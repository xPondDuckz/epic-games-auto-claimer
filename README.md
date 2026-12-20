<div align="center">

<img src="assets/app_icon.png" alt="Epic Games Auto-Claimer Logo" width="84" height="84" />

# Epic Games Auto-Claimer

**Never miss a weekly free game on the Epic Games Store.**  
*100% Local • Open Source • Zero Password Storage • macOS/iOS-Style Dark & Light UI • 1-Click Updates*

[![Latest Release](https://img.shields.io/github/v/release/xPondDuckz/epic-games-auto-claimer?style=for-the-badge&logo=github&color=0078F2)](https://github.com/xPondDuckz/epic-games-auto-claimer/releases/latest)
[![License: MIT](https://img.shields.io/badge/License-MIT-10B981?style=for-the-badge)](LICENSE)
[![Windows](https://img.shields.io/badge/Windows-10%20%2F%2011-0078D6?style=for-the-badge&logo=windows)](https://github.com/xPondDuckz/epic-games-auto-claimer/releases/latest)
[![CI Build](https://github.com/xPondDuckz/epic-games-auto-claimer/actions/workflows/ci.yml/badge.svg)](https://github.com/xPondDuckz/epic-games-auto-claimer/actions/workflows/ci.yml)
[![Made in Thailand](https://img.shields.io/badge/Made%20in-Thailand%20%F0%9F%87%B9%F0%9F%87%AD-EF3340?style=for-the-badge)](https://github.com/xPondDuckz)

**[⬇️ Download](https://github.com/xPondDuckz/epic-games-auto-claimer/releases/latest)** · **[⚡ Quick Start](#-quick-start-3-steps)** · **[🎛️ 2 Modes](#-two-ways-to-use-it)** · **[🔒 Security](#-why-its-100-safe)** · **[❓ FAQ](#-faq)** · **[🇹🇭 ภาษาไทย](#-คู่มือภาษาไทย)**

</div>

---

## 📸 Preview

<table>
  <tr>
    <td align="center" width="50%">
      <img src="docs/preview-welcome.png?raw=true&v=1.3.0" alt="Welcome Screen" width="100%" /><br/>
      <sub><b>First Launch</b> — Start in Safe Mode (zero login) or sign in via Edge / Chrome / Brave</sub>
    </td>
    <td align="center" width="50%">
      <img src="docs/preview-dashboard.png?raw=true&v=1.3.0" alt="Live Dashboard" width="100%" /><br/>
      <sub><b>Dashboard</b> — Dark &amp; Light Glass UI, 100% Auto-Save, Countdown, EN / ไทย &amp; 1-Click Updates</sub>
    </td>
  </tr>
</table>

---

## 💡 Why This Exists

Epic Games gives away free PC games every Thursday, and it is easy to forget until the offer expires. Closed-source claimers exist, but gamers rightly avoid them out of fear of **password stealers, spyware, or Discord token grabbers** (fake *"MrBeast crypto"* spam).

Built in Thailand 🇹🇭 by [**xPondDuckz**](https://github.com/xPondDuckz), this app runs **100% on your PC**, stores **zero passwords**, and keeps every line of code open for anyone to verify in seconds.

---

## 🎛️ Two Ways to Use It

Pick the mode that fits your comfort level on first launch (you can switch anytime in **Settings**):

| | 🛡️ Safe Mode: Notify & Open *(Default — Recommended)* | ⚡ Auto-Claim Mode *(Optional)* |
| :--- | :--- | :--- |
| **How it works** | Checks Epic's public free-games API and pops up a **clickable Windows Toast** (or Discord link) that opens the store page so you click **GET** yourself. | Opens your own Chromium browser in an **isolated profile** to claim free games automatically on schedule. |
| **Epic Login** | **Not required** (zero account access) | Sign in once directly on `store.epicgames.com` |
| **Epic ToS Risk** | **100% ToS-Safe** (zero ban risk) | ⚠️ Automated checkout may violate Epic's ToS *(use at your own risk)* |
| **Discord Proof** | Rich game card + direct store link | Rich game card + **proof screenshot** of the Epic Store tab |

---

## ⚡ Quick Start (3 Steps)

1. **Download** **`EpicAutoClaim-Setup.exe`** from [**Releases**](https://github.com/xPondDuckz/epic-games-auto-claimer/releases/latest) *(or grab `EpicAutoClaim-GUI-Portable.zip` if you prefer portable)*.
2. **Double-click** **`EpicAutoClaim-Setup.exe`** -> installs cleanly to `%LOCALAPPDATA%\Programs\EpicAutoClaim` (no Admin UAC required — deleting the file in Downloads won't stop the app!).
3. **Pick Safe Mode** (or sign in for Auto-Claim) -> click **Save & Start in System Tray**. Future updates take **1 click inside the app** (SHA-256 verified).

> **Windows SmartScreen**: Because this is a free open-source app without a paid code-signing certificate, Windows may show *"Windows protected your PC"*. Click **More info** -> **Run anyway**.

<details>
<summary><b>🐍 Portable ZIP &amp; Python Source Setup (Zero Binaries)</b></summary>

- **Windows Installer (`EpicAutoClaim-Setup.exe` — ⭐ Recommended)**: Per-user Inno Setup installer (no Admin needed, shows in Windows Installed Apps, survives deleting `Downloads`, supports 1-click SHA-256 verified in-app updates).
- **Portable ZIP (`EpicAutoClaim-GUI-Portable.zip`)**: Extract anywhere and run `EpicAutoClaim-GUI.exe` — zero `_MEI` temp warnings, stores settings/logs cleanly in `%LOCALAPPDATA%\EpicAutoClaim`.
- **Python Source**: 100% plain-text auditability with zero `.exe` binaries (requires Python 3.10+ and 3 packages).

```powershell
git clone https://github.com/xPondDuckz/epic-games-auto-claimer.git
cd epic-games-auto-claimer
pip install -r requirements.txt
python epic_claimer.py
```

</details>

---

## 📘 Daily Usage & Features

- **Dashboard**: View **Live Free Games** right now + **Coming Next Week** previews, switch **EN | ไทย** live, and check claim history.
- **System Tray (Blue `E` Icon)**: Runs quietly in your taskbar. Right-click anytime to **Check Free Games**, **Open Free Games Store**, **View History**, **Open Screenshots**, or **Settings**.
- **Discord Webhook & Proof Screenshots *(Optional)***:
  1. In Discord: **Edit Channel -> Integrations -> Webhooks -> New Webhook -> Copy Webhook URL**.
  2. Paste into **Settings -> Discord Webhook URL** -> click **Test Notification** -> **Save**.
  3. In `Auto-Claim` mode, each claimed game attaches a **proof screenshot of the isolated Epic Store browser tab** (saved locally in `screenshots/`, auto-kept to the latest 30 — **never** captures your desktop or other windows).
- **Update Checker with Changelog**: Go to **About -> Check for Updates** to see what's new before downloading.
- **Switch Account or Clean Uninstall**:
  - In the app: **Account & Reset -> Switch Account / Logout** or **Reset All & Uninstall**.
  - If you already deleted the `.exe`, run in PowerShell:
    ```powershell
    Remove-Item -Recurse -Force "$env:USERPROFILE\.epic_auto_claim_profile"
    schtasks /Delete /TN EpicGamesAutoClaimer /F
    ```

---

## 🔒 Why It's 100% Safe

| Guarantee | Details |
| :--- | :--- |
| **Zero Password Storage** | You sign in on Epic's official page. The app never asks for, sees, or stores credentials. |
| **Isolated Browser Profile** | Uses `%USERPROFILE%\.epic_auto_claim_profile` — completely separate from your main Chrome/Edge cookies & passwords. |
| **Tab-Only Screenshots** | CDP captures only the isolated Epic Store tab for claim proof — never your desktop screen. |
| **Minimal Network Access** | Only `epicgames.com`, your optional `discord.com` webhook, and `api.github.com` when you click **Check for Updates**. |
| **GitHub Actions Build** | Every release `.exe` is compiled automatically by [`.github/workflows/ci.yml`](.github/workflows/ci.yml) with `SHA256SUMS.txt`. |

**Verify every URL & import in 30 seconds** (full details in [SECURITY.md](SECURITY.md)):
```powershell
Select-String -Path *.py -Pattern 'https?://|^import |^from '
Get-FileHash .\EpicAutoClaim-GUI-Portable.zip -Algorithm SHA256
```

<p align="left">
  <a href="https://www.virustotal.com/"><img src="assets/virustotal.png" alt="VirusTotal" width="145" /></a>
</p>

> **Antivirus Note**: Unsigned PyInstaller builds can trigger 1–3 generic ML false positives on minor VirusTotal engines while **Windows Defender, BitDefender, Kaspersky, ESET, Avast, and AVG** pass clean (and VirusTotal **Code Insights** confirms *"No malicious behavior"*). Prefer zero binaries? Run from Python source above.

---

<details>
<summary><b>💻 CLI Commands Reference</b></summary>

| Command | Description |
| :--- | :--- |
| `python epic_claimer.py` | First-run setup wizard; starts System Tray after setup |
| `python epic_claimer.py --settings` | Open Dark-Mode WebView2 GUI |
| `python epic_claimer.py --tray` | Run in Windows System Tray with scheduler |
| `python epic_claimer.py --menu` | Open interactive TrueColor CMD menu |
| `python epic_claimer.py --claim` | Run unattended auto-claim check |
| `python epic_claimer.py --notify-only` | Check & notify freebies without launching a browser |
| `python epic_claimer.py --status` | Show config summary, Toast status & last check time |
| `python epic_claimer.py --history` | Show claim history (add `--gui` for GUI tab) |
| `python epic_claimer.py --test-notify` | Send test Windows Toast & Discord alert |
| `python epic_claimer.py --logout` | Clear isolated Epic login session |
| `python epic_claimer.py --reset` | Factory reset all local data, profile, task & shortcuts |

</details>

## ❓ FAQ

- **Supported browsers (for Auto-Claim)?** Microsoft Edge, Google Chrome, Brave, Vivaldi, and Opera on Windows 10/11. *(Safe Mode works with any default browser, including Firefox.)*
- **Windows Toast not appearing?** Turn on notifications in **Windows Settings -> System -> Notifications** (the app warns you automatically if OS notifications are disabled).
- **"Session expired"?** Epic expires cookies periodically — click **Sign in to Epic Games** on the Dashboard to refresh.

---

## 💬 Feedback & Bug Reports

English & Thai issues are welcome:  
🐛 [**Report a Bug**](https://github.com/xPondDuckz/epic-games-auto-claimer/issues/new?template=bug_report.md) · 💡 [**Request a Feature**](https://github.com/xPondDuckz/epic-games-auto-claimer/issues/new?template=feature_request.md)

---

## 🇹🇭 คู่มือภาษาไทย

> 🇹🇭 พัฒนาโดยคนไทย ([**xPondDuckz**](https://github.com/xPondDuckz)) — โปรแกรม **Open Source 100%** สำหรับ Windows ช่วยติดตามและรับเกมแจกฟรีประจำสัปดาห์บน Epic Games Store โดย **ไม่เก็บรหัสผ่าน ทำงานในเครื่อง 100% และตรวจสอบโค้ดได้ทุกบรรทัด**

### 💡 ที่มาที่ไป
ทุกคืนวันพฤหัสฯ Epic Games จะแจกเกมฟรี 7 วันซึ่งหลายคนมักลืมกดรับ ครั้นจะใช้บอทแจกฟรีทั่วไปก็เสี่ยงเจอไวรัส ขโมยรหัสผ่าน หรือดัก Token Discord (สแปม MrBeast แจกเหรียญ) โปรเจกต์นี้จึงเปิดโค้ดทั้งหมดให้โปร่งใส 100% และเลือกใช้งานได้ 2 โหมดตามความสบายใจ

---

### 🎛️ เลือกใช้งานได้ 2 โหมด (สลับได้ตลอดในหน้าตั้งค่า)

| | 🛡️ โหมดปลอดภัย: แจ้งเตือน + เปิดหน้ากดรับ *(ค่าเริ่มต้น — แนะนำ)* | ⚡ โหมดกดรับอัตโนมัติ (`Auto-Claim`) *(ตัวเลือกเสริม)* |
| :--- | :--- | :--- |
| **การทำงาน** | เช็กเกมฟรีจาก API สาธารณะ แล้วเด้ง **Windows Toast ที่คลิกเปิดหน้าเว็บ Epic ได้ทันที** (หรือส่งลิงก์เข้า Discord) ให้กดรับเองใน 1 คลิก | เปิดเบราว์เซอร์ในเครื่องแบบ **แยกโปรไฟล์** เข้าไปกดรับเกมฟรีให้อัตโนมัติตามเวลาที่ตั้งไว้ |
| **การล็อกอิน** | **ไม่ต้องล็อกอิน** | ล็อกอินครั้งเดียวบนหน้าเว็บ `store.epicgames.com` โดยตรง |
| **กฎของ Epic (ToS)** | **ถูกกฎ 100% (ไม่มีความเสี่ยงโดนแบน)** | ⚠️ การใช้สคริปต์กดรับอัตโนมัติอาจขัดต่อ ToS ของ Epic *(ใช้โดยรับความเสี่ยงเอง)* |
| **แจ้งเตือน Discord** | การ์ดเกมฟรี + ปุ่มลิงก์เปิดหน้าร้านค้า | การ์ดเกมที่รับแล้ว + **แนบภาพแคปหลักฐานการรับเกม** |

---

### ⚡ วิธีติดตั้งและเริ่มใช้งาน (3 ขั้นตอน — ไม่ต้องลง Python)

1. **ดาวน์โหลด** **`EpicAutoClaim-Setup.exe`** จากหน้า [**Releases ล่าสุด**](https://github.com/xPondDuckz/epic-games-auto-claimer/releases/latest) *(หรือเลือก `EpicAutoClaim-GUI-Portable.zip` หากต้องการแบบพกพา)*
2. **ดับเบิลคลิกติดตั้ง** — ติดตั้งลง `%LOCALAPPDATA%\Programs\EpicAutoClaim` ทันที ไม่ต้องขอสิทธิ์ Admin และ **ลบไฟล์ Setup ใน Downloads ทิ้งได้โดยไม่ทำให้โปรแกรมหยุดทำงาน**
3. **เลือก โหมดปลอดภัย** (หรือล็อกอินหากต้องการใช้ Auto-Claim) -> กด **บันทึกและเริ่มทำงานที่ System Tray** (รอบหน้ามีเวอร์ชันใหม่กด **อัปเดตเลย 1 คลิก** ในแอปได้ทันที พร้อมตรวจ SHA-256)

> **หมายเหตุ SmartScreen**: หาก Windows ขึ้นเตือนสีฟ้า *"Windows protected your PC"* (เพราะเป็นแอปฟรี Open Source ที่ไม่ได้ซื้อใบรับรอง Code Signing) ให้กด **More info (ข้อมูลเพิ่มเติม)** -> **Run anyway (เรียกใช้ต่อไป)**

<details>
<summary><b>🐍 รุ่น Portable ZIP &amp; วิธีรันจากโค้ด Python โดยตรง (ไร้ไฟล์ .exe)</b></summary>

- **ตัวติดตั้ง (`EpicAutoClaim-Setup.exe` — ⭐ แนะนำ)**: ดับเบิลคลิกติดตั้งจบ ถอนติดตั้งผ่าน Windows Settings ได้ และอัปเดตในแอปได้ใน 1 คลิก
- **รุ่น Portable (`EpicAutoClaim-GUI-Portable.zip`)**: แตกไฟล์แล้วรันได้เลย ไม่มีเตือน `Temp\_MEI` และเก็บไฟล์ตั้งค่า/ประวัติ/log อย่างเป็นระเบียบใน `%LOCALAPPDATA%\EpicAutoClaim`
- **รันจากโค้ด Python โดยตรง** (ไร้ไฟล์ `.exe` 100%):
  ```powershell
  git clone https://github.com/xPondDuckz/epic-games-auto-claimer.git
  cd epic-games-auto-claimer
  pip install -r requirements.txt
  python epic_claimer.py
  ```

</details>

---

### 📘 ฟีเจอร์และการใช้งานประจำวัน

- **แดชบอร์ด (Dashboard)**: ดูปก **เกมแจกฟรีตอนนี้** + **เกมฟรีสัปดาห์หน้า** สดๆ สลับภาษา **EN | ไทย** ได้ทันที
- **System Tray (ไอคอนตัว `E` มุมขวาล่าง)**: คลิกขวาเพื่อ **ตรวจสอบเกมฟรี**, **เปิดหน้าเกมฟรี Epic ในเบราว์เซอร์**, **ดูประวัติ**, **เปิดโฟลเดอร์ภาพหน้าจอ** หรือ **ตั้งค่า**
- **แจ้งเตือน Discord Webhook + ภาพแคปหลักฐาน *(ไม่บังคับ)***:
  1. ใน Discord: **แก้ไขช่อง -> การเชื่อมต่อ (Integrations) -> Webhooks -> สร้าง Webhook ใหม่ -> คัดลอก URL**
  2. นำไปวางในแท็บ **ตั้งค่า -> Discord Webhook URL** กด **ทดสอบแจ้งเตือน** แล้วกด **บันทึก**
  3. ในโหมด `Auto-Claim` เมื่อรับเกมเสร็จ โปรแกรมจะแคปภาพ **เฉพาะแท็บหน้าเว็บ Epic Store ในเบราว์เซอร์แยกเท่านั้น** (ไม่แคปหน้าจอคอมหรือโปรแกรมอื่นเด็ดขาด) เก็บไว้ใน `screenshots/` (สูงสุด 30 ภาพล่าสุด) และแนบส่งเข้าห้อง Discord ของคุณเป็นหลักฐาน
- **เช็กอัปเดตพร้อมดูรายละเอียด**: ในแท็บ **เกี่ยวกับ -> ตรวจสอบอัปเดต** จะแสดงรายการสิ่งที่อัปเดตใหม่ให้อ่านก่อนโหลด
- **สลับบัญชี / ล้างข้อมูลถอนการติดตั้ง**:
  - ในแอป: แท็บ **บัญชี & รีเซ็ต** -> **สลับบัญชี / ออกจากระบบ** หรือ **รีเซ็ตทั้งหมด & ถอนการติดตั้ง**
  - กรณีลบไฟล์ `.exe` ไปแล้ว รัน 2 คำสั่งนี้ใน PowerShell เพื่อล้างโปรไฟล์และงานตั้งเวลาออกทั้งหมด:
    ```powershell
    Remove-Item -Recurse -Force "$env:USERPROFILE\.epic_auto_claim_profile"
    schtasks /Delete /TN EpicGamesAutoClaimer /F
    ```

---

### 🔒 ความปลอดภัย & ผลสแกน VirusTotal

- **ไม่เก็บรหัสผ่าน & แยกโปรไฟล์เบราว์เซอร์**: เซสชันแยกอยู่ใน `%USERPROFILE%\.epic_auto_claim_profile` ไม่แตะ Chrome/Edge หลักของคุณ
- **ไม่มีสปายแวร์ • ไม่ขุดคริปโต • ปลอด MrBeast แจกเหรียญ**: ต่อเน็ตเฉพาะ `epicgames.com`, `discord.com` (เมื่อคุณใส่ Webhook เอง) และ `api.github.com` (เฉพาะตอนกดปุ่มตรวจสอบอัปเดตเอง)
- **Build อัตโนมัติบน GitHub Actions**: ทุกไฟล์ใน Releases สร้างจากโค้ดเปิดเผยบน GitHub พร้อม `SHA256SUMS.txt` (แอนติไวรัสหลักทั้ง Windows Defender, BitDefender, Kaspersky, ESET, Avast, AVG ผ่านสะอาด 100% และ **VirusTotal Code Insights** ยืนยัน *"No malicious behavior"*)

🐛 [**แจ้งบั๊ก / ปัญหาการใช้งาน**](https://github.com/xPondDuckz/epic-games-auto-claimer/issues/new?template=bug_report.md) · 💡 [**เสนอฟีเจอร์ใหม่**](https://github.com/xPondDuckz/epic-games-auto-claimer/issues/new?template=feature_request.md)

---

<div align="center">
  <strong>Crafted with ❤️ in Thailand 🇹🇭 by <a href="https://github.com/xPondDuckz">xPondDuckz</a></strong><br/>
  <sub>Open Source under the <a href="LICENSE">MIT License</a> • Star ⭐ this repo if it saved you a free game!</sub><br/>
  <sub><i>Unofficial community project — not affiliated with, endorsed by, or sponsored by Epic Games, Inc.</i></sub>
</div>
