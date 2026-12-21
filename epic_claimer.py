import argparse
import asyncio
import builtins
import ctypes
import json
import logging
import os
import re
import shutil
import subprocess
import sys
import tempfile
from datetime import datetime, timezone
from logging.handlers import RotatingFileHandler
from xml.sax.saxutils import escape as xml_escape

try:
    import msvcrt
except ImportError:
    msvcrt = None

import websockets

import cli_ui
import tray_app

_ORIG_INPUT = builtins.input

from browser_cdp import (
    CDPClient,
    acquire_browser_lock,
    claim_single_game,
    cleanup_profile_browser,
    find_browser,
    get_free_port,
    get_page_target,
    has_epic_auth_cookies,
    launch_browser,
    list_installed_browsers,
    release_browser_lock,
    wait_for_login,
)
from epic_api import fetch_free_games, format_local_date, parse_iso_utc
from notifier import (
    is_windows_toast_enabled,
    mask_webhook_url,
    send_claim_success,
    send_new_freebies_alert,
    send_test_notification,
    send_warning_alert,
    send_windows_toast,
    send_windows_toast_test,
    should_send_throttled_alert,
    validate_webhook_url,
)

if sys.stdout and hasattr(sys.stdout, "reconfigure"):
    try:
        sys.stdout.reconfigure(encoding="utf-8", errors="replace")
    except Exception:
        pass
if sys.stderr and hasattr(sys.stderr, "reconfigure"):
    try:
        sys.stderr.reconfigure(encoding="utf-8", errors="replace")
    except Exception:
        pass


USE_COLOR = cli_ui.USE_COLOR


class C:
    RESET = cli_ui.RESET
    BOLD = cli_ui.BOLD
    DIM = cli_ui.DIM
    CYAN = cli_ui.CYAN
    GREEN = cli_ui.GREEN
    YELLOW = cli_ui.AMBER
    RED = cli_ui.RED
    BLUE = cli_ui.ACCENT
    MUTED = cli_ui.MUTED
    WHITE = cli_ui.WHITE


def is_gui_build():
    """Return True when running as a frozen windowed executable or pythonw.exe."""
    if os.path.basename(getattr(sys, "executable", "") or "").lower() == "pythonw.exe":
        return True
    return bool(getattr(sys, "frozen", False) and (sys.stdout is None or sys.stdin is None))


def has_saved_login_profile(profile_dir=None, cache_path=None):
    """Return True if the isolated browser profile directory contains session data and auth is verified."""
    pdir = profile_dir if profile_dir is not None else PROFILE_DIR
    if not pdir or not os.path.isdir(pdir):
        return False
    candidates = (
        os.path.join(pdir, "Default", "Network", "Cookies"),
        os.path.join(pdir, "Default", "Cookies"),
        os.path.join(pdir, "Local State"),
    )
    if not any(os.path.isfile(path) for path in candidates):
        return False
    cpath = CACHE_FILE if cache_path is None else cache_path
    cache = load_cache(cpath)
    meta = cache.get("_meta") if isinstance(cache.get("_meta"), dict) else {}
    return meta.get("auth_verified") is True


def cprint(text, color=""):
    if sys.stdout is None:
        return
    line = f"{color}{text}{C.RESET}" if color else str(text)
    try:
        print(line)
    except UnicodeEncodeError:
        enc = getattr(sys.stdout, "encoding", None) or "ascii"
        safe = line.encode(enc, errors="replace").decode(enc, errors="replace")
        try:
            print(safe)
        except Exception:
            pass
    except Exception:
        pass


def print_banner(title, subtitle=""):
    cli_ui.draw_header(title, subtitle=subtitle)

if getattr(sys, "frozen", False):
    APP_DIR = os.path.dirname(sys.executable)
else:
    APP_DIR = os.path.dirname(os.path.abspath(__file__))


def _resolve_data_dir(app_dir=None, frozen=None, localappdata=None):
    """Store user data in %LOCALAPPDATA%\\EpicAutoClaim for frozen Windows builds so the app folder stays clean."""
    base_dir = APP_DIR if app_dir is None else app_dir
    is_frozen = getattr(sys, "frozen", False) if frozen is None else bool(frozen)
    la = os.environ.get("LOCALAPPDATA", "") if localappdata is None else localappdata
    if is_frozen and os.name == "nt" and la:
        return os.path.join(la, "EpicAutoClaim")
    return base_dir


def _migrate_legacy_data_files(legacy_dir, data_dir):
    """One-time copy of legacy config/history from app folder into DATA_DIR so upgrades preserve settings."""
    if not legacy_dir or not data_dir:
        return
    if os.path.normcase(os.path.abspath(legacy_dir)) == os.path.normcase(os.path.abspath(data_dir)):
        return
    for filename in ("config.json", "epic_history.json"):
        src = os.path.join(legacy_dir, filename)
        dst = os.path.join(data_dir, filename)
        if os.path.isfile(src) and not os.path.exists(dst):
            try:
                os.makedirs(data_dir, exist_ok=True)
                shutil.copy2(src, dst)
            except OSError:
                pass


DATA_DIR = _resolve_data_dir()
_migrate_legacy_data_files(APP_DIR, DATA_DIR)


def get_app_icon_path():
    """Resolve assets/app_icon.ico in both PyInstaller frozen and normal Python runs."""
    base = getattr(sys, "_MEIPASS", APP_DIR)
    candidate = os.path.join(base, "assets", "app_icon.ico")
    if os.path.isfile(candidate):
        return candidate
    fallback = os.path.join(APP_DIR, "assets", "app_icon.ico")
    return fallback if os.path.isfile(fallback) else ""

CONFIG_FILE = os.path.join(DATA_DIR, "config.json")
CACHE_FILE = os.path.join(DATA_DIR, "epic_history.json")
LOG_FILE = os.path.join(DATA_DIR, "epic_claimer.log")
SCREENSHOT_DIR = os.path.join(DATA_DIR, "screenshots")
PROFILE_DIR = os.path.join(
    os.environ.get("USERPROFILE", os.path.expanduser("~")),
    ".epic_auto_claim_profile",
)
TASK_NAME = "EpicGamesAutoClaimer"
START_MENU_FOLDER = "Epic Games Auto-Claimer"

DEFAULT_SCHEDULE = {
    "enabled": False,
    "on_logon": True,
    "mode": "logon_only",
    "time": "10:00",
    "interval_hours": 6,
}

DEFAULT_CONFIG = {
    "language": "en",
    "theme": "dark",
    "font_style": "modern",
    "country": "TH",
    "mode": "notify_only",
    "discord_webhook_url": "",
    "discord_mention": "",
    "windows_notifications": True,
    "notify_new_freebies": True,
    "notify_on_error": True,
    "auto_check_updates": True,
    "capture_screenshots": True,
    "save_screenshots_locally": True,
    "auto_open_store_on_new": False,
    "hide_window": True,
    "max_screenshots": 30,
    "browser_path": "",
    "start_menu_shortcuts": True,
    "schedule": dict(DEFAULT_SCHEDULE),
}

