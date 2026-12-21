import asyncio
import base64
import ctypes
import json
import os
import re
import socket
import subprocess
import threading
import time
from urllib.parse import urlparse

import requests
import websockets

AUTH_COOKIE_NAMES = {"EPIC_BEARER_TOKEN", "EPIC_SSO"}

JS_READ_ACCOUNT_NAME = r"""
(() => {
    const selectors = [
        'epic-header',
        '[data-testid="user-menu"]',
        'header button[aria-label]',
        'header a[aria-label]',
    ];
    for (const sel of selectors) {
        const el = document.querySelector(sel);
        if (!el) continue;
        const label = (el.getAttribute('aria-label') || el.innerText || '').trim();
        if (label && !/ลงชื่อเข้าใช้|Sign In|ดาวน์โหลด|Download|Epic Games/i.test(label) && label.length <= 40) {
            return label.split('\n')[0].trim();
        }
    }
    return '';
})()
"""

JS_RESUME_ACCOUNT = r"""
(() => {
    if (!/ยินดีต้อนรับกลับมา|Welcome back/i.test(document.body.innerText || '')) {
        return false;
    }
    const el = Array.from(document.querySelectorAll('button, div[role="button"], a')).find(node => {
        if (node.offsetWidth <= 0) return false;
        const text = (node.innerText || '').trim();
        return (
            node.getAttribute('data-testid') === 'account-card' ||
            node.classList.contains('account-card') ||
            /ดำเนินการต่อ|Continue/i.test(text) ||
            (text.length > 0 && (node.querySelector('img') || node.querySelector('svg')))
        );
    });
    if (el) { el.click(); return true; }
    return false;
})()
"""

JS_INSPECT_STORE_PAGE = r"""
(() => {
    const ownedRe = /^(อยู่ในคลัง|ในไลบรารี|ดูในคลัง|IN LIBRARY|OWNED|INSTALL)$/i;
    const ownedLooseRe = /อยู่ในคลัง|ในไลบรารี|ดูในคลัง|IN LIBRARY|OWNED/i;
    const claimRe = /^(รับ|ดาวน์โหลด|GET|GET IT NOW)$/i;

    // 1. Bypass age gate if visible
    const ageBtn = Array.from(document.querySelectorAll('button, a')).find(b => {
        if (b.offsetWidth <= 0) return false;
        const t = (b.innerText || '').trim();
        return /^(ดำเนินการต่อ|Continue|ดูผลิตภัณฑ์|View Product|ยืนยัน)$/i.test(t);
    });
    if (ageBtn && !ageBtn.closest('header, nav')) {
        ageBtn.click();
        return { status: 'age_gate', text: (ageBtn.innerText || '').trim() };
    }

    // 2. Prioritize official purchase CTA button (never matches header Download Launcher button)
    const primaryCta = document.querySelector('[data-testid="purchase-cta-button"]');
    if (primaryCta && primaryCta.offsetWidth > 0) {
        const text = (primaryCta.innerText || '').trim();
        if (ownedLooseRe.test(text)) {
            return { status: 'already_owned', text };
        }
        if (/ดาวน์โหลด|รับ|GET/i.test(text)) {
            return { status: 'can_claim', text };
        }
        if (text) {
            return { status: 'other', text };
        }
    }

    // 3. Fallback: scan non-header buttons
    const bodyBtns = Array.from(document.querySelectorAll('button')).filter(
        b => b.offsetWidth > 0 && !b.closest('header, nav')
    );
    const ownedBtn = bodyBtns.find(b => ownedRe.test((b.innerText || '').trim()));
    if (ownedBtn) {
        return { status: 'already_owned', text: ownedBtn.innerText.trim() };
    }
    const claimBtn = bodyBtns.find(b => claimRe.test((b.innerText || '').trim()));
    if (claimBtn) {
        return { status: 'can_claim', text: claimBtn.innerText.trim() };
    }

    return { status: 'loading', text: '' };
})()
"""

