<div align="center">

<img src="assets/app_icon.ico" alt="Epic Games Auto-Claimer Logo" width="88" height="88" />

# Epic Games Auto-Claimer

**Never miss a weekly 100% free game on the Epic Games Store — automatically, safely, and 100% locally on Windows.**  
*Open Source • Zero Password Storage • Isolated Browser Profile • Dark-Mode WebView2 GUI & System Tray*

[![Latest Release](https://img.shields.io/github/v/release/xPondDuckz/epic-games-auto-claimer?style=for-the-badge&logo=github&color=0078F2)](https://github.com/xPondDuckz/epic-games-auto-claimer/releases/latest)
[![License: MIT](https://img.shields.io/badge/License-MIT-10B981?style=for-the-badge)](LICENSE)
[![Platform](https://img.shields.io/badge/Windows-10%20%2F%2011-0078D6?style=for-the-badge&logo=windows)](https://github.com/xPondDuckz/epic-games-auto-claimer/releases/latest)
[![CI Tests](https://github.com/xPondDuckz/epic-games-auto-claimer/actions/workflows/ci.yml/badge.svg)](https://github.com/xPondDuckz/epic-games-auto-claimer/actions/workflows/ci.yml)
[![Zero Passwords](https://img.shields.io/badge/Passwords-Never%20Stored-2ECC71?style=for-the-badge)](#-security-privacy--virustotal)
[![Made in Thailand](https://img.shields.io/badge/Made%20in-Thailand%20%F0%9F%87%B9%F0%9F%87%AD-EF3340?style=for-the-badge)](https://github.com/xPondDuckz)

<sub>Crafted by a Thai developer 🇹🇭 (<a href="https://github.com/xPondDuckz">xPondDuckz</a>) — built for gamers who want free games without risking their accounts.</sub>

[📖 Story](#-why-i-built-this) · [⭐ Why Use This](#-why-use-epic-games-auto-claimer) · [📸 Preview](#-preview) · [⬇️ Download & Install](#%EF%B8%8F-download--installation) · [📘 How to Use](#-how-to-use) · [🔒 Security](#-security-privacy--virustotal) · [❓ FAQ](#-faq--troubleshooting) · [🇹🇭 คู่มือภาษาไทย](#-คู่มือภาษาไทย)

</div>

---

## 📸 Preview

<table>
  <tr>
    <td align="center" width="50%">
      <img src="docs/preview-welcome.png" alt="First-Run Welcome & Browser Picker" width="100%" /><br/>
      <sub><b>First-Run Onboarding</b> — Pick Edge, Chrome, or Brave (or choose Zero-Login Notify-Only mode)</sub>
    </td>
    <td align="center" width="50%">
      <img src="docs/preview-dashboard.png" alt="Dark-Mode Dashboard with Live Free Games" width="100%" /><br/>
      <sub><b>Live Dashboard</b> — Real-time Epic free game cover cards, KPIs, EN / ไทย toggle &amp; System Tray</sub>
    </td>
  </tr>
</table>

---

## 💡 Why I Built This

Every Thursday, the Epic Games Store gives away free PC games — sometimes major AAA titles — for just 7 days. It's painfully easy to forget and miss them.

While auto-claimers exist, most gamers hesitate to touch them because closed-source tools are notorious for **password stealers, spyware, crypto miners, and Discord token grabbers** (the classic *"MrBeast Bitcoin giveaway"* account hijack).

**Epic Games Auto-Claimer** was built in Thailand 🇹🇭 to solve that exact problem:
- **100% Open Source (MIT)** — every single line of Python and HTML is readable and auditable in 30 seconds.
- **100% Local** — runs directly on your own PC using your own browser; no remote server ever touches your account.
- **Zero Password Storage** — you log in directly on Epic Games' official website inside an isolated browser profile.

> **⚠️ Terms of Service Notice**:
> - **Safe Mode (`Notify & Open Claim Page` — Recommended)**: Uses only Epic's public free-games API and sends clickable Windows Toast / Discord notifications that redirect straight to the official Epic Store page so you can click **GET** manually — **100% ToS-safe, zero login, zero ban risk**.
> - **Optional `Auto-Claim` Mode**: Automating store checkout via browser automation may violate Epic Games' Terms of Service. Use `Auto-Claim` at your own risk.

---

## ⭐ Why Use Epic Games Auto-Claimer?

- **Set It Once, Never Miss a Free Game**: Runs quietly in your Windows System Tray and checks automatically on Windows startup, daily at your chosen time, or every N hours.
- **Privacy-First by Design**: Uses a separate, empty browser profile (`%USERPROFILE%\.epic_auto_claim_profile`). It **never** reads your main Chrome/Edge cookies, saved passwords, or banking sessions.
- **Zero-Login Option (`Notify-Only`)**: Don't want to sign in at all? Choose **Notify-Only** mode to get instant Windows Toast or Discord alerts with direct store links to claim manually.
- **Modern Dark-Mode Desktop UI**: Native Windows WebView2 app (`EN | ไทย` live language switch), live free-game cover cards, claim history search, built-in update checker, and one-click bug/feature feedback.
- **Smart Claim Engine**: Automatically handles age gates, `/bundles/` URLs, Free-to-Play direct-add modals, cross-origin checkout iframes, and verifies `IN LIBRARY` before marking a game as claimed.
- **Dual Notifications**: Native **Windows Desktop Toasts** (zero extra setup) + optional **Discord Webhook** rich embeds with proof screenshots.

---

## ⬇️ Download & Installation

### Choose Your Version

| Version | Best For | Details |
| :--- | :--- | :--- |
| **`EpicAutoClaim-GUI-Portable.zip`** *(⭐ Recommended)* | Everyday Windows 10/11 users | Extract the ZIP and run `EpicAutoClaim-GUI.exe`. Unpacked `--onedir` layout launches **~2× faster** and minimizes antivirus false positives. |
| **`EpicAutoClaim-GUI.exe`** *(Single-File)* | Single-file convenience | Portable single-file executable with the same Dark-Mode GUI & System Tray (zero black CMD windows). |
| **`EpicAutoClaim-CLI.exe`** | Power users & scripting | Modern **24-bit TrueColor CMD** menu with single-keypress controls and full CLI flags (`--claim`, `--status`, `--history`, `--reset`). |
| **Python Source (`python epic_claimer.py`)** | Maximum transparency | Run directly from plain, readable `.py` source files — zero compiled `.exe`, only 3 dependencies (`requests`, `websockets`, `pywebview`). |

### Option A: Windows App (No Python Required)
1. Go to the [**Latest Release**](https://github.com/xPondDuckz/epic-games-auto-claimer/releases/latest) page.
2. Download **`EpicAutoClaim-GUI-Portable.zip`** (recommended) or **`EpicAutoClaim-GUI.exe`**.
3. If you downloaded the ZIP, right-click it -> **Extract All...** into a permanent folder (e.g. `C:\Tools\EpicAutoClaim`).
4. Double-click **`EpicAutoClaim-GUI.exe`**.
   > **Windows SmartScreen Note**: Because this is a free open-source app without a paid EV code-signing certificate, Windows may show *"Windows protected your PC"*. Click **More info** -> **Run anyway**.

### Option B: Run From Python Source (100% Plain Text)
Requires **Python 3.10+** on Windows 10/11:
```powershell
git clone https://github.com/xPondDuckz/epic-games-auto-claimer.git
cd epic-games-auto-claimer
pip install -r requirements.txt
python epic_claimer.py
```

---

## 📘 How to Use

### 1. First-Time Setup (Takes ~30 Seconds)
1. Launch **`EpicAutoClaim-GUI.exe`** — the **Welcome** screen appears automatically.
2. *(Optional)* Switch language between **EN** and **ไทย** at the top-right corner.
3. Choose your installed Chromium browser (**Auto-detect**, **Microsoft Edge**, **Google Chrome**, or **Brave**).
4. Click **Sign in to Epic Games** -> your browser opens Epic's official login page -> sign in normally (including 2FA / CAPTCHA if prompted).
5. Once logged in, the app detects your session automatically and closes the login browser.
6. Review your settings (Notifications, Schedule) and click **Save & Start in System Tray**.

### 2. Safe Mode: Notify & Redirect to Claim Page (Recommended — 100% ToS-Safe)
On the Welcome screen, click **"Safe Mode: Notify & Open Claim Page (Recommended)"**. The app checks Epic's public free-games API with **zero login** and sends a clickable **Windows Toast** (with an **Open Claim Page** button) and/or **Discord Webhook** alert that opens the exact Epic Store page in your browser so you can click **GET** yourself in 1 second.

### 3. Setting Up Discord Webhook Notifications (Optional)
1. Open Discord -> right-click the channel where you want free-game alerts -> **Edit Channel**.
2. Go to **Integrations** -> **Webhooks** -> **New Webhook** -> **Copy Webhook URL**.
3. Open Epic Auto-Claimer -> **Settings** tab -> paste the URL into **Discord Webhook URL**.
4. Click **Test Notification** to verify it works, then click **Save Changes**.

### 4. System Tray & Automatic Schedule
- After setup, the blue **E** icon sits quietly in your Windows System Tray (bottom-right taskbar).
- **Right-click the tray icon** anytime to:
  - **Check & Claim Now** — immediately scan and claim active free games
  - **Open Settings / Dashboard** — view live freebies, history, and settings
  - **View Claim History** / **Open Screenshots** — verify claimed games
  - **Switch Account / Logout** or **Reset All & Uninstall**
- In **Settings -> Schedule**, choose when auto-claiming runs: **On Windows logon**, **Logon + Daily at HH:MM**, **Every N hours**, or **Daily only**.

### 5. Switch Account or Clean Uninstall
- **Inside the app**: Go to **Account & Reset** tab -> **Switch Account / Logout** (clears only login cookies) or **Reset All & Uninstall** (deletes config, history, isolated profile, Task Scheduler job, and Start Menu shortcuts).
- **If you already deleted the `.exe`**: Run these 2 commands in PowerShell to remove everything cleanly:
```powershell
Remove-Item -Recurse -Force "$env:USERPROFILE\.epic_auto_claim_profile"
schtasks /Delete /TN EpicGamesAutoClaimer /F
```

---

## 🔒 Security, Privacy & VirusTotal

| Security Guarantee | How It Works |
| :--- | :--- |
| **Zero Password Storage** | You log in directly on `store.epicgames.com`. This app never asks for, sees, or stores your email or password. |
| **Isolated Browser Profile** | Stores session data only in `%USERPROFILE%\.epic_auto_claim_profile` — completely separate from your daily browser. |
| **No Spyware • No Miners • No Token Grabbers** | 100% open-source Python + single offline `ui/index.html` (zero external CDNs, zero telemetry, zero analytics). |
| **Minimal Network Surface** | Connects only to `epicgames.com`, optionally your own `discord.com` webhook URL, and `api.github.com` **only** when you manually click **Check for Updates**. |

### Audit Every URL & Import in 30 Seconds
```powershell
Select-String -Path *.py -Pattern 'https?://|^import |^from '
```
Full security architecture is documented in [SECURITY.md](SECURITY.md).

### VirusTotal & SHA-256 Verification
<p align="left">
  <a href="https://www.virustotal.com/">
    <img src="assets/virustotal.png" alt="VirusTotal" width="160" />
  </a>
</p>

Every official release binary on [GitHub Releases](https://github.com/xPondDuckz/epic-games-auto-claimer/releases) is **built automatically from this public repository by GitHub Actions** ([`.github/workflows/ci.yml`](.github/workflows/ci.yml)) — never compiled on a private machine — and published with `SHA256SUMS.txt`.

Verify your downloaded file locally:
```powershell
Get-FileHash .\EpicAutoClaim-GUI-Portable.zip -Algorithm SHA256
```
> **About Antivirus False Positives**: Unsigned PyInstaller executables commonly trigger 1–3 generic AI/ML heuristic warnings on minor VirusTotal scanners (such as `SecureAge` or `CrowdStrike ML`) while major engines (**Windows Defender, BitDefender, Kaspersky, ESET, Avast, AVG**) pass clean and VirusTotal's own **Code Insights** confirms *"No malicious behavior"*. For 100% zero-binary peace of mind, run directly from the Python source (`python epic_claimer.py`).

---

<details>
<summary><b>💻 CLI Commands Reference (Click to expand)</b></summary>

| Command | Description |
| :--- | :--- |
| `python epic_claimer.py` | First-run setup wizard; launches **System Tray** after setup |
| `python epic_claimer.py --settings` | Open the Dark-Mode WebView2 Settings GUI |
| `python epic_claimer.py --tray` | Run in Windows System Tray with built-in scheduler |
| `python epic_claimer.py --menu` | Open interactive TrueColor console Main Menu |
| `python epic_claimer.py --claim` | Unattended check & auto-claim (used by Task Scheduler) |
| `python epic_claimer.py --notify-only` | Check & notify new freebies without launching a browser |
| `python epic_claimer.py --status` | Show config summary (webhook masked), Toast status & last check time |
| `python epic_claimer.py --history` | Show claimed/failed/pending games (add `--gui` for dark window) |
| `python epic_claimer.py --test-notify` | Send a test Windows Toast and/or Discord notification |
| `python epic_claimer.py --logout` | Clear saved Epic login profile to switch accounts |
| `python epic_claimer.py --reset` | Factory reset: delete config, history, logs, profile, schedule & shortcuts |

</details>

---

## ❓ FAQ & Troubleshooting

- **Which browsers are supported?**  
  Any Chromium-based browser on Windows: **Microsoft Edge** (pre-installed on Windows 10/11), **Google Chrome**, **Brave**, **Vivaldi**, and **Opera**. *(Firefox removed Chrome DevTools Protocol; WebDriver BiDi support is planned for a future release.)*
- **Windows Toast notifications aren't showing up?**  
  Check **Windows Settings -> System -> Notifications** and make sure notifications are turned **On** (the app's Settings tab automatically warns you if they are turned off and provides a direct button to open OS settings).
- **The app says "Session expired"?**  
  Epic Games periodically expires login cookies for security. Just click **Sign in to Epic Games** on the Dashboard to refresh your local session.
- **Does it touch my main browser's cookies or tabs?**  
  Never. It launches with `--user-data-dir=%USERPROFILE%\.epic_auto_claim_profile`, completely isolated from your personal browser data.

---

## 💬 Feedback & Support

Found a bug or have an idea for a new feature? Open an issue on GitHub (English & Thai are both welcome):
- 🐛 [Report a Bug](https://github.com/xPondDuckz/epic-games-auto-claimer/issues/new?template=bug_report.md)
- 💡 [Request a Feature](https://github.com/xPondDuckz/epic-games-auto-claimer/issues/new?template=feature_request.md)

---

## 🇹🇭 คู่มือภาษาไทย

> 🇹🇭 **พัฒนาโดยคนไทย ([xPondDuckz](https://github.com/xPondDuckz))** — ตั้งใจสร้างเป็นโปรแกรม **Open Source 100%** ให้เกมเมอร์ไทยและทั่วโลกเก็บเกมฟรีประจำสัปดาห์ได้อย่างสบายใจ ปลอดภัย ตรวจสอบโค้ดได้ทุกบรรทัด

### 💡 ที่มาที่ไปของโปรเจกต์
ทุกคืนวันพฤหัสบดี **Epic Games Store** จะแจกเกม PC ฟรี 100% (บางสัปดาห์เป็นเกม AAA ดังๆ) แต่หลายคนมักลืมเข้าไปกดรับจนหมดเขต  
ครั้นจะโหลดโปรแกรมรับเกมอัตโนมัติทั่วไปมาใช้ หลายคนก็กังวลเรื่องความปลอดภัย ทั้ง **ไวรัส สปายแวร์ ขโมยรหัสผ่าน หรือดัก Token Discord (พวกสแปม MrBeast แจก Bitcoin)**

โปรเจกต์นี้จึงถูกสร้างขึ้นมาเพื่อแก้ปัญหานี้โดยตรง:
- **เปิดเผยโค้ดทั้งหมด 100% (Open Source / MIT)** ตรวจสอบได้ทุกบรรทัด
- **ทำงานบนเครื่องของคุณ 100%** ไม่มีเซิร์ฟเวอร์กลาง ไม่เก็บข้อมูลใดๆ
- **ไม่เคยขอและไม่เก็บรหัสผ่าน** คุณล็อกอินผ่านหน้าเว็บทางการของ Epic Games โดยตรง

> **⚠️ คำเตือนเรื่องเงื่อนไขการใช้งาน (Terms of Service)**:
> - **โหมดปลอดภัย (`แจ้งเตือน + เปิดหน้ากดรับเกม` — แนะนำ)**: ดึงข้อมูลจาก API สาธารณะของ Epic เท่านั้น แล้วเด้งแจ้งเตือน Windows Toast (คลิกแล้วเปิดหน้ากดรับเกมบนเว็บ Epic ให้ทันที) หรือส่งเข้า Discord เพื่อให้คุณกดรับเอง — **ถูกกฎ Epic 100%, ไม่ต้องล็อกอิน, ไม่มีโอกาสโดนแบน**
> - **โหมดกดรับอัตโนมัติ (`Auto-Claim` — ตัวเลือกเสริม)**: การใช้สคริปต์กดรับเกมอัตโนมัติอาจขัดต่อเงื่อนไขการใช้งาน (ToS) ของ Epic Games กรุณาเลือกใช้โหมดนี้โดยรับความเสี่ยงด้วยตนเอง

---

### ⭐ ทำไมต้องใช้โปรแกรมนี้?
- **ตั้งค่าครั้งเดียว ไม่พลาดเกมฟรีอีกต่อไป**: รันเงียบๆ อยู่ที่ System Tray มุมขวาล่าง ตรวจรับเกมให้อัตโนมัติตอนเปิดเครื่อง / ทุกวันตามเวลา / หรือทุกๆ กี่ชั่วโมงก็ได้
- **แยกโปรไฟล์เบราว์เซอร์ 100%**: เก็บเซสชันแยกไว้ใน `%USERPROFILE%\.epic_auto_claim_profile` **ไม่ยุ่งกับคุกกี้ รหัสผ่าน หรือเว็บธนาคาร** ใน Chrome/Edge หลักของคุณ
- **มีโหมดไม่ต้องล็อกอิน (`Notify-Only`)**: สำหรับคนที่ไม่อยากล็อกอินเลย แค่รับแจ้งเตือนพร้อมลิงก์เกมฟรีไปกดรับเองได้
- **หน้าตา Dark-Mode สวยงาม ใช้งานง่าย**: รองรับภาษาไทย/อังกฤษ สลับได้ทันที มีการ์ดโชว์ปกเกมฟรีสดๆ ประวัติการรับเกม ปุ่มเช็กอัปเดต และปุ่มแจ้งบั๊กในตัว
- **แจ้งเตือนครบทั้ง Windows Toast + Discord Webhook**: เด้งแจ้งเตือนบนหน้าจอ Windows ทันที และส่งเข้าห้อง Discord พร้อมภาพหน้าจอหลักฐานได้

---

### 📥 วิธีดาวน์โหลดและติดตั้ง

#### เลือกรุ่นที่เหมาะกับคุณ
1. **`EpicAutoClaim-GUI-Portable.zip` (⭐ แนะนำที่สุดสำหรับผู้ใช้ทั่วไป)**: แตกไฟล์แล้วเปิด `EpicAutoClaim-GUI.exe` ได้เลย — โครงสร้าง `--onedir` **เปิดโปรแกรมเร็วกว่า 2 เท่า** และ**ลดโอกาสแจ้งเตือน False Positive บนแอนติไวรัสได้ดีที่สุด** ไร้หน้าต่างดำ CMD
2. **`EpicAutoClaim-GUI.exe` (ไฟล์เดียวพกพา)**: ตัวโปรแกรม GUI แบบไฟล์เดียวจบ ใช้งานเหมือนรุ่น Portable ทุกประการ
3. **`EpicAutoClaim-CLI.exe` (สายเทค / สคริปต์)**: หน้าต่าง CMD สีสัน TrueColor สวยงาม กดปุ่มเดียวไม่ต้องกด Enter และรองรับคำสั่ง CLI ครบทุกตัว
4. **รันจากโค้ด Python โดยตรง** *(โปร่งใส 100% ไร้ไฟล์ `.exe`)*: โคลนโค้ดแล้วรัน `pip install -r requirements.txt` และ `python epic_claimer.py`

#### ขั้นตอนการติดตั้ง (สำหรับผู้ใช้ Windows ทั่วไป — ไม่ต้องลง Python)
1. เข้าไปที่หน้า [**Releases ล่าสุด**](https://github.com/xPondDuckz/epic-games-auto-claimer/releases/latest)
2. กดดาวน์โหลดไฟล์ **`EpicAutoClaim-GUI-Portable.zip`** (แนะนำ)
3. คลิกขวาไฟล์ ZIP -> **Extract All...** (แตกไฟล์ไว้ในโฟลเดอร์ถาวร เช่น `C:\Tools\EpicAutoClaim`)
4. ดับเบิลคลิกเปิด **`EpicAutoClaim-GUI.exe`**
   > *หมายเหตุ: หาก Windows SmartScreen ขึ้นเตือนสีฟ้า ("Windows protected your PC") เพราะเป็นโปรแกรมฟรี Open Source ที่ไม่ได้ซื้อใบรับรอง Code Signing ให้กด **More info (ข้อมูลเพิ่มเติม)** -> **Run anyway (เรียกใช้ต่อไป)***

---

### 📘 วิธีใช้งานต่างๆ

#### 1. การตั้งค่าครั้งแรก (ใช้เวลาไม่ถึง 30 วินาที)
1. เปิดโปรแกรม **`EpicAutoClaim-GUI.exe`** จะขึ้นหน้าต้อนรับ (สามารถกดสลับเป็น **ไทย** ได้ที่มุมขวาบน)
2. เลือกเบราว์เซอร์ที่มีในเครื่อง (**ตรวจหาอัตโนมัติ**, **Microsoft Edge**, **Google Chrome**, หรือ **Brave**)
3. กด **เข้าสู่ระบบ Epic Games** -> เบราว์เซอร์จะเปิดหน้าล็อกอินทางการของ Epic -> ล็อกอินตามปกติ (รวมถึง 2FA / CAPTCHA)
4. เมื่อล็อกอินสำเร็จ โปรแกรมจะตรวจจับอัตโนมัติและปิดหน้าต่างเบราว์เซอร์ให้เอง
5. ตรวจสอบการตั้งค่าแจ้งเตือน/ตารางเวลา แล้วกด **บันทึกและเริ่มทำงานที่ System Tray**

#### 2. โหมดปลอดภัย: แจ้งเตือน + เปิดหน้ากดรับเกม (แนะนำ — ถูกกฎ 100% ไม่ต้องล็อกอิน)
ที่หน้าต้อนรับ กดปุ่ม **"โหมดปลอดภัย: แจ้งเตือน + เปิดหน้ากดรับเกม (แนะนำ)"** โปรแกรมจะดึงข้อมูลเกมฟรีจาก API สาธารณะของ Epic แล้วเด้ง **Windows Toast ที่คลิกเปิดหน้ากดรับเกมบนเว็บ Epic ได้ทันที** (หรือส่งเข้า Discord) ให้คุณกดรับเองใน 1 คลิก ปลอดภัยต่อบัญชี 100%

#### 3. วิธีตั้งค่าแจ้งเตือนเข้า Discord (ไม่บังคับ)
1. เปิด Discord -> คลิกขวาห้องที่ต้องการให้ส่งแจ้งเตือน -> **แก้ไขช่อง (Edit Channel)**
2. ไปที่ **การเชื่อมต่อ (Integrations)** -> **Webhooks** -> **สร้าง Webhook ใหม่** -> กด **คัดลอก URL ของ Webhook**
3. ในโปรแกรม Epic Auto-Claimer ไปที่แท็บ **ตั้งค่า (Settings)** -> วาง URL ในช่อง **Discord Webhook URL**
4. กด **ทดสอบแจ้งเตือน** เพื่อเช็กว่าข้อความเข้าห้องจริง แล้วกด **บันทึกการตั้งค่า**

#### 4. การใช้งานผ่าน System Tray & ตารางเวลาอัตโนมัติ
- หลังกดบันทึก ไอคอนตัว **E** สีฟ้าจะทำงานเงียบๆ อยู่ที่มุมขวาล่าง (System Tray)
- **คลิกขวาที่ไอคอนตัว E** เพื่อสั่งงานได้ทันที: ตรวจสอบและกดรับเกมทันที, เปิดหน้าต่างตั้งค่า/แดชบอร์ด, ดูประวัติรับเกม, เปิดโฟลเดอร์ภาพหน้าจอ, สลับบัญชี หรือถอนการติดตั้ง
- ตั้งความถี่อัตโนมัติได้ในแท็บ **ตั้งค่า**: เมื่อเปิดเครื่อง Windows, เปิดเครื่อง + ทุกวันตามเวลา (เช่น `10:00`), ทุกๆ N ชั่วโมง, หรือทุกวันตามเวลาเท่านั้น

#### 5. วิธีสลับบัญชี / ถอนการติดตั้งแบบสะอาดหมดจด
- **ในโปรแกรม**: ไปที่แท็บ **บัญชี & รีเซ็ต** -> กด **สลับบัญชี / ออกจากระบบ** (ล้างเฉพาะเซสชันล็อกอิน) หรือ **รีเซ็ตทั้งหมด & ถอนการติดตั้ง** (ลบการตั้งค่า ประวัติ โปรไฟล์ งานตั้งเวลา และทางลัด Start Menu ทั้งหมด)
- **กรณีลบไฟล์ `.exe` ทิ้งไปแล้ว**: รัน 2 บรรทัดนี้ใน PowerShell เพื่อล้างข้อมูลออกให้หมดทันที:
```powershell
Remove-Item -Recurse -Force "$env:USERPROFILE\.epic_auto_claim_profile"
schtasks /Delete /TN EpicGamesAutoClaimer /F
```

---

### 🔒 ทำไมถึงมั่นใจได้ว่าปลอดภัย 100% & ผลตรวจ VirusTotal
- **ไม่เก็บรหัสผ่านเด็ดขาด & แยกโปรไฟล์เบราว์เซอร์**: ไม่ยุ่งกับข้อมูลเบราว์เซอร์หลักของคุณ
- **ไม่มีสปายแวร์ • ไม่ขุดคริปโต • ปลอด MrBeast แจกเหรียญ**: ต่อเน็ตแค่ `epicgames.com`, `discord.com` (เฉพาะกรณีคุณใส่ Webhook เอง) และ `api.github.com` (เฉพาะตอนคุณกดปุ่มตรวจสอบอัปเดตเอง)
- **Build อัตโนมัติบน GitHub Actions**: ไฟล์ `.exe` ทุกตัวในหน้า Releases ถูกสร้างจากโค้ดเปิดเผยบน GitHub โดยตรง พร้อมไฟล์ `SHA256SUMS.txt` ให้เช็กความตรงกันของไฟล์
- *หมายเหตุเรื่อง VirusTotal*: ไฟล์ `.exe` ที่แพ็กด้วย PyInstaller โดยไม่ได้ซื้อ Code Signing Certificate อาจขึ้น False Positive 1–3 ตัวในแอนติไวรัสค่ายรอง (ขณะที่ Windows Defender, BitDefender, Kaspersky, ESET, Avast, AVG ผ่านสะอาด 100% และระบบ **Code Insights** ของ VirusTotal ยืนยันว่า *"No malicious behavior"*) หากต้องการความสบายใจ 100% แบบไร้ไฟล์ `.exe` แนะนำให้รันจากโค้ด Python ตรงๆ (`python epic_claimer.py`) ได้เลยครับ

---

### ❓ คำถามที่พบบ่อย (FAQ)
- **รองรับเบราว์เซอร์อะไรบ้าง?**  
  รองรับเบราว์เซอร์ตระกูล Chromium บน Windows ทุกตัว: **Microsoft Edge**, **Google Chrome**, **Brave**, **Vivaldi**, และ **Opera**
- **ทำไมไม่เห็นแจ้งเตือน Windows Toast?**  
  เข้าไปที่ **Windows Settings -> System -> Notifications** แล้วเช็กว่าเปิดการแจ้งเตือนไว้หรือไม่ (ในหน้าตั้งค่าของโปรแกรมจะเตือนให้อัตโนมัติพร้อมปุ่มกดเปิดหน้าตั้งค่า Windows)
- **ขึ้นว่า "เซสชันหมดอายุ" ต้องทำยังไง?**  
  เป็นระบบความปลอดภัยปกติของ Epic Games ที่รีเซ็ตคุกกี้เป็นระยะ แค่กด **เข้าสู่ระบบ Epic Games** ที่หน้าแดชบอร์ดเพื่อล็อกอินใหม่ก็ใช้งานต่อได้ทันที

---

### 💬 แจ้งบั๊ก & เสนอฟีเจอร์ใหม่
พบปัญหาการใช้งานหรืออยากให้เพิ่มฟีเจอร์อะไร สามารถส่งเรื่องผ่าน GitHub Issues ได้เลยครับ (พิมพ์ภาษาไทยได้เต็มที่):
- 🐛 [แจ้งบั๊ก / ปัญหาการใช้งาน (Report a Bug)](https://github.com/xPondDuckz/epic-games-auto-claimer/issues/new?template=bug_report.md)
- 💡 [เสนอฟีเจอร์ใหม่ (Request a Feature)](https://github.com/xPondDuckz/epic-games-auto-claimer/issues/new?template=feature_request.md)

---

<div align="center">
  <strong>Crafted with ❤️ in Thailand 🇹🇭 by <a href="https://github.com/xPondDuckz">xPondDuckz</a></strong><br/>
  <sub>Open Source under the <a href="LICENSE">MIT License</a> • Star ⭐ this repo if it saved you a free game!</sub>
</div>