STRINGS = {
    "en": {
        "banner": "=== Epic Games Auto-Claimer ===",
        "setup_title": "First-Time Setup Wizard",
        "choose_mode": "\nSelect mode:\n  [1] Auto-Claim (login in isolated browser profile & claim games automatically)\n  [2] Notify-Only (Zero-Login — only check free games & send Discord alert)\nChoice [1]: ",
        "notify_only_note": "[i] Notify-Only mode selected: skipping browser login (zero account access).",
        "browser_missing": "[!] No supported Chromium browser (Edge/Chrome/Brave/Vivaldi/Opera) found.",
        "browser_using": "[*] Using browser: {name}",
        "browser_pick_title": "\nMultiple browsers detected. Choose which browser to use:",
        "browser_custom_opt": "  [0] Enter custom browser .exe path",
        "browser_pick_prompt": "Choice [1]: ",
        "browser_custom_prompt": "Full path to Chromium browser .exe (leave blank to cancel): ",
        "browser_invalid_path": "[!] File not found. Please check the path.",
        "login_step": "\n[Step 1/4] Epic Games Login",
        "login_prompt": "Opening browser to Epic Games login page. Please sign in; this window will detect login automatically...",
        "login_ok": "[+] Login verified! Session saved in isolated profile.",
        "login_ok_user": "[+] Login verified! Signed in as: {user}",
        "login_fail": "[!] Login was not completed yet.",
        "login_retry": "Retry Epic Games login before continuing? (Y/n): ",
        "webhook_step": "\n[Step 2/4] Notifications (Windows Toast & Optional Discord Webhook)",
        "ask_win_notify": "Enable Windows desktop notifications? (Y/n): ",
        "win_toast_disabled_warn": "[!] Windows Notifications are currently turned OFF in Windows Settings — toasts won't appear until enabled.",
        "ask_open_win_notify_settings": "Open Windows Notification Settings now? (Y/n): ",
        "press_any_key_toast_test": "Press any key to send test notification...",
        "setup_toast_sent": "[+] Test Windows notification sent! Check bottom-right corner.",
        "setup_toast_fail": "[!] Could not send test Windows notification.",
        "ask_webhook": "Do you want to receive Discord Webhook notifications when games are claimed? (y/N): ",
        "enter_webhook": "Paste your Discord Webhook URL (leave blank to skip): ",
        "invalid_webhook": "[!] Invalid Discord Webhook URL format. Please try again or leave blank to skip.",
        "testing_webhook": "[*] Sending test message to Discord...",
        "webhook_ok": "[+] Test notification delivered!",
        "webhook_fail": "[!] Test failed ({detail}). Keep this URL anyway? (y/N): ",
        "window_step": "\n[Step 3/4] Browser Window Mode",
        "ask_hide": "Hide browser window off-screen while auto-claiming? (Y/n): ",
        "sched_step": "\n[Step 4/4] Automatic Schedule (Windows Task Scheduler)",
        "ask_sched": "Enable automatic schedule via Windows Task Scheduler? (Y/n): ",
        "sched_menu_title": "Choose schedule mode:",
        "sched_opt_1": "On Windows logon only (Recommended)",
        "sched_opt_2": "On logon + daily at custom time (default 10:00)",
        "sched_opt_3": "Every N hours (6h / 12h / custom 1-24h) + on logon",
        "sched_opt_4": "Daily at custom time only (no logon trigger)",
        "sched_choice_prompt": "Choice [1]: ",
        "sched_time_prompt": "Daily run time (24h HH:MM, default {default}): ",
        "sched_time_invalid": "[!] Invalid time format. Use 24-hour HH:MM (00:00 - 23:59).",
        "sched_interval_menu": "  [1] Every 6h   [2] Every 12h   [3] Custom (1-24h)",
        "sched_interval_custom": "Run every how many hours (1-24)? ",
        "sched_interval_invalid": "[!] Enter a whole number from 1 to 24.",
        "setup_done": "\n[+] Configuration saved to config.json!",
        "ask_run_now": "Run a free-game check & claim right now? (Y/n): ",
        "ask_start_tray": "Start in System Tray now? (Y/n): ",
        "tray_launched": "[+] Epic Games Auto-Claimer is now running in the System Tray.",
        "sched_ok": "[+] Scheduled task '{name}' created ({summary}).",
        "sched_fail": "[!] Failed to create scheduled task: {detail}",
        "unsched_ok": "[+] Scheduled task '{name}' removed.",
        "unsched_fail": "[!] Failed to remove scheduled task: {detail}",
        "ask_shortcuts": "Create Windows Start Menu shortcuts (Settings / Switch Account / Reset)? (Y/n): ",
        "shortcuts_ok": "[+] Windows Start Menu shortcuts created.",
        "shortcuts_fail": "[!] Could not create Start Menu shortcuts: {detail}",
        "shortcuts_removed": "[+] Windows Start Menu shortcuts removed.",
        "history_empty": "No games recorded yet.",
        "menu_title": "Epic Games Auto-Claimer  |  Main Menu",
        "menu_opt_1_claim": "Check & Claim Free Games Now",
        "menu_opt_1_notify": "Check Free Games Now",
        "menu_opt_2": "View Claimed Games History",
        "menu_opt_3": "Open Screenshots Folder",
        "menu_opt_4": "Show Status",
        "menu_opt_5": "Test Notification (Windows Toast / Discord)",
        "menu_opt_6": "Settings / Re-run Setup",
        "menu_opt_7": "Switch Account / Logout",
        "menu_opt_8": "Reset All & Remove Schedule",
        "menu_opt_0": "Exit",
        "menu_prompt": "Select an option [1]: ",
        "menu_invalid": "[!] Invalid option. Choose 0-8.",
        "menu_open_ss": "[+] Opened screenshots folder: {path}",
        "test_notify_title": "Epic Games Auto-Claimer  |  Test Notification",
        "test_toast_title": "Epic Games Auto-Claimer — Test",
        "test_toast_body": "Windows desktop notifications are working!",
        "test_toast_ok": "[+] Windows Toast: delivered!",
        "test_toast_fail": "[!] Windows Toast: failed to send.",
        "test_toast_skip": "[i] Windows Toast: skipped (disabled in config).",
        "test_discord_ok": "[+] Discord Webhook: delivered!",
        "test_discord_fail": "[!] Discord Webhook: failed ({detail}).",
        "test_discord_skip": "[i] Discord Webhook: skipped (not configured).",
        "logout_confirm": "Clear saved Epic Games login session (switch account)? (y/N): ",
        "logout_cancelled": "[i] Logout cancelled.",
        "logout_ok": "[+] Login session cleared! Isolated browser profile removed.",
        "logout_partial": "[!] Could not remove all profile files (close open browser windows and retry).",
        "busy_other": "[!] Another EpicAutoClaim run is using the browser. Wait for it to finish and retry.",
        "logout_relogin": "Sign in to a new Epic Games account right now? (Y/n): ",
        "reset_warning": (
            "\n[!] WARNING: Factory Reset will permanently delete:\n"
            "  - config.json (settings & webhook)\n"
            "  - epic_history.json (claim history)\n"
            "  - screenshots/ (saved screenshots)\n"
            "  - epic_claimer.log* (log files)\n"
            "  - Isolated browser login profile ({profile})\n"
            "  - Windows Task Scheduler job ({task})"
        ),
        "reset_confirm": "Are you sure you want to delete ALL data and remove the schedule? (y/N): ",
        "reset_cancelled": "[i] Reset cancelled.",
        "reset_done": "[+] Factory reset complete. All local data, login profile, and schedule cleared.",
    },
    "th": {
        "banner": "=== Epic Games Auto-Claimer (ระบบรับเกมฟรีอัตโนมัติ) ===",
        "setup_title": "ตั้งค่าการใช้งานครั้งแรก",
        "choose_mode": "\nเลือกโหมดการทำงาน:\n  [1] รับเกมอัตโนมัติ (ล็อกอินในโปรไฟล์เบราว์เซอร์แยก ไม่แตะเบราว์เซอร์หลัก)\n  [2] แจ้งเตือนอย่างเดียว (ไม่ต้องล็อกอิน ไม่เปิดเบราว์เซอร์ — ส่งลิงก์เข้า Discord อย่างเดียว)\nเลือก [1]: ",
        "notify_only_note": "[i] เลือกโหมดแจ้งเตือนอย่างเดียว: ข้ามการล็อกอิน (ไม่เข้าถึงบัญชี Epic ของคุณเลย)",
        "browser_missing": "[!] ไม่พบเบราว์เซอร์ที่รองรับ (Edge / Chrome / Brave / Vivaldi / Opera) ในเครื่อง",
        "browser_using": "[*] ใช้เบราว์เซอร์: {name}",
        "browser_pick_title": "\nตรวจพบเบราว์เซอร์หลายตัวในเครื่อง เลือกตัวที่ต้องการใช้งาน:",
        "browser_custom_opt": "  [0] ระบุตำแหน่งไฟล์ .exe ของเบราว์เซอร์เอง",
        "browser_pick_prompt": "เลือก [1]: ",
        "browser_custom_prompt": "วาง path เต็มของไฟล์เบราว์เซอร์ .exe (ปล่อยว่างเพื่อยกเลิก): ",
        "browser_invalid_path": "[!] ไม่พบไฟล์ตาม path ที่ระบุ กรุณาตรวจสอบอีกครั้ง",
        "login_step": "\n[ขั้นที่ 1/4] เข้าสู่ระบบ Epic Games",
        "login_prompt": "กำลังเปิดเบราว์เซอร์ไปหน้าล็อกอิน Epic Games กรุณาล็อกอินให้เสร็จ ระบบจะตรวจจับและปิดให้เองอัตโนมัติ...",
        "login_ok": "[+] ยืนยันการล็อกอินสำเร็จ! บันทึกเซสชันแยกอย่างปลอดภัยแล้ว",
        "login_ok_user": "[+] ยืนยันการล็อกอินสำเร็จ! เข้าสู่ระบบในชื่อ: {user}",
        "login_fail": "[!] ยังล็อกอินไม่สำเร็จ (อาจปิดหน้าต่างก่อนหรือหมดเวลา)",
        "login_retry": "ต้องการเปิดหน้าล็อกอินใหม่อีกครั้งก่อนไปขั้นถัดไปหรือไม่? (Y/n): ",
        "webhook_step": "\n[ขั้นที่ 2/4] การแจ้งเตือน (Windows Toast และ Discord Webhook ไม่บังคับ)",
        "ask_win_notify": "เปิดการแจ้งเตือนบนหน้าจอ Windows (Toast) หรือไม่? (Y/n): ",
        "win_toast_disabled_warn": "[!] การแจ้งเตือนของ Windows ถูกปิดอยู่ใน Windows Settings — แจ้งเตือนจะไม่เด้งจนกว่าจะเปิดใช้งาน",
        "ask_open_win_notify_settings": "เปิดหน้าตั้งค่า Windows Notification Settings ตอนนี้เลยหรือไม่? (Y/n): ",
        "press_any_key_toast_test": "กดปุ่มใดก็ได้เพื่อส่งแจ้งเตือนทดสอบ...",
        "setup_toast_sent": "[+] ส่งแจ้งเตือน Windows ทดสอบแล้ว! ดูที่มุมขวาล่างของจอ",
        "setup_toast_fail": "[!] ไม่สามารถส่งแจ้งเตือน Windows ทดสอบได้",
        "ask_webhook": "ต้องการใช้ Discord Webhook เพื่อส่งแจ้งเตือนเมื่อรับเกมฟรีหรือไม่? (y/N): ",
        "enter_webhook": "วางลิงก์ Discord Webhook URL (ปล่อยว่างเพื่อข้าม): ",
        "invalid_webhook": "[!] รูปแบบลิงก์ Discord Webhook ไม่ถูกต้อง กรุณาลองใหม่หรือปล่อยว่างเพื่อข้าม",
        "testing_webhook": "[*] กำลังส่งข้อความทดสอบไปที่ Discord...",
        "webhook_ok": "[+] ส่งข้อความทดสอบไปที่ Discord สำเร็จ!",
        "webhook_fail": "[!] ส่งข้อความทดสอบไม่สำเร็จ ({detail}) ต้องการบันทึกลิงก์นี้ไว้หรือไม่? (y/N): ",
        "window_step": "\n[ขั้นที่ 3/4] โหมดหน้าต่างเบราว์เซอร์",
        "ask_hide": "ต้องการซ่อนหน้าต่างเบราว์เซอร์ไว้นอกจอตอนกดรับเกมอัตโนมัติหรือไม่? (Y/n): ",
        "sched_step": "\n[ขั้นที่ 4/4] ตั้งเวลารันอัตโนมัติ (Windows Task Scheduler)",
        "ask_sched": "ต้องการตั้งเวลารันอัตโนมัติผ่าน Windows Task Scheduler หรือไม่? (Y/n): ",
        "sched_menu_title": "เลือกรูปแบบการตั้งเวลา:",
        "sched_opt_1": "ตอนเปิดเครื่องเท่านั้น (แนะนำ)",
        "sched_opt_2": "ตอนเปิดเครื่อง + ทุกวันตามเวลาที่กำหนด (ค่าเริ่มต้น 10:00)",
        "sched_opt_3": "ทุก N ชั่วโมง (6 ชม. / 12 ชม. / กำหนดเอง 1-24 ชม.) + ตอนเปิดเครื่อง",
        "sched_opt_4": "ทุกวันตามเวลาที่กำหนดเท่านั้น (ไม่รันตอนเปิดเครื่อง)",
        "sched_choice_prompt": "เลือก [1]: ",
        "sched_time_prompt": "เวลาที่ต้องการรันทุกวัน (24 ชม. HH:MM, ค่าเริ่มต้น {default}): ",
        "sched_time_invalid": "[!] รูปแบบเวลาไม่ถูกต้อง กรุณากรอกแบบ 24 ชั่วโมง HH:MM (00:00 - 23:59)",
        "sched_interval_menu": "  [1] ทุก 6 ชั่วโมง   [2] ทุก 12 ชั่วโมง   [3] กำหนดเอง (1-24 ชั่วโมง)",
        "sched_interval_custom": "ต้องการให้รันทุกกี่ชั่วโมง (1-24)? ",
        "sched_interval_invalid": "[!] กรุณากรอกตัวเลขจำนวนเต็มระหว่าง 1 ถึง 24",
        "setup_done": "\n[+] บันทึกการตั้งค่าลง config.json เรียบร้อยแล้ว!",
        "ask_run_now": "ต้องการตรวจสอบและกดรับเกมฟรีตอนนี้เลยหรือไม่? (Y/n): ",
        "ask_start_tray": "เริ่มทำงานใน System Tray ตอนนี้เลยหรือไม่? (Y/n): ",
        "tray_launched": "[+] Epic Games Auto-Claimer เริ่มทำงานใน System Tray แล้ว",
        "sched_ok": "[+] สร้างงานรันอัตโนมัติ '{name}' สำเร็จ ({summary})",
        "sched_fail": "[!] สร้างงานรันอัตโนมัติไม่สำเร็จ: {detail}",
        "unsched_ok": "[+] ลบงานรันอัตโนมัติ '{name}' เรียบร้อยแล้ว",
        "unsched_fail": "[!] ลบงานรันอัตโนมัติไม่สำเร็จ: {detail}",
        "ask_shortcuts": "สร้างทางลัดใน Windows Start Menu (ตั้งค่า / เปลี่ยนบัญชี / รีเซ็ต) หรือไม่? (Y/n): ",
        "shortcuts_ok": "[+] สร้างทางลัดใน Windows Start Menu เรียบร้อยแล้ว",
        "shortcuts_fail": "[!] ไม่สามารถสร้างทางลัดใน Start Menu ได้: {detail}",
        "shortcuts_removed": "[+] ลบทางลัดใน Windows Start Menu เรียบร้อยแล้ว",
        "history_empty": "ยังไม่มีประวัติเกมในระบบ",
        "menu_title": "Epic Games Auto-Claimer  |  เมนูหลัก",
        "menu_opt_1_claim": "ตรวจสอบและกดรับเกมฟรีตอนนี้",
        "menu_opt_1_notify": "ตรวจสอบเกมฟรีตอนนี้",
        "menu_opt_2": "ดูประวัติการรับเกมฟรี",
        "menu_opt_3": "เปิดโฟลเดอร์ภาพหน้าจอ (Screenshots)",
        "menu_opt_4": "แสดงสถานะการตั้งค่า",
        "menu_opt_5": "ทดสอบการแจ้งเตือน (Windows Toast / Discord)",
        "menu_opt_6": "ตั้งค่าใหม่ / รัน Setup Wizard",
        "menu_opt_7": "เปลี่ยนบัญชี / ออกจากระบบ",
        "menu_opt_8": "รีเซ็ตข้อมูลทั้งหมดและลบงานตั้งเวลา",
        "menu_opt_0": "ออกจากโปรแกรม",
        "menu_prompt": "เลือกเมนู [1]: ",
        "menu_invalid": "[!] ตัวเลือกไม่ถูกต้อง กรุณาเลือก 0-8",
        "menu_open_ss": "[+] เปิดโฟลเดอร์ภาพหน้าจอแล้ว: {path}",
        "test_notify_title": "Epic Games Auto-Claimer  |  ทดสอบการแจ้งเตือน",
        "test_toast_title": "Epic Games Auto-Claimer — ทดสอบแจ้งเตือน",
        "test_toast_body": "การแจ้งเตือนบนหน้าจอ Windows ใช้งานได้ปกติแล้ว!",
        "test_toast_ok": "[+] Windows Toast: ส่งแจ้งเตือนสำเร็จ!",
        "test_toast_fail": "[!] Windows Toast: ส่งแจ้งเตือนไม่สำเร็จ",
        "test_toast_skip": "[i] Windows Toast: ข้าม (ปิดใช้งานอยู่ในการตั้งค่า)",
        "test_discord_ok": "[+] Discord Webhook: ส่งข้อความทดสอบสำเร็จ!",
        "test_discord_fail": "[!] Discord Webhook: ส่งไม่สำเร็จ ({detail})",
        "test_discord_skip": "[i] Discord Webhook: ข้าม (ยังไม่ได้ตั้งค่า Webhook)",
        "logout_confirm": "ต้องการล้างเซสชันล็อกอิน Epic Games (เพื่อเปลี่ยนบัญชี) หรือไม่? (y/N): ",
        "logout_cancelled": "[i] ยกเลิกการออกจากระบบ",
        "logout_ok": "[+] ล้างเซสชันล็อกอินเรียบร้อยแล้ว! ลบโปรไฟล์เบราว์เซอร์แยกแล้ว",
        "logout_partial": "[!] ลบไฟล์โปรไฟล์ได้ไม่ครบ (กรุณาปิดหน้าต่างเบราว์เซอร์ที่เปิดอยู่แล้วลองใหม่)",
        "busy_other": "[!] มีการทำงานอื่นกำลังใช้เบราว์เซอร์อยู่ กรุณารอให้เสร็จแล้วลองใหม่",
        "logout_relogin": "ต้องการเข้าสู่ระบบบัญชี Epic Games ใหม่ตอนนี้เลยหรือไม่? (Y/n): ",
        "reset_warning": (
            "\n[!] คำเตือน: การรีเซ็ตทั้งหมดจะลบข้อมูลต่อไปนี้อย่างถาวร:\n"
            "  - config.json (การตั้งค่าและ Webhook)\n"
            "  - epic_history.json (ประวัติการรับเกม)\n"
            "  - screenshots/ (โฟลเดอร์ภาพหน้าจอ)\n"
            "  - epic_claimer.log* (ไฟล์บันทึกการทำงาน)\n"
            "  - โปรไฟล์ล็อกอินเบราว์เซอร์แยก ({profile})\n"
            "  - งานรันอัตโนมัติใน Windows Task Scheduler ({task})"
        ),
        "reset_confirm": "ยืนยันที่จะลบข้อมูลทั้งหมดและยกเลิกงานตั้งเวลาหรือไม่? (y/N): ",
        "reset_cancelled": "[i] ยกเลิกการรีเซ็ตข้อมูล",
        "reset_done": "[+] รีเซ็ตข้อมูลทั้งหมดเรียบร้อยแล้ว (ลบการตั้งค่า ประวัติ โปรไฟล์ล็อกอิน และงานตั้งเวลาแล้ว)",
    },
}