JS_CLICK_PURCHASE_CTA = r"""
(() => {
    const primaryCta = document.querySelector('[data-testid="purchase-cta-button"]');
    if (primaryCta && primaryCta.offsetWidth > 0) {
        primaryCta.click();
        return true;
    }
    const claimBtn = Array.from(document.querySelectorAll('button')).find(b => {
        if (b.offsetWidth <= 0 || b.closest('header, nav')) return false;
        return /^(รับ|ดาวน์โหลด|GET|GET IT NOW)$/i.test((b.innerText || '').trim());
    });
    if (claimBtn) {
        claimBtn.click();
        return true;
    }
    return false;
})()
"""

JS_CHECK_ORDER_OR_COMPLETE = r"""
(() => {
    const orderRe = /เพิ่มไปยังไลบรารี|ADD TO LIBRARY|ทำการสั่งซื้อ|PLACE ORDER|SUBMIT ORDER/i;
    const ownedRe = /อยู่ในคลัง|ในไลบรารี|ดูในคลัง|IN LIBRARY|OWNED/i;
    const doneModalRe = /ติดตั้ง Epic Games Launcher หรือยัง|Have you installed the Epic Games Launcher|ขอบคุณที่สั่งซื้อ|Thank you for buying|Your order has been placed/i;
    const captchaRe = /hcaptcha|arkoselabs|funcaptcha|captcha|challenge/i;

    // 1. Check if CAPTCHA / challenge is visible
    const hasCaptcha = Array.from(document.querySelectorAll('iframe')).some(f => {
        const src = (f.getAttribute('src') || '') + ' ' + (f.getAttribute('title') || '');
        return f.offsetWidth > 50 && captchaRe.test(src);
    });
    if (hasCaptcha) {
        return { state: 'captcha' };
    }

    // 2. Check if already completed (F2P direct-add or thank-you modal)
    const bodyText = document.body.innerText || '';
    if (doneModalRe.test(bodyText)) {
        return { state: 'completed', reason: 'done_modal' };
    }
    const primaryCta = document.querySelector('[data-testid="purchase-cta-button"]');
    if (primaryCta && ownedRe.test((primaryCta.innerText || '').trim())) {
        return { state: 'completed', reason: 'cta_in_library' };
    }

    // 3. Check same-origin iframes for Place Order / Add to Library
    const clickInDoc = (doc) => {
        const btns = Array.from(doc.querySelectorAll('button, div[role="button"], a'));
        const target = btns.find(b => b.offsetWidth > 0 && !b.disabled && orderRe.test((b.innerText || '').trim()));
        if (target) {
            target.click();
            return target.innerText.trim();
        }
        return null;
    };

    for (const f of Array.from(document.querySelectorAll('iframe'))) {
        try {
            if (f.contentDocument) {
                const clickedText = clickInDoc(f.contentDocument);
                if (clickedText) {
                    return { state: 'clicked_order', text: clickedText, inIframe: true };
                }
            }
        } catch (e) {}
    }

    // 4. Fallback: main document
    const clickedMain = clickInDoc(document);
    if (clickedMain) {
        return { state: 'clicked_order', text: clickedMain, inIframe: false };
    }

    return { state: 'waiting' };
})()
"""

JS_CLICK_ORDER_IN_FRAME = r"""
(() => {
    const orderRe = /เพิ่มไปยังไลบรารี|ADD TO LIBRARY|ทำการสั่งซื้อ|PLACE ORDER|SUBMIT ORDER/i;
    const btns = Array.from(document.querySelectorAll('button, div[role="button"], a'));
    const target = btns.find(b => b.offsetWidth > 0 && !b.disabled && orderRe.test((b.innerText || '').trim()));
    if (target) {
        target.click();
        return { clicked: true, text: target.innerText.trim() };
    }
    return { clicked: false };
})()
"""

