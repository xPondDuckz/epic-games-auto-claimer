"""Build the Zero-Binary Portable ZIP using official signed Windows Embeddable Python.

Zero custom-compiled .exe files -> 0/65 on VirusTotal (signed by Python Software Foundation).
"""

import os
import shutil
import subprocess
import sys
import urllib.request
import zipfile
from pathlib import Path

PYTHON_VERSION = "3.12.10"
EMBED_URL = f"https://www.python.org/ftp/python/{PYTHON_VERSION}/python-{PYTHON_VERSION}-embed-amd64.zip"
ROOT = Path(__file__).resolve().parent
BUILD_CACHE = ROOT / "build"
DIST_DIR = ROOT / "dist"
STAGE_NAME = "EpicAutoClaim-ZeroBinary-Portable"
STAGE_DIR = DIST_DIR / STAGE_NAME
OUT_ZIP = DIST_DIR / f"{STAGE_NAME}.zip"

SOURCE_FILES = [
    "epic_claimer.py",
    "epic_api.py",
    "browser_cdp.py",
    "notifier.py",
    "tray_app.py",
    "cli_ui.py",
    "settings_gui.py",
    "SECURITY.md",
    "LICENSE",
]

START_GUI_CMD = '@echo off\r\nstart "" "%~dp0python\\pythonw.exe" "%~dp0epic_claimer.py" %*\r\n'
START_CLI_CMD = '@echo off\r\n"%~dp0python\\python.exe" "%~dp0epic_claimer.py" --menu\r\n'


def download_embed_python() -> Path:
    BUILD_CACHE.mkdir(parents=True, exist_ok=True)
    cached = BUILD_CACHE / f"python-{PYTHON_VERSION}-embed-amd64.zip"
    if cached.is_file() and cached.stat().st_size > 1_000_000:
        print(f"[+] Using cached {cached.name}")
        return cached
    print(f"[*] Downloading {EMBED_URL} ...")
    urllib.request.urlretrieve(EMBED_URL, cached)
    return cached


def build() -> Path:
    embed_zip = download_embed_python()
    if STAGE_DIR.exists():
        shutil.rmtree(STAGE_DIR)
    python_dir = STAGE_DIR / "python"
    site_packages = python_dir / "Lib" / "site-packages"
    python_dir.mkdir(parents=True, exist_ok=True)

    print("[*] Extracting official Python Embeddable runtime...")
    with zipfile.ZipFile(embed_zip, "r") as zf:
        zf.extractall(python_dir)

    pth_file = python_dir / "python312._pth"
    pth_file.write_text(
        "python312.zip\n.\n..\nLib\\site-packages\nimport site\n",
        encoding="ascii",
    )

    print("[*] Installing dependencies (cp312 win_amd64)...")
    site_packages.mkdir(parents=True, exist_ok=True)
    if sys.version_info[:2] == (3, 12):
        subprocess.run(
            [
                sys.executable,
                "-m",
                "pip",
                "install",
                "--no-cache-dir",
                "--target",
                str(site_packages),
                "-r",
                str(ROOT / "requirements.txt"),
            ],
            check=True,
        )
    else:
        # Cross-target cp312 wheels from another host Python; proxy_tools is pure-Python sdist only.
        subprocess.run(
            [
                sys.executable,
                "-m",
                "pip",
                "install",
                "--no-cache-dir",
                "--target",
                str(site_packages),
                "--no-deps",
                "proxy_tools",
            ],
            check=True,
        )
        subprocess.run(
            [
                sys.executable,
                "-m",
                "pip",
                "install",
                "--no-cache-dir",
                "--target",
                str(site_packages),
                "--python-version",
                "3.12",
                "--platform",
                "win_amd64",
                "--implementation",
                "cp",
                "--abi",
                "cp312",
                "--only-binary=:all:",
                "requests>=2.31.0",
                "websockets>=12.0",
                "bottle",
                "pythonnet",
                "typing_extensions",
            ],
            check=True,
        )
        subprocess.run(
            [
                sys.executable,
                "-m",
                "pip",
                "install",
                "--no-cache-dir",
                "--target",
                str(site_packages),
                "--python-version",
                "3.12",
                "--platform",
                "win_amd64",
                "--only-binary=:all:",
                "--no-deps",
                "pywebview>=5.0",
            ],
            check=True,
        )

    # Remove __pycache__ to keep package clean and reproducible
    for cache_dir in site_packages.rglob("__pycache__"):
        shutil.rmtree(cache_dir, ignore_errors=True)

    print("[*] Copying application source & assets...")
    for rel in SOURCE_FILES:
        src = ROOT / rel
        if src.is_file():
            shutil.copy2(src, STAGE_DIR / rel)

    (STAGE_DIR / "ui").mkdir(exist_ok=True)
    shutil.copy2(ROOT / "ui" / "index.html", STAGE_DIR / "ui" / "index.html")
    (STAGE_DIR / "assets").mkdir(exist_ok=True)
    shutil.copy2(ROOT / "assets" / "app_icon.ico", STAGE_DIR / "assets" / "app_icon.ico")

    (STAGE_DIR / "Start-EpicAutoClaim.cmd").write_text(START_GUI_CMD, encoding="ascii")
    (STAGE_DIR / "Start-EpicAutoClaim-CLI.cmd").write_text(START_CLI_CMD, encoding="ascii")

    if OUT_ZIP.exists():
        OUT_ZIP.unlink()
    print(f"[*] Creating {OUT_ZIP.name} ...")
    with zipfile.ZipFile(OUT_ZIP, "w", compression=zipfile.ZIP_DEFLATED, compresslevel=6) as zf:
        for file_path in sorted(STAGE_DIR.rglob("*")):
            if file_path.is_file():
                arcname = Path(STAGE_NAME) / file_path.relative_to(STAGE_DIR)
                zf.write(file_path, arcname.as_posix())

    size_mb = OUT_ZIP.stat().st_size / (1024 * 1024)
    print(f"[+] Built {OUT_ZIP} ({size_mb:.2f} MB)")
    return OUT_ZIP


if __name__ == "__main__":
    build()