class _ColorLogFormatter(logging.Formatter):
    LEVEL_COLORS = {
        logging.INFO: C.DIM,
        logging.WARNING: C.YELLOW,
        logging.ERROR: C.RED + C.BOLD,
    }

    def format(self, record):
        msg = super().format(record)
        color = self.LEVEL_COLORS.get(record.levelno, "")
        return f"{color}{msg}{C.RESET}" if color else msg


def setup_logging(log_path=LOG_FILE):
    logger = logging.getLogger("epic_claimer")
    if logger.handlers:
        return logger
    logger.setLevel(logging.INFO)
    plain_fmt = logging.Formatter("[%(asctime)s] %(levelname)s %(message)s", datefmt="%Y-%m-%d %H:%M:%S")

    log_parent = os.path.dirname(os.path.abspath(log_path))
    if log_parent:
        os.makedirs(log_parent, exist_ok=True)
    file_handler = RotatingFileHandler(log_path, maxBytes=256 * 1024, backupCount=1, encoding="utf-8")
    file_handler.setFormatter(plain_fmt)
    logger.addHandler(file_handler)

    if sys.stdout is not None:
        stream_handler = logging.StreamHandler(sys.stdout)
        stream_handler.setFormatter(_ColorLogFormatter("[%(asctime)s] %(levelname)s %(message)s", datefmt="%H:%M:%S"))
        logger.addHandler(stream_handler)
    return logger


def load_config(config_path=CONFIG_FILE):
    cfg = dict(DEFAULT_CONFIG)
    cfg["schedule"] = dict(DEFAULT_SCHEDULE)
    if os.path.exists(config_path):
        try:
            with open(config_path, "r", encoding="utf-8") as fh:
                data = json.load(fh)
            if isinstance(data, dict):
                sched_data = data.get("schedule")
                cfg.update(data)
                merged_sched = dict(DEFAULT_SCHEDULE)
                if isinstance(sched_data, dict):
                    merged_sched.update(sched_data)
                cfg["schedule"] = merged_sched
        except Exception:
            pass
    return cfg


def save_config(cfg, config_path=CONFIG_FILE):
    parent = os.path.dirname(os.path.abspath(config_path))
    if parent:
        os.makedirs(parent, exist_ok=True)
    tmp_path = f"{config_path}.tmp"
    with open(tmp_path, "w", encoding="utf-8") as fh:
        json.dump(cfg, fh, indent=2, ensure_ascii=False)
    os.replace(tmp_path, config_path)


def load_cache(cache_path=CACHE_FILE):
    if os.path.exists(cache_path):
        try:
            with open(cache_path, "r", encoding="utf-8") as fh:
                data = json.load(fh)
            if isinstance(data, dict):
                return data
        except Exception:
            pass
    return {}


def save_cache(cache, cache_path=CACHE_FILE):
    parent = os.path.dirname(os.path.abspath(cache_path))
    if parent:
        os.makedirs(parent, exist_ok=True)
    tmp_path = f"{cache_path}.tmp"
    with open(tmp_path, "w", encoding="utf-8") as fh:
        json.dump(cache, fh, indent=2, ensure_ascii=False)
    os.replace(tmp_path, cache_path)


def set_auth_verified(verified, account_name="", cache_path=None):
    """Persist verified Epic Games login status in cache metadata."""
    path = CACHE_FILE if cache_path is None else cache_path
    cache = load_cache(path)
    meta = cache.setdefault("_meta", {})
    meta["auth_verified"] = bool(verified)
    if verified:
        if account_name:
            meta["account_name"] = account_name
    else:
        meta.pop("account_name", None)
    save_cache(cache, path)
    return cache


def prune_screenshots(screenshot_dir=SCREENSHOT_DIR, max_keep=30):
    if max_keep <= 0 or not os.path.isdir(screenshot_dir):
        return 0
    files = [
        os.path.join(screenshot_dir, name)
        for name in os.listdir(screenshot_dir)
        if name.lower().endswith(".png")
    ]
    if len(files) <= max_keep:
        return 0
    files.sort(key=lambda p: os.path.getmtime(p), reverse=True)
    removed = 0
    for old_path in files[max_keep:]:
        try:
            os.remove(old_path)
            removed += 1
        except OSError:
            pass
    return removed


def parse_time_hhmm(raw):
    if not isinstance(raw, str):
        return None
    m = re.fullmatch(r"([0-9]{1,2}):([0-9]{2})", raw.strip())
    if not m:
        return None
    hour, minute = int(m.group(1)), int(m.group(2))
    if not (0 <= hour <= 23 and 0 <= minute <= 59):
        return None
    return f"{hour:02d}:{minute:02d}"


def _normalize_schedule(schedule=None):
    s = dict(DEFAULT_SCHEDULE)
    if isinstance(schedule, dict):
        s.update(schedule)
    mode = s.get("mode", DEFAULT_SCHEDULE["mode"])
    if mode not in ("daily", "interval", "logon_only"):
        mode = DEFAULT_SCHEDULE["mode"]
    on_logon = True if mode == "logon_only" else bool(s.get("on_logon", True))
    time_str = parse_time_hhmm(s.get("time")) or "10:00"
    try:
        interval = int(s.get("interval_hours", 6))
    except (TypeError, ValueError):
        interval = 6
    if not (1 <= interval <= 24):
        interval = 6
    return {
        "enabled": bool(s.get("enabled", False)),
        "on_logon": on_logon,
        "mode": mode,
        "time": time_str,
        "interval_hours": interval,
    }


def format_schedule_summary(schedule, lang="en"):
    if not isinstance(schedule, dict) or schedule.get("enabled") is False:
        return "ปิดใช้งาน" if lang == "th" else "Disabled"
    s = _normalize_schedule(schedule)
    if s["mode"] == "logon_only":
        return "ตอนเปิดเครื่องเท่านั้น" if lang == "th" else "On Windows logon only"
    if s["mode"] == "interval":
        h = s["interval_hours"]
        if s["on_logon"]:
            return f"ตอนเปิดเครื่อง + ทุก {h} ชั่วโมง" if lang == "th" else f"On Windows logon + every {h}h"
        return f"ทุก {h} ชั่วโมง" if lang == "th" else f"Every {h}h"
    t_str = s["time"]
    if s["on_logon"]:
        return f"ตอนเปิดเครื่อง + ทุกวันเวลา {t_str} น." if lang == "th" else f"On Windows logon + daily at {t_str}"
    return f"ทุกวันเวลา {t_str} น." if lang == "th" else f"Daily at {t_str}"


def _build_task_xml(notify_only=False, schedule=None):
    s = _normalize_schedule(schedule)
    use_tray = bool(s["on_logon"])
    if use_tray:
        flag = "--tray"
    else:
        flag = "--notify-only" if notify_only else "--claim"

    if getattr(sys, "frozen", False):
        command = sys.executable
        arguments = flag
    else:
        pythonw = os.path.join(os.path.dirname(sys.executable), "pythonw.exe")
        command = pythonw if os.path.isfile(pythonw) else sys.executable
        arguments = f'"{os.path.abspath(__file__)}" {flag}'

    triggers = []
    if s["on_logon"]:
        triggers.append(
            "    <LogonTrigger>\n"
            "      <Enabled>true</Enabled>\n"
            "      <Delay>PT1M</Delay>\n"
            "    </LogonTrigger>"
        )
    if s["mode"] == "daily":
        triggers.append(
            "    <CalendarTrigger>\n"
            f"      <StartBoundary>2026-01-01T{s['time']}:00</StartBoundary>\n"
            "      <Enabled>true</Enabled>\n"
            "      <ScheduleByDay>\n"
            "        <DaysInterval>1</DaysInterval>\n"
            "      </ScheduleByDay>\n"
            "    </CalendarTrigger>"
        )
    elif s["mode"] == "interval":
        triggers.append(
            "    <CalendarTrigger>\n"
            "      <Repetition>\n"
            f"        <Interval>PT{s['interval_hours']}H</Interval>\n"
            "        <Duration>P1D</Duration>\n"
            "      </Repetition>\n"
            "      <StartBoundary>2026-01-01T00:00:00</StartBoundary>\n"
            "      <Enabled>true</Enabled>\n"
            "      <ScheduleByDay>\n"
            "        <DaysInterval>1</DaysInterval>\n"
            "      </ScheduleByDay>\n"
            "    </CalendarTrigger>"
        )
    triggers_xml = "\n".join(triggers)
    exec_limit = "PT0S" if use_tray else "PT10M"

    return f"""<?xml version="1.0" encoding="UTF-16"?>
<Task version="1.2" xmlns="http://schemas.microsoft.com/windows/2004/02/mit/task">
  <Triggers>
{triggers_xml}
  </Triggers>
  <Settings>
    <MultipleInstancesPolicy>IgnoreNew</MultipleInstancesPolicy>
    <DisallowStartIfOnBatteries>false</DisallowStartIfOnBatteries>
    <StopIfGoingOnBatteries>false</StopIfGoingOnBatteries>
    <StartWhenAvailable>true</StartWhenAvailable>
    <Hidden>true</Hidden>
    <ExecutionTimeLimit>{exec_limit}</ExecutionTimeLimit>
  </Settings>
  <Actions Context="Author">
    <Exec>
      <Command>{xml_escape(command)}</Command>
      <Arguments>{xml_escape(arguments)}</Arguments>
      <WorkingDirectory>{xml_escape(APP_DIR)}</WorkingDirectory>
    </Exec>
  </Actions>
</Task>
"""


