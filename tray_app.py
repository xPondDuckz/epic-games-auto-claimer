import asyncio
import ctypes
from ctypes import wintypes
from datetime import datetime
import os
import struct
import subprocess
import sys
import threading
import time

MUTEX_NAME = "Local\\EpicGamesAutoClaimerTray"
ERROR_ALREADY_EXISTS = 183

# Win32 window & tray constants
WM_DESTROY = 0x0002
WM_CLOSE = 0x0010
WM_COMMAND = 0x0111
WM_USER = 0x0400
WM_TRAYICON = WM_USER + 20
WM_LBUTTONUP = 0x0202
WM_LBUTTONDBLCLK = 0x0203
WM_RBUTTONUP = 0x0205

NIM_ADD = 0x00000000
NIM_MODIFY = 0x00000001
NIM_DELETE = 0x00000002

NIF_MESSAGE = 0x00000001
NIF_ICON = 0x00000002
NIF_TIP = 0x00000004
NIF_INFO = 0x00000010

NIIF_NONE = 0x00000000
NIIF_INFO = 0x00000001
NIIF_WARNING = 0x00000002
NIIF_ERROR = 0x00000003

MF_STRING = 0x00000000
MF_SEPARATOR = 0x00000800
TPM_LEFTALIGN = 0x0000
TPM_BOTTOMALIGN = 0x0020
TPM_RIGHTBUTTON = 0x0002

SW_HIDE = 0
IDI_APPLICATION = 32512
IMAGE_ICON = 1
LR_LOADFROMFILE = 0x0010
LR_DEFAULTSIZE = 0x0040
MB_OK = 0x00000000
MB_YESNO = 0x00000004
MB_ICONQUESTION = 0x00000020
MB_ICONWARNING = 0x00000030
MB_ICONINFORMATION = 0x00000040
IDYES = 6

# Menu command IDs
ID_CHECK_NOW = 1001
ID_HISTORY = 1002
ID_SCREENSHOTS = 1003
ID_TEST_NOTIFY = 1004
ID_SETUP = 1005
ID_LOGOUT = 1006
ID_RESET = 1007
ID_EXIT = 1008
ID_OPEN_STORE = 1009
ID_OPEN_DASHBOARD = 1010

LRESULT = ctypes.c_ssize_t
HCURSOR = wintypes.HANDLE
HICON = wintypes.HANDLE
HBRUSH = wintypes.HANDLE
HMENU = wintypes.HANDLE
HINSTANCE = wintypes.HANDLE

WNDPROC = ctypes.WINFUNCTYPE(LRESULT, wintypes.HWND, wintypes.UINT, wintypes.WPARAM, wintypes.LPARAM)


class GUID(ctypes.Structure):
    _fields_ = [
        ("Data1", wintypes.DWORD),
        ("Data2", wintypes.WORD),
        ("Data3", wintypes.WORD),
        ("Data4", ctypes.c_ubyte * 8),
    ]


class WNDCLASSEXW(ctypes.Structure):
    _fields_ = [
        ("cbSize", wintypes.UINT),
        ("style", wintypes.UINT),
        ("lpfnWndProc", WNDPROC),
        ("cbClsExtra", ctypes.c_int),
        ("cbWndExtra", ctypes.c_int),
        ("hInstance", HINSTANCE),
        ("hIcon", HICON),
        ("hCursor", HCURSOR),
        ("hbrBackground", HBRUSH),
        ("lpszMenuName", wintypes.LPCWSTR),
        ("lpszClassName", wintypes.LPCWSTR),
        ("hIconSm", HICON),
    ]


class NOTIFYICONDATAW(ctypes.Structure):
    _fields_ = [
        ("cbSize", wintypes.DWORD),
        ("hWnd", wintypes.HWND),
        ("uID", wintypes.UINT),
        ("uFlags", wintypes.UINT),
        ("uCallbackMessage", wintypes.UINT),
        ("hIcon", HICON),
        ("szTip", wintypes.WCHAR * 128),
        ("dwState", wintypes.DWORD),
        ("dwStateMask", wintypes.DWORD),
        ("szInfo", wintypes.WCHAR * 256),
        ("uVersion", wintypes.UINT),
        ("szInfoTitle", wintypes.WCHAR * 64),
        ("dwInfoFlags", wintypes.DWORD),
        ("guidItem", GUID),
        ("hBalloonIcon", HICON),
    ]


