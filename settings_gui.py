import asyncio
import ctypes
from datetime import datetime, timezone
import os
from pathlib import Path
import re
import sys
import threading
import time
import webbrowser

# =============================================================================
# App Metadata — Edit your name & GitHub URL below before publishing/building!
# =============================================================================
APP_VERSION = "1.5.0"
APP_AUTHOR = "xPondDuckz"
APP_GITHUB_URL = "https://github.com/xPondDuckz/epic-games-auto-claimer"
APP_LICENSE = "MIT License"
GITHUB_RELEASES_API_URL = "https://api.github.com/repos/xPondDuckz/epic-games-auto-claimer/releases/latest"

SETTINGS_MUTEX_NAME = "Local\\EpicGamesAutoClaimerSettings"
ERROR_ALREADY_EXISTS = 183
WINDOW_TITLE = "Epic Games Auto-Claimer"

SCHEDULE_CHOICES = ("logon_only", "logon_daily", "logon_interval", "daily_only")
NAV_TABS = ("dashboard", "history", "settings", "account", "about")

_ACTIVE_WINDOW = None

GUI_STRINGS = {
    "en": {
        "win_title": WINDOW_TITLE,
        "header_sub_first_run": "First-Time Setup • Sign in & save to start",
        "btn_save_first_run": "Save & Start in System Tray",
        "btn_sign_in": "Sign in to Epic Games",
        "err_webhook": "Invalid Discord Webhook URL (must start with https://discord.com/api/webhooks/...).",
        "err_time": "Invalid daily time. Use 24-hour HH:MM format (e.g. 10:00).",
        "err_interval": "Interval must be a whole number between 1 and 24 hours.",
        "err_login_required": "Please sign in to Epic Games first to enable Auto-Claim (or switch to Notify-Only mode).",
        "status_test_ok": "Test notification sent!",
        "status_test_none": "Enable Windows Notifications or enter a Discord Webhook URL first.",
        "status_test_warn": "Test completed with warnings: {detail}",
        "status_check_claimed": "Claimed: {titles}",
        "status_check_found_safe": "Found {count} active free game(s): {titles}",
        "status_check_owned": "All current free games are already in your library.",
        "status_check_none": "No active free games found right now.",
        "status_check_auth": "Session expired — please sign in to Epic Games again.",
        "status_check_err": "Check failed: {detail}",
        "status_login_ok": "Signed in successfully{user}!",
        "status_login_fail": "Sign-in cancelled or timed out.",
        "status_login_cancelled": "Sign-in cancelled.",
        "status_busy": "Another run is using the browser. Wait for it to finish, then retry.",
        "no_browser_found": "No supported Chromium browser found.",
        "security_summary": (
            "• Zero Password Storage: Logins stay exclusively inside your local isolated browser profile.\n"
            "• Minimal Network Surface: Connects only to Epic Games Store API & optional Discord Webhook.\n"
            "• 100% Local & Open Source: No telemetry, no analytics, no remote servers.\n"
            "• Full Uninstall: Use Account & Reset -> Reset All & Uninstall to remove all local data."
        ),
    },
    "th": {
        "win_title": WINDOW_TITLE,
        "header_sub_first_run": "ตั้งค่าเริ่มต้น • เข้าสู่ระบบและกดบันทึกเพื่อเริ่มทำงาน",
        "btn_save_first_run": "บันทึกและเริ่มทำงานที่ System Tray",
        "btn_sign_in": "เข้าสู่ระบบ Epic Games",
        "err_webhook": "ลิงก์ Discord Webhook ไม่ถูกต้อง (ต้องขึ้นต้นด้วย https://discord.com/api/webhooks/...)",
        "err_time": "รูปแบบเวลาไม่ถูกต้อง กรุณาใช้รูปแบบ 24 ชั่วโมง HH:MM (เช่น 10:00)",
        "err_interval": "ระยะเวลาต้องเป็นตัวเลขจำนวนเต็มระหว่าง 1 ถึง 24 ชั่วโมง",
        "err_login_required": "กรุณาเข้าสู่ระบบ Epic Games ก่อนบันทึกโหมดรับอัตโนมัติ (หรือเปลี่ยนเป็นโหมดแจ้งเตือนอย่างเดียว)",
        "status_test_ok": "ส่งการแจ้งเตือนทดสอบเรียบร้อยแล้ว!",
        "status_test_none": "กรุณาเปิดแจ้งเตือน Windows หรือใส่ลิงก์ Discord Webhook ก่อนทดสอบ",
        "status_test_warn": "ทดสอบเสร็จสิ้นพร้อมคำเตือน: {detail}",
        "status_check_claimed": "กดรับเกมสำเร็จ: {titles}",
        "status_check_found_safe": "พบเกมแจกฟรีตอนนี้ {count} เกม: {titles}",
        "status_check_owned": "เกมแจกฟรีทั้งหมดมีอยู่ในคลังของคุณแล้ว",
        "status_check_none": "ไม่พบเกมแจกฟรีในขณะนี้",
        "status_check_auth": "เซสชันหมดอายุ — กรุณาเข้าสู่ระบบ Epic Games ใหม่",
        "status_check_err": "ตรวจสอบล้มเหลว: {detail}",
        "status_login_ok": "เข้าสู่ระบบสำเร็จ{user}!",
        "status_login_fail": "ยกเลิกการเข้าสู่ระบบหรือหมดเวลา",
        "status_login_cancelled": "ยกเลิกการเข้าสู่ระบบแล้ว",
        "status_busy": "มีการทำงานอื่นกำลังใช้เบราว์เซอร์อยู่ กรุณารอให้เสร็จแล้วลองใหม่",
        "no_browser_found": "ไม่พบเบราว์เซอร์ Chromium ที่รองรับในเครื่อง",
        "security_summary": (
            "• ไม่เก็บรหัสผ่าน: ข้อมูลการเข้าสู่ระบบอยู่เฉพาะในโฟลเดอร์โปรไฟล์เบราว์เซอร์แยกอิสระบนเครื่องของคุณ\n"
            "• เชื่อมต่อเฉพาะที่จำเป็น: เชื่อมต่อเฉพาะ Epic Games Store API และ Discord Webhook (ถ้าตั้งค่า)\n"
            "• ทำงานในเครื่อง 100% & โอเพนซอร์ส: ไม่มี Telemetry ไม่ส่งข้อมูลออกภายนอก\n"
            "• ลบข้อมูลทั้งหมดได้ทันที: ไปที่ บัญชี & รีเซ็ต -> รีเซ็ตทั้งหมด & ถอนการติดตั้ง"
        ),
    },
}