JS_VERIFY_CLAIMED = r"""
(() => {
    const ownedRe = /อยู่ในคลัง|ในไลบรารี|ดูในคลัง|IN LIBRARY|OWNED/i;
    const doneModalRe = /ติดตั้ง Epic Games Launcher หรือยัง|Have you installed the Epic Games Launcher|ขอบคุณที่สั่งซื้อ|Thank you for buying|Your order has been placed/i;
    const captchaRe = /hcaptcha|arkoselabs|funcaptcha|captcha|challenge/i;

    const hasCaptcha = Array.from(document.querySelectorAll('iframe')).some(f => {
        const src = (f.getAttribute('src') || '') + ' ' + (f.getAttribute('title') || '');
        return f.offsetWidth > 50 && captchaRe.test(src);
    });
    if (hasCaptcha) {
        return { state: 'captcha' };
    }

    if (doneModalRe.test(document.body.innerText || '')) {
        return { state: 'confirmed', reason: 'done_modal' };
    }

    const primaryCta = document.querySelector('[data-testid="purchase-cta-button"]');
    if (primaryCta && ownedRe.test((primaryCta.innerText || '').trim())) {
        return { state: 'confirmed', reason: 'cta_in_library' };
    }

    return { state: 'pending' };
})()
"""


BROWSER_SPECS = [
    ("Microsoft Edge", ("Microsoft", "Edge", "Application", "msedge.exe")),
    ("Google Chrome", ("Google", "Chrome", "Application", "chrome.exe")),
    ("Brave", ("BraveSoftware", "Brave-Browser", "Application", "brave.exe")),
    ("Vivaldi", ("Vivaldi", "Application", "vivaldi.exe")),
    ("Opera GX", ("Programs", "Opera GX", "opera.exe")),
    ("Opera", ("Programs", "Opera", "opera.exe")),
]


def list_installed_browsers():
    pf86 = os.environ.get("ProgramFiles(x86)", r"C:\Program Files (x86)")
    pf64 = os.environ.get("ProgramFiles", r"C:\Program Files")
    local_app = os.environ.get("LOCALAPPDATA", "")

    found = []
    seen_paths = set()
    for label, rel in BROWSER_SPECS:
        for base in (pf86, pf64, local_app):
            if not base:
                continue
            path = os.path.join(base, *rel)
            norm = os.path.normcase(os.path.abspath(path))
            if os.path.isfile(path) and norm not in seen_paths:
                seen_paths.add(norm)
                found.append((label, path))
                break
    return found


def find_browser(custom_path=""):
    if custom_path and os.path.isfile(custom_path):
        return custom_path
    installed = list_installed_browsers()
    return installed[0][1] if installed else None


def get_free_port():
    with socket.socket(socket.AF_INET, socket.SOCK_STREAM) as sock:
        sock.bind(("127.0.0.1", 0))
        return sock.getsockname()[1]


RUN_LOCK_NAME = "Local\\EpicGamesAutoClaimerBrowser"
ERROR_ALREADY_EXISTS = 183
_WAIT_OBJECT_0 = 0
_WAIT_ABANDONED = 0x80
_fallback_lock = threading.Lock()
_held_condition = threading.Condition()
_held_locally = False
_kernel32 = None


def _get_kernel32():
    global _kernel32
    if _kernel32 is None:
        kernel32 = ctypes.WinDLL("kernel32", use_last_error=True)
        kernel32.CreateMutexW.restype = ctypes.c_void_p
        kernel32.CreateMutexW.argtypes = (ctypes.c_void_p, ctypes.c_int, ctypes.c_wchar_p)
        kernel32.WaitForSingleObject.restype = ctypes.c_uint32
        kernel32.WaitForSingleObject.argtypes = (ctypes.c_void_p, ctypes.c_uint32)
        kernel32.ReleaseMutex.argtypes = (ctypes.c_void_p,)
        kernel32.CloseHandle.argtypes = (ctypes.c_void_p,)
        _kernel32 = kernel32
    return _kernel32