def install_schedule(lang="en", notify_only=False, schedule=None):
    t = STRINGS[lang]
    active_sched = _normalize_schedule(schedule)
    active_sched["enabled"] = True
    xml_content = _build_task_xml(notify_only=notify_only, schedule=active_sched)
    tmp_file = None
    try:
        with tempfile.NamedTemporaryFile("w", suffix=".xml", delete=False, encoding="utf-16") as fh:
            fh.write(xml_content)
            tmp_file = fh.name
        res = subprocess.run(
            ["schtasks", "/Create", "/TN", TASK_NAME, "/XML", tmp_file, "/F"],
            capture_output=True,
            text=True,
            timeout=15,
            creationflags=getattr(subprocess, "CREATE_NO_WINDOW", 0),
        )
        if res.returncode == 0:
            summary = format_schedule_summary(active_sched, lang=lang)
            cprint(t["sched_ok"].format(name=TASK_NAME, summary=summary), C.GREEN + C.BOLD)
            return True
        cprint(t["sched_fail"].format(detail=(res.stderr or res.stdout).strip()), C.RED)
        return False
    except Exception as exc:
        cprint(t["sched_fail"].format(detail=exc), C.RED)
        return False
    finally:
        if tmp_file and os.path.exists(tmp_file):
            try:
                os.remove(tmp_file)
            except OSError:
                pass


def remove_schedule(lang="en"):
    t = STRINGS[lang]
    try:
        res = subprocess.run(
            ["schtasks", "/Delete", "/TN", TASK_NAME, "/F"],
            capture_output=True,
            text=True,
            timeout=15,
            creationflags=getattr(subprocess, "CREATE_NO_WINDOW", 0),
        )
        if res.returncode == 0:
            cprint(t["unsched_ok"].format(name=TASK_NAME), C.GREEN + C.BOLD)
            return True
        cprint(t["unsched_fail"].format(detail=(res.stderr or res.stdout).strip()), C.YELLOW)
        return False
    except Exception as exc:
        cprint(t["unsched_fail"].format(detail=exc), C.YELLOW)
        return False


def repair_schedule_if_needed(cfg, lang=None, frozen=None):
    """Auto-repair Windows Scheduled Task if enabled in config but missing or pointing to a deleted/moved .exe."""
    is_frozen = getattr(sys, "frozen", False) if frozen is None else bool(frozen)
    if os.name != "nt" or not is_frozen or not isinstance(cfg, dict):
        return False
    sched = _normalize_schedule(cfg.get("schedule"))
    if not sched.get("enabled"):
        return False
    use_lang = lang or cfg.get("language", "en")
    needs_repair = False
    try:
        res = subprocess.run(
            ["schtasks", "/Query", "/TN", TASK_NAME, "/XML"],
            capture_output=True,
            text=True,
            timeout=10,
            creationflags=getattr(subprocess, "CREATE_NO_WINDOW", 0),
        )
        if res.returncode != 0:
            needs_repair = True
        else:
            match = re.search(r"<Command>(.*?)</Command>", res.stdout or "", re.IGNORECASE | re.DOTALL)
            cmd_path = (match.group(1).strip().strip('"') if match else "")
            if not cmd_path or not os.path.isfile(cmd_path):
                needs_repair = True
    except Exception:
        return False

    if not needs_repair:
        return False
    return bool(install_schedule(lang=use_lang, notify_only=(cfg.get("mode") == "notify_only"), schedule=sched))


def _get_start_menu_folder(programs_dir=None):
    if programs_dir:
        base = programs_dir
    else:
        appdata = os.environ.get("APPDATA", "")
        if not appdata:
            return None
        base = os.path.join(appdata, "Microsoft", "Windows", "Start Menu", "Programs")
    return os.path.join(base, START_MENU_FOLDER)


def _ps_single_quote(value):
    return "'" + str(value).replace("'", "''") + "'"


def install_start_menu_shortcuts(lang="en", programs_dir=None):
    if os.name != "nt":
        return False
    folder = _get_start_menu_folder(programs_dir=programs_dir)
    if not folder:
        return False
    os.makedirs(folder, exist_ok=True)

    if getattr(sys, "frozen", False):
        target = sys.executable
        arg_prefix = ""
    else:
        pythonw = os.path.join(os.path.dirname(sys.executable), "pythonw.exe")
        target = pythonw if os.path.isfile(pythonw) else sys.executable
        arg_prefix = f'"{os.path.abspath(__file__)}" '

    shortcuts = [
        ("Epic Games Auto-Claimer.lnk", f"{arg_prefix}--tray", "Run Epic Games Auto-Claimer in System Tray"),
        ("Settings.lnk", f"{arg_prefix}--settings", "Open Epic Games Auto-Claimer Settings"),
        ("Switch Account.lnk", f"{arg_prefix}--logout --gui", "Switch Epic Games account (clear login session)"),
        ("Reset & Uninstall.lnk", f"{arg_prefix}--reset --gui", "Reset all data and uninstall schedule & shortcuts"),
    ]

    icon_path = get_app_icon_path()
    if getattr(sys, "frozen", False):
        icon_location = f"{target},0"
    elif icon_path:
        icon_location = icon_path
    else:
        icon_location = f"{target},0"

    ps_lines = ["$ws = New-Object -ComObject WScript.Shell"]
    for filename, arguments, desc in shortcuts:
        lnk_path = os.path.join(folder, filename)
        ps_lines.append(f"$s = $ws.CreateShortcut({_ps_single_quote(lnk_path)})")
        ps_lines.append(f"$s.TargetPath = {_ps_single_quote(target)}")
        ps_lines.append(f"$s.Arguments = {_ps_single_quote(arguments.strip())}")
        ps_lines.append(f"$s.WorkingDirectory = {_ps_single_quote(APP_DIR)}")
        ps_lines.append(f"$s.Description = {_ps_single_quote(desc)}")
        ps_lines.append(f"$s.IconLocation = {_ps_single_quote(icon_location)}")
        ps_lines.append("$s.Save()")

    script = "; ".join(ps_lines)
    flags = getattr(subprocess, "CREATE_NO_WINDOW", 0)
    try:
        res = subprocess.run(
            ["powershell", "-NoProfile", "-ExecutionPolicy", "Bypass", "-Command", script],
            capture_output=True,
            text=True,
            timeout=20,
            creationflags=flags,
        )
        return res.returncode == 0
    except Exception:
        return False


def remove_start_menu_shortcuts(programs_dir=None):
    folder = _get_start_menu_folder(programs_dir=programs_dir)
    if not folder or not os.path.exists(folder):
        return False
    shutil.rmtree(folder, ignore_errors=True)
    return not os.path.exists(folder)


def _close_log_file_handlers():
    logger = logging.getLogger("epic_claimer")
    for handler in list(logger.handlers):
        if isinstance(handler, logging.FileHandler):
            try:
                handler.flush()
                handler.close()
            except Exception:
                pass
            logger.removeHandler(handler)


def clear_login_profile(profile_dir=PROFILE_DIR, cache_path=None, _locked=False):
    token = None
    if not _locked:
        token = acquire_browser_lock(timeout=2)
        if token is None:
            return False
    try:
        cleanup_profile_browser(profile_dir)
        if profile_dir and os.path.exists(profile_dir):
            shutil.rmtree(profile_dir, ignore_errors=True)
        try:
            set_auth_verified(False, cache_path=cache_path)
        except Exception:
            pass
        return not (profile_dir and os.path.exists(profile_dir))
    finally:
        if not _locked:
            release_browser_lock(token)


def reset_all_data(
    app_dir=DATA_DIR,
    profile_dir=PROFILE_DIR,
    remove_task=True,
    remove_shortcuts=None,
    programs_dir=None,
    lang="en",
):
    token = acquire_browser_lock(timeout=5)
    try:
        _close_log_file_handlers()
        if remove_shortcuts is None:
            remove_shortcuts = remove_task
        removed = {
            "config": False,
            "history": False,
            "screenshots": False,
            "logs": [],
            "profile": False,
            "task_removed": False,
            "shortcuts_removed": False,
        }

        profile_existed = bool(profile_dir and os.path.exists(profile_dir))
        hist_path = os.path.join(app_dir, "epic_history.json") if app_dir and os.path.isdir(app_dir) else None
        profile_gone = clear_login_profile(profile_dir, cache_path=hist_path, _locked=True)
        removed["profile"] = profile_existed and profile_gone

        if app_dir and os.path.isdir(app_dir):
            for key, filename in (("config", "config.json"), ("history", "epic_history.json")):
                path = os.path.join(app_dir, filename)
                if os.path.exists(path):
                    try:
                        os.remove(path)
                        removed[key] = True
                    except OSError:
                        pass
                tmp_path = f"{path}.tmp"
                if os.path.exists(tmp_path):
                    try:
                        os.remove(tmp_path)
                    except OSError:
                        pass

            ss_dir = os.path.join(app_dir, "screenshots")
            if os.path.exists(ss_dir):
                shutil.rmtree(ss_dir, ignore_errors=True)
                removed["screenshots"] = not os.path.exists(ss_dir)

            for name in os.listdir(app_dir):
                if name.startswith("epic_claimer.log"):
                    log_p = os.path.join(app_dir, name)
                    if os.path.isfile(log_p):
                        try:
                            os.remove(log_p)
                            removed["logs"].append(name)
                        except OSError:
                            pass

        if remove_task:
            removed["task_removed"] = bool(remove_schedule(lang=lang))
        if remove_shortcuts:
            removed["shortcuts_removed"] = bool(remove_start_menu_shortcuts(programs_dir=programs_dir))

        return removed
    finally:
        if token is not None:
            release_browser_lock(token)


def run_test_notifications(cfg, lang=None):
    lang = lang or cfg.get("language", "en")
    t = STRINGS.get(lang, STRINGS["en"])
    print_banner(t["test_notify_title"])
    results = {"windows_toast": None, "discord": None}

    if cfg.get("windows_notifications", True):
        if not is_windows_toast_enabled():
            cprint(t["win_toast_disabled_warn"], C.YELLOW + C.BOLD)
        ok = send_windows_toast(t["test_toast_title"], t["test_toast_body"])
        results["windows_toast"] = bool(ok)
        if ok:
            cprint(t["test_toast_ok"], C.GREEN + C.BOLD)
        else:
            cprint(t["test_toast_fail"], C.RED)
    else:
        cprint(t["test_toast_skip"], C.DIM)

    webhook_url = (cfg.get("discord_webhook_url") or "").strip()
    discord_mention = (cfg.get("discord_mention") or "").strip()
    if validate_webhook_url(webhook_url):
        cprint(t["testing_webhook"], C.CYAN)
        ok, detail = send_test_notification(webhook_url, lang=lang)
        results["discord"] = bool(ok)
        if ok:
            cprint(t["test_discord_ok"], C.GREEN + C.BOLD)
        else:
            cprint(t["test_discord_fail"].format(detail=detail), C.RED)
    else:
        cprint(t["test_discord_skip"], C.DIM)

    return results


def read_single_key(prompt, valid_keys, default=""):
    valid_set = {str(k).lower() for k in valid_keys}
    default_norm = str(default).lower() if default != "" else ""

    use_msvcrt = (
        os.name == "nt"
        and msvcrt is not None
        and sys.stdin is not None
        and sys.stdin.isatty()
        and builtins.input is _ORIG_INPUT
    )

    if use_msvcrt:
        sys.stdout.write(prompt)
        sys.stdout.flush()
        while True:
            ch = msvcrt.getwch()
            if ch in ("\x00", "\xe0"):
                msvcrt.getwch()
                continue
            if ch == "\x03":
                sys.stdout.write("\n")
                sys.stdout.flush()
                raise KeyboardInterrupt
            if ch in ("\r", "\n"):
                if default_norm != "":
                    sys.stdout.write(f"{default_norm}\n")
                    sys.stdout.flush()
                    return default_norm
                continue
            low = ch.lower()
            if low in valid_set:
                sys.stdout.write(f"{ch}\n")
                sys.stdout.flush()
                return low

    while True:
        raw = input(prompt).strip().lower()
        if not raw:
            if default_norm != "":
                return default_norm
            continue
        if raw in valid_set:
            return raw
        if valid_set == {"y", "n"} and raw in ("yes", "no", "1", "0", "ใช่", "ไม่"):
            return "y" if raw in ("yes", "1", "ใช่") else "n"


def _ask_yes_no(prompt, default=False):
    default_key = "y" if default else "n"
    ans = read_single_key(prompt, ("y", "n"), default=default_key)
    return ans == "y"