TRAY_STRINGS = {
    "en": {
        "tooltip": "Epic Games Auto-Claimer",
        "menu_open_dashboard": "Open Dashboard",
        "menu_check_claim": "Check & Claim Now",
        "menu_check_notify": "Check Free Games Now",
        "menu_open_store": "Open Epic Free Games",
        "menu_history": "View Claimed History",
        "menu_screenshots": "Open Screenshots Folder",
        "menu_test_notify": "Test Notification",
        "menu_setup": "Settings",
        "menu_logout": "Switch Account / Logout",
        "menu_reset": "Reset All & Uninstall",
        "menu_exit": "Exit",
        "started_title": "Epic Games Auto-Claimer",
        "started_body": "Running in System Tray. Right-click the icon for options.",
        "already_running_title": "Epic Games Auto-Claimer",
        "already_running_body": "Already running in the System Tray.",
        "checking_title": "Checking Free Games",
        "checking_body": "Checking Epic Games Store for free games...",
        "busy_title": "Check In Progress",
        "busy_body": "A free-game check is already running.",
        "all_owned_title": "Epic Games Auto-Claimer",
        "all_owned_body": "All active free games are already in your library!",
        "no_active_body": "No active free games found right now.",
        "claimed_title": "Claimed Free Games!",
        "claimed_body": "Added to library: {titles}",
        "failed_title": "Auto-Claim Needs Attention",
        "failed_body": "Could not auto-claim: {titles}",
        "auth_title": "Epic Games Session Expired",
        "auth_body": "Right-click the tray icon -> Settings to sign in again.",
        "error_title": "Check Failed",
        "error_body": "Could not reach Epic Games Store ({detail}).",
        "new_freebies_title": "Free on Epic Games",
        "new_freebies_body": "Free now: {titles}",
        "test_title": "Epic Games Auto-Claimer — Test",
        "test_body": "Tray notifications are working!",
        "test_discord_ok": "Tray & Discord notifications delivered!",
        "test_discord_fail": "Tray OK, but Discord failed ({detail}).",
        "toast_disabled_title": "Windows Notifications Turned Off",
        "toast_disabled_body": (
            "Windows Notifications are currently turned OFF in Windows Settings, "
            "so desktop notifications won't appear.\n\n"
            "Enable them in Windows Settings -> System -> Notifications."
        ),
        "logout_confirm_title": "Switch Account / Logout",
        "logout_confirm_body": "Clear saved Epic Games login session to switch accounts?",
        "logout_relogin_body": "Login session cleared!\n\nOpen browser to sign in to a new Epic Games account now?",
        "logout_done_title": "Epic Games Account Switched",
        "logout_done_body": "Signed in successfully{user}!",
        "logout_cleared_body": "Login session cleared.",
        "logout_fail_body": "Login was not completed.",
        "logout_no_browser": "No supported Chromium browser (Edge / Chrome / Brave) found.",
        "reset_confirm_title": "Reset All & Uninstall",
        "reset_confirm_body": (
            "Permanently delete ALL local data and uninstall?\n\n"
            "• config.json, epic_history.json, screenshots/, logs\n"
            "• Isolated browser login profile\n"
            "• Windows Task Scheduler job & Start Menu shortcuts"
        ),
        "reset_done_body": "Factory reset complete. All local data, login profile, schedule, and Start Menu shortcuts have been removed.",
        "update_avail_title": "Update Available ({ver})",
        "update_avail_body": "A new version of Epic Games Auto-Claimer is ready. Click the tray icon to update in 1 click.",
    },
    "th": {
        "tooltip": "Epic Games Auto-Claimer (รับเกมฟรีอัตโนมัติ)",
        "menu_open_dashboard": "เปิดแดชบอร์ด",
        "menu_check_claim": "ตรวจสอบและกดรับเกมตอนนี้",
        "menu_check_notify": "ตรวจสอบเกมฟรีตอนนี้",
        "menu_open_store": "เปิดหน้าเกมฟรี Epic",
        "menu_history": "ดูประวัติการรับเกมฟรี",
        "menu_screenshots": "เปิดโฟลเดอร์ภาพหน้าจอ (Screenshots)",
        "menu_test_notify": "ทดสอบการแจ้งเตือน",
        "menu_setup": "ตั้งค่า",
        "menu_logout": "เปลี่ยนบัญชี / ออกจากระบบ",
        "menu_reset": "รีเซ็ตทั้งหมดและถอนการติดตั้ง",
        "menu_exit": "ออกจากโปรแกรม",
        "started_title": "Epic Games Auto-Claimer",
        "started_body": "ทำงานอยู่ใน System Tray แล้ว คลิกขวาที่ไอคอนเพื่อดูเมนู",
        "already_running_title": "Epic Games Auto-Claimer",
        "already_running_body": "โปรแกรมกำลังทำงานอยู่ใน System Tray แล้ว",
        "checking_title": "กำลังตรวจสอบเกมฟรี",
        "checking_body": "กำลังเช็กเกมฟรีบน Epic Games Store...",
        "busy_title": "กำลังตรวจสอบอยู่",
        "busy_body": "ระบบกำลังตรวจสอบเกมฟรีอยู่แล้ว กรุณารอสักครู่",
        "all_owned_title": "Epic Games Auto-Claimer",
        "all_owned_body": "เกมฟรีที่แจกอยู่ตอนนี้ทั้งหมดอยู่ในคลังของคุณแล้ว!",
        "no_active_body": "ยังไม่พบเกมฟรีที่เปิดแจกในขณะนี้",
        "claimed_title": "กดรับเกมฟรีสำเร็จ!",
        "claimed_body": "เพิ่มเข้าคลังแล้ว: {titles}",
        "failed_title": "กดรับเกมไม่สำเร็จ",
        "failed_body": "ไม่สามารถรับอัตโนมัติได้: {titles}",
        "auth_title": "เซสชัน Epic Games หมดอายุ",
        "auth_body": "คลิกขวาที่ไอคอน -> ตั้งค่าใหม่ เพื่อเข้าสู่ระบบอีกครั้ง",
        "error_title": "ตรวจสอบไม่สำเร็จ",
        "error_body": "ไม่สามารถเชื่อมต่อ Epic Games Store ({detail})",
        "new_freebies_title": "เกมฟรีใหม่บน Epic Games",
        "new_freebies_body": "แจกฟรีตอนนี้: {titles}",
        "test_title": "Epic Games Auto-Claimer — ทดสอบแจ้งเตือน",
        "test_body": "การแจ้งเตือนจาก System Tray ใช้งานได้ปกติแล้ว!",
        "test_discord_ok": "แจ้งเตือน Tray และ Discord ส่งสำเร็จแล้ว!",
        "test_discord_fail": "แจ้งเตือน Tray สำเร็จ แต่ Discord ไม่สำเร็จ ({detail})",
        "toast_disabled_title": "การแจ้งเตือนของ Windows ถูกปิดอยู่",
        "toast_disabled_body": (
            "การแจ้งเตือนของ Windows ถูกปิดอยู่ใน Windows Settings "
            "ทำให้การแจ้งเตือนไม่สามารถแสดงบนหน้าจอได้\n\n"
            "กรุณาเปิดที่ Windows Settings -> System -> Notifications"
        ),
        "logout_confirm_title": "เปลี่ยนบัญชี / ออกจากระบบ",
        "logout_confirm_body": "ต้องการล้างเซสชันล็อกอิน Epic Games ปัจจุบัน (เพื่อเปลี่ยนบัญชี) หรือไม่?",
        "logout_relogin_body": "ล้างเซสชันเรียบร้อยแล้ว!\n\nต้องการเปิดเบราว์เซอร์เพื่อเข้าสู่ระบบบัญชีใหม่ตอนนี้เลยหรือไม่?",
        "logout_done_title": "เปลี่ยนบัญชี Epic Games สำเร็จ",
        "logout_done_body": "เข้าสู่ระบบเรียบร้อยแล้ว{user}!",
        "logout_cleared_body": "ล้างเซสชันล็อกอินเรียบร้อยแล้ว",
        "logout_fail_body": "ยังไม่ได้เข้าสู่ระบบ",
        "logout_no_browser": "ไม่พบเบราว์เซอร์ที่รองรับ (Edge / Chrome / Brave) ในเครื่อง",
        "reset_confirm_title": "รีเซ็ตทั้งหมดและถอนการติดตั้ง",
        "reset_confirm_body": (
            "ยืนยันลบข้อมูลทั้งหมดอย่างถาวรหรือไม่?\n\n"
            "• config.json, epic_history.json, screenshots/, logs\n"
            "• โปรไฟล์ล็อกอินเบราว์เซอร์แยก\n"
            "• งานตั้งเวลา Task Scheduler และทางลัด Start Menu"
        ),
        "reset_done_body": "รีเซ็ตข้อมูลทั้งหมดและถอนการติดตั้งเรียบร้อยแล้ว",
        "update_avail_title": "มีอัปเดตเวอร์ชันใหม่ ({ver})",
        "update_avail_body": "Epic Games Auto-Claimer เวอร์ชันใหม่พร้อมแล้ว คลิกที่ไอคอน Tray เพื่อกดอัปเดตใน 1 คลิก",
    },
}

