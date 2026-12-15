<div align="center">

<img src="assets/app_icon.ico" alt="Epic Games Auto-Claimer Logo" width="84" height="84" />

# Epic Games Auto-Claimer

**Automatically checks & claims 100% free weekly games on the Epic Games Store for Windows.**  
*100% Local • Open Source • Zero Password Storage • Built-in System Tray & Dark-Mode WebView2 GUI*

[![Release](https://img.shields.io/badge/release-v1.1.0-0078F2?style=for-the-badge&logo=github)](https://github.com/xPondDuckz/epic-games-auto-claimer/releases)
[![License: MIT](https://img.shields.io/badge/License-MIT-10B981?style=for-the-badge)](LICENSE)
[![Platform](https://img.shields.io/badge/Windows-10%20%2F%2011-0078D6?style=for-the-badge&logo=windows)](https://github.com/xPondDuckz/epic-games-auto-claimer/releases)
[![CI Tests](https://github.com/xPondDuckz/epic-games-auto-claimer/actions/workflows/ci.yml/badge.svg)](https://github.com/xPondDuckz/epic-games-auto-claimer/actions/workflows/ci.yml)
[![Zero Passwords](https://img.shields.io/badge/Passwords-Never%20Stored-2ECC71?style=for-the-badge)](#security--zero-data-collection)
[![VirusTotal](https://img.shields.io/badge/VirusTotal-Verify%20SHA--256-394EFF?style=for-the-badge&logo=virustotal)](#virustotal--sha-256-verification)
[![Made in Thailand](https://img.shields.io/badge/Made%20in-Thailand%20%F0%9F%87%B9%F0%9F%87%AD-EF3340?style=for-the-badge)](https://github.com/xPondDuckz)

<sub>Built by a Thai developer 🇹🇭 (<a href="https://github.com/xPondDuckz">xPondDuckz</a>) — 100% transparent, privacy-first, and free for gamers worldwide.</sub>

[English](#-choose-your-version) · [📸 Preview](#-preview) · [🇹🇭 ภาษาไทย](#-คู่มือภาษาไทย) · [🔒 Security Audit](#-security--zero-data-collection) · [🛡️ VirusTotal](#-virustotal--sha-256-verification) · [⬇️ Releases](https://github.com/xPondDuckz/epic-games-auto-claimer/releases)

</div>

---

## 📸 Preview

<table>
  <tr>
    <td align="center" width="50%">
      <img src="docs/preview-welcome.png" alt="First-Run Welcome & Browser Picker" width="100%" /><br/>
      <sub><b>First-Run Onboarding</b> — Auto-detect, Edge, Chrome &amp; Brave picker + Zero-Login Notify-Only option</sub>
    </td>
    <td align="center" width="50%">
      <img src="docs/preview-dashboard.png" alt="Dark-Mode Dashboard with Live Free Games" width="100%" /><br/>
      <sub><b>Live Dashboard</b> — Real-time Epic free game cover cards, KPIs, EN / ไทย toggle &amp; System Tray</sub>
    </td>
  </tr>
</table>

---

## 🔒 Security & Zero Data Collection

Most gamers hesitate to use auto-claim tools out of fear of **spyware, password stealers, crypto miners, or Discord token grabbers (fake MrBeast Bitcoin spam)**. This project is built from day one so **you never have to trust anyone blindly**:

| Security Guarantee | How It Works |
| :--- | :--- |
| **No Password Storage** | You sign in directly on Epic Games' official login page. This app **never** sees, reads, or stores your email or password. |
| **Isolated Browser Profile** | Uses a dedicated empty folder (`%USERPROFILE%\.epic_auto_claim_profile`). It **never** touches your main Chrome/Edge cookies, banking logins, or saved passwords. |
| **Zero-Login Mode (`Notify-Only`)** | Prefer not to log in at all? Pick **Notify-Only** on first launch — it only reads Epic's public free-games API and sends you a Windows Toast / Discord link to claim manually. |
| **No Spyware • No Miners • No Token Grabbers** | 100% open-source, readable Python + single offline `ui/index.html` (zero external CDNs, zero analytics, zero telemetry, zero remote servers). |
| **Minimal Network Surface** | `epicgames.com` (public free-game feed & store), optionally your own `discord.com` webhook URL, and `api.github.com` **only** when you manually click **Check for Updates** on the About tab. Nothing else. |

### Audit the Entire Codebase Yourself in 30 Seconds
Run this single PowerShell command in the repository folder to list **every URL and external import** in the entire project:
```powershell
Select-String -Path *.py -Pattern 'https?://|^import |^from '
```
Read the full transparency report in [SECURITY.md](SECURITY.md).

---

## 🛡️ VirusTotal & SHA-256 Verification

<p align="left">
  <a href="https://www.virustotal.com/">
    <img src="assets/virustotal.png" alt="VirusTotal" width="170" />
  </a>
</p>

Every official `.exe` on [GitHub Releases](https://github.com/xPondDuckz/epic-games-auto-claimer/releases) is **compiled automatically from this public source code by GitHub Actions** ([`.github/workflows/ci.yml`](.github/workflows/ci.yml)) — never uploaded manually from a private PC — and published alongside `SHA256SUMS.txt`.

1. **Zero-Binary Option (100% Recommended for Maximum Trust):**
   Run directly from the plain, readable Python source code (`python epic_claimer.py`) — zero compiled binaries, 100% auditable in 30 seconds.
2. **Verify your downloaded file hash locally:**
   ```powershell
   Get-FileHash .\EpicAutoClaim-GUI-Portable.zip -Algorithm SHA256
   ```
   Confirm the hash matches `SHA256SUMS.txt` generated by GitHub Actions on the Release page.
3. **Why `EpicAutoClaim-GUI-Portable.zip` (`--onedir`) has the fewest VirusTotal false positives & fastest launch:**
   Unsigned single-file (`--onefile`) PyInstaller `.exe` bundles decompress into `%TEMP%` on every launch, which routinely triggers 1–3 generic AI/ML heuristic false positives on minor scanners (such as `SecureAge` or `Elastic`) while all major engines (**Windows Defender, BitDefender, Kaspersky, ESET, Avast, AVG**) report clean. Our **`EpicAutoClaim-GUI-Portable.zip`** uses an unpacked `--onedir` layout (`upx=False`) — it **starts ~2× faster** and minimizes AV false positives! For zero binaries at all, run directly from Python source (`python epic_claimer.py`).

---

## ⬇️ Choose Your Version

| Version | Best For | Experience |
| :--- | :--- | :--- |
| **`EpicAutoClaim-ZeroBinary-Portable.zip`** *(🛡️ 0/65 VirusTotal — Recommended)* | Maximum trust without installing Python | Bundles official **Python Software Foundation–signed `pythonw.exe`** + readable `.py` source + `Start-EpicAutoClaim.cmd` — **zero custom `.exe`**, **0/65 VirusTotal**, identical Dark-Mode GUI & System Tray! |
| **`EpicAutoClaim-GUI-Portable.zip`** *(⚡ Fast `.exe`)* | Everyday Windows 10/11 users | Extract & run `EpicAutoClaim-GUI.exe` — unpacked `--onedir` build launches **~2× faster**, pure **Dark-Mode WebView2 GUI** + **System Tray**. |
| **`EpicAutoClaim-GUI.exe`** *(Single-File)* | Single-file convenience | Portable single-file `.exe` with the same Dark-Mode GUI & System Tray — zero black CMD windows ever. |
| **Python Source (`python epic_claimer.py`)** *(Most Transparent)* | Maximum security & auditability | Run directly from readable `.py` files — **zero `.exe`**, zero AV false positives, only 3 dependencies (`requests`, `websockets`, `pywebview`). |
| **`EpicAutoClaim-CLI.exe`** | Power users & scripting | Modern **24-bit TrueColor CMD** interface, single-keypress menus, and full CLI flags (`--claim`, `--status`, `--history`, `--reset`). |

---

## ✨ Key Features

- **Sleek Dark-Mode GUI (`pywebview` + Windows WebView2)**: Live Epic free-game cover cards on Dashboard, 5 tabs (`Dashboard`, `History`, `Settings`, `Account & Reset`, `About`), live **`EN | ไทย`** language switcher, and custom browser logos (**Edge, Chrome, Brave, Vivaldi, Opera**).
- **Smart First-Run Onboarding**: Guides you to sign in to Epic Games first (or choose Zero-Login Notify-Only mode) before enabling System Tray auto-claim.
- **Windows System Tray**: Quietly sits in your taskbar tray with right-click access to **Check & Claim Now**, **History**, **Screenshots**, **Test Notification**, **Settings**, **Switch Account**, and **Reset & Uninstall**.
- **Reliable Claim Engine**: Handles age gates, `/bundles/` URLs, `/home` slug quirks, Free-to-Play direct-add modals, cross-origin checkout iframes (OOPiF via CDP), and verifies `IN LIBRARY` / `ในไลบรารี` ownership before recording success.
- **Native Windows Toasts + Optional Discord Webhook**: Desktop alerts out of the box (with automatic detection if Windows Notifications are turned off), plus optional Discord embeds with proof screenshots and 24-hour error throttling.

---

## 🚀 Quick Start (Python Source)

```powershell
git clone https://github.com/xPondDuckz/epic-games-auto-claimer.git
cd epic-games-auto-claimer
pip install -r requirements.txt
python epic_claimer.py
```

### Build `.exe` Yourself (Optional)
```powershell
pip install pyinstaller
pyinstaller EpicAutoClaim-GUI-Portable.spec
pyinstaller EpicAutoClaim-GUI.spec
pyinstaller EpicAutoClaim-CLI.spec
```

---

## 💻 CLI Commands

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

---

## 🧹 Uninstall / Clean Removal (Even If `.exe` Was Deleted)

Right-click the System Tray icon -> **Reset All & Uninstall** (or run `EpicAutoClaim-CLI.exe --reset`).  
If you already deleted the `.exe`, remove your local login profile & Task Scheduler job cleanly with 2 PowerShell commands:

```powershell
Remove-Item -Recurse -Force "$env:USERPROFILE\.epic_auto_claim_profile"
schtasks /Delete /TN EpicGamesAutoClaimer /F
```

---

## 💬 Feedback & Support

Found a bug or want to suggest a new feature? Open an issue directly on GitHub (English & Thai welcome):
- 🐛 [Report a Bug](https://github.com/xPondDuckz/epic-games-auto-claimer/issues/new?template=bug_report.md)
- 💡 [Request a Feature](https://github.com/xPondDuckz/epic-games-auto-claimer/issues/new?template=feature_request.md)

---

## 🇹🇭 คู่มือภาษาไทย

> 🇹🇭 **พัฒนาโดยคนไทย ([xPondDuckz](https://github.com/xPondDuckz))** — ตั้งใจทำเป็นโปรแกรม **Open Source 100%** ให้เกมเมอร์ไทยและทั่วโลกได้ใช้รับเกมฟรีอย่างสบายใจ ปลอดภัย ตรวจสอบโค้ดได้ทุกบรรทัด ไร้กังวลเรื่องสปายแวร์หรือการดักข้อมูล

**Epic Games Auto-Claimer** โปรแกรมโอเพนซอร์สสำหรับ Windows ที่ช่วยตรวจสอบและกดรับเกมแจกฟรี 100% ประจำสัปดาห์บน **Epic Games Store** ให้อัตโนมัติ ทำงานบนเครื่องของคุณ 100% มีทั้งหน้าต่าง **Dark-Mode GUI** สวยงาม, **System Tray** มุมขวาล่าง, แจ้งเตือน **Windows Toast** ในตัว และ **Discord Webhook** (เลือกเปิด/ปิดได้)

### 🔒 ทำไมถึงมั่นใจได้ว่าปลอดภัย 100% (ไม่มีการดักข้อมูล / ไม่มีไวรัส)
- **ไม่เก็บรหัสผ่านเด็ดขาด**: คุณล็อกอินผ่านหน้าเว็บทางการของ Epic Games โดยตรง โปรแกรมไม่เคยขอและไม่สามารถอ่านรหัสผ่านของคุณได้
- **แยกโปรไฟล์ออกจากเบราว์เซอร์หลัก**: เก็บเซสชันแยกไว้ใน `%USERPROFILE%\.epic_auto_claim_profile` จึงไม่ยุ่งกับคุกกี้ รหัสผ่าน หรือเว็บธนาคารใน Chrome/Edge ที่คุณใช้งานประจำ
- **ไม่มีสปายแวร์ • ไม่ขุดคริปโต • ปลอด MrBeast แจกเหรียญ**: โค้ดเปิดเผยทั้งหมด ต่อเน็ตแค่ 2 โดเมนคือ `epicgames.com` และ `discord.com` (เฉพาะกรณีคุณใส่ Webhook เอง)
- **มีโหมดไม่ต้องล็อกอิน (`Notify-Only`)**: สำหรับคนที่ไม่อยากล็อกอินเลย เลือกโหมดแจ้งเตือนอย่างเดียวเพื่อรับลิงก์เกมฟรีไปกดรับเองได้
- **ตรวจสอบได้ด้วย VirusTotal + GitHub Actions**: ไฟล์ `.exe` ในหน้า [Releases](https://github.com/xPondDuckz/epic-games-auto-claimer/releases) ถูก build อัตโนมัติจากโค้ดบน GitHub โดยตรง (ปิด UPX แล้ว) พร้อมไฟล์ `SHA256SUMS.txt` — *หมายเหตุ: ไฟล์ `.exe` ที่แพ็กด้วย PyInstaller โดยไม่ได้เซ็น Code Signing Certificate อาจขึ้น False Positive 1–3 ตัวในแอนติไวรัสค่ายรอง (ขณะที่ Windows Defender, BitDefender, Avast, Kaspersky, ESET ผ่านสะอาด 100%) หากต้องการความสบายใจ 100% แนะนำให้รันจากโค้ด Python ตรงๆ (`python epic_claimer.py`) ได้เลย*

### 📥 เลือกรุ่นที่เหมาะกับคุณ
1. **`EpicAutoClaim-ZeroBinary-Portable.zip` (🛡️ แนะนำที่สุด — VirusTotal 0/65 สะอาด 100%)**: แตกไฟล์แล้วดับเบิลคลิก `Start-EpicAutoClaim.cmd` ได้เลย (ไม่ต้องลง Python) — ข้างในใช้ `pythonw.exe` ที่เซ็น Digital Signature โดย **Python Software Foundation ของแท้** + โค้ด `.py` เปิดอ่านได้ทุกบรรทัด ไม่มีไฟล์ `.exe` ที่คอมไพล์เองเลย หน้าตา GUI + System Tray เหมือนรุ่น `.exe` 100%
2. **`EpicAutoClaim-GUI-Portable.zip` (⚡ รุ่น `.exe` แตกโฟลเดอร์)**: แตกไฟล์แล้วเปิด `EpicAutoClaim-GUI.exe` ได้เลย — โครงสร้าง `--onedir` เปิดเร็ว ไร้หน้าต่างดำ CMD
3. **`EpicAutoClaim-GUI.exe` (ไฟล์เดียวพกพา)**: ตัวโปรแกรม GUI แบบไฟล์เดียวจบ
4. **`EpicAutoClaim-CLI.exe` (สายเทค / สคริปต์)**: หน้าต่าง CMD สีสัน TrueColor สวยงาม กดปุ่มเดียวไม่ต้องกด Enter และรองรับคำสั่ง CLI ครบทุกตัว

### 🧹 วิธีถอนการติดตั้ง / ลบข้อมูลล็อกอิน
คลิกขวาไอคอนตัว **E** ใน System Tray -> **รีเซ็ตทั้งหมดและถอนการติดตั้ง**  
หรือหากลบไฟล์ `.exe` ทิ้งไปแล้ว สามารถรัน 2 บรรทัดนี้ใน PowerShell เพื่อล้างข้อมูลทั้งหมดได้ทันที:
```powershell
Remove-Item -Recurse -Force "$env:USERPROFILE\.epic_auto_claim_profile"
schtasks /Delete /TN EpicGamesAutoClaimer /F
```

### 💬 แจ้งบั๊ก & เสนอฟีเจอร์ใหม่
พบปัญหาการใช้งานหรืออยากให้เพิ่มฟีเจอร์อะไร สามารถส่งเรื่องผ่าน GitHub Issues ได้เลยครับ (พิมพ์ภาษาไทยได้เต็มที่):
- 🐛 [แจ้งบั๊ก / ปัญหาการใช้งาน (Report a Bug)](https://github.com/xPondDuckz/epic-games-auto-claimer/issues/new?template=bug_report.md)
- 💡 [เสนอฟีเจอร์ใหม่ (Request a Feature)](https://github.com/xPondDuckz/epic-games-auto-claimer/issues/new?template=feature_request.md)

---

<div align="center">
  <strong>Crafted with ❤️ in Thailand 🇹🇭 by <a href="https://github.com/xPondDuckz">xPondDuckz</a></strong><br/>
  <sub>Open Source under the <a href="LICENSE">MIT License</a> • Star ⭐ this repo if it saved you a free game!</sub>
</div>