def parse_semver(v):
    """Parse a version string like 'v1.2.3' or '1.2' into a comparable (major, minor, patch) tuple."""
    text = str(v or "").strip().lstrip("vV")
    match = re.match(r"^(\d+)(?:\.(\d+))?(?:\.(\d+))?", text)
    if not match:
        return (0, 0, 0)
    return (
        int(match.group(1)),
        int(match.group(2) or 0),
        int(match.group(3) or 0),
    )


def check_latest_release(current_version=APP_VERSION, timeout=8):
    """Manually query GitHub Releases API for the latest tag (opt-in only, never called on startup)."""
    import requests

    cur_clean = str(current_version or APP_VERSION).strip().lstrip("vV")
    headers = {
        "Accept": "application/vnd.github+json",
        "User-Agent": f"EpicAutoClaim/{cur_clean}",
    }
    try:
        resp = requests.get(GITHUB_RELEASES_API_URL, headers=headers, timeout=timeout)
        if resp.status_code != 200:
            return {"ok": False, "error": f"GitHub API returned HTTP {resp.status_code}"}
        payload = resp.json() if hasattr(resp, "json") else {}
        if not isinstance(payload, dict):
            return {"ok": False, "error": "Invalid GitHub API response"}
        tag = str(payload.get("tag_name") or "").strip()
        if not tag:
            return {"ok": False, "error": "No release tag found"}
        html_url = str(payload.get("html_url") or f"{APP_GITHUB_URL}/releases").strip()
        release_name = str(payload.get("name") or tag).strip()
        notes = str(payload.get("body") or "").strip()
        if len(notes) > 2500:
            notes = notes[:2497].rstrip() + "..."
        published_at = str(payload.get("published_at") or "").strip()
        has_update = parse_semver(tag) > parse_semver(cur_clean)
        import updater

        assets = updater.extract_release_assets(payload)
        return {
            "ok": True,
            "current": cur_clean,
            "latest": tag,
            "name": release_name,
            "notes": notes,
            "published_at": published_at,
            "has_update": has_update,
            "url": html_url,
            "assets": assets,
            "can_in_app_update": bool(
                getattr(sys, "frozen", False)
                and assets.get("checksums_url")
                and (assets.get("setup_url") or assets.get("portable_url"))
            ),
        }
    except Exception as exc:
        return {"ok": False, "error": str(exc)}


def get_ui_html_path():
    """Resolve ui/index.html cleanly in both PyInstaller frozen (_MEIPASS) and source mode."""
    candidates = []
    meipass = getattr(sys, "_MEIPASS", None)
    if meipass:
        candidates.append(os.path.join(meipass, "ui", "index.html"))
    if getattr(sys, "frozen", False):
        candidates.append(os.path.join(os.path.dirname(sys.executable), "ui", "index.html"))
    candidates.append(os.path.join(os.path.dirname(os.path.abspath(__file__)), "ui", "index.html"))
    candidates.append(os.path.join(os.getcwd(), "ui", "index.html"))

    for path in candidates:
        if os.path.isfile(path):
            return os.path.abspath(path)
    return os.path.abspath(candidates[-2])


def schedule_to_choice_key(schedule):
    import epic_claimer

    s = epic_claimer._normalize_schedule(schedule)
    if s["mode"] == "daily":
        return "logon_daily" if s["on_logon"] else "daily_only"
    if s["mode"] == "interval":
        return "logon_interval"
    return "logon_only"