def acquire_browser_lock(timeout=0.0):
    """Guard the shared browser profile across processes and threads.

    Returns an opaque token when acquired, None when another run holds it.
    A local flag gives non-reentrant semantics inside one process; the named
    mutex covers other processes and is released by the OS if we crash.
    """
    global _held_locally
    deadline = time.monotonic() + max(0.0, timeout)
    with _held_condition:
        while _held_locally:
            remaining = deadline - time.monotonic()
            if remaining <= 0:
                return None
            _held_condition.wait(remaining)
        _held_locally = True

    token = False  # False = could not create the OS lock; run anyway
    try:
        if os.name == "nt":
            kernel32 = _get_kernel32()
            handle = kernel32.CreateMutexW(None, True, RUN_LOCK_NAME)
            if handle:
                if ctypes.get_last_error() != ERROR_ALREADY_EXISTS:
                    token = handle
                else:
                    remaining_ms = max(0, int((deadline - time.monotonic()) * 1000))
                    if kernel32.WaitForSingleObject(handle, remaining_ms) in (_WAIT_OBJECT_0, _WAIT_ABANDONED):
                        token = handle
                    else:
                        kernel32.CloseHandle(handle)
                        token = None
        else:
            token = True if _fallback_lock.acquire(blocking=False) else None
    except Exception:
        token = False

    if token is None:
        with _held_condition:
            _held_locally = False
            _held_condition.notify()
    return token


def release_browser_lock(token):
    global _held_locally
    if token is None:
        return
    try:
        if token is True:
            try:
                _fallback_lock.release()
            except RuntimeError:
                pass
        elif token:
            kernel32 = _get_kernel32()
            kernel32.ReleaseMutex(token)
            kernel32.CloseHandle(token)
    except Exception:
        pass
    finally:
        with _held_condition:
            _held_locally = False
            _held_condition.notify()


def cleanup_profile_browser(profile_dir):
    if not profile_dir:
        return
    needle = os.path.basename(os.path.normpath(profile_dir))
    if not needle:
        return
    safe_needle = needle.replace("'", "''")
    ps_cmd = (
        "Get-CimInstance Win32_Process | Where-Object { "
        "$_.Name -in @('msedge.exe','chrome.exe','brave.exe','vivaldi.exe','opera.exe') -and "
        f"$_.CommandLine -like '*{safe_needle}*' "
        "} | ForEach-Object { Stop-Process -Id $_.ProcessId -Force -ErrorAction SilentlyContinue }"
    )
    try:
        subprocess.run(
            ["powershell", "-NoProfile", "-Command", ps_cmd],
            timeout=6,
            capture_output=True,
            creationflags=getattr(subprocess, "CREATE_NO_WINDOW", 0),
        )
    except Exception:
        pass


class CDPClient:
    def __init__(self, ws):
        self.ws = ws
        self._next_id = 1

    async def send(self, method, params=None, timeout=15):
        cmd_id = self._next_id
        self._next_id += 1
        await self.ws.send(json.dumps({"id": cmd_id, "method": method, "params": params or {}}))
        deadline = time.monotonic() + timeout
        while True:
            remaining = deadline - time.monotonic()
            if remaining <= 0:
                return {}
            raw = await asyncio.wait_for(self.ws.recv(), timeout=remaining)
            resp = json.loads(raw)
            if resp.get("id") == cmd_id:
                return resp

    async def evaluate(self, expression, timeout=15):
        res = await self.send(
            "Runtime.evaluate",
            {"expression": expression, "returnByValue": True},
            timeout=timeout,
        )
        return res.get("result", {}).get("result", {}).get("value")


def launch_browser(browser_path, profile_dir, port, hide_window=False, start_url=None):
    os.makedirs(profile_dir, exist_ok=True)
    cleanup_profile_browser(profile_dir)
    time.sleep(0.5)

    cmd = [
        browser_path,
        f"--user-data-dir={profile_dir}",
        f"--remote-debugging-port={port}",
        "--no-first-run",
        "--no-default-browser-check",
        "--disable-features=msStartupBoost",
        "--window-size=1280,900",
    ]
    if hide_window:
        cmd.append("--window-position=-2400,-2400")
    else:
        cmd.append("--window-position=120,80")
    if start_url:
        cmd.append(start_url)
    return subprocess.Popen(cmd)


def get_page_target(port, timeout=15):
    deadline = time.monotonic() + timeout
    while time.monotonic() < deadline:
        try:
            resp = requests.get(f"http://127.0.0.1:{port}/json", timeout=2)
            for target in resp.json():
                if target.get("type") == "page" and target.get("webSocketDebuggerUrl"):
                    return target
        except Exception:
            pass
        time.sleep(0.75)
    return None


