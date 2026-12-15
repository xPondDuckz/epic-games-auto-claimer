import base64
import json
import os
import re
import subprocess
from datetime import datetime, timedelta, timezone
from xml.sax.saxutils import escape as xml_escape

try:
    import winreg
except ImportError:  # pragma: no cover - non-Windows
    winreg = None

import requests

from epic_api import format_local_date, parse_iso_utc

AVATAR_URL = "https://raw.githubusercontent.com/xPondDuckz/epic-games-auto-claimer/main/assets/app_icon.png"
TOAST_APP_ID = r"{1AC14E77-02E7-4E5D-B744-2EB1AE5198B7}\WindowsPowerShell\v1.0\powershell.exe"
WEBHOOK_PATTERN = re.compile(
    r"^https://(?:(?:canary|ptb)\.)?discord(?:app)?\.com/api/webhooks/\d+/[A-Za-z0-9._-]+/?$"
)
MENTION_PATTERN = re.compile(r"^(?:@here|@everyone|<@(?:!|&)?\d{15,22}>)$")


def sanitize_discord_mention(mention):
    if not mention or not isinstance(mention, str):
        return ""
    clean = mention.strip()
    return clean if MENTION_PATTERN.match(clean) else ""


def validate_webhook_url(url):
    if not url or not isinstance(url, str):
        return False
    return bool(WEBHOOK_PATTERN.match(url.strip()))


def mask_webhook_url(url):
    if not url:
        return "(disabled)"
    clean = url.strip()
    parts = clean.rstrip("/").split("/")
    if len(parts) >= 2:
        token = parts[-1]
        masked_token = f"****{token[-4:]}" if len(token) > 4 else "****"
        return "/".join(parts[:-1] + [masked_token])
    return "****"


def should_send_throttled_alert(last_iso, cooldown_hours=24, now_utc=None):
    if not last_iso:
        return True
    last_dt = parse_iso_utc(last_iso)
    if not last_dt:
        return True
    now = now_utc or datetime.now(timezone.utc)
    return (now - last_dt) >= timedelta(hours=cooldown_hours)


def _post_discord(webhook_url, payload, screenshot_path=None, timeout=15):
    if not validate_webhook_url(webhook_url):
        return False, "invalid_webhook"
    try:
        if screenshot_path and os.path.exists(screenshot_path):
            filename = os.path.basename(screenshot_path)
            with open(screenshot_path, "rb") as fh:
                resp = requests.post(
                    webhook_url.strip(),
                    data={"payload_json": json.dumps(payload)},
                    files={"file": (filename, fh, "image/png")},
                    timeout=timeout,
                )
        else:
            resp = requests.post(webhook_url.strip(), json=payload, timeout=timeout)
        ok = 200 <= resp.status_code < 300
        return ok, f"HTTP {resp.status_code}"
    except Exception as exc:
        return False, str(exc)


def send_test_notification(webhook_url, lang="en", mention=""):
    if lang == "th":
        embed = {
            "title": "ทดสอบการเชื่อมต่อ Discord Webhook สำเร็จ",
            "description": "Epic Games Auto-Claimer พร้อมส่งแจ้งเตือนเมื่อมีเกมฟรีใหม่หรือรับเกมเข้าคลังแล้ว\n\n**[เปิดหน้าเกมฟรี Epic Games Store](https://store.epicgames.com/free-games)**",
            "color": 0x0078F2,
            "timestamp": datetime.now(timezone.utc).isoformat(),
        }
    else:
        embed = {
            "title": "Discord Webhook Connected",
            "description": "Epic Games Auto-Claimer is ready to notify you about free games and auto-claims.\n\n**[Open Epic Games Free Games](https://store.epicgames.com/free-games)**",
            "color": 0x0078F2,
            "timestamp": datetime.now(timezone.utc).isoformat(),
        }
    payload = {
        "username": "Epic Games Auto-Claimer",
        "avatar_url": AVATAR_URL,
        "embeds": [embed],
    }
    clean_mention = sanitize_discord_mention(mention)
    if clean_mention:
        payload["content"] = clean_mention
    return _post_discord(webhook_url, payload)