def validate_settings_form(
    sched_enabled,
    sched_choice_key=None,
    time_str="10:00",
    interval_str="6",
    webhook_url="",
    lang="en",
):
    """Validate settings form inputs and return (ok, error_msg, schedule_dict).

    Accepts either a single dict payload or positional/keyword arguments.
    """
    if isinstance(sched_enabled, dict):
        data = sched_enabled
        sched_enabled = bool(data.get("sched_enabled", True))
        sched_choice_key = data.get("sched_choice", "logon_only")
        time_str = data.get("time", "10:00")
        interval_str = data.get("interval_hours", "6")
        webhook_url = data.get("discord_webhook_url", "")
        lang = data.get("language", lang or "en")

    import epic_claimer
    import notifier

    t = GUI_STRINGS.get(lang, GUI_STRINGS["en"])
    wh = (webhook_url or "").strip()
    if wh and not notifier.validate_webhook_url(wh):
        return False, t["err_webhook"], None

    choice = sched_choice_key if sched_choice_key in SCHEDULE_CHOICES else "logon_only"
    parsed_time = epic_claimer.parse_time_hhmm((str(time_str or "")).strip())
    if sched_enabled and choice in ("logon_daily", "daily_only"):
        if not parsed_time:
            return False, t["err_time"], None
    else:
        parsed_time = parsed_time or "10:00"

    raw_int = str(interval_str or "").strip()
    if sched_enabled and choice == "logon_interval":
        if not (raw_int.isascii() and raw_int.isdigit() and 1 <= int(raw_int) <= 24):
            return False, t["err_interval"], None
        interval_hours = int(raw_int)
    else:
        interval_hours = int(raw_int) if (raw_int.isascii() and raw_int.isdigit() and 1 <= int(raw_int) <= 24) else 6

    if choice == "logon_only":
        mode, on_logon = "logon_only", True
    elif choice == "logon_daily":
        mode, on_logon = "daily", True
    elif choice == "daily_only":
        mode, on_logon = "daily", False
    else:
        mode, on_logon = "interval", True

    sched = {
        "enabled": bool(sched_enabled),
        "on_logon": on_logon,
        "mode": mode,
        "time": parsed_time,
        "interval_hours": interval_hours,
    }
    return True, "", sched


def has_saved_login_profile(profile_dir=None, cache_path=None):
    """Return True if the isolated browser profile directory exists with session data and verified auth."""
    import epic_claimer

    return epic_claimer.has_saved_login_profile(profile_dir=profile_dir, cache_path=cache_path)


def _load_history_rows(lang="en"):
    from datetime import datetime, timezone
    import epic_claimer
    from epic_api import format_local_date, parse_iso_utc

    cache = epic_claimer.load_cache(epic_claimer.CACHE_FILE)
    meta = cache.get("_meta") if isinstance(cache.get("_meta"), dict) else {}
    last_iso = meta.get("last_checked_at")
    last_checked = format_local_date(last_iso, lang=lang) if last_iso else ""
    now_utc = datetime.now(timezone.utc)

    items = [
        (gid, entry)
        for gid, entry in cache.items()
        if gid != "_meta" and isinstance(entry, dict)
    ]

    def _sort_key(pair):
        entry = pair[1]
        ts = entry.get("claimed_at") or entry.get("notified_at") or ""
        return ts

    items.sort(key=_sort_key, reverse=True)

    rows = []
    claimed_count = 0
    for gid, entry in items:
        is_claimed = bool(entry.get("claimed"))
        if is_claimed:
            claimed_count += 1
            status = "already_owned" if entry.get("claim_source") == "already_owned" else "claimed"
        elif entry.get("last_error"):
            status = "failed"
        else:
            end_dt = parse_iso_utc(entry.get("end"))
            status = "missed" if (end_dt is not None and end_dt < now_utc) else "pending"
        ts_iso = entry.get("claimed_at") or entry.get("notified_at")
        raw_ss = os.path.basename(str(entry.get("screenshot") or "").strip())
        ss_file = raw_ss if (raw_ss and os.path.isfile(os.path.join(epic_claimer.SCREENSHOT_DIR, raw_ss))) else ""
        rows.append({
            "id": gid,
            "title": entry.get("title") or gid,
            "status": status,
            "date": format_local_date(ts_iso, lang=lang) if ts_iso else "-",
            "error": entry.get("last_error") or "",
            "image": entry.get("image") or "",
            "url": entry.get("url") or "",
            "formatted_price": entry.get("formatted_price") or "",
            "original_price": float(entry.get("original_price") or 0.0),
            "currency": str(entry.get("currency") or "").upper(),
            "screenshot": ss_file,
        })

    return rows, claimed_count, last_checked


def compute_total_saved_text(rows, lang="en"):
    """Sum claimed game original prices grouped by currency and format for display."""
    default_cur = "THB" if lang == "th" else "USD"
    totals = {}
    for r in rows or []:
        if r.get("status") not in ("claimed", "already_owned"):
            continue
        try:
            amt = float(r.get("original_price") or 0.0)
        except (TypeError, ValueError):
            amt = 0.0
        if amt <= 0:
            continue
        cur = str(r.get("currency") or "").strip().upper() or default_cur
        totals[cur] = totals.get(cur, 0.0) + amt

    if not totals:
        return "฿0" if lang == "th" else "$0.00"

    parts = []
    for cur in sorted(totals, key=lambda c: ({"THB": 0, "USD": 1}.get(c, 2), c)):
        amt = totals[cur]
        if cur == "THB":
            parts.append(f"฿{amt:,.0f}" if amt.is_integer() else f"฿{amt:,.2f}")
        elif cur == "USD":
            parts.append(f"${amt:,.2f}")
        else:
            parts.append(f"{amt:,.2f} {cur}")
    return " + ".join(parts)