_WIN32_READY = False
_kernel32 = None
_user32 = None
_shell32 = None


def _setup_win32_prototypes():
    global _WIN32_READY, _kernel32, _user32, _shell32
    if _WIN32_READY or os.name != "nt":
        return
    _kernel32 = ctypes.WinDLL("kernel32", use_last_error=True)
    _user32 = ctypes.WinDLL("user32", use_last_error=True)
    _shell32 = ctypes.WinDLL("shell32", use_last_error=True)

    _kernel32.GetModuleHandleW.argtypes = [wintypes.LPCWSTR]
    _kernel32.GetModuleHandleW.restype = HINSTANCE

    _kernel32.CreateMutexW.argtypes = [ctypes.c_void_p, wintypes.BOOL, wintypes.LPCWSTR]
    _kernel32.CreateMutexW.restype = wintypes.HANDLE

    _kernel32.OpenMutexW.argtypes = [wintypes.DWORD, wintypes.BOOL, wintypes.LPCWSTR]
    _kernel32.OpenMutexW.restype = wintypes.HANDLE

    _kernel32.CloseHandle.argtypes = [wintypes.HANDLE]
    _kernel32.CloseHandle.restype = wintypes.BOOL

    _kernel32.GetConsoleWindow.argtypes = []
    _kernel32.GetConsoleWindow.restype = wintypes.HWND

    _user32.ShowWindow.argtypes = [wintypes.HWND, ctypes.c_int]
    _user32.ShowWindow.restype = wintypes.BOOL

    _user32.RegisterClassExW.argtypes = [ctypes.POINTER(WNDCLASSEXW)]
    _user32.RegisterClassExW.restype = wintypes.ATOM

    _user32.UnregisterClassW.argtypes = [wintypes.LPCWSTR, HINSTANCE]
    _user32.UnregisterClassW.restype = wintypes.BOOL

    _user32.CreateWindowExW.argtypes = [
        wintypes.DWORD,
        wintypes.LPCWSTR,
        wintypes.LPCWSTR,
        wintypes.DWORD,
        ctypes.c_int,
        ctypes.c_int,
        ctypes.c_int,
        ctypes.c_int,
        wintypes.HWND,
        HMENU,
        HINSTANCE,
        ctypes.c_void_p,
    ]
    _user32.CreateWindowExW.restype = wintypes.HWND

    _user32.DestroyWindow.argtypes = [wintypes.HWND]
    _user32.DestroyWindow.restype = wintypes.BOOL

    _user32.DefWindowProcW.argtypes = [wintypes.HWND, wintypes.UINT, wintypes.WPARAM, wintypes.LPARAM]
    _user32.DefWindowProcW.restype = LRESULT

    _user32.GetMessageW.argtypes = [ctypes.POINTER(wintypes.MSG), wintypes.HWND, wintypes.UINT, wintypes.UINT]
    _user32.GetMessageW.restype = wintypes.BOOL

    _user32.TranslateMessage.argtypes = [ctypes.POINTER(wintypes.MSG)]
    _user32.TranslateMessage.restype = wintypes.BOOL

    _user32.DispatchMessageW.argtypes = [ctypes.POINTER(wintypes.MSG)]
    _user32.DispatchMessageW.restype = LRESULT

    _user32.PostMessageW.argtypes = [wintypes.HWND, wintypes.UINT, wintypes.WPARAM, wintypes.LPARAM]
    _user32.PostMessageW.restype = wintypes.BOOL

    _user32.PostQuitMessage.argtypes = [ctypes.c_int]
    _user32.PostQuitMessage.restype = None

    _user32.CreatePopupMenu.argtypes = []
    _user32.CreatePopupMenu.restype = HMENU

    _user32.AppendMenuW.argtypes = [HMENU, wintypes.UINT, ctypes.c_size_t, wintypes.LPCWSTR]
    _user32.AppendMenuW.restype = wintypes.BOOL

    _user32.SetMenuDefaultItem.argtypes = [HMENU, wintypes.UINT, wintypes.UINT]
    _user32.SetMenuDefaultItem.restype = wintypes.BOOL

    _user32.TrackPopupMenu.argtypes = [
        HMENU,
        wintypes.UINT,
        ctypes.c_int,
        ctypes.c_int,
        ctypes.c_int,
        wintypes.HWND,
        ctypes.c_void_p,
    ]
    _user32.TrackPopupMenu.restype = wintypes.BOOL

    _user32.DestroyMenu.argtypes = [HMENU]
    _user32.DestroyMenu.restype = wintypes.BOOL

    _user32.SetForegroundWindow.argtypes = [wintypes.HWND]
    _user32.SetForegroundWindow.restype = wintypes.BOOL

    _user32.GetCursorPos.argtypes = [ctypes.POINTER(wintypes.POINT)]
    _user32.GetCursorPos.restype = wintypes.BOOL

    _user32.LoadIconW.argtypes = [HINSTANCE, wintypes.LPCWSTR]
    _user32.LoadIconW.restype = HICON

    _user32.LoadImageW.argtypes = [
        HINSTANCE,
        wintypes.LPCWSTR,
        wintypes.UINT,
        ctypes.c_int,
        ctypes.c_int,
        wintypes.UINT,
    ]
    _user32.LoadImageW.restype = HICON

    _user32.CreateIconFromResourceEx.argtypes = [
        ctypes.c_void_p,
        wintypes.DWORD,
        wintypes.BOOL,
        wintypes.DWORD,
        ctypes.c_int,
        ctypes.c_int,
        wintypes.UINT,
    ]
    _user32.CreateIconFromResourceEx.restype = HICON

    _user32.DestroyIcon.argtypes = [HICON]
    _user32.DestroyIcon.restype = wintypes.BOOL

    _user32.MessageBoxW.argtypes = [wintypes.HWND, wintypes.LPCWSTR, wintypes.LPCWSTR, wintypes.UINT]
    _user32.MessageBoxW.restype = ctypes.c_int

    _shell32.Shell_NotifyIconW.argtypes = [wintypes.DWORD, ctypes.POINTER(NOTIFYICONDATAW)]
    _shell32.Shell_NotifyIconW.restype = wintypes.BOOL

    _WIN32_READY = True