def send_new_freebies_alert(games, webhook_url, lang="en", mention=""):
    if not games or not validate_webhook_url(webhook_url):
        return False, "skipped"

    embeds = []
    for game in games[:10]:
        end_text = format_local_date(game.get("end"), lang=lang)
        desc = (game.get("description") or "").strip()
        if len(desc) > 220:
            desc = desc[:217] + "..."
        price_str = game.get("formatted_price") or f"{game.get('original_price', 0):.2f}"
        url = game.get("url") or "https://store.epicgames.com/free-games"

        if lang == "th":
            embed = {
                "title": f"{game['title']} — ฟรี 100% บน Epic Games Store",
                "url": url,
                "description": f"{desc}\n\n**[เปิดหน้าร้านค้า]({url})**",
                "color": 0x0078F2,
                "fields": [
                    {"name": "มูลค่าปกติ", "value": f"~~{price_str}~~ -> **ฟรี**", "inline": True},
                    {"name": "หมดเขต", "value": end_text, "inline": True},
                ],
                "footer": {"text": "Epic Games Auto-Claimer"},
                "timestamp": datetime.now(timezone.utc).isoformat(),
            }
        else:
            embed = {
                "title": f"{game['title']} — 100% Free on Epic Games Store",
                "url": url,
                "description": f"{desc}\n\n**[Open Store Page]({url})**",
                "color": 0x0078F2,
                "fields": [
                    {"name": "Regular Price", "value": f"~~{price_str}~~ -> **FREE**", "inline": True},
                    {"name": "Ends", "value": end_text, "inline": True},
                ],
                "footer": {"text": "Epic Games Auto-Claimer"},
                "timestamp": datetime.now(timezone.utc).isoformat(),
            }

        if game.get("image"):
            embed["image"] = {"url": game["image"]}
        embeds.append(embed)

    payload = {
        "username": "Epic Games Freebies",
        "avatar_url": AVATAR_URL,
        "embeds": embeds,
    }
    clean_mention = sanitize_discord_mention(mention)
    if clean_mention:
        payload["content"] = clean_mention
    return _post_discord(webhook_url, payload)


def send_claim_success(game, webhook_url, screenshot_path=None, lang="en", mention=""):
    if not validate_webhook_url(webhook_url):
        return False, "skipped"

    price_str = game.get("formatted_price") or f"{game.get('original_price', 0):.2f}"
    url = game.get("url") or "https://store.epicgames.com/free-games"

    if lang == "th":
        embed = {
            "title": f"กดรับเกมสำเร็จ: {game['title']}",
            "url": url,
            "description": f"เพิ่มเกม **{game['title']}** เข้าคลัง Epic Games ของคุณเรียบร้อยแล้ว",
            "color": 0x2ECC71,
            "fields": [
                {"name": "ราคาปกติ", "value": f"~~{price_str}~~ -> **ฟรี**", "inline": True},
                {"name": "สถานะ", "value": "อยู่ในคลังถาวร (Claimed)", "inline": True},
            ],
            "footer": {"text": "Epic Games Auto-Claimer"},
            "timestamp": datetime.now(timezone.utc).isoformat(),
        }
    else:
        embed = {
            "title": f"Claimed Successfully: {game['title']}",
            "url": url,
            "description": f"Added **{game['title']}** to your Epic Games library.",
            "color": 0x2ECC71,
            "fields": [
                {"name": "Regular Price", "value": f"~~{price_str}~~ -> **FREE**", "inline": True},
                {"name": "Status", "value": "In Library (Claimed)", "inline": True},
            ],
            "footer": {"text": "Epic Games Auto-Claimer"},
            "timestamp": datetime.now(timezone.utc).isoformat(),
        }

    if screenshot_path and os.path.exists(screenshot_path):
        embed["image"] = {"url": f"attachment://{os.path.basename(screenshot_path)}"}
    elif game.get("image"):
        embed["image"] = {"url": game["image"]}

    payload = {
        "username": "Epic Games Claimer",
        "avatar_url": AVATAR_URL,
        "embeds": [embed],
    }
    clean_mention = sanitize_discord_mention(mention)
    if clean_mention:
        payload["content"] = clean_mention
    return _post_discord(webhook_url, payload, screenshot_path=screenshot_path)