def _wait_any_key(prompt):
    use_msvcrt = (
        os.name == "nt"
        and msvcrt is not None
        and sys.stdin is not None
        and sys.stdin.isatty()
        and builtins.input is _ORIG_INPUT
    )
    if use_msvcrt:
        sys.stdout.write(prompt)
        sys.stdout.flush()
        ch = msvcrt.getwch()
        if ch in ("\x00", "\xe0"):
            msvcrt.getwch()
        elif ch == "\x03":
            sys.stdout.write("\n")
            sys.stdout.flush()
            raise KeyboardInterrupt
        sys.stdout.write("\n")
        sys.stdout.flush()
        return
    try:
        input(prompt)
    except EOFError:
        pass


def _select_browser_interactive(cfg, t):
    installed = list_installed_browsers()
    if len(installed) == 1:
        name, path = installed[0]
        cli_ui.print_badge("info", t["browser_using"].format(name=name))
        return path

    if len(installed) >= 2:
        card_lines = []
        for idx, (name, _) in enumerate(installed, start=1):
            card_lines.append(
                cli_ui.draw_option(
                    str(idx),
                    name,
                    desc="(default)" if idx == 1 else "",
                    recommended=(idx == 1),
                )
            )
        custom_lbl = t["browser_custom_opt"].strip()
        if custom_lbl.startswith("[0]"):
            custom_lbl = custom_lbl[3:].strip()
        card_lines.append(cli_ui.draw_option("0", custom_lbl))
        cli_ui.draw_card(t["browser_pick_title"].strip().rstrip(":"), card_lines, border_color=cli_ui.ACCENT)
        if len(installed) <= 9:
            valid = tuple(str(i) for i in range(0, len(installed) + 1))
            choice = read_single_key(f"\n{C.BOLD}{t['browser_pick_prompt']}{C.RESET}", valid, default="1")
            if choice != "0":
                return installed[int(choice) - 1][1]
        else:
            while True:
                choice = input(f"\n{C.BOLD}{t['browser_pick_prompt']}{C.RESET}").strip()
                if not choice:
                    return installed[0][1]
                if choice == "0":
                    break
                if choice.isdigit() and 1 <= int(choice) <= len(installed):
                    return installed[int(choice) - 1][1]

    # No browser found or user chose custom path
    while True:
        custom = input(t["browser_custom_prompt"]).strip().strip('"')
        if not custom:
            return find_browser(cfg.get("browser_path", ""))
        if os.path.isfile(custom):
            return custom
        cli_ui.print_badge("err", t["browser_invalid_path"])


def _configure_schedule_interactive(cfg, t, lang, is_notify_only):
    sched = _normalize_schedule(cfg.get("schedule"))
    if not _ask_yes_no(t["ask_sched"], default=True):
        sched["enabled"] = False
        cfg["schedule"] = sched
        return

    sched_lines = [
        cli_ui.draw_option(str(idx), t[f"sched_opt_{idx}"], recommended=(idx == 1))
        for idx in range(1, 5)
    ]
    cli_ui.draw_card(t["sched_menu_title"].strip().rstrip(":"), sched_lines, border_color=cli_ui.ACCENT)
    choice = read_single_key(f"\n{C.BOLD}{t['sched_choice_prompt']}{C.RESET}", ("1", "2", "3", "4"), default="1")

    if choice == "1":
        sched["mode"] = "logon_only"
        sched["on_logon"] = True
    elif choice in ("2", "4"):
        sched["mode"] = "daily"
        sched["on_logon"] = choice == "2"
        default_time = sched["time"]
        while True:
            raw = input(t["sched_time_prompt"].format(default=default_time)).strip()
            if not raw:
                sched["time"] = default_time
                break
            parsed = parse_time_hhmm(raw)
            if parsed:
                sched["time"] = parsed
                break
            cli_ui.print_badge("err", t["sched_time_invalid"])
    else:
        sched["mode"] = "interval"
        sched["on_logon"] = True
        interval_opts = (
            [
                cli_ui.draw_option("1", "ทุก 6 ชั่วโมง", recommended=True),
                cli_ui.draw_option("2", "ทุก 12 ชั่วโมง"),
                cli_ui.draw_option("3", "กำหนดเอง (1-24 ชั่วโมง)"),
            ]
            if lang == "th"
            else [
                cli_ui.draw_option("1", "Every 6 hours", recommended=True),
                cli_ui.draw_option("2", "Every 12 hours"),
                cli_ui.draw_option("3", "Custom (1-24 hours)"),
            ]
        )
        cli_ui.draw_card("Interval" if lang != "th" else "ช่วงเวลา", interval_opts)
        ichoice = read_single_key(f"\n{C.BOLD}{t['sched_choice_prompt']}{C.RESET}", ("1", "2", "3"), default="1")
        if ichoice == "1":
            sched["interval_hours"] = 6
        elif ichoice == "2":
            sched["interval_hours"] = 12
        else:
            while True:
                raw_h = input(t["sched_interval_custom"]).strip()
                if raw_h.isascii() and raw_h.isdigit() and 1 <= int(raw_h) <= 24:
                    sched["interval_hours"] = int(raw_h)
                    break
                cli_ui.print_badge("err", t["sched_interval_invalid"])

    ok = install_schedule(lang=lang, notify_only=is_notify_only, schedule=sched)
    sched["enabled"] = bool(ok)
    cfg["schedule"] = sched


def run_setup_wizard(logger):
    cfg = load_config()
    setup_sub = "Local-only • Open Source • Zero Password Storage"

    cli_ui.clear_screen()
    cli_ui.draw_header("Epic Games Auto-Claimer  ·  Setup", setup_sub)
    cli_ui.draw_card(
        "Language / ภาษา",
        [
            cli_ui.draw_option("1", "English", desc="Default", recommended=True),
            cli_ui.draw_option("2", "ภาษาไทย", desc="Thai"),
        ],
        border_color=cli_ui.ACCENT,
    )
    lang_choice = read_single_key(
        f"\n{C.BOLD}Select language [1]: {C.RESET}",
        ("1", "2"),
        default="1",
    )
    lang = "th" if lang_choice == "2" else "en"
    cfg["language"] = lang
    cfg["country"] = "TH" if lang == "th" else "US"
    t = STRINGS[lang]
    steps = ["บัญชี", "แจ้งเตือน", "หน้าต่าง", "ตั้งเวลา"] if lang == "th" else ["Account", "Notify", "Window", "Schedule"]
    header_title = "Epic Games Auto-Claimer  ·  ตั้งค่า" if lang == "th" else "Epic Games Auto-Claimer  ·  Setup"

    cli_ui.clear_screen()
    cli_ui.draw_header(header_title, setup_sub)
    mode_lines = (
        [
            cli_ui.draw_option(
                "1",
                "โหมดปลอดภัย: แจ้งเตือน + เปิดหน้ากดรับเกม (Safe Mode)",
                desc="ไม่ต้องล็อกอิน ถูกกฎ Epic 100% คลิกแจ้งเตือนเพื่อเปิดหน้ากดรับทันที",
                recommended=True,
            ),
            cli_ui.draw_option(
                "2",
                "กดรับเกมอัตโนมัติ (Auto-Claim — ตัวเลือกเสริม)",
                desc="ล็อกอินในโปรไฟล์แยก (หมายเหตุ: อาจขัดต่อ ToS ของ Epic ใช้โดยรับความเสี่ยงเอง)",
            ),
        ]
        if lang == "th"
        else [
            cli_ui.draw_option(
                "1",
                "Safe Mode: Notify & Open Claim Page",
                desc="100% ToS-safe, zero login — click alert to open store page",
                recommended=True,
            ),
            cli_ui.draw_option(
                "2",
                "Auto-Claim (Optional)",
                desc="Isolated browser profile (Note: may violate Epic ToS, use at own risk)",
            ),
        ]
    )
    cli_ui.draw_card("โหมดการทำงาน" if lang == "th" else "Operating Mode", mode_lines, border_color=cli_ui.ACCENT)
    mode_prompt = "เลือกโหมด [1]: " if lang == "th" else "Select mode [1]: "
    mode_in = read_single_key(f"\n{C.BOLD}{mode_prompt}{C.RESET}", ("1", "2"), default="1")
    is_notify_only = mode_in == "1"
    cfg["mode"] = "notify_only" if is_notify_only else "auto_claim"

    # Step 1: Epic Games Login (skipped in Zero-Login Notify-Only mode)
    cli_ui.clear_screen()
    cli_ui.draw_header(header_title, setup_sub)
    cli_ui.draw_stepper(1, steps)
    if is_notify_only:
        cli_ui.print_badge("info", t["notify_only_note"])
    else:
        browser_path = _select_browser_interactive(cfg, t)
        if not browser_path:
            cli_ui.print_badge("err", t["browser_missing"])
            return cfg
        cfg["browser_path"] = browser_path

        while True:
            cli_ui.print_badge("info", t["login_prompt"])
            logged_in, account_name = asyncio.run(
                wait_for_login(browser_path, PROFILE_DIR, lang=lang, timeout=300, logger=logger)
            )
            if logged_in:
                set_auth_verified(True, account_name)
                if account_name:
                    cli_ui.print_badge("ok", t["login_ok_user"].format(user=account_name))
                else:
                    cli_ui.print_badge("ok", t["login_ok"])
                break
            cli_ui.print_badge("warn", t["login_fail"])
            if not _ask_yes_no(t["login_retry"], default=True):
                break

    # Step 2: Windows Toast & Optional Discord Webhook
    cli_ui.clear_screen()
    cli_ui.draw_header(header_title, setup_sub)
    cli_ui.draw_stepper(2, steps)
    cfg["windows_notifications"] = _ask_yes_no(t["ask_win_notify"], default=True)
    if cfg["windows_notifications"]:
        if not is_windows_toast_enabled():
            cli_ui.print_badge("warn", t["win_toast_disabled_warn"])
            if _ask_yes_no(t["ask_open_win_notify_settings"], default=True):
                try:
                    os.startfile("ms-settings:notifications")
                except Exception:
                    pass
                _wait_any_key(t["press_any_key_toast_test"])
        if send_windows_toast_test(lang=lang):
            cli_ui.print_badge("ok", t["setup_toast_sent"])
        else:
            cli_ui.print_badge("warn", t["setup_toast_fail"])
    if _ask_yes_no(t["ask_webhook"], default=is_notify_only):
        while True:
            url = input(t["enter_webhook"]).strip()
            if not url:
                cfg["discord_webhook_url"] = ""
                break
            if not validate_webhook_url(url):
                cli_ui.print_badge("err", t["invalid_webhook"])
                continue
            cli_ui.print_badge("info", t["testing_webhook"])
            ok, detail = send_test_notification(url, lang=lang)
            if ok:
                cli_ui.print_badge("ok", t["webhook_ok"])
                cfg["discord_webhook_url"] = url
                break
            if _ask_yes_no(f"{C.YELLOW}{t['webhook_fail'].format(detail=detail)}{C.RESET}", default=False):
                cfg["discord_webhook_url"] = url
                break
    else:
        cfg["discord_webhook_url"] = ""

    # Step 3: Window visibility (only relevant for auto_claim)
    if not is_notify_only:
        cli_ui.clear_screen()
        cli_ui.draw_header(header_title, setup_sub)
        cli_ui.draw_stepper(3, steps)
        cfg["hide_window"] = _ask_yes_no(t["ask_hide"], default=True)

    # Step 4: Windows Task Scheduler & Start Menu Shortcuts
    cli_ui.clear_screen()
    cli_ui.draw_header(header_title, setup_sub)
    cli_ui.draw_stepper(4, steps)
    _configure_schedule_interactive(cfg, t, lang, is_notify_only)
    if os.name == "nt":
        if _ask_yes_no(t["ask_shortcuts"], default=True):
            ok_sc = install_start_menu_shortcuts(lang=lang)
            cfg["start_menu_shortcuts"] = bool(ok_sc)
            if ok_sc:
                cli_ui.print_badge("ok", t["shortcuts_ok"])
            else:
                cli_ui.print_badge("warn", t["shortcuts_fail"].format(detail="PowerShell shortcut creation failed"))
        else:
            cfg["start_menu_shortcuts"] = False

    save_config(cfg)
    cli_ui.print_badge("ok", t["setup_done"].strip())
    return cfg