def get_browser_ws_url(port, timeout=20):
    deadline = time.monotonic() + timeout
    while time.monotonic() < deadline:
        try:
            resp = requests.get(f"http://127.0.0.1:{port}/json/version", timeout=2)
            ws_url = resp.json().get("webSocketDebuggerUrl")
            if ws_url:
                return ws_url
        except Exception:
            pass
        time.sleep(0.5)
    return None


def is_authenticated_cookie_set(cookie_names):
    return bool(set(cookie_names or ()) & AUTH_COOKIE_NAMES)


def _extract_epic_cookie_names(cookies):
    names = set()
    for c in cookies or ():
        if not (c.get("value") or "").strip():
            continue
        domain = (c.get("domain") or "").lstrip(".").lower()
        if domain == "epicgames.com" or domain.endswith(".epicgames.com"):
            name = c.get("name")
            if name:
                names.add(name)
    return names


def is_store_page_url(url):
    parsed = urlparse((url or "").strip())
    host = (parsed.hostname or "").lower()
    path = (parsed.path or "").lower()
    return (
        parsed.scheme in ("http", "https")
        and host == "store.epicgames.com"
        and not path.startswith("/id/")
    )


async def has_epic_auth_cookies(cdp):
    res = await cdp.send(
        "Network.getCookies",
        {"urls": ["https://store.epicgames.com", "https://www.epicgames.com"]},
    )
    cookies = res.get("result", {}).get("cookies", [])
    names = {c.get("name") for c in cookies if (c.get("value") or "").strip()}
    return is_authenticated_cookie_set(names), sorted(n for n in names if n and "EPIC" in n)


def _get_store_page_target(port):
    try:
        targets = requests.get(f"http://127.0.0.1:{port}/json", timeout=2).json()
    except Exception:
        return None
    for target in targets:
        if target.get("type") == "page" and is_store_page_url(target.get("url")):
            return target
    return None


async def _try_read_display_name(port):
    target = _get_store_page_target(port)
    if not target or not target.get("webSocketDebuggerUrl"):
        return ""
    try:
        async with websockets.connect(target["webSocketDebuggerUrl"], max_size=2**22) as page_ws:
            page_cdp = CDPClient(page_ws)
            name = await page_cdp.evaluate(JS_READ_ACCOUNT_NAME, timeout=4)
            return str(name).strip() if name else ""
    except Exception:
        return ""


async def wait_for_login(browser_path, profile_dir, lang="en", timeout=300, logger=None, cancel_event=None):
    port = get_free_port()
    url_locale = "th" if lang == "th" else "en-US"
    login_url = (
        f"https://www.epicgames.com/id/login"
        f"?redirectUrl=https%3A%2F%2Fstore.epicgames.com%2F{url_locale}%2F"
    )
    proc = launch_browser(browser_path, profile_dir, port, hide_window=False, start_url=login_url)
    logged_in = False
    account_name = ""
    try:
        browser_ws_url = get_browser_ws_url(port, timeout=20)
        if not browser_ws_url:
            if logger:
                logger.warning("Could not connect to browser CDP endpoint on port %d.", port)
            return False, ""

        async with websockets.connect(browser_ws_url, max_size=2**24, ping_interval=20) as ws:
            cdp = CDPClient(ws)
            deadline = time.monotonic() + timeout
            while time.monotonic() < deadline:
                if cancel_event is not None and cancel_event.is_set():
                    if logger:
                        logger.info("Epic Games login wait cancelled by user.")
                    break
                try:
                    res = await cdp.send("Storage.getCookies", timeout=5)
                except websockets.ConnectionClosed:
                    break

                cookies = res.get("result", {}).get("cookies", [])
                epic_cookies = _extract_epic_cookie_names(cookies)

                if is_authenticated_cookie_set(epic_cookies) and _get_store_page_target(port):
                    if logger:
                        logger.info(
                            "Verified Epic Games login (cookies=%s).",
                            sorted(epic_cookies & AUTH_COOKIE_NAMES),
                        )
                    await asyncio.sleep(3)
                    account_name = await _try_read_display_name(port)
                    logged_in = True
                    break

                for _ in range(3):
                    if cancel_event is not None and cancel_event.is_set():
                        break
                    await asyncio.sleep(0.5)

            try:
                await cdp.send("Browser.close", timeout=5)
            except Exception:
                pass
    except websockets.ConnectionClosed:
        pass
    except Exception as exc:
        if logger:
            logger.warning("Login wait interrupted: %s", exc)
    finally:
        try:
            proc.wait(timeout=5)
        except Exception:
            try:
                proc.terminate()
            except Exception:
                pass
            cleanup_profile_browser(profile_dir)
    return logged_in, account_name