def send_warning_alert(kind, message, webhook_url, lang="en", screenshot_path=None, url=None, mention=""):
    if not validate_webhook_url(webhook_url):
        return False, "skipped"

    if kind == "auth_expired":
        title = (
            "เซสชัน Epic Games หมดอายุ — ต้องล็อกอินใหม่"
            if lang == "th"
            else "Epic Games Session Expired — Re-login Required"
        )
        color = 0xE67E22
    else:
        title = (
            "กดรับเกมไม่สำเร็จ — แนะนำให้กดรับเอง"
            if lang == "th"
            else "Auto-Claim Needs Attention"
        )
        color = 0xE74C3C

    desc = message
    if url:
        link_label = "คลิกเพื่อเปิดหน้าร้านค้าและกดรับเอง" if lang == "th" else "Click here to claim manually"
        desc = f"{message}\n\n**[{link_label}]({url})**"

    embed = {
        "title": title,
        "description": desc,
        "color": color,
        "footer": {"text": "Epic Games Auto-Claimer"},
        "timestamp": datetime.now(timezone.utc).isoformat(),
    }
    if url:
        embed["url"] = url
    if screenshot_path and os.path.exists(screenshot_path):
        embed["image"] = {"url": f"attachment://{os.path.basename(screenshot_path)}"}

    payload = {
        "username": "Epic Games Claimer",
        "avatar_url": AVATAR_URL,
        "embeds": [embed],
    }
    clean_mention = sanitize_discord_mention(mention)
    if clean_mention:
        payload["content"] = clean_mention
    return _post_discord(webhook_url, payload, screenshot_path=screenshot_path)


def _xml_escape_text(text):
    clean = "" if text is None else str(text)
    return xml_escape(clean, {'"': "&quot;", "'": "&apos;"})


def build_toast_ps_script(title, message, url=None, action_label=None):
    safe_title = _xml_escape_text(title)
    safe_message = _xml_escape_text(message)
    clean_url = (url or "").strip() if isinstance(url, str) else ""
    has_url = clean_url.startswith("https://")
    safe_url = _xml_escape_text(clean_url) if has_url else ""
    toast_open = f'<toast activationType="protocol" launch="{safe_url}">' if has_url else "<toast>"
    actions_xml = ""
    if has_url:
        btn_text = _xml_escape_text(action_label or "Open Claim Page")
        actions_xml = (
            "  <actions>\n"
            f'    <action content="{btn_text}" arguments="{safe_url}" activationType="protocol" />\n'
            "  </actions>\n"
        )
    return (
        "[Windows.UI.Notifications.ToastNotificationManager, Windows.UI.Notifications, ContentType = WindowsRuntime] | Out-Null\n"
        "[Windows.Data.Xml.Dom.XmlDocument, Windows.Data.Xml.Dom.XmlDocument, ContentType = WindowsRuntime] | Out-Null\n"
        "$xml = New-Object Windows.Data.Xml.Dom.XmlDocument\n"
        "$xml.LoadXml(@'\n"
        f"{toast_open}\n"
        "  <visual>\n"
        "    <binding template=\"ToastGeneric\">\n"
        f"      <text>{safe_title}</text>\n"
        f"      <text>{safe_message}</text>\n"
        "    </binding>\n"
        "  </visual>\n"
        f"{actions_xml}"
        "</toast>\n"
        "'@)\n"
        "$toast = [Windows.UI.Notifications.ToastNotification]::new($xml)\n"
        f"$appId = '{TOAST_APP_ID}'\n"
        "[Windows.UI.Notifications.ToastNotificationManager]::CreateToastNotifier($appId).Show($toast)\n"
    )


def send_windows_toast(title, message, timeout=8, url=None, action_label=None):
    if os.name != "nt":
        return False
    try:
        script = build_toast_ps_script(title, message, url=url, action_label=action_label)
        encoded = base64.b64encode(script.encode("utf-16le")).decode("ascii")
        flags = getattr(subprocess, "CREATE_NO_WINDOW", 0)
        res = subprocess.run(
            [
                "powershell.exe",
                "-NoProfile",
                "-NonInteractive",
                "-ExecutionPolicy",
                "Bypass",
                "-EncodedCommand",
                encoded,
            ],
            capture_output=True,
            timeout=timeout,
            creationflags=flags,
        )
        return res.returncode == 0
    except Exception:
        return False


def is_windows_toast_enabled():
    if os.name != "nt" or winreg is None:
        return True
    try:
        with winreg.OpenKey(
            winreg.HKEY_CURRENT_USER,
            r"Software\Microsoft\Windows\CurrentVersion\PushNotifications",
        ) as key:
            val, _ = winreg.QueryValueEx(key, "ToastEnabled")
            return val != 0
    except OSError:
        return True
    except Exception:
        return True


def send_windows_toast_test(lang="en"):
    if lang == "th":
        title = "Epic Games Auto-Claimer — ทดสอบแจ้งเตือน"
        message = "การแจ้งเตือนบนหน้าจอ Windows ใช้งานได้ปกติแล้ว!"
    else:
        title = "Epic Games Auto-Claimer — Test"
        message = "Windows desktop notifications are working!"
    return send_windows_toast(title, message)