def print_status():
    cfg = load_config(CONFIG_FILE)
    cache = load_cache(CACHE_FILE)
    lang = cfg.get("language", "en")
    browser = find_browser(cfg.get("browser_path", ""))
    claimed_count = sum(1 for k, v in cache.items() if k != "_meta" and isinstance(v, dict) and v.get("claimed"))
    win_on = bool(cfg.get("windows_notifications", True))
    win_label = f"{cli_ui.GREEN}✓ Enabled{cli_ui.RESET}" if win_on else f"{cli_ui.MUTED}✗ Disabled{cli_ui.RESET}"
    last_checked_iso = (cache.get("_meta") or {}).get("last_checked_at") if isinstance(cache.get("_meta"), dict) else None
    last_checked_str = format_local_date(last_checked_iso, lang=lang) if last_checked_iso else "Never"
    signed_in = has_saved_login_profile(PROFILE_DIR)
    acct_label = (
        f"{cli_ui.GREEN}✓ Signed in{cli_ui.RESET}"
        if signed_in
        else f"{cli_ui.AMBER}• Not signed in{cli_ui.RESET}"
    )

    def _kv(label, value):
        return f"{cli_ui.CYAN}{cli_ui.pad_right(label, 14)}{cli_ui.RESET}{value}"

    cli_ui.draw_header("Epic Games Auto-Claimer  ·  Status")
    lines = [
        _kv("Config file", f"{CONFIG_FILE} {cli_ui.MUTED}({'exists' if os.path.exists(CONFIG_FILE) else 'not created yet'}){cli_ui.RESET}"),
        _kv("Mode", f"{cli_ui.WHITE}{cli_ui.BOLD}{cfg.get('mode', 'auto_claim')}{cli_ui.RESET}"),
        _kv("Account", acct_label),
        _kv("Language", f"{lang}  {cli_ui.MUTED}·{cli_ui.RESET}  Country: {cfg.get('country', 'TH')}"),
        _kv("Browser", browser if browser else f"{cli_ui.RED}✗ NOT FOUND{cli_ui.RESET}"),
        _kv("Profile dir", f"{PROFILE_DIR} {cli_ui.MUTED}({'exists' if os.path.isdir(PROFILE_DIR) else 'empty'}){cli_ui.RESET}"),
        _kv("Win Notify", win_label),
        _kv("Webhook", mask_webhook_url(cfg.get("discord_webhook_url", ""))),
        _kv("Hide window", f"{cli_ui.GREEN}✓ Yes{cli_ui.RESET}" if cfg.get("hide_window", True) else f"{cli_ui.MUTED}• No{cli_ui.RESET}"),
        _kv("Schedule", format_schedule_summary(cfg.get("schedule"), lang=lang)),
        _kv("Last checked", last_checked_str),
        _kv("Claimed log", f"{cli_ui.GREEN}✓ {claimed_count} game(s) recorded{cli_ui.RESET}"),
    ]
    cli_ui.draw_card("Configuration & Runtime", lines, border_color=cli_ui.ACCENT)


def print_history(cfg=None, cache_path=None):
    if cfg is None:
        cfg = load_config(CONFIG_FILE)
    lang = cfg.get("language", "en")
    t = STRINGS.get(lang, STRINGS["en"])
    cache = load_cache(cache_path or CACHE_FILE)
    items = [(k, v) for k, v in cache.items() if k != "_meta" and isinstance(v, dict)]

    cli_ui.draw_header("Epic Games Auto-Claimer  ·  History")
    if not items:
        cli_ui.draw_card("Claimed Games" if lang != "th" else "ประวัติการรับเกม", [f"{cli_ui.MUTED}• {t['history_empty']}{cli_ui.RESET}"])
        return

    def _sort_key(pair):
        _, entry = pair
        ts = entry.get("claimed_at") or entry.get("notified_at")
        return parse_iso_utc(ts) or datetime.min.replace(tzinfo=timezone.utc)

    items.sort(key=_sort_key, reverse=True)
    claimed_n = failed_n = pending_n = 0
    rows = []
    for game_id, entry in items:
        title = entry.get("title") or game_id
        ts_iso = entry.get("claimed_at") or entry.get("notified_at")
        ts_str = format_local_date(ts_iso, lang=lang) if ts_iso else "-"
        if entry.get("claimed"):
            claimed_n += 1
            badge = f"{cli_ui.GREEN}{cli_ui.BOLD}✓ [Claimed]{cli_ui.RESET}"
            rows.append(f"{badge} {cli_ui.WHITE}{title}{cli_ui.RESET} {cli_ui.MUTED}({ts_str}){cli_ui.RESET}")
        elif entry.get("last_error"):
            failed_n += 1
            badge = f"{cli_ui.RED}{cli_ui.BOLD}✗ [Failed] {cli_ui.RESET}"
            rows.append(
                f"{badge} {cli_ui.WHITE}{title}{cli_ui.RESET} {cli_ui.MUTED}({ts_str}){cli_ui.RESET} {cli_ui.RED}- {entry['last_error']}{cli_ui.RESET}"
            )
        else:
            pending_n += 1
            badge = f"{cli_ui.AMBER}{cli_ui.BOLD}• [Pending]{cli_ui.RESET}"
            rows.append(f"{badge} {cli_ui.WHITE}{title}{cli_ui.RESET} {cli_ui.MUTED}({ts_str}){cli_ui.RESET}")

    rows.append("")
    rows.append(
        f"{cli_ui.MUTED}Total: {len(items)}  ·  {cli_ui.GREEN}Claimed: {claimed_n}{cli_ui.MUTED}  ·  {cli_ui.RED}Failed: {failed_n}{cli_ui.MUTED}  ·  {cli_ui.AMBER}Pending: {pending_n}{cli_ui.RESET}"
    )
    cli_ui.draw_card("Claimed Games" if lang != "th" else "ประวัติการรับเกม", rows, border_color=cli_ui.ACCENT)


async def run_claim_cycle(cfg, logger, notify_only=False, summary_out=None, notify_fn=None):
    lang = cfg.get("language", "en")
    country = cfg.get("country", "TH")
    webhook_url = (cfg.get("discord_webhook_url") or "").strip()
    discord_mention = (cfg.get("discord_mention") or "").strip()
    win_notify = bool(cfg.get("windows_notifications", True))
    desktop_notify = notify_fn or send_windows_toast
    summary = summary_out if isinstance(summary_out, dict) else {}
    summary.setdefault("active_count", 0)
    summary.setdefault("claimed_titles", [])
    summary.setdefault("already_owned_titles", [])
    summary.setdefault("failed_titles", [])
    summary.setdefault("new_titles", [])
    summary.setdefault("auth_expired", False)
    summary.setdefault("busy", False)
    summary.setdefault("error", "")

    now_iso = datetime.now(timezone.utc).isoformat()
    cache = load_cache(CACHE_FILE)
    meta = cache.setdefault("_meta", {})
    meta["last_checked_at"] = now_iso
    save_cache(cache, CACHE_FILE)

    try:
        active_games, upcoming_games = fetch_free_games(lang=lang, country=country)
    except RuntimeError as exc:
        logger.error("%s", exc)
        summary["error"] = str(exc)
        return 1

    summary["active_count"] = len(active_games)
    summary["active_titles"] = [g["title"] for g in active_games]
    logger.info("Found %d active free game(s), %d upcoming.", len(active_games), len(upcoming_games))
    if not active_games:
        return 0

    # 1. Notify newly discovered freebies (if enabled)
    new_games = []
    for game in active_games:
        entry = cache.setdefault(game["id"], {})
        entry["title"] = game["title"]
        entry["end"] = game["end"]
        entry["image"] = game.get("image") or entry.get("image") or ""
        entry["url"] = game.get("url") or entry.get("url") or ""
        entry["formatted_price"] = game.get("formatted_price") or entry.get("formatted_price") or ""
        if game.get("original_price"):
            entry["original_price"] = float(game["original_price"])
        if game.get("currency"):
            entry["currency"] = game["currency"]
        if not entry.get("notified_at"):
            new_games.append(game)

    summary["new_titles"] = [g["title"] for g in new_games]
    if new_games and cfg.get("notify_new_freebies", True):
        if webhook_url:
            ok, detail = send_new_freebies_alert(new_games, webhook_url, lang=lang, mention=discord_mention)
            logger.info("New freebies Discord alert (%d game(s)): ok=%s (%s)", len(new_games), ok, detail)
        if notify_only:
            claim_url = (
                (new_games[0].get("url") or "https://store.epicgames.com/free-games")
                if len(new_games) == 1
                else "https://store.epicgames.com/free-games"
            )
            if win_notify:
                titles = ", ".join(g["title"] for g in new_games)
                toast_title = f"เกมฟรีใหม่บน Epic: {titles}" if lang == "th" else f"Free on Epic: {titles}"
                toast_msg = (
                    "คลิกเพื่อเปิดหน้ากดรับเกมบน Epic Games Store ได้เลย"
                    if lang == "th"
                    else "Click to open the Epic Games Store claim page."
                )
                if notify_fn is None:
                    action_label = "เปิดหน้ากดรับเกม" if lang == "th" else "Open Claim Page"
                    ok = send_windows_toast(toast_title, toast_msg, url=claim_url, action_label=action_label)
                else:
                    ok = desktop_notify(toast_title, toast_msg)
                logger.info("New freebies Windows toast (%d game(s)): ok=%s", len(new_games), ok)
            if cfg.get("auto_open_store_on_new", False):
                try:
                    import webbrowser

                    webbrowser.open(claim_url)
                    logger.info("Auto-opened store claim page: %s", claim_url)
                except Exception as exc:
                    logger.warning("Failed to auto-open store page: %s", exc)
    for game in new_games:
        cache[game["id"]]["notified_at"] = now_iso
    save_cache(cache, CACHE_FILE)

    if notify_only:
        return 0

    # 2. Filter games still needing claim
    to_claim = [g for g in active_games if not cache.get(g["id"], {}).get("claimed")]
    if not to_claim:
        summary["already_owned_titles"] = [g["title"] for g in active_games]
        logger.info("All %d active free game(s) are already claimed.", len(active_games))
        return 0

    browser_path = find_browser(cfg.get("browser_path", ""))
    if not browser_path:
        logger.error("No Chromium browser (Edge/Chrome/Brave) found.")
        summary["error"] = "no_browser"
        return 1

    lock_token = acquire_browser_lock(timeout=0)
    if lock_token is None:
        logger.warning("Another EpicAutoClaim run is using the browser profile; skipping this check.")
        summary["busy"] = True
        return 3

    logger.info("Claiming %d game(s): %s", len(to_claim), [g["title"] for g in to_claim])
    proc = None
    temp_ss_dir = None
    try:
        port = get_free_port()
        proc = launch_browser(
            browser_path,
            PROFILE_DIR,
            port,
            hide_window=bool(cfg.get("hide_window", True)),
        )
        target = get_page_target(port, timeout=15)
        if not target:
            logger.error("Could not connect to browser CDP debugger on port %d.", port)
            summary["error"] = "cdp_connect_failed"
            return 1

        async with websockets.connect(target["webSocketDebuggerUrl"], max_size=2**24) as ws:
            cdp = CDPClient(ws)
            try:
                await cdp.send("Page.enable")
                await cdp.send("Runtime.enable")
                await cdp.send("Network.enable")

                logged_in, active_keys = await has_epic_auth_cookies(cdp)
                logger.info("Epic auth check: logged_in=%s (keys=%s)", logged_in, active_keys)

                if not logged_in:
                    summary["auth_expired"] = True
                    set_auth_verified(False)
                    meta["auth_verified"] = False
                    meta.pop("account_name", None)
                    logger.warning("Epic Games session expired or not logged in. Run with --setup.")
                    if (
                        cfg.get("notify_on_error", True)
                        and (webhook_url or win_notify)
                        and should_send_throttled_alert(meta.get("last_auth_alert"), cooldown_hours=24)
                    ):
                        msg = (
                            "กรุณารัน `epic_claimer.py --setup` เพื่อล็อกอินบัญชี Epic Games ใหม่"
                            if lang == "th"
                            else "Please run `epic_claimer.py --setup` to sign in to your Epic Games account again."
                        )
                        if webhook_url:
                            send_warning_alert("auth_expired", msg, webhook_url, lang=lang, mention=discord_mention)
                        if win_notify:
                            toast_title = (
                                "เซสชัน Epic Games หมดอายุ"
                                if lang == "th"
                                else "Epic Games Session Expired"
                            )
                            toast_msg = (
                                "กรุณาเปิดโปรแกรมและเลือก Settings เพื่อล็อกอิน Epic Games ใหม่"
                                if lang == "th"
                                else "Please open EpicAutoClaim and re-run Setup to sign in again."
                            )
                            desktop_notify(toast_title, toast_msg)
                        meta["last_auth_alert"] = now_iso
                        save_cache(cache, CACHE_FILE)
                    return 2

                set_auth_verified(True)
                meta["auth_verified"] = True

                capture_ss = bool(cfg.get("capture_screenshots", True))
                keep_ss_local = bool(cfg.get("save_screenshots_locally", True))
                temp_ss_dir = None
                if capture_ss and keep_ss_local:
                    ss_dir = SCREENSHOT_DIR
                elif capture_ss and webhook_url:
                    import tempfile

                    temp_ss_dir = tempfile.mkdtemp(prefix="epic_ss_")
                    ss_dir = temp_ss_dir
                else:
                    ss_dir = None
                for game in to_claim:
                    result = await claim_single_game(cdp, port, game, ss_dir, logger)
                    status = result["status"]
                    entry = cache.setdefault(game["id"], {})
                    entry["title"] = game["title"]
                    entry["end"] = game["end"]
                    entry["image"] = game.get("image") or entry.get("image") or ""
                    entry["url"] = game.get("url") or entry.get("url") or ""
                    entry["formatted_price"] = game.get("formatted_price") or entry.get("formatted_price") or ""
                    if game.get("original_price"):
                        entry["original_price"] = float(game["original_price"])
                    if game.get("currency"):
                        entry["currency"] = game["currency"]

                    if status in ("claimed", "already_owned"):
                        entry["claimed"] = True
                        entry["claim_source"] = status
                        entry["claimed_at"] = datetime.now(timezone.utc).isoformat()
                        if status == "claimed" and keep_ss_local and result.get("screenshot"):
                            entry["screenshot"] = os.path.basename(result["screenshot"])
                        entry.pop("last_error", None)
                        save_cache(cache, CACHE_FILE)
                        if status == "claimed":
                            summary["claimed_titles"].append(game["title"])
                            if webhook_url:
                                ok, detail = send_claim_success(
                                    game,
                                    webhook_url,
                                    screenshot_path=result.get("screenshot"),
                                    lang=lang,
                                    mention=discord_mention,
                                )
                                logger.info("Sent Discord claim confirmation: ok=%s (%s)", ok, detail)
                            if win_notify:
                                toast_title = (
                                    f"กดรับเกมสำเร็จ: {game['title']}"
                                    if lang == "th"
                                    else f"Claimed: {game['title']}"
                                )
                                toast_msg = (
                                    "เพิ่มเกมเข้าคลัง Epic Games เรียบร้อยแล้ว"
                                    if lang == "th"
                                    else "Added to your Epic Games library."
                                )
                                ok = desktop_notify(toast_title, toast_msg)
                                logger.info("Sent Windows claim toast: ok=%s", ok)
                        else:
                            summary["already_owned_titles"].append(game["title"])
                    else:
                        summary["failed_titles"].append(game["title"])
                        entry["last_error"] = result.get("detail")
                        if (
                            cfg.get("notify_on_error", True)
                            and (webhook_url or win_notify)
                            and should_send_throttled_alert(entry.get("last_error_alert_at"), cooldown_hours=24)
                        ):
                            msg = (
                                f"รับเกม **{game['title']}** ไม่สำเร็จ ({result.get('detail')})"
                                if lang == "th"
                                else f"Could not auto-claim **{game['title']}** ({result.get('detail')})."
                            )
                            if webhook_url:
                                send_warning_alert(
                                    "claim_failed",
                                    msg,
                                    webhook_url,
                                    lang=lang,
                                    screenshot_path=result.get("screenshot"),
                                    url=game.get("url"),
                                    mention=discord_mention,
                                )
                            if win_notify:
                                toast_title = (
                                    "กดรับเกมไม่สำเร็จ"
                                    if lang == "th"
                                    else "Auto-Claim Needs Attention"
                                )
                                toast_msg = (
                                    f"รับเกม {game['title']} ไม่สำเร็จ ({result.get('detail')})"
                                    if lang == "th"
                                    else f"Could not auto-claim {game['title']} ({result.get('detail')})."
                                )
                                desktop_notify(toast_title, toast_msg)
                            entry["last_error_alert_at"] = datetime.now(timezone.utc).isoformat()
                        save_cache(cache, CACHE_FILE)
            finally:
                try:
                    await cdp.send("Browser.close", timeout=5)
                except Exception:
                    pass
    finally:
        if proc is not None:
            try:
                proc.wait(timeout=3)
            except Exception:
                try:
                    proc.terminate()
                    proc.wait(timeout=3)
                except Exception:
                    pass
        cleanup_profile_browser(PROFILE_DIR)
        try:
            if temp_ss_dir and os.path.isdir(temp_ss_dir):
                shutil.rmtree(temp_ss_dir, ignore_errors=True)
            if cfg.get("capture_screenshots", True) and cfg.get("save_screenshots_locally", True):
                prune_screenshots(SCREENSHOT_DIR, max_keep=int(cfg.get("max_screenshots", 30)))
        finally:
            release_browser_lock(lock_token)

    return 0