async def _try_click_order_in_oopif(port):
    try:
        targets = requests.get(f"http://127.0.0.1:{port}/json", timeout=2).json()
    except Exception:
        return None

    for target in targets:
        if target.get("type") != "iframe":
            continue
        url = (target.get("url") or "").lower()
        ws_url = target.get("webSocketDebuggerUrl")
        if not ws_url or "epicgames.com" not in url:
            continue
        try:
            async with websockets.connect(ws_url, max_size=2**22) as iframe_ws:
                iframe_cdp = CDPClient(iframe_ws)
                val = await iframe_cdp.evaluate(JS_CLICK_ORDER_IN_FRAME, timeout=5)
                if isinstance(val, dict) and val.get("clicked"):
                    return val.get("text") or "PLACE ORDER"
        except Exception:
            continue
    return None


JS_DISMISS_POST_CLAIM_MODAL = r"""
(() => {
  let dismissed = false;
  const dialogs = Array.from(document.querySelectorAll('[role="dialog"], [aria-modal="true"], [class*="modal" i]'));
  for (const dlg of dialogs) {
    const style = window.getComputedStyle(dlg);
    if (style.display === 'none' || style.visibility === 'hidden' || style.opacity === '0') continue;
    const rect = dlg.getBoundingClientRect();
    if (rect.width < 120 || rect.height < 80) continue;

    // 1. Prefer explicit Close / X button inside the modal
    const closeBtn = dlg.querySelector(
      'button[aria-label*="close" i], button[aria-label*="dismiss" i], button[aria-label*="ปิด"], button[data-testid*="close" i]'
    );
    if (closeBtn) {
      closeBtn.click();
      dismissed = true;
      continue;
    }

    // 2. Fallback: small icon-only button near top-right corner of the dialog (Epic Launcher modal X)
    const buttons = Array.from(dlg.querySelectorAll('button'));
    for (const b of buttons) {
      const br = b.getBoundingClientRect();
      const txt = (b.innerText || '').trim();
      const nearTopRight = br.width > 0 && br.width <= 56 && br.height <= 56 && (br.right >= rect.right - 80) && (br.top <= rect.top + 80);
      if (nearTopRight && (txt === '' || txt === '×' || txt === '✕' || txt.toLowerCase() === 'x')) {
        b.click();
        dismissed = true;
        break;
      }
    }
  }
  try {
    document.dispatchEvent(new KeyboardEvent('keydown', { key: 'Escape', code: 'Escape', keyCode: 27, bubbles: true }));
    document.dispatchEvent(new KeyboardEvent('keyup', { key: 'Escape', code: 'Escape', keyCode: 27, bubbles: true }));
  } catch (e) {}
  return dismissed;
})()
"""