def _apply_native_window_chrome(window_title=WINDOW_TITLE, dark=True):
    """Apply Windows 11 Dark/Light Titlebar (DwmSetWindowAttribute 20) and custom app icon (WM_SETICON)."""
    if os.name != "nt":
        return False
    try:
        import epic_claimer

        user32 = ctypes.WinDLL("user32", use_last_error=True)
        dwmapi = ctypes.WinDLL("dwmapi", use_last_error=True)

        hwnd = 0
        for _ in range(15):
            hwnd = user32.FindWindowW(None, window_title)
            if hwnd:
                break
            time.sleep(0.08)
        if not hwnd:
            return False

        # Windows 11/10 Dark/Light Titlebar
        val = ctypes.c_int(1 if dark else 0)
        for attr in (20, 19):
            res = dwmapi.DwmSetWindowAttribute(hwnd, attr, ctypes.byref(val), ctypes.sizeof(val))
            if res == 0:
                break

        # Custom Window Icon (WM_SETICON)
        icon_path = epic_claimer.get_app_icon_path()
        if icon_path and os.path.isfile(icon_path):
            IMAGE_ICON = 1
            LR_LOADFROMFILE = 0x00000010
            LR_DEFAULTSIZE = 0x00000040
            WM_SETICON = 0x0080
            ICON_SMALL = 0
            ICON_BIG = 1
            hicon_big = user32.LoadImageW(None, icon_path, IMAGE_ICON, 32, 32, LR_LOADFROMFILE)
            hicon_small = user32.LoadImageW(None, icon_path, IMAGE_ICON, 16, 16, LR_LOADFROMFILE | LR_DEFAULTSIZE)
            if hicon_big:
                user32.SendMessageW(hwnd, WM_SETICON, ICON_BIG, hicon_big)
            if hicon_small:
                user32.SendMessageW(hwnd, WM_SETICON, ICON_SMALL, hicon_small)
        return True
    except Exception:
        return False


def _bring_existing_settings_to_front():
    if os.name != "nt":
        return False
    try:
        user32 = ctypes.WinDLL("user32", use_last_error=True)
        hwnd = user32.FindWindowW(None, WINDOW_TITLE)
        if hwnd:
            user32.ShowWindow(hwnd, 9)  # SW_RESTORE
            user32.SetForegroundWindow(hwnd)
            return True
    except Exception:
        pass
    return False