def run_logout_interactive(cfg, logger, assume_yes=False):
    lang = cfg.get("language", "en")
    t = STRINGS.get(lang, STRINGS["en"])
    if not assume_yes:
        if not _ask_yes_no(f"{C.YELLOW}{t['logout_confirm']}{C.RESET}", default=False):
            cprint(t["logout_cancelled"], C.DIM)
            return 0

    ok = clear_login_profile(PROFILE_DIR)
    if ok:
        cprint(t["logout_ok"], C.GREEN + C.BOLD)
    else:
        cprint(t["logout_partial"], C.YELLOW)

    if ok and not assume_yes and sys.stdin and sys.stdin.isatty():
        if _ask_yes_no(t["logout_relogin"], default=True):
            browser_path = find_browser(cfg.get("browser_path", "")) or _select_browser_interactive(cfg, t)
            if not browser_path:
                cprint(t["browser_missing"], C.RED + C.BOLD)
                return 1
            if cfg.get("browser_path") != browser_path and os.path.exists(CONFIG_FILE):
                cfg["browser_path"] = browser_path
                save_config(cfg)
            cprint(t["login_prompt"], C.YELLOW)
            logged_in, account_name = asyncio.run(
                wait_for_login(browser_path, PROFILE_DIR, lang=lang, timeout=300, logger=logger)
            )
            if logged_in:
                set_auth_verified(True, account_name)
                if account_name:
                    cprint(t["login_ok_user"].format(user=account_name), C.GREEN + C.BOLD)
                else:
                    cprint(t["login_ok"], C.GREEN + C.BOLD)
            else:
                cprint(t["login_fail"], C.YELLOW)
    return 0 if ok else 1


def run_reset_interactive(cfg, assume_yes=False):
    lang = cfg.get("language", "en")
    t = STRINGS.get(lang, STRINGS["en"])
    cprint(t["reset_warning"].format(profile=PROFILE_DIR, task=TASK_NAME), C.RED + C.BOLD)
    if not assume_yes:
        if not _ask_yes_no(f"\n{C.YELLOW}{t['reset_confirm']}{C.RESET}", default=False):
            cprint(t["reset_cancelled"], C.DIM)
            return False

    reset_all_data(app_dir=DATA_DIR, profile_dir=PROFILE_DIR, remove_task=True, lang=lang)
    cprint(t["reset_done"], C.GREEN + C.BOLD)
    return True


def _win_messagebox(text, title, flags=0):
    if os.name != "nt":
        return 0
    try:
        user32 = ctypes.WinDLL("user32", use_last_error=True)
        return int(user32.MessageBoxW(None, str(text), str(title), int(flags)))
    except Exception:
        return 0


def run_logout_gui(cfg, logger, assume_yes=False):
    tray_app.hide_console_window()
    lang = cfg.get("language", "en")
    is_th = lang == "th"
    title = "เปลี่ยนบัญชี / ออกจากระบบ" if is_th else "Switch Account / Logout"
    MB_OK = 0x00000000
    MB_YESNO = 0x00000004
    MB_ICONQUESTION = 0x00000020
    MB_ICONINFORMATION = 0x00000040
    MB_ICONWARNING = 0x00000030
    IDYES = 6

    if not assume_yes:
        prompt = (
            "ต้องการล้างเซสชันล็อกอิน Epic Games ปัจจุบัน (เพื่อเปลี่ยนบัญชี) หรือไม่?"
            if is_th
            else "Clear saved Epic Games login session to switch accounts?"
        )
        if _win_messagebox(prompt, title, MB_YESNO | MB_ICONQUESTION) != IDYES:
            return 0

    ok = clear_login_profile(PROFILE_DIR)
    if not ok:
        msg = (
            "ไม่สามารถลบไฟล์โปรไฟล์ได้ทั้งหมด กรุณาปิดหน้าต่างเบราว์เซอร์ที่เปิดอยู่แล้วลองใหม่"
            if is_th
            else "Could not remove all profile files. Close open browser windows and try again."
        )
        _win_messagebox(msg, title, MB_OK | MB_ICONWARNING)
        return 1

    if not assume_yes:
        relogin_prompt = (
            "ล้างเซสชันเรียบร้อยแล้ว!\n\nต้องการเปิดเบราว์เซอร์เพื่อเข้าสู่ระบบบัญชี Epic Games ใหม่ตอนนี้เลยหรือไม่?"
            if is_th
            else "Login session cleared!\n\nSign in to a new Epic Games account right now?"
        )
        if _win_messagebox(relogin_prompt, title, MB_YESNO | MB_ICONQUESTION) == IDYES:
            browser_path = find_browser(cfg.get("browser_path", ""))
            if not browser_path:
                err_msg = (
                    "ไม่พบเบราว์เซอร์ที่รองรับ (Edge / Chrome / Brave) ในเครื่อง"
                    if is_th
                    else "No supported Chromium browser (Edge / Chrome / Brave) found."
                )
                _win_messagebox(err_msg, title, MB_OK | MB_ICONWARNING)
                return 1
            logged_in, account_name = asyncio.run(
                wait_for_login(browser_path, PROFILE_DIR, lang=lang, timeout=300, logger=logger)
            )
            if logged_in:
                set_auth_verified(True, account_name)
                done_msg = (
                    f"เข้าสู่ระบบสำเร็จ! ({account_name})" if (is_th and account_name)
                    else ("เข้าสู่ระบบ Epic Games สำเร็จแล้ว!" if is_th
                          else (f"Signed in as: {account_name}" if account_name else "Login verified! Session saved."))
                )
                _win_messagebox(done_msg, title, MB_OK | MB_ICONINFORMATION)
            else:
                fail_msg = (
                    "ยังไม่ได้เข้าสู่ระบบ (ปิดหน้าต่างก่อนหรือหมดเวลา)"
                    if is_th
                    else "Login was not completed before timeout or window close."
                )
                _win_messagebox(fail_msg, title, MB_OK | MB_ICONWARNING)
    return 0


def run_reset_gui(cfg, assume_yes=False):
    tray_app.hide_console_window()
    lang = cfg.get("language", "en")
    is_th = lang == "th"
    title = "รีเซ็ตทั้งหมดและถอนการติดตั้ง" if is_th else "Reset All & Uninstall"
    MB_OK = 0x00000000
    MB_YESNO = 0x00000004
    MB_ICONWARNING = 0x00000030
    MB_ICONINFORMATION = 0x00000040
    IDYES = 6

    if not assume_yes:
        prompt = (
            "ยืนยันลบข้อมูลทั้งหมดอย่างถาวรหรือไม่?\n\n"
            "• config.json, epic_history.json, screenshots/, logs\n"
            "• โปรไฟล์ล็อกอินเบราว์เซอร์แยก\n"
            "• งานตั้งเวลา Windows Task Scheduler\n"
            "• ทางลัดใน Windows Start Menu"
            if is_th
            else "Permanently delete ALL local data and uninstall?\n\n"
            "• config.json, epic_history.json, screenshots/, logs\n"
            "• Isolated browser login profile\n"
            "• Windows Task Scheduler job\n"
            "• Windows Start Menu shortcuts"
        )
        if _win_messagebox(prompt, title, MB_YESNO | MB_ICONWARNING) != IDYES:
            return False

    reset_all_data(app_dir=DATA_DIR, profile_dir=PROFILE_DIR, remove_task=True, remove_shortcuts=True, lang=lang)
    done_msg = (
        "รีเซ็ตข้อมูลทั้งหมดและถอนการติดตั้งเรียบร้อยแล้ว"
        if is_th
        else "Factory reset complete. All local data, login profile, schedule, and Start Menu shortcuts have been removed."
    )
    _win_messagebox(done_msg, title, MB_OK | MB_ICONINFORMATION)
    return True