def _build_proof_overlay_js(stamp_text):
    safe_stamp = json.dumps(str(stamp_text or "CLAIMED"))
    return f"""
(() => {{
  const ownedRe = /\\b(in library|owned)\\b|ในไลบรารี|เป็นเจ้าของแล้ว/i;
  const ctas = Array.from(document.querySelectorAll('button, a[role="button"], [data-testid*="purchase" i]'));
  let target = null;
  for (const el of ctas) {{
    const txt = (el.innerText || el.textContent || '').trim();
    if (!txt || txt.length > 40 || !ownedRe.test(txt)) continue;
    const r = el.getBoundingClientRect();
    if (r.width >= 60 && r.height >= 24) {{
      target = el;
      break;
    }}
  }}
  if (target) {{
    target.dataset.epicOrigOutline = target.style.outline || '';
    target.dataset.epicOrigShadow = target.style.boxShadow || '';
    target.dataset.epicOrigRadius = target.style.borderRadius || '';
    target.style.outline = '3px solid #22C55E';
    target.style.boxShadow = '0 0 0 6px rgba(34, 197, 94, 0.28), 0 0 26px rgba(34, 197, 94, 0.55)';
    target.style.borderRadius = '10px';
    target.dataset.epicProofTarget = '1';
  }}
  const old = document.getElementById('__epic_claim_proof_badge__');
  if (old) old.remove();
  const badge = document.createElement('div');
  badge.id = '__epic_claim_proof_badge__';
  badge.textContent = {safe_stamp};
  Object.assign(badge.style, {{
    position: 'fixed',
    left: '20px',
    bottom: '20px',
    zIndex: '2147483647',
    padding: '9px 15px',
    borderRadius: '12px',
    background: 'rgba(10, 16, 28, 0.88)',
    border: '1.5px solid rgba(34, 197, 94, 0.72)',
    color: '#DCFCE7',
    fontFamily: '"Segoe UI", system-ui, sans-serif',
    fontSize: '13px',
    fontWeight: '700',
    letterSpacing: '0.01em',
    boxShadow: '0 8px 28px rgba(0, 0, 0, 0.48)',
    backdropFilter: 'blur(10px)',
    pointerEvents: 'none',
  }});
  document.body.appendChild(badge);
  return Boolean(target);
}})()
"""


JS_REMOVE_PROOF_OVERLAY = r"""
(() => {
  const badge = document.getElementById('__epic_claim_proof_badge__');
  if (badge) badge.remove();
  document.querySelectorAll('[data-epic-proof-target="1"]').forEach(el => {
    el.style.outline = el.dataset.epicOrigOutline || '';
    el.style.boxShadow = el.dataset.epicOrigShadow || '';
    el.style.borderRadius = el.dataset.epicOrigRadius || '';
    delete el.dataset.epicProofTarget;
    delete el.dataset.epicOrigOutline;
    delete el.dataset.epicOrigShadow;
    delete el.dataset.epicOrigRadius;
  });
  return true;
})()
"""


async def _dismiss_post_claim_modals(cdp):
    """Close Epic's post-claim Launcher download popup so the 'In Library' state is clearly visible."""
    for _ in range(2):
        try:
            dismissed = await cdp.evaluate(JS_DISMISS_POST_CLAIM_MODAL)
            if not dismissed:
                break
            await asyncio.sleep(0.45)
        except Exception:
            break


async def _capture_screenshot(cdp, screenshot_dir, prefix, slug):
    if not screenshot_dir:
        return None
    os.makedirs(screenshot_dir, exist_ok=True)
    safe_slug = re.sub(r"[^a-zA-Z0-9_-]+", "-", slug or "game").strip("-")[:60] or "game"
    path = os.path.join(screenshot_dir, f"{prefix}_{safe_slug}_{int(time.time())}.png")
    res = await cdp.send("Page.captureScreenshot", {"format": "png"})
    data = res.get("result", {}).get("data")
    if not data:
        return None
    with open(path, "wb") as fh:
        fh.write(base64.b64decode(data))
    return path