class SettingsBridge:
    """Python <-> JS API exposed to ui/index.html via pywebview."""

    def __init__(self, on_saved=None, on_reset=None, first_run=False, initial_tab=None):
        self._window = None
        self._on_saved = on_saved
        self._on_reset = on_reset
        self._first_run = bool(first_run)
        self._initial_tab = initial_tab if initial_tab in NAV_TABS else None
        self._busy_lock = threading.Lock()
        self._login_cancel_event = threading.Event()

    def attach_window(self, window):
        self._window = window

    def _close_window(self):
        if self._window is not None:
            try:
                self._window.destroy()
            except Exception:
                pass

    def get_initial_state(self):
        import browser_cdp
        import epic_claimer
        import notifier

        cfg = epic_claimer.load_config(epic_claimer.CONFIG_FILE)
        lang = cfg.get("language", "en")
        if lang not in GUI_STRINGS:
            lang = "en"

        browsers = [
            {"name": name, "path": path}
            for name, path in (browser_cdp.list_installed_browsers() or [])
        ]
        rows, claimed_count, last_checked = _load_history_rows(lang=lang)
        sched = epic_claimer._normalize_schedule(cfg.get("schedule"))
        cache = epic_claimer.load_cache(epic_claimer.CACHE_FILE)
        meta = cache.get("_meta") if isinstance(cache.get("_meta"), dict) else {}
        signed_in = has_saved_login_profile()
        account_name = str(meta.get("account_name") or "").strip() if signed_in else ""

        import tray_app
        import updater

        threading.Thread(
            target=epic_claimer.repair_schedule_if_needed,
            args=(cfg,),
            daemon=True,
        ).start()

        return {
            "config": {
                "language": lang,
                "theme": "light" if cfg.get("theme") == "light" else "dark",
                "font_style": cfg.get("font_style") if cfg.get("font_style") in ("modern", "editorial", "tech") else "modern",
                "country": cfg.get("country", "TH" if lang == "th" else "US"),
                "mode": cfg.get("mode", "notify_only"),
                "browser_path": cfg.get("browser_path", ""),
                "hide_window": bool(cfg.get("hide_window", True)),
                "capture_screenshots": bool(cfg.get("capture_screenshots", True)),
                "save_screenshots_locally": bool(cfg.get("save_screenshots_locally", True)),
                "auto_open_store_on_new": bool(cfg.get("auto_open_store_on_new", False)),
                "windows_notifications": bool(cfg.get("windows_notifications", True)),
                "notify_new_freebies": bool(cfg.get("notify_new_freebies", True)),
                "notify_on_error": bool(cfg.get("notify_on_error", True)),
                "auto_check_updates": bool(cfg.get("auto_check_updates", True)),
                "discord_webhook_url": cfg.get("discord_webhook_url", ""),
                "discord_mention": cfg.get("discord_mention", ""),
                "schedule": sched,
                "start_menu_shortcuts": bool(cfg.get("start_menu_shortcuts", True)),
            },
            "sched_choice": schedule_to_choice_key(sched),
            "browsers": browsers,
            "claimed_count": claimed_count,
            "total_saved": compute_total_saved_text(rows, lang=lang),
            "last_checked": last_checked,
            "signed_in": signed_in,
            "account_name": account_name,
            "toast_enabled": notifier.is_windows_toast_enabled(),
            "tray_running": tray_app.is_tray_already_running(),
            "history": rows,
            "profile_dir": epic_claimer.PROFILE_DIR,
            "app": {
                "version": APP_VERSION,
                "author": APP_AUTHOR,
                "github_url": APP_GITHUB_URL,
                "license": APP_LICENSE,
                "is_installed": updater.is_installed_copy(app_dir=epic_claimer.APP_DIR),
                "risky_location": updater.is_risky_portable_location(app_dir=epic_claimer.APP_DIR),
                "app_dir": epic_claimer.APP_DIR,
            },
            "first_run": self._first_run,
            "initial_tab": self._initial_tab,
        }

    def get_free_games(self, lang="en", country="US"):
        from datetime import datetime, timezone
        import epic_api
        import epic_claimer

        lang = "th" if lang == "th" else "en"
        country = (country or ("TH" if lang == "th" else "US")).upper()
        try:
            active, upcoming = epic_api.fetch_free_games(lang=lang, country=country, timeout=12)
            cache = epic_claimer.load_cache(epic_claimer.CACHE_FILE)
            out = []
            for g in active:
                gid = g.get("id")
                entry = cache.get(gid) if isinstance(cache.get(gid), dict) else {}
                if gid and isinstance(cache.get(gid), dict):
                    for field in ("image", "url", "formatted_price"):
                        if not entry.get(field) and g.get(field):
                            entry[field] = g[field]
                    if not entry.get("original_price") and g.get("original_price"):
                        entry["original_price"] = float(g["original_price"])
                    if not entry.get("currency") and g.get("currency"):
                        entry["currency"] = g["currency"]
                if entry.get("claimed"):
                    claim_status = "already_owned" if entry.get("claim_source") == "already_owned" else "claimed"
                elif entry.get("last_error"):
                    claim_status = "failed"
                else:
                    claim_status = "claimable"
                out.append({
                    "id": gid,
                    "title": g.get("title") or "Untitled",
                    "url": g.get("url") or "",
                    "formatted_price": g.get("formatted_price") or "",
                    "image": g.get("image") or "",
                    "end": g.get("end") or "",
                    "end_formatted": epic_api.format_local_date(g.get("end"), lang=lang),
                    "owned": bool(entry.get("claimed")),
                    "claim_status": claim_status,
                    "claim_error": str(entry.get("last_error") or ""),
                })
            upcoming_out = []
            for g in upcoming:
                upcoming_out.append({
                    "id": g.get("id"),
                    "title": g.get("title") or "Untitled",
                    "url": g.get("url") or "https://store.epicgames.com/free-games",
                    "formatted_price": g.get("formatted_price") or "",
                    "image": g.get("image") or "",
                    "start": g.get("start") or "",
                    "start_formatted": epic_api.format_local_date(g.get("start"), lang=lang),
                    "end_formatted": epic_api.format_local_date(g.get("end"), lang=lang),
                })
            meta = cache.setdefault("_meta", {})
            meta["last_free_games_cache"] = {
                "games": out,
                "upcoming": upcoming_out,
                "cached_at": datetime.now(timezone.utc).isoformat(),
            }
            epic_claimer.save_cache(cache, epic_claimer.CACHE_FILE)
            return {"ok": True, "offline": False, "games": out, "upcoming": upcoming_out}
        except Exception as exc:
            try:
                cache = epic_claimer.load_cache(epic_claimer.CACHE_FILE)
                meta = cache.get("_meta") if isinstance(cache.get("_meta"), dict) else {}
                saved = meta.get("last_free_games_cache")
                if isinstance(saved, dict) and (saved.get("games") or saved.get("upcoming")):
                    return {
                        "ok": True,
                        "offline": True,
                        "games": saved.get("games") or [],
                        "upcoming": saved.get("upcoming") or [],
                        "cached_at": epic_api.format_local_date(saved.get("cached_at"), lang=lang),
                        "error": str(exc),
                    }
            except Exception:
                pass
            return {"ok": False, "offline": True, "games": [], "upcoming": [], "error": str(exc)}

    def get_tray_status(self):
        import tray_app

        return {"ok": True, "running": tray_app.is_tray_already_running()}

    def start_tray(self):
        import epic_claimer
        import tray_app

        try:
            if not tray_app.is_tray_already_running():
                epic_claimer._launch_tray_detached()
                for _ in range(13):
                    time.sleep(0.2)
                    if tray_app.is_tray_already_running():
                        break
            return {"ok": True, "running": tray_app.is_tray_already_running()}
        except Exception as exc:
            return {"ok": False, "running": tray_app.is_tray_already_running(), "error": str(exc)}

    def get_history(self, lang="en"):
        lang = "th" if lang == "th" else "en"
        rows, claimed_count, last_checked = _load_history_rows(lang=lang)
        return {
            "ok": True,
            "rows": rows,
            "claimed_count": claimed_count,
            "total_saved": compute_total_saved_text(rows, lang=lang),
            "last_checked": last_checked,
        }

    def browse_browser(self):
        if self._window is None:
            return {"ok": False, "path": ""}
        try:
            import webview

            dialog_type = (
                webview.FileDialog.OPEN
                if hasattr(webview, "FileDialog")
                else webview.OPEN_DIALOG
            )
            result = self._window.create_file_dialog(
                dialog_type,
                allow_multiple=False,
                file_types=("Executable (*.exe)", "All files (*.*)"),
            )
            if result and len(result) > 0:
                return {"ok": True, "path": str(result[0])}
        except Exception as exc:
            return {"ok": False, "path": "", "error": str(exc)}
        return {"ok": False, "path": ""}

    def save_settings(self, payload):
        import epic_claimer

        data = payload if isinstance(payload, dict) else {}
        cfg = epic_claimer.load_config(epic_claimer.CONFIG_FILE)
        lang = "th" if (data.get("language") or cfg.get("language")) == "th" else "en"
        mode_key = "notify_only" if data.get("mode") == "notify_only" else "auto_claim"

        if data.get("quick_lang_switch"):
            cfg["language"] = lang
            cfg["country"] = "TH" if lang == "th" else "US"
            epic_claimer.save_config(cfg, epic_claimer.CONFIG_FILE)
            return {"ok": True, "language": lang}

        if data.get("quick_theme_switch"):
            theme = "light" if data.get("theme") == "light" else "dark"
            cfg["theme"] = theme
            epic_claimer.save_config(cfg, epic_claimer.CONFIG_FILE)
            _apply_native_window_chrome(WINDOW_TITLE, dark=(theme == "dark"))
            return {"ok": True, "theme": theme}

        if data.get("quick_font_switch"):
            fs = str(data.get("font_style") or "modern").strip().lower()
            if fs not in ("modern", "editorial", "tech"):
                fs = "modern"
            cfg["font_style"] = fs
            epic_claimer.save_config(cfg, epic_claimer.CONFIG_FILE)
            return {"ok": True, "font_style": fs}

        if data.get("quick_mode_switch"):
            if mode_key == "auto_claim" and not has_saved_login_profile():
                return {"ok": False, "error": GUI_STRINGS[lang]["err_login_required"]}
            cfg["mode"] = mode_key
            epic_claimer.save_config(cfg, epic_claimer.CONFIG_FILE)
            sched = epic_claimer._normalize_schedule(cfg.get("schedule"))
            had_warning = False
            if sched.get("enabled"):
                try:
                    if not epic_claimer.install_schedule(
                        lang=lang, notify_only=(mode_key == "notify_only"), schedule=sched
                    ):
                        had_warning = True
                except Exception:
                    had_warning = True
            return {"ok": True, "warning": had_warning, "mode": mode_key, "schedule": sched}

        ok, err, sched = validate_settings_form(data, lang=lang)
        if not ok:
            return {"ok": False, "error": err}

        if self._first_run and mode_key == "auto_claim" and not has_saved_login_profile():
            return {"ok": False, "error": GUI_STRINGS[lang]["err_login_required"]}
        want_shortcuts = bool(data.get("start_menu_shortcuts", True))

        cfg["language"] = lang
        if "theme" in data:
            cfg["theme"] = "light" if data.get("theme") == "light" else "dark"
        else:
            cfg["theme"] = "light" if cfg.get("theme") == "light" else "dark"
        fs = str(data.get("font_style") or cfg.get("font_style") or "modern").strip().lower()
        cfg["font_style"] = fs if fs in ("modern", "editorial", "tech") else "modern"
        cfg["country"] = "TH" if lang == "th" else "US"
        cfg["mode"] = mode_key
        cfg["browser_path"] = str(data.get("browser_path") or "").strip()
        cfg["hide_window"] = bool(data.get("hide_window", True))
        cfg["capture_screenshots"] = bool(data.get("capture_screenshots", True))
        cfg["save_screenshots_locally"] = bool(data.get("save_screenshots_locally", True))
        cfg["auto_open_store_on_new"] = bool(data.get("auto_open_store_on_new", False))
        cfg["windows_notifications"] = bool(data.get("windows_notifications", True))
        cfg["notify_new_freebies"] = bool(data.get("notify_new_freebies", True))
        cfg["notify_on_error"] = bool(data.get("notify_on_error", True))
        cfg["auto_check_updates"] = bool(data.get("auto_check_updates", True))
        import notifier

        new_webhook = str(data.get("discord_webhook_url") or "").strip()
        new_mention = notifier.sanitize_discord_mention(str(data.get("discord_mention") or ""))
        if data.get("from_onboarding") and not new_webhook and cfg.get("discord_webhook_url"):
            pass  # Preserve existing Discord webhook when re-running onboarding
        else:
            cfg["discord_webhook_url"] = new_webhook
            cfg["discord_mention"] = new_mention
        cfg["schedule"] = sched
        cfg["start_menu_shortcuts"] = want_shortcuts

        epic_claimer.save_config(cfg, epic_claimer.CONFIG_FILE)

        had_warning = False
        try:
            if sched["enabled"]:
                if not epic_claimer.install_schedule(
                    lang=lang, notify_only=(mode_key == "notify_only"), schedule=sched
                ):
                    had_warning = True
            else:
                epic_claimer.remove_schedule(lang=lang)
        except Exception:
            had_warning = True

        if os.name == "nt":
            try:
                if want_shortcuts:
                    if not epic_claimer.install_start_menu_shortcuts(lang=lang):
                        had_warning = True
                else:
                    epic_claimer.remove_start_menu_shortcuts()
            except Exception:
                had_warning = True

        if callable(self._on_saved):
            try:
                self._on_saved(cfg)
            except Exception:
                pass

        from_onboarding = bool(data.get("from_onboarding"))
        if from_onboarding:
            self._first_run = False
            if os.name == "nt":
                try:
                    import tray_app

                    if not tray_app.is_tray_already_running():
                        epic_claimer._launch_tray_detached()
                except Exception:
                    pass
        elif self._first_run:
            threading.Timer(0.15, self._close_window).start()

        return {"ok": True, "warning": had_warning, "schedule": sched}

    def check_now(self):
        import epic_claimer

        if not self._busy_lock.acquire(blocking=False):
            cfg = epic_claimer.load_config(epic_claimer.CONFIG_FILE)
            lang = "th" if cfg.get("language") == "th" else "en"
            return {"ok": False, "level": "warn", "message": GUI_STRINGS[lang]["status_busy"]}
        try:
            cfg = epic_claimer.load_config(epic_claimer.CONFIG_FILE)
            lang = "th" if cfg.get("language") == "th" else "en"
            t = GUI_STRINGS[lang]
            logger = epic_claimer.setup_logging()
            summary = {}
            rc = asyncio.run(
                epic_claimer.run_claim_cycle(
                    cfg,
                    logger,
                    notify_only=(cfg.get("mode") == "notify_only"),
                    summary_out=summary,
                )
            )
            rows, claimed_count, last_checked = _load_history_rows(lang=lang)
            status = "ok"
            if summary.get("busy") or rc == 3:
                msg, level, ok, status = t["status_busy"], "warn", False, "busy"
            elif summary.get("auth_expired") or rc == 2:
                msg, level, ok, status = t["status_check_auth"], "warn", False, "auth_expired"
            elif summary.get("error") or rc == 1:
                msg = t["status_check_err"].format(detail=summary.get("error") or "error")
                level, ok, status = "err", False, "error"
            elif summary.get("claimed_titles"):
                msg = t["status_check_claimed"].format(titles=", ".join(summary["claimed_titles"]))
                level, ok, status = "ok", True, "claimed"
            elif summary.get("active_count", 0) == 0:
                msg, level, ok, status = t["status_check_none"], "info", True, "none"
            elif cfg.get("mode") == "notify_only":
                titles = ", ".join(summary.get("active_titles") or summary.get("new_titles") or [])
                msg = t["status_check_found_safe"].format(
                    count=summary.get("active_count", 0),
                    titles=titles or "-",
                )
                level, ok, status = "ok", True, "found"
            else:
                msg, level, ok, status = t["status_check_owned"], "ok", True, "owned"

            return {
                "ok": ok,
                "status": status,
                "logged_in": has_saved_login_profile(),
                "level": level,
                "message": msg,
                "summary": summary,
                "history": rows,
                "claimed_count": claimed_count,
                "total_saved": compute_total_saved_text(rows, lang=lang),
                "last_checked": last_checked,
            }
        except Exception as exc:
            return {"ok": False, "level": "err", "message": str(exc)}
        finally:
            self._busy_lock.release()

    def cancel_sign_in(self):
        self._login_cancel_event.set()
        return {"ok": True}

    def sign_in(self, lang="en", browser_path=""):
        import epic_claimer

        lang = "th" if lang == "th" else "en"
        t = GUI_STRINGS[lang]
        if not self._busy_lock.acquire(blocking=False):
            return {"ok": False, "account_name": "", "message": t["status_busy"]}
        try:
            self._login_cancel_event.clear()
            cfg = epic_claimer.load_config(epic_claimer.CONFIG_FILE)
            resolved = (browser_path or "").strip() or epic_claimer.find_browser(cfg.get("browser_path", ""))
            if not resolved:
                return {"ok": False, "account_name": "", "message": t["no_browser_found"]}
            from browser_cdp import acquire_browser_lock, release_browser_lock

            lock_token = acquire_browser_lock(timeout=0)
            if lock_token is None:
                return {"ok": False, "account_name": "", "message": t["status_busy"]}
            try:
                logger = epic_claimer.setup_logging()
                logged_in, account_name = asyncio.run(
                    epic_claimer.wait_for_login(
                        resolved,
                        epic_claimer.PROFILE_DIR,
                        lang=lang,
                        timeout=300,
                        logger=logger,
                        cancel_event=self._login_cancel_event,
                    )
                )
            finally:
                release_browser_lock(lock_token)
            if logged_in:
                epic_claimer.set_auth_verified(True, account_name)
                suffix = f" ({account_name})" if account_name else ""
                return {
                    "ok": True,
                    "account_name": account_name or "",
                    "message": t["status_login_ok"].format(user=suffix),
                }
            if self._login_cancel_event.is_set():
                return {"ok": False, "cancelled": True, "account_name": "", "message": t["status_login_cancelled"]}
            return {"ok": False, "account_name": "", "message": t["status_login_fail"]}
        except Exception as exc:
            return {"ok": False, "account_name": "", "message": f"Login error: {exc}"}
        finally:
            self._busy_lock.release()

    def logout_account(self):
        import epic_claimer

        if not epic_claimer.clear_login_profile(epic_claimer.PROFILE_DIR):
            cfg = epic_claimer.load_config(epic_claimer.CONFIG_FILE)
            lang = "th" if cfg.get("language") == "th" else "en"
            return {"ok": False, "message": GUI_STRINGS[lang]["status_busy"]}
        return {"ok": True}

    def reset_all(self):
        import epic_claimer

        cfg = epic_claimer.load_config(epic_claimer.CONFIG_FILE)
        lang = "th" if cfg.get("language") == "th" else "en"
        epic_claimer.reset_all_data(
            app_dir=epic_claimer.DATA_DIR,
            profile_dir=epic_claimer.PROFILE_DIR,
            remove_task=True,
            remove_shortcuts=True,
            lang=lang,
        )
        if callable(self._on_reset):
            try:
                self._on_reset()
            except Exception:
                pass
        threading.Timer(0.15, self._close_window).start()
        return {"ok": True}

    def test_notification(self, lang="en", win_notify=True, webhook_url="", mention=""):
        import notifier

        lang = "th" if lang == "th" else "en"
        t = GUI_STRINGS[lang]
        wh = (webhook_url or "").strip()
        if not win_notify and not wh:
            return {"ok": False, "message": t["status_test_none"]}
        warnings = []
        if win_notify:
            if not notifier.send_windows_toast_test(lang=lang):
                warnings.append("Windows Toast failed")
        if wh:
            if not notifier.validate_webhook_url(wh):
                warnings.append(t["err_webhook"])
            else:
                ok, detail = notifier.send_test_notification(wh, lang=lang, mention=mention)
                if not ok:
                    warnings.append(f"Discord: {detail}")
        if warnings:
            return {"ok": False, "message": t["status_test_warn"].format(detail="; ".join(warnings))}
        return {"ok": True, "message": t["status_test_ok"]}

    def open_screenshots(self):
        import epic_claimer

        os.makedirs(epic_claimer.SCREENSHOT_DIR, exist_ok=True)
        if hasattr(os, "startfile"):
            os.startfile(epic_claimer.SCREENSHOT_DIR)
        return {"ok": True}

    def open_screenshot(self, filename=""):
        import epic_claimer

        safe_name = os.path.basename(str(filename or "").strip())
        if not safe_name or not safe_name.lower().endswith((".png", ".jpg", ".jpeg", ".webp")):
            return {"ok": False, "error": "Invalid screenshot filename"}
        ss_dir = os.path.abspath(epic_claimer.SCREENSHOT_DIR)
        full_path = os.path.abspath(os.path.join(ss_dir, safe_name))
        if not full_path.startswith(ss_dir + os.sep) or not os.path.isfile(full_path):
            return {"ok": False, "error": "Screenshot file not found"}
        if hasattr(os, "startfile"):
            os.startfile(full_path)
        return {"ok": True}

    def open_win_notifications(self):
        try:
            if hasattr(os, "startfile"):
                os.startfile("ms-settings:notifications")
            return {"ok": True}
        except Exception as exc:
            return {"ok": False, "error": str(exc)}

    def open_external_url(self, url):
        target = str(url or "").strip()
        if not (target.startswith("https://") or target.startswith("http://")):
            return {"ok": False, "error": "Unsupported URL scheme"}
        try:
            webbrowser.open(target)
            return {"ok": True}
        except Exception as exc:
            return {"ok": False, "error": str(exc)}

    def check_for_updates(self):
        return check_latest_release(current_version=APP_VERSION)

    def install_update(self):
        import epic_claimer
        import updater

        rel = check_latest_release(current_version=APP_VERSION)
        if not rel.get("ok"):
            return {"ok": False, "error": rel.get("error") or "Update check failed"}
        if not rel.get("has_update"):
            return {"ok": False, "error": "Already up to date"}
        res = updater.download_and_apply_update(rel, app_dir=epic_claimer.APP_DIR)
        if res.get("ok"):
            threading.Timer(0.4, self._close_window).start()
        return res

    def open_security_doc(self):
        import epic_claimer

        cfg = epic_claimer.load_config(epic_claimer.CONFIG_FILE)
        lang = "th" if cfg.get("language") == "th" else "en"
        candidates = [
            os.path.join(os.path.dirname(os.path.abspath(__file__)), "SECURITY.md"),
            os.path.join(os.getcwd(), "SECURITY.md"),
        ]
        meipass = getattr(sys, "_MEIPASS", None)
        if meipass:
            candidates.insert(0, os.path.join(meipass, "SECURITY.md"))
        if getattr(sys, "frozen", False):
            candidates.insert(0, os.path.join(os.path.dirname(sys.executable), "SECURITY.md"))
        for path in candidates:
            if os.path.isfile(path) and hasattr(os, "startfile"):
                try:
                    os.startfile(path)
                    return {"opened": True}
                except Exception:
                    break
        return {"opened": False, "summary": GUI_STRINGS[lang]["security_summary"]}