def _build_blue_icon_dib():
    """Build a 16x16 32-bit BGRA icon DIB (Epic blue badge with white 'E')."""
    w, h = 16, 16
    # BITMAPINFOHEADER: height is 2*h for icon (XOR + AND masks)
    header = struct.pack(
        "<IiiHHIIiiII",
        40,      # biSize
        w,       # biWidth
        h * 2,   # biHeight (XOR + AND)
        1,       # biPlanes
        32,      # biBitCount
        0,       # biCompression (BI_RGB)
        w * h * 4,
        0,
        0,
        0,
        0,
    )
    # 16x16 glyph bitmap (top-to-bottom); DIB pixels are stored bottom-to-top
    rows = [
        "................",
        ".##############.",
        ".##############.",
        ".###WWWWWWWW###.",
        ".###WWWWWWWW###.",
        ".###WW#########.",
        ".###WW#########.",
        ".###WWWWWWW####.",
        ".###WWWWWWW####.",
        ".###WW#########.",
        ".###WW#########.",
        ".###WWWWWWWW###.",
        ".###WWWWWWWW###.",
        ".##############.",
        ".##############.",
        "................",
    ]
    blue = bytes((0xF2, 0x78, 0x00, 0xFF))   # BGRA for #0078F2
    white = bytes((0xFF, 0xFF, 0xFF, 0xFF))
    clear = bytes((0x00, 0x00, 0x00, 0x00))

    xor_pixels = bytearray()
    for row in reversed(rows):
        for ch in row:
            if ch == "W":
                xor_pixels += white
            elif ch == "#":
                xor_pixels += blue
            else:
                xor_pixels += clear

    # 1-bit AND mask: 16 rows * 4 bytes (DWORD-aligned stride per row)
    and_mask = bytearray()
    for row in reversed(rows):
        bits = 0
        for idx, ch in enumerate(row):
            if ch == ".":
                bits |= 1 << (15 - idx)
        and_mask += struct.pack(">H", bits) + b"\x00\x00"

    return header + bytes(xor_pixels) + bytes(and_mask)


def create_tray_icon():
    """Load assets/app_icon.ico via LoadImageW, falling back to DIB and IDI_APPLICATION."""
    _setup_win32_prototypes()
    try:
        import epic_claimer

        icon_path = epic_claimer.get_app_icon_path()
        if icon_path:
            hicon = _user32.LoadImageW(
                None,
                icon_path,
                IMAGE_ICON,
                0,
                0,
                LR_LOADFROMFILE | LR_DEFAULTSIZE,
            )
            if hicon:
                return hicon, True
    except Exception:
        pass
    try:
        dib = _build_blue_icon_dib()
        buf = ctypes.create_string_buffer(dib, len(dib))
        hicon = _user32.CreateIconFromResourceEx(
            ctypes.byref(buf),
            len(dib),
            True,
            0x00030000,
            16,
            16,
            0,
        )
        if hicon:
            return hicon, True
    except Exception:
        pass
    fallback = _user32.LoadIconW(None, ctypes.cast(IDI_APPLICATION, wintypes.LPCWSTR))
    return fallback, False