async def claim_single_game(cdp, port, game, screenshot_dir, logger):
    url = game["url"]
    title = game["title"]
    slug = game.get("slug") or title

    logger.info("Opening %s (%s)", title, url)
    await cdp.send("Page.navigate", {"url": url})
    await asyncio.sleep(4)

    resumed = await cdp.evaluate(JS_RESUME_ACCOUNT)
    if resumed:
        logger.info("Resumed saved Epic account session; waiting 4s...")
        await asyncio.sleep(4)

    # Poll up to 15s for hydration, age gate, and ownership status
    btn_status = "loading"
    btn_text = ""
    for _ in range(15):
        val = await cdp.evaluate(JS_INSPECT_STORE_PAGE) or {}
        btn_status = val.get("status", "loading")
        btn_text = val.get("text", "")
        if btn_status == "age_gate":
            logger.info("Bypassed age gate ('%s').", btn_text)
            await asyncio.sleep(2)
            continue
        if btn_status in ("already_owned", "can_claim"):
            break
        await asyncio.sleep(1)

    logger.info("Status for '%s': %s ('%s')", title, btn_status, btn_text)

    if btn_status == "already_owned":
        return {"status": "already_owned", "screenshot": None, "detail": btn_text}

    if btn_status != "can_claim":
        ss = await _capture_screenshot(cdp, screenshot_dir, "failed", slug)
        return {"status": "failed", "screenshot": ss, "detail": f"Unexpected CTA state: {btn_status} ({btn_text})"}

    clicked_cta = await cdp.evaluate(JS_CLICK_PURCHASE_CTA)
    if not clicked_cta:
        ss = await _capture_screenshot(cdp, screenshot_dir, "failed", slug)
        return {"status": "failed", "screenshot": ss, "detail": "Could not click purchase CTA"}

    logger.info("Clicked CTA for '%s'; waiting for checkout or direct library add...", title)

    clicked_order = False
    direct_completed = False
    for attempt in range(1, 21):
        await asyncio.sleep(1)
        val = await cdp.evaluate(JS_CHECK_ORDER_OR_COMPLETE) or {}
        state = val.get("state")

        if state == "captcha":
            ss = await _capture_screenshot(cdp, screenshot_dir, "captcha", slug)
            return {"status": "captcha", "screenshot": ss, "detail": "CAPTCHA challenge detected"}

        if state == "completed":
            logger.info("Direct-add completed for '%s' (%s at %ds).", title, val.get("reason"), attempt)
            direct_completed = True
            break

        if state == "clicked_order":
            logger.info(
                "Clicked order confirmation '%s' at %ds (inIframe=%s).",
                val.get("text"), attempt, val.get("inIframe"),
            )
            clicked_order = True
            break

        # Also check cross-origin checkout iframes via CDP target list
        if attempt >= 3:
            oopif_text = await _try_click_order_in_oopif(port)
            if oopif_text:
                logger.info("Clicked cross-origin checkout button '%s' at %ds.", oopif_text, attempt)
                clicked_order = True
                break

    if not direct_completed and not clicked_order:
        ss = await _capture_screenshot(cdp, screenshot_dir, "timeout", slug)
        return {"status": "failed", "screenshot": ss, "detail": "Checkout button did not appear within 20s"}

    # Verify post-order completion (instead of blind sleep)
    if clicked_order:
        confirmed = False
        for _ in range(15):
            await asyncio.sleep(1)
            ver = await cdp.evaluate(JS_VERIFY_CLAIMED) or {}
            vstate = ver.get("state")
            if vstate == "captcha":
                ss = await _capture_screenshot(cdp, screenshot_dir, "captcha", slug)
                return {"status": "captcha", "screenshot": ss, "detail": "CAPTCHA triggered after clicking order"}
            if vstate == "confirmed":
                logger.info("Order confirmed for '%s' (%s).", title, ver.get("reason"))
                confirmed = True
                break
        if not confirmed:
            ss = await _capture_screenshot(cdp, screenshot_dir, "unconfirmed", slug)
            return {"status": "failed", "screenshot": ss, "detail": "Order clicked but library confirmation not seen"}

    if screenshot_dir:
        await _dismiss_post_claim_modals(cdp)
        stamp = time.strftime("✓ CLAIMED · %Y-%m-%d %H:%M · Epic Auto-Claimer")
        try:
            await cdp.evaluate(_build_proof_overlay_js(stamp))
            await asyncio.sleep(0.15)
        except Exception:
            pass
        try:
            ss = await _capture_screenshot(cdp, screenshot_dir, "claimed", slug)
        finally:
            try:
                await cdp.evaluate(JS_REMOVE_PROOF_OVERLAY)
            except Exception:
                pass
    else:
        ss = None
    return {"status": "claimed", "screenshot": ss, "detail": "ok"}
