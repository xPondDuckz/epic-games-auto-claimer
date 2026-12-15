# Security & Transparency Policy / นโยบายความปลอดภัยและความโปร่งใส

## Why This Tool Is Auditable & Safe

People are rightly cautious about browser extensions and closed-source `.exe` files that interact with game accounts. This project is designed so **you never have to trust the author blindly**:

1. **100% Plain, Readable Python (5 short files, zero extra dependencies)**
   - No obfuscation, no minified bundles, no remote code loading, no auto-updaters.
   - Only 2 third-party packages: `requests` and `websockets` (the Windows System Tray app in `tray_app.py` uses only Python's standard-library `ctypes` Win32 API).
2. **Isolated Browser Profile (Never Touches Your Main Browser)**
   - Unlike browser extensions that run inside your main Chrome/Edge profile (alongside banking, email, Steam, and saved passwords), Auto-Claim mode launches a **separate empty profile** at `%USERPROFILE%\.epic_auto_claim_profile`.
   - Your password is never requested, read, or stored — you sign in directly on Epic Games' official login page.
3. **Zero-Login Mode (`--notify-only`)**
   - Prefer not to sign in at all? Choose **Notify-Only** during `--setup`. It only queries Epic's public catalog API and sends you a Discord link to claim manually — zero browser, zero login.
4. **Complete Network Allowlist**
   This codebase contacts **only** these domains:
   - `store-site-backend-static.ak.epicgames.com` — public free-games JSON feed
   - `store.epicgames.com` — opened inside your own local Edge/Chrome/Brave browser (Auto-Claim mode only)
   - `discord.com/api/webhooks/...` — **only** if you explicitly enter your own Discord Webhook URL
   - `api.github.com/repos/xPondDuckz/epic-games-auto-claimer/releases/latest` — **opt-in read-only check**, contacted **only** when you manually click **Check for Updates** on the About tab (never contacted on startup or in the background)
   - `127.0.0.1` (localhost) — local Chrome DevTools Protocol connection to your browser
   - **Windows Desktop Notifications (Toast)** — uses local PowerShell WinRT (`Windows.UI.Notifications.ToastNotificationManager`) strictly on your machine, with **zero extra network calls** and zero third-party packages.
   - Zero analytics, zero telemetry, zero third-party servers.
5. **Reproducible `.exe` Builds via GitHub Actions**
   - If you use a prebuilt `.exe` from GitHub Releases, it is compiled directly from this repository's source by GitHub Actions (`.github/workflows/ci.yml`) and published with `SHA256SUMS.txt`.
   - For maximum peace of mind, run directly from Python source (`python epic_claimer.py`).

## Audit the Entire Codebase in 30 Seconds

Run this PowerShell command in the repository root to list every URL and external import in the project:

```powershell
Select-String -Path *.py -Pattern 'https?://|^import |^from '
```

Verify a downloaded `.exe` against `SHA256SUMS.txt`:

```powershell
Get-FileHash .\EpicAutoClaim.exe -Algorithm SHA256
```

## Uninstall / Remove Login Even If `.exe` Was Deleted

Because your Epic Games session is stored strictly in `%USERPROFILE%\.epic_auto_claim_profile` and the startup job is a standard Windows Task Scheduler entry (`EpicGamesAutoClaimer`), you can wipe everything completely in PowerShell even after deleting `EpicAutoClaim.exe`:

```powershell
Remove-Item -Recurse -Force "$env:USERPROFILE\.epic_auto_claim_profile"
schtasks /Delete /TN EpicGamesAutoClaimer /F
```

---

## 🇹🇭 สรุปความปลอดภัยสำหรับผู้ใช้ไทย

- **ไม่เก็บรหัสผ่านและไม่ยุ่งกับเบราว์เซอร์หลัก**: โหมดรับเกมอัตโนมัติแยกโปรไฟล์ไว้ที่ `%USERPROFILE%\.epic_auto_claim_profile` ต่างหาก จึงมองไม่เห็นรหัสผ่าน คุกกี้ธนาคาร หรือบัญชีอื่นในเบราว์เซอร์ที่คุณใช้งานประจำ
- **ไม่อยากล็อกอินเลยก็ใช้ได้**: ในหน้า `--setup` เลือกโหมด `[2] แจ้งเตือนอย่างเดียว` ระบบจะเช็คเกมฟรีจาก API สาธารณะของ Epic แล้วส่งลิงก์เข้า Discord ให้คุณไปกดรับเอง
- **ไม่มีสปายแวร์ / ไม่มีขุดคริปโต / ไม่ส่งข้อมูลกลับเซิร์ฟเวอร์อื่น**: โค้ด Python ทั้งหมดมีแค่ 5 ไฟล์สั้นๆ อ่านเองหรือโยนให้ AI ตรวจทั้งโฟลเดอร์ได้ใน 2 นาที (แม้แต่ไอคอน System Tray ใน `tray_app.py` ก็เขียนด้วย Python stdlib `ctypes` ล้วนๆ ไม่ลงไลบรารีเพิ่ม) ส่วนการเช็คอัปเดต (`api.github.com`) จะเชื่อมต่อเฉพาะเมื่อคุณกดปุ่ม **ตรวจสอบอัปเดต** เองในหน้า "เกี่ยวกับ" เท่านั้น (ไม่เช็คอัตโนมัติตอนเปิดโปรแกรม)
- **การแจ้งเตือนบนหน้าจอ Windows (Toast)**: ใช้คำสั่ง PowerShell WinRT (`ToastNotificationManager`) บนเครื่องของคุณเท่านั้น ไม่มีการเชื่อมต่อเน็ตเพิ่มและไม่ใช้ไลบรารีภายนอก
- **ไฟล์ `.exe` สร้างจาก GitHub Actions โดยตรง**: ตรวจสอบค่า `SHA256` เทียบกับไฟล์ `SHA256SUMS.txt` ได้ หรือรันจากโค้ด Python ตรงๆ ได้เลย
- **ถอนการติดตั้ง / ลบล็อกอินได้ทันทีแม้ลบไฟล์ `.exe` ไปแล้ว**: เปิด PowerShell แล้วรัน 2 คำสั่งนี้เพื่อลบโปรไฟล์ล็อกอินและงานตั้งเวลาออกทั้งหมด:
  ```powershell
  Remove-Item -Recurse -Force "$env:USERPROFILE\.epic_auto_claim_profile"
  schtasks /Delete /TN EpicGamesAutoClaimer /F
  ```
- **Terms of Service / กฎการใช้งานของ Epic Games**: โหมด **Safe Mode (แจ้งเตือน + คลิกเปิดหน้ากดรับเกม)** ใช้เฉพาะ API สาธารณะและให้ผู้ใช้กดรับเองบนเว็บทางการ จึง **ถูกกฎ 100% และไม่มีความเสี่ยงโดนแบน** ส่วนโหมด `Auto-Claim` เป็นตัวเลือกเสริมที่อาจขัดต่อเงื่อนไขการใช้งาน (ToS) ของ Epic Games กรุณาใช้โดยรับความเสี่ยงเอง