def hide_console_window():
    """Hide the attached console window if present."""
    if os.name != "nt":
        return False
    _setup_win32_prototypes()
    hwnd = _kernel32.GetConsoleWindow()
    if hwnd:
        _user32.ShowWindow(hwnd, SW_HIDE)
        return True
    return False


def is_schedule_due(schedule, now_local, last_run_date=None, last_run_ts=None):
    """Return True if a background scheduled check should run now."""
    import epic_claimer

    s = epic_claimer._normalize_schedule(schedule)
    if not s["enabled"]:
        return False

    mode = s["mode"]
    if mode == "daily":
        parts = s["time"].split(":")
        target_h, target_m = int(parts[0]), int(parts[1])
        if last_run_date == now_local.date():
            return False
        return (now_local.hour, now_local.minute) >= (target_h, target_m)

    if mode == "interval":
        if last_run_ts is None:
            return True
        elapsed = now_local.timestamp() - float(last_run_ts)
        return elapsed >= s["interval_hours"] * 3600

    return False


class EpicTrayApp:
    def __init__(self, logger=None):
        import epic_claimer

        self.logger = logger or epic_claimer.setup_logging()
        self.hwnd = None
        self.hicon = None
        self._owns_icon = False
        self._mutex = None
        self._nid_lock = threading.Lock()
        self._claim_lock = threading.Lock()
        self._stop_event = threading.Event()
        self._wndproc_ref = None
        self._class_name = "EpicGamesAutoClaimerTrayWnd"
        self._hinstance = None
        self._last_open_ts = 0.0

    def _get_lang_and_strings(self):
        import epic_claimer

        cfg = epic_claimer.load_config(epic_claimer.CONFIG_FILE)
        lang = cfg.get("language", "en")
        return cfg, lang, TRAY_STRINGS.get(lang, TRAY_STRINGS["en"])

    def show_tray_notification(self, title, message, flags=NIIF_INFO):
        if os.name != "nt" or not self.hwnd:
            return False
        _setup_win32_prototypes()
        with self._nid_lock:
            nid = NOTIFYICONDATAW()
            nid.cbSize = ctypes.sizeof(NOTIFYICONDATAW)
            nid.hWnd = self.hwnd
            nid.uID = 1
            nid.uFlags = NIF_INFO
            nid.szInfoTitle = str(title or "")[:63]
            nid.szInfo = str(message or "")[:255]
            nid.dwInfoFlags = flags
            return bool(_shell32.Shell_NotifyIconW(NIM_MODIFY, ctypes.byref(nid)))

    def _spawn_console_action(self, extra_args):
        import epic_claimer

        if getattr(sys, "frozen", False):
            cmd = [sys.executable, *extra_args]
        else:
            cmd = [sys.executable, os.path.abspath(epic_claimer.__file__), *extra_args]
        creationflags = getattr(subprocess, "CREATE_NEW_CONSOLE", 0)
        try:
            subprocess.Popen(cmd, creationflags=creationflags, cwd=epic_claimer.APP_DIR)
        except Exception as exc:
            self.logger.error("Failed to launch console action %s: %s", extra_args, exc)

    def _spawn_gui_action(self, extra_args):
        import epic_claimer

        if getattr(sys, "frozen", False):
            cmd = [sys.executable, *extra_args]
        else:
            pythonw = os.path.join(os.path.dirname(sys.executable), "pythonw.exe")
            exe = pythonw if os.path.isfile(pythonw) else sys.executable
            cmd = [exe, os.path.abspath(epic_claimer.__file__), *extra_args]
        creationflags = getattr(subprocess, "CREATE_NO_WINDOW", 0)
        try:
            subprocess.Popen(cmd, creationflags=creationflags, cwd=epic_claimer.APP_DIR)
        except Exception as exc:
            self.logger.error("Failed to launch GUI action %s: %s", extra_args, exc)

    def _run_logout_worker(self):
        import epic_claimer

        cfg, lang, ts = self._get_lang_and_strings()
        if _user32 is None:
            return
        res = _user32.MessageBoxW(
            None,
            ts["logout_confirm_body"],
            ts["logout_confirm_title"],
            MB_YESNO | MB_ICONQUESTION,
        )
        if res != IDYES:
            return

        if not epic_claimer.clear_login_profile(epic_claimer.PROFILE_DIR):
            self.show_tray_notification(ts["busy_title"], ts["busy_body"], NIIF_WARNING)
            return
        relogin = _user32.MessageBoxW(
            None,
            ts["logout_relogin_body"],
            ts["logout_confirm_title"],
            MB_YESNO | MB_ICONQUESTION,
        )
        if relogin != IDYES:
            self.show_tray_notification(ts["logout_confirm_title"], ts["logout_cleared_body"], NIIF_INFO)
            return

        browser_path = epic_claimer.find_browser(cfg.get("browser_path", ""))
        if not browser_path:
            self.show_tray_notification(ts["logout_confirm_title"], ts["logout_no_browser"], NIIF_WARNING)
            return

        from browser_cdp import acquire_browser_lock, release_browser_lock

        lock_token = acquire_browser_lock(timeout=0)
        if lock_token is None:
            self.show_tray_notification(ts["busy_title"], ts["busy_body"], NIIF_WARNING)
            return

        try:
            logged_in, account_name = asyncio.run(
                epic_claimer.wait_for_login(
                    browser_path,
                    epic_claimer.PROFILE_DIR,
                    lang=lang,
                    timeout=300,
                    logger=self.logger,
                )
            )
            if logged_in:
                epic_claimer.set_auth_verified(True, account_name)
                suffix = f" ({account_name})" if account_name else ""
                self.show_tray_notification(
                    ts["logout_done_title"],
                    ts["logout_done_body"].format(user=suffix),
                    NIIF_INFO,
                )
            else:
                self.show_tray_notification(ts["logout_confirm_title"], ts["logout_fail_body"], NIIF_WARNING)
        except Exception as exc:
            self.logger.error("Tray logout relogin error: %s", exc)
            self.show_tray_notification(ts["logout_confirm_title"], ts["logout_fail_body"], NIIF_WARNING)
        finally:
            release_browser_lock(lock_token)

    def _run_reset_worker(self):
        import epic_claimer

        _, lang, ts = self._get_lang_and_strings()
        if _user32 is None:
            return
        res = _user32.MessageBoxW(
            None,
            ts["reset_confirm_body"],
            ts["reset_confirm_title"],
            MB_YESNO | MB_ICONWARNING,
        )
        if res != IDYES:
            return

        epic_claimer.reset_all_data(
            app_dir=epic_claimer.APP_DIR,
            profile_dir=epic_claimer.PROFILE_DIR,
            remove_task=True,
            remove_shortcuts=True,
            lang=lang,
        )
        _user32.MessageBoxW(
            None,
            ts["reset_done_body"],
            ts["reset_confirm_title"],
            MB_OK | MB_ICONINFORMATION,
        )
        if self.hwnd:
            _user32.PostMessageW(self.hwnd, WM_CLOSE, 0, 0)

    def _run_claim_worker(self, manual=False):
        import epic_claimer

        cfg, lang, ts = self._get_lang_and_strings()
        if not self._claim_lock.acquire(blocking=False):
            if manual:
                self.show_tray_notification(ts["busy_title"], ts["busy_body"], NIIF_INFO)
            return

        try:
            if manual:
                self.show_tray_notification(ts["checking_title"], ts["checking_body"], NIIF_INFO)

            is_notify_only = cfg.get("mode") == "notify_only"
            summary = {}
            rc = asyncio.run(
                epic_claimer.run_claim_cycle(
                    cfg,
                    self.logger,
                    notify_only=is_notify_only,
                    summary_out=summary,
                    notify_fn=self.show_tray_notification,
                )
            )

            if summary.get("busy") or rc == 3:
                if manual:
                    self.show_tray_notification(ts["busy_title"], ts["busy_body"], NIIF_INFO)
                else:
                    self.logger.info("Scheduled check skipped: browser profile is busy.")
                return

            if not manual:
                return

            if summary.get("auth_expired") or rc == 2:
                self.show_tray_notification(ts["auth_title"], ts["auth_body"], NIIF_WARNING)
            elif summary.get("error") or rc == 1:
                detail = summary.get("error") or "unknown error"
                self.show_tray_notification(
                    ts["error_title"],
                    ts["error_body"].format(detail=detail),
                    NIIF_ERROR,
                )
            elif summary.get("claimed_titles"):
                titles = ", ".join(summary["claimed_titles"])
                self.show_tray_notification(
                    ts["claimed_title"],
                    ts["claimed_body"].format(titles=titles),
                    NIIF_INFO,
                )
            elif summary.get("failed_titles"):
                titles = ", ".join(summary["failed_titles"])
                self.show_tray_notification(
                    ts["failed_title"],
                    ts["failed_body"].format(titles=titles),
                    NIIF_WARNING,
                )
            elif is_notify_only and summary.get("new_titles"):
                titles = ", ".join(summary["new_titles"])
                self.show_tray_notification(
                    ts["new_freebies_title"],
                    ts["new_freebies_body"].format(titles=titles),
                    NIIF_INFO,
                )
            elif summary.get("active_count", 0) == 0:
                self.show_tray_notification(ts["all_owned_title"], ts["no_active_body"], NIIF_INFO)
            else:
                self.show_tray_notification(ts["all_owned_title"], ts["all_owned_body"], NIIF_INFO)
        except Exception as exc:
            self.logger.error("Tray claim worker error: %s", exc)
            if manual:
                self.show_tray_notification(
                    ts["error_title"],
                    ts["error_body"].format(detail=exc),
                    NIIF_ERROR,
                )
        finally:
            self._claim_lock.release()

    def _run_test_notify_worker(self):
        import notifier

        cfg, lang, ts = self._get_lang_and_strings()
        toast_enabled = notifier.is_windows_toast_enabled()
        if not toast_enabled:
            if _user32 is not None:
                _user32.MessageBoxW(
                    None,
                    ts["toast_disabled_body"],
                    ts["toast_disabled_title"],
                    MB_OK | MB_ICONWARNING,
                )
        else:
            self.show_tray_notification(ts["test_title"], ts["test_body"], NIIF_INFO)
        webhook_url = (cfg.get("discord_webhook_url") or "").strip()
        if notifier.validate_webhook_url(webhook_url):
            ok, detail = notifier.send_test_notification(webhook_url, lang=lang)
            if toast_enabled:
                if ok:
                    self.show_tray_notification(ts["test_title"], ts["test_discord_ok"], NIIF_INFO)
                else:
                    self.show_tray_notification(
                        ts["test_title"],
                        ts["test_discord_fail"].format(detail=detail),
                        NIIF_WARNING,
                    )

    def _check_update_if_due(self, cfg):
        import epic_claimer
        import settings_gui

        if not cfg.get("auto_check_updates", True):
            return
        now_ts = time.time()
        cache = epic_claimer.load_cache(epic_claimer.CACHE_FILE)
        meta = cache.setdefault("_meta", {})
        last_chk = float(meta.get("last_update_check_ts") or 0)
        if now_ts - last_chk < 86400:
            return
        res = settings_gui.check_latest_release(current_version=settings_gui.APP_VERSION, timeout=8)
        meta["last_update_check_ts"] = now_ts
        if res.get("ok") and res.get("has_update"):
            latest = str(res.get("latest") or "").strip()
            if latest and meta.get("last_notified_version") != latest:
                meta["last_notified_version"] = latest
                lang = "th" if cfg.get("language") == "th" else "en"
                ts = TRAY_STRINGS.get(lang, TRAY_STRINGS["en"])
                self.show_tray_notification(
                    ts["update_avail_title"].format(ver=latest),
                    ts["update_avail_body"],
                    NIIF_INFO,
                )
        epic_claimer.save_cache(cache, epic_claimer.CACHE_FILE)

    def _scheduler_loop(self):
        import epic_claimer

        # Wait briefly on startup before running logon check
        if self._stop_event.wait(5):
            return

        last_run_date = None
        last_run_ts = None

        try:
            cfg = epic_claimer.load_config(epic_claimer.CONFIG_FILE)
            epic_claimer.repair_schedule_if_needed(cfg)
            sched = epic_claimer._normalize_schedule(cfg.get("schedule"))
            if sched["on_logon"]:
                now = datetime.now()
                last_run_date = now.date()
                last_run_ts = now.timestamp()
                self._run_claim_worker(manual=False)
            self._check_update_if_due(cfg)
        except Exception as exc:
            self.logger.error("Initial tray check failed: %s", exc)

        while not self._stop_event.wait(60):
            try:
                cfg = epic_claimer.load_config(epic_claimer.CONFIG_FILE)
                now = datetime.now()
                if is_schedule_due(cfg.get("schedule"), now, last_run_date=last_run_date, last_run_ts=last_run_ts):
                    last_run_date = now.date()
                    last_run_ts = now.timestamp()
                    self._run_claim_worker(manual=False)
                self._check_update_if_due(cfg)
            except Exception as exc:
                self.logger.error("Scheduled tray check failed: %s", exc)

    def _show_context_menu(self):
        cfg, _, ts = self._get_lang_and_strings()
        is_notify_only = cfg.get("mode") == "notify_only"
        check_label = ts["menu_check_notify"] if is_notify_only else ts["menu_check_claim"]

        hmenu = _user32.CreatePopupMenu()
        if not hmenu:
            return
        try:
            _user32.AppendMenuW(hmenu, MF_STRING, ID_OPEN_DASHBOARD, ts["menu_open_dashboard"])
            _user32.SetMenuDefaultItem(hmenu, ID_OPEN_DASHBOARD, 0)
            _user32.AppendMenuW(hmenu, MF_STRING, ID_CHECK_NOW, check_label)
            _user32.AppendMenuW(hmenu, MF_SEPARATOR, 0, None)
            _user32.AppendMenuW(hmenu, MF_STRING, ID_OPEN_STORE, ts["menu_open_store"])
            _user32.AppendMenuW(hmenu, MF_STRING, ID_SETUP, ts["menu_setup"])
            _user32.AppendMenuW(hmenu, MF_SEPARATOR, 0, None)
            _user32.AppendMenuW(hmenu, MF_STRING, ID_EXIT, ts["menu_exit"])

            pt = wintypes.POINT()
            _user32.GetCursorPos(ctypes.byref(pt))
            _user32.SetForegroundWindow(self.hwnd)
            _user32.TrackPopupMenu(
                hmenu,
                TPM_LEFTALIGN | TPM_BOTTOMALIGN | TPM_RIGHTBUTTON,
                pt.x,
                pt.y,
                0,
                self.hwnd,
                None,
            )
            _user32.PostMessageW(self.hwnd, 0, 0, 0)
        finally:
            _user32.DestroyMenu(hmenu)

    def _handle_command(self, cmd_id):
        import epic_claimer

        if cmd_id == ID_OPEN_DASHBOARD:
            self._spawn_gui_action(["--settings"])
        elif cmd_id == ID_CHECK_NOW:
            threading.Thread(target=self._run_claim_worker, kwargs={"manual": True}, daemon=True).start()
        elif cmd_id == ID_OPEN_STORE:
            import webbrowser
            webbrowser.open("https://store.epicgames.com/free-games")
        elif cmd_id == ID_HISTORY:
            self._spawn_gui_action(["--history", "--gui"])
        elif cmd_id == ID_SCREENSHOTS:
            os.makedirs(epic_claimer.SCREENSHOT_DIR, exist_ok=True)
            if hasattr(os, "startfile"):
                os.startfile(epic_claimer.SCREENSHOT_DIR)
        elif cmd_id == ID_TEST_NOTIFY:
            threading.Thread(target=self._run_test_notify_worker, daemon=True).start()
        elif cmd_id == ID_SETUP:
            self._spawn_gui_action(["--settings", "--tab", "settings"])
        elif cmd_id == ID_LOGOUT:
            threading.Thread(target=self._run_logout_worker, daemon=True).start()
        elif cmd_id == ID_RESET:
            threading.Thread(target=self._run_reset_worker, daemon=True).start()
        elif cmd_id == ID_EXIT:
            self.shutdown()

    def _wndproc(self, hwnd, msg, wparam, lparam):
        if msg == WM_TRAYICON:
            event = lparam & 0xFFFF
            if event == WM_RBUTTONUP:
                self._show_context_menu()
                return 0
            if event in (WM_LBUTTONUP, WM_LBUTTONDBLCLK):
                now_mono = time.monotonic()
                if now_mono - self._last_open_ts >= 0.6:
                    self._last_open_ts = now_mono
                    self._handle_command(ID_OPEN_DASHBOARD)
                return 0
        elif msg == WM_COMMAND:
            cmd_id = wparam & 0xFFFF
            self._handle_command(cmd_id)
            return 0
        elif msg == WM_CLOSE:
            self.shutdown()
            return 0
        elif msg == WM_DESTROY:
            _user32.PostQuitMessage(0)
            return 0
        return _user32.DefWindowProcW(hwnd, msg, wparam, lparam)

    def _remove_tray_icon(self):
        if not self.hwnd:
            return
        with self._nid_lock:
            nid = NOTIFYICONDATAW()
            nid.cbSize = ctypes.sizeof(NOTIFYICONDATAW)
            nid.hWnd = self.hwnd
            nid.uID = 1
            _shell32.Shell_NotifyIconW(NIM_DELETE, ctypes.byref(nid))

    def shutdown(self):
        self._stop_event.set()
        self._remove_tray_icon()
        if self.hwnd:
            hwnd = self.hwnd
            self.hwnd = None
            _user32.DestroyWindow(hwnd)

    def run(self):
        if os.name != "nt":
            self.logger.error("System Tray mode is only supported on Windows.")
            return 1

        _setup_win32_prototypes()
        _, _, ts = self._get_lang_and_strings()

        # Single-instance Mutex
        self._mutex = _kernel32.CreateMutexW(None, False, MUTEX_NAME)
        last_err = ctypes.get_last_error()
        if last_err == ERROR_ALREADY_EXISTS:
            if self._mutex:
                _kernel32.CloseHandle(self._mutex)
                self._mutex = None
            self.logger.info("Epic Games Auto-Claimer tray is already running.")
            try:
                import notifier
                notifier.send_windows_toast(ts["already_running_title"], ts["already_running_body"])
            except Exception:
                pass
            return 0

        hide_console_window()

        self._hinstance = _kernel32.GetModuleHandleW(None)
        self._wndproc_ref = WNDPROC(self._wndproc)

        wc = WNDCLASSEXW()
        wc.cbSize = ctypes.sizeof(WNDCLASSEXW)
        wc.lpfnWndProc = self._wndproc_ref
        wc.hInstance = self._hinstance
        wc.lpszClassName = self._class_name

        atom = _user32.RegisterClassExW(ctypes.byref(wc))
        if not atom:
            err = ctypes.get_last_error()
            if err != 1410:  # ERROR_CLASS_ALREADY_EXISTS
                self.logger.error("RegisterClassExW failed (error=%d).", err)
                _kernel32.CloseHandle(self._mutex)
                self._mutex = None
                return 1

        try:
            self.hwnd = _user32.CreateWindowExW(
                0,
                self._class_name,
                "EpicGamesAutoClaimerTray",
                0,
                0,
                0,
                0,
                0,
                None,
                None,
                self._hinstance,
                None,
            )
            if not self.hwnd:
                self.logger.error("CreateWindowExW failed (error=%d).", ctypes.get_last_error())
                return 1

            self.hicon, self._owns_icon = create_tray_icon()

            with self._nid_lock:
                nid = NOTIFYICONDATAW()
                nid.cbSize = ctypes.sizeof(NOTIFYICONDATAW)
                nid.hWnd = self.hwnd
                nid.uID = 1
                nid.uFlags = NIF_MESSAGE | NIF_ICON | NIF_TIP
                nid.uCallbackMessage = WM_TRAYICON
                nid.hIcon = self.hicon
                nid.szTip = ts["tooltip"][:127]
                if not _shell32.Shell_NotifyIconW(NIM_ADD, ctypes.byref(nid)):
                    self.logger.error("Shell_NotifyIconW(NIM_ADD) failed.")
                    return 1

            self.show_tray_notification(ts["started_title"], ts["started_body"], NIIF_INFO)

            sched_thread = threading.Thread(target=self._scheduler_loop, daemon=True)
            sched_thread.start()

            msg = wintypes.MSG()
            while True:
                res = _user32.GetMessageW(ctypes.byref(msg), None, 0, 0)
                if res <= 0:
                    break
                _user32.TranslateMessage(ctypes.byref(msg))
                _user32.DispatchMessageW(ctypes.byref(msg))
            return 0
        finally:
            self._stop_event.set()
            self._remove_tray_icon()
            if self.hwnd:
                _user32.DestroyWindow(self.hwnd)
                self.hwnd = None
            if self._owns_icon and self.hicon:
                _user32.DestroyIcon(self.hicon)
                self.hicon = None
            try:
                _user32.UnregisterClassW(self._class_name, self._hinstance)
            except Exception:
                pass
            if self._mutex:
                _kernel32.CloseHandle(self._mutex)
                self._mutex = None


def is_tray_already_running():
    """Return True if another instance of the System Tray app already holds the mutex."""
    if os.name != "nt":
        return False
    _setup_win32_prototypes()
    handle = _kernel32.OpenMutexW(0x00100000, False, MUTEX_NAME)  # SYNCHRONIZE
    if handle:
        _kernel32.CloseHandle(handle)
        return True
    return False


def run_tray_app(logger=None):
    app = EpicTrayApp(logger=logger)
    return app.run()