def open_settings_gui(on_saved=None, on_reset=None, first_run=False, initial_tab=None):
    """Open the modern WebView2 Settings & Dashboard desktop app with single-window guard."""
    global _ACTIVE_WINDOW

    if _ACTIVE_WINDOW is not None:
        _bring_existing_settings_to_front()
        return True

    mutex_handle = None
    kernel32 = None
    if os.name == "nt":
        try:
            kernel32 = ctypes.WinDLL("kernel32", use_last_error=True)
            mutex_handle = kernel32.CreateMutexW(None, False, SETTINGS_MUTEX_NAME)
            if ctypes.get_last_error() == ERROR_ALREADY_EXISTS:
                if mutex_handle:
                    kernel32.CloseHandle(mutex_handle)
                _bring_existing_settings_to_front()
                return True
        except Exception:
            mutex_handle = None

    try:
        import epic_claimer
        import webview

        cfg = epic_claimer.load_config(epic_claimer.CONFIG_FILE)
        is_light = cfg.get("theme") == "light"
        html_path = get_ui_html_path()
        url = Path(html_path).as_uri()
        bridge = SettingsBridge(
            on_saved=on_saved,
            on_reset=on_reset,
            first_run=first_run,
            initial_tab=initial_tab,
        )
        window = webview.create_window(
            WINDOW_TITLE,
            url=url,
            js_api=bridge,
            width=1040,
            height=700,
            min_size=(880, 600),
            background_color="#F2F2F7" if is_light else "#0B0C0E",
        )
        bridge.attach_window(window)
        _ACTIVE_WINDOW = window

        def _on_loaded():
            _apply_native_window_chrome(WINDOW_TITLE, dark=not is_light)

        icon_path = epic_claimer.get_app_icon_path()
        start_kwargs = {"gui": "edgechromium"}
        if icon_path and os.path.isfile(icon_path):
            start_kwargs["icon"] = icon_path
        webview.start(_on_loaded, **start_kwargs)
        return True
    finally:
        _ACTIVE_WINDOW = None
        if mutex_handle and kernel32 is not None:
            try:
                kernel32.CloseHandle(mutex_handle)
            except Exception:
                pass


def open_history_window(lang=None):
    """Open the desktop app directly on the History tab."""
    return open_settings_gui(initial_tab="history")