def run_main_menu(logger):
    while True:
        cfg = load_config(CONFIG_FILE)
        cache = load_cache(CACHE_FILE)
        lang = cfg.get("language", "en")
        t = STRINGS.get(lang, STRINGS["en"])
        is_notify_only = cfg.get("mode") == "notify_only"
        opt1 = t["menu_opt_1_notify"] if is_notify_only else t["menu_opt_1_claim"]

        claimed_count = sum(
            1 for k, v in cache.items() if k != "_meta" and isinstance(v, dict) and v.get("claimed")
        )
        signed_in = has_saved_login_profile(PROFILE_DIR)
        sched_summary = format_schedule_summary(cfg.get("schedule"), lang=lang)
        if lang == "th":
            mode_val = "แจ้งเตือนเท่านั้น" if is_notify_only else "รับเกมอัตโนมัติ"
            acct_val = "ไม่ต้องล็อกอิน" if is_notify_only else ("เข้าสู่ระบบแล้ว" if signed_in else "ยังไม่เข้าสู่ระบบ")
            pills = [
                ("โหมด", mode_val, cli_ui.CYAN),
                ("บัญชี", acct_val, cli_ui.GREEN if signed_in else (cli_ui.MUTED if is_notify_only else cli_ui.AMBER)),
                ("รับแล้ว", str(claimed_count), cli_ui.GREEN if claimed_count else cli_ui.MUTED),
                ("ตั้งเวลา", sched_summary, cli_ui.WHITE),
            ]
            actions_title = "การทำงาน"
            manage_title = "จัดการระบบ"
            pause_prompt = f"\n{cli_ui.MUTED}กดปุ่มใดก็ได้เพื่อกลับไปที่เมนูหลัก...{cli_ui.RESET}"
        else:
            mode_val = "Notify-Only" if is_notify_only else "Auto-Claim"
            acct_val = "Zero-Login" if is_notify_only else ("Signed in" if signed_in else "Not signed in")
            pills = [
                ("Mode", mode_val, cli_ui.CYAN),
                ("Account", acct_val, cli_ui.GREEN if signed_in else (cli_ui.MUTED if is_notify_only else cli_ui.AMBER)),
                ("Claimed", str(claimed_count), cli_ui.GREEN if claimed_count else cli_ui.MUTED),
                ("Schedule", sched_summary, cli_ui.WHITE),
            ]
            actions_title = "Actions"
            manage_title = "Manage"
            pause_prompt = f"\n{cli_ui.MUTED}Press any key to return to menu...{cli_ui.RESET}"

        cli_ui.clear_screen()
        cli_ui.draw_header(t["menu_title"], status_pills=pills)
        cli_ui.draw_card(
            actions_title,
            [
                cli_ui.draw_option("1", opt1, recommended=True),
                cli_ui.draw_option("2", t["menu_opt_2"]),
                cli_ui.draw_option("3", t["menu_opt_3"]),
                cli_ui.draw_option("4", t["menu_opt_4"]),
                cli_ui.draw_option("5", t["menu_opt_5"]),
            ],
            border_color=cli_ui.ACCENT,
        )
        cli_ui.draw_card(
            manage_title,
            [
                cli_ui.draw_option("6", t["menu_opt_6"]),
                cli_ui.draw_option("7", t["menu_opt_7"]),
                cli_ui.draw_option("8", t["menu_opt_8"], danger=True),
                cli_ui.draw_option("0", t["menu_opt_0"]),
            ],
            border_color=cli_ui.MUTED,
        )

        try:
            choice = read_single_key(
                f"\n{C.BOLD}{t['menu_prompt']}{C.RESET}",
                tuple(str(i) for i in range(9)),
                default="1",
            )
        except (EOFError, KeyboardInterrupt):
            print()
            return 0

        if choice == "1":
            asyncio.run(run_claim_cycle(cfg, logger, notify_only=is_notify_only))
            _wait_any_key(pause_prompt)
        elif choice == "2":
            print_history(cfg)
            _wait_any_key(pause_prompt)
        elif choice == "3":
            os.makedirs(SCREENSHOT_DIR, exist_ok=True)
            if hasattr(os, "startfile"):
                os.startfile(SCREENSHOT_DIR)
            cli_ui.print_badge("ok", t["menu_open_ss"].format(path=SCREENSHOT_DIR))
        elif choice == "4":
            print_status()
            _wait_any_key(pause_prompt)
        elif choice == "5":
            run_test_notifications(cfg, lang=lang)
            _wait_any_key(pause_prompt)
        elif choice == "6":
            run_setup_wizard(logger)
        elif choice == "7":
            run_logout_interactive(cfg, logger, assume_yes=False)
        elif choice == "8":
            if run_reset_interactive(cfg, assume_yes=False):
                return 0
        elif choice == "0":
            return 0
        else:
            cli_ui.print_badge("warn", t["menu_invalid"])


def _launch_tray_detached():
    if getattr(sys, "frozen", False):
        cmd = [sys.executable, "--tray"]
    else:
        pythonw = os.path.join(os.path.dirname(sys.executable), "pythonw.exe")
        exe = pythonw if os.path.isfile(pythonw) else sys.executable
        cmd = [exe, os.path.abspath(__file__), "--tray"]
    flags = getattr(subprocess, "DETACHED_PROCESS", 0) | getattr(subprocess, "CREATE_NO_WINDOW", 0)
    subprocess.Popen(cmd, creationflags=flags, cwd=APP_DIR)


def _pause_before_exit(lang="en"):
    if sys.stdin is None:
        return
    try:
        prompt = (
            "\nกด Enter เพื่อปิดหน้าต่าง..."
            if lang == "th"
            else "\nPress Enter to close..."
        )
        input(prompt)
    except (EOFError, KeyboardInterrupt):
        pass


def parse_args(argv=None):
    parser = argparse.ArgumentParser(description="Epic Games Store Free Games Auto-Claimer")
    parser.add_argument("--setup", action="store_true", help="Run interactive setup wizard (login + notifications + schedule)")
    parser.add_argument("--settings", action="store_true", help="Open Dark-Mode Settings GUI")
    parser.add_argument("--tab", choices=["dashboard", "history", "settings", "about"], default=None, help="Initial GUI tab to open")
    parser.add_argument("--tray", action="store_true", help="Run in Windows System Tray (background icon + scheduler)")
    parser.add_argument("--menu", action="store_true", help="Open interactive console Main Menu")
    parser.add_argument("--pause", action="store_true", help="Wait for Enter before closing after command finishes")
    parser.add_argument("--gui", action="store_true", help="Use native Windows dialogs without a console window (for --logout / --reset)")
    parser.add_argument("--claim", action="store_true", help="Run unattended check & auto-claim")
    parser.add_argument("--notify-only", action="store_true", help="Check & notify new freebies without opening browser")
    parser.add_argument("--schedule", action="store_true", help="Register Windows Task Scheduler job")
    parser.add_argument("--unschedule", action="store_true", help="Remove Windows Task Scheduler job")
    parser.add_argument("--status", action="store_true", help="Show current configuration and claim summary")
    parser.add_argument("--history", action="store_true", help="Show history of claimed and detected free games")
    parser.add_argument("--test-notify", action="store_true", help="Send test Windows Toast and/or Discord notification")
    parser.add_argument("--logout", action="store_true", help="Clear saved Epic Games login profile (switch account)")
    parser.add_argument("--reset", action="store_true", help="Delete all local data, login profile, and scheduled task")
    parser.add_argument("--yes", "-y", action="store_true", help="Skip confirmation prompt for --logout or --reset")
    return parser.parse_args(argv)


def main(argv=None):
    args = parse_args(argv)
    logger = setup_logging()

    if not is_gui_build():
        cli_ui.set_console_title("Epic Games Auto-Claimer")

    if args.tray:
        return tray_app.run_tray_app(logger)

    has_cli_action_flag = any(
        (
            args.claim,
            args.notify_only,
            args.status,
            args.schedule,
            args.unschedule,
            args.logout,
            args.reset,
            args.test_notify,
            args.history,
            args.menu,
        )
    )

    if is_gui_build() and not has_cli_action_flag:
        import settings_gui

        config_exists = os.path.exists(CONFIG_FILE)
        if not config_exists or args.setup or args.settings:
            first_run = not config_exists
            settings_gui.open_settings_gui(first_run=first_run)
            if first_run and os.path.exists(CONFIG_FILE) and not tray_app.is_tray_already_running():
                try:
                    _launch_tray_detached()
                except Exception as exc:
                    logger.error("Failed to launch System Tray after first-run setup: %s", exc)
            return 0
        if tray_app.is_tray_already_running():
            settings_gui.open_settings_gui()
            return 0
        return tray_app.run_tray_app(logger)

    if args.settings:
        tray_app.hide_console_window()
        import settings_gui

        settings_gui.open_settings_gui(first_run=not os.path.exists(CONFIG_FILE), initial_tab=args.tab)
        return 0

    cfg = load_config(CONFIG_FILE)
    lang = cfg.get("language", "en")

    if args.status:
        print_status()
        if args.pause:
            _pause_before_exit(lang)
        return 0

    if args.history:
        if args.gui or is_gui_build():
            tray_app.hide_console_window()
            import settings_gui

            settings_gui.open_history_window()
            return 0
        print_history(cfg)
        if args.pause:
            _pause_before_exit(lang)
        return 0

    if args.test_notify:
        res = run_test_notifications(cfg, lang=lang)
        if args.pause:
            _pause_before_exit(lang)
        return 0 if all(v is not False for v in res.values()) else 1

    if args.logout:
        if args.gui:
            return run_logout_gui(cfg, logger, assume_yes=args.yes)
        rc = run_logout_interactive(cfg, logger, assume_yes=args.yes)
        if args.pause:
            _pause_before_exit(lang)
        return rc

    if args.reset:
        if args.gui:
            run_reset_gui(cfg, assume_yes=args.yes)
            return 0
        run_reset_interactive(cfg, assume_yes=args.yes)
        if args.pause:
            _pause_before_exit(lang)
        return 0

    if args.menu:
        return run_main_menu(logger)

    if args.schedule:
        sched = dict(cfg.get("schedule") or DEFAULT_SCHEDULE)
        ok = install_schedule(lang=lang, notify_only=(cfg.get("mode") == "notify_only"), schedule=sched)
        if ok:
            sched["enabled"] = True
            cfg["schedule"] = sched
            if os.path.exists(CONFIG_FILE):
                save_config(cfg)
        return 0 if ok else 1
    if args.unschedule:
        ok = remove_schedule(lang=lang)
        if ok and os.path.exists(CONFIG_FILE):
            cfg["schedule"]["enabled"] = False
            save_config(cfg)
        return 0 if ok else 1

    has_action_flag = any(
        (
            args.setup,
            args.settings,
            args.tray,
            args.menu,
            args.claim,
            args.notify_only,
            args.schedule,
            args.unschedule,
            args.status,
            args.history,
            args.test_notify,
            args.logout,
            args.reset,
        )
    )
    if not has_action_flag and os.path.exists(CONFIG_FILE):
        return tray_app.run_tray_app(logger)

    launched_tray = False
    if args.setup or (not args.claim and not args.notify_only and not os.path.exists(CONFIG_FILE)):
        cfg = run_setup_wizard(logger)
        lang = cfg.get("language", "en")
        t = STRINGS[lang]
        exit_code = 0
        if _ask_yes_no(t["ask_run_now"], default=True):
            exit_code = asyncio.run(
                run_claim_cycle(cfg, logger, notify_only=(cfg.get("mode") == "notify_only"))
            )
        if os.name == "nt" and _ask_yes_no(t["ask_start_tray"], default=True):
            try:
                _launch_tray_detached()
                cprint(t["tray_launched"], C.GREEN + C.BOLD)
                launched_tray = True
            except Exception as exc:
                logger.error("Failed to launch System Tray: %s", exc)
    else:
        use_notify_only = args.notify_only or (not args.claim and cfg.get("mode") == "notify_only")
        exit_code = asyncio.run(run_claim_cycle(cfg, logger, notify_only=use_notify_only))

    if (
        args.pause
        or (getattr(sys, "frozen", False) and not is_gui_build() and not args.claim and not args.notify_only)
    ) and not launched_tray:
        _pause_before_exit(cfg.get("language", "en"))
    return exit_code


if __name__ == "__main__":
    sys.exit(main())
