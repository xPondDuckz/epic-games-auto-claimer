"""SHA-256 verified in-app updater and install-location helpers (stdlib + requests only)."""

import hashlib
import os
import re
import subprocess
import sys
import tempfile

ALLOWED_RELEASE_PREFIX = "https://github.com/xPondDuckz/epic-games-auto-claimer/releases/download/"
SETUP_ASSET_NAME = "EpicAutoClaim-Setup.exe"
PORTABLE_ASSET_NAME = "EpicAutoClaim-GUI-Portable.zip"
CHECKSUMS_ASSET_NAME = "SHA256SUMS.txt"


def is_allowed_release_url(url):
    """Ensure download URLs strictly point to this repo's GitHub Releases download path."""
    text = str(url or "").strip()
    if not text.startswith(ALLOWED_RELEASE_PREFIX):
        return False
    # Disallow path traversal or query/fragment tricks
    if ".." in text or "\r" in text or "\n" in text:
        return False
    return True


def is_installed_copy(app_dir=None, frozen=None, localappdata=None):
    """Return True when running from the per-user Inno Setup install directory."""
    is_frozen = getattr(sys, "frozen", False) if frozen is None else bool(frozen)
    if not is_frozen:
        return False
    base = app_dir or (os.path.dirname(sys.executable) if getattr(sys, "frozen", False) else os.path.dirname(os.path.abspath(__file__)))
    if not base:
        return False
    norm_base = os.path.normcase(os.path.abspath(base))
    la = os.environ.get("LOCALAPPDATA", "") if localappdata is None else localappdata
    if la:
        expected = os.path.normcase(os.path.abspath(os.path.join(la, "Programs", "EpicAutoClaim")))
        if norm_base == expected:
            return True
    return os.path.isfile(os.path.join(base, "unins000.exe"))


def is_risky_portable_location(app_dir=None, frozen=None, localappdata=None, userprofile=None, temp_dir=None):
    """Return True when frozen Portable build is running inside Downloads or Temp (risk of accidental deletion)."""
    is_frozen = getattr(sys, "frozen", False) if frozen is None else bool(frozen)
    if not is_frozen:
        return False
    if is_installed_copy(app_dir=app_dir, frozen=is_frozen, localappdata=localappdata):
        return False
    base = app_dir or (os.path.dirname(sys.executable) if getattr(sys, "frozen", False) else os.path.dirname(os.path.abspath(__file__)))
    if not base:
        return False
    norm_base = os.path.normcase(os.path.abspath(base))

    risky_roots = []
    up = os.environ.get("USERPROFILE", os.path.expanduser("~")) if userprofile is None else userprofile
    if up:
        risky_roots.append(os.path.join(up, "Downloads"))
    td = tempfile.gettempdir() if temp_dir is None else temp_dir
    if td:
        risky_roots.append(td)
    for root in risky_roots:
        norm_root = os.path.normcase(os.path.abspath(root))
        if norm_base == norm_root or norm_base.startswith(norm_root + os.sep):
            return True
    return False


def parse_sha256sums(text):
    """Parse standard '<64-hex>  <filename>' checksum lines into {filename: lowercase_hex}."""
    mapping = {}
    for raw_line in str(text or "").splitlines():
        line = raw_line.strip()
        if not line:
            continue
        match = re.match(r"^([0-9a-fA-F]{64})\s+\*?(.+)$", line)
        if match:
            digest = match.group(1).lower()
            filename = os.path.basename(match.group(2).strip())
            if filename:
                mapping[filename] = digest
    return mapping


def verify_file_sha256(file_path, expected_hex):
    """Compute streaming SHA-256 of file_path and compare against expected_hex."""
    expected = str(expected_hex or "").strip().lower()
    if not re.match(r"^[0-9a-f]{64}$", expected):
        return False
    if not file_path or not os.path.isfile(file_path):
        return False
    h = hashlib.sha256()
    with open(file_path, "rb") as fh:
        while True:
            chunk = fh.read(65536)
            if not chunk:
                break
            h.update(chunk)
    return h.hexdigest().lower() == expected


def extract_release_assets(payload):
    """Extract allowlisted installer, portable zip, and SHA256SUMS URLs from GitHub Release JSON."""
    assets = {"setup_url": "", "portable_url": "", "checksums_url": ""}
    if not isinstance(payload, dict):
        return assets
    for item in payload.get("assets") or []:
        if not isinstance(item, dict):
            continue
        name = str(item.get("name") or "").strip()
        url = str(item.get("browser_download_url") or "").strip()
        if not is_allowed_release_url(url):
            continue
        if name == SETUP_ASSET_NAME:
            assets["setup_url"] = url
        elif name == PORTABLE_ASSET_NAME:
            assets["portable_url"] = url
        elif name == CHECKSUMS_ASSET_NAME:
            assets["checksums_url"] = url
    return assets


def _download_file(url, dest_path, timeout=60):
    import requests

    with requests.get(url, stream=True, timeout=timeout, headers={"User-Agent": "EpicAutoClaim-Updater"}) as resp:
        if resp.status_code != 200:
            raise RuntimeError(f"Download failed (HTTP {resp.status_code})")
        with open(dest_path, "wb") as fh:
            for chunk in resp.iter_content(chunk_size=65536):
                if chunk:
                    fh.write(chunk)


def _ps_single_quote(val):
    return "'" + str(val).replace("'", "''") + "'"


def _build_portable_swap_script(zip_path, target_dir, current_pid):
    """Build the detached PowerShell script that stops matching processes, extracts ZIP, and relaunches."""
    exe_path = os.path.join(target_dir, "EpicAutoClaim-GUI.exe")
    stage_dir = os.path.join(os.path.dirname(zip_path), "extracted")
    dst_norm = os.path.normpath(target_dir).rstrip("\\/") + "\\"
    return (
        "$ErrorActionPreference = 'Stop'\n"
        f"$dst = {_ps_single_quote(target_dir)}\n"
        f"$dstPrefix = {_ps_single_quote(dst_norm)}\n"
        f"$currentPid = {int(current_pid)}\n"
        "$wasTray = $false\n"
        "$procs = @(Get-CimInstance Win32_Process -Filter \"Name='EpicAutoClaim-GUI.exe'\" -ErrorAction SilentlyContinue | Where-Object {\n"
        "  $_.ExecutablePath -and $_.ExecutablePath.StartsWith($dstPrefix, [System.StringComparison]::OrdinalIgnoreCase)\n"
        "})\n"
        "foreach ($p in $procs) {\n"
        "  if ($p.CommandLine -like '*--tray*') { $wasTray = $true }\n"
        "  Stop-Process -Id $p.ProcessId -Force -ErrorAction SilentlyContinue\n"
        "}\n"
        "for ($i = 0; $i -lt 40; $i++) {\n"
        "  $selfAlive = Get-Process -Id $currentPid -ErrorAction SilentlyContinue\n"
        "  $remaining = @(Get-CimInstance Win32_Process -Filter \"Name='EpicAutoClaim-GUI.exe'\" -ErrorAction SilentlyContinue | Where-Object {\n"
        "    $_.ExecutablePath -and $_.ExecutablePath.StartsWith($dstPrefix, [System.StringComparison]::OrdinalIgnoreCase)\n"
        "  })\n"
        "  if (-not $selfAlive -and $remaining.Count -eq 0) { break }\n"
        "  Start-Sleep -Milliseconds 250\n"
        "}\n"
        f"$zip = {_ps_single_quote(zip_path)}\n"
        f"$stage = {_ps_single_quote(stage_dir)}\n"
        "if (Test-Path $stage) { Remove-Item -Recurse -Force $stage }\n"
        "Expand-Archive -Path $zip -DestinationPath $stage -Force\n"
        "$inner = Join-Path $stage 'EpicAutoClaim-GUI-Portable'\n"
        "$src = if (Test-Path $inner) { $inner } else { $stage }\n"
        "Copy-Item -Path (Join-Path $src '*') -Destination $dst -Recurse -Force\n"
        f"$exe = {_ps_single_quote(exe_path)}\n"
        "if (Test-Path $exe) {\n"
        "  if ($wasTray) { Start-Process -FilePath $exe -ArgumentList '--tray' -WorkingDirectory $dst }\n"
        "  Start-Process -FilePath $exe -ArgumentList '--settings' -WorkingDirectory $dst\n"
        "}\n"
        f"Remove-Item -Recurse -Force {_ps_single_quote(os.path.dirname(zip_path))} -ErrorAction SilentlyContinue\n"
    )


def _launch_portable_swap(zip_path, target_dir, current_pid):
    """Spawn a detached PowerShell helper that waits for exit, extracts verified ZIP, and relaunches."""
    script_path = os.path.join(os.path.dirname(zip_path), "apply_update.ps1")
    ps_script = _build_portable_swap_script(zip_path, target_dir, current_pid)
    with open(script_path, "w", encoding="utf-8") as fh:
        fh.write(ps_script)
    flags = getattr(subprocess, "CREATE_NO_WINDOW", 0) | getattr(subprocess, "DETACHED_PROCESS", 0)
    subprocess.Popen(
        ["powershell.exe", "-NoProfile", "-ExecutionPolicy", "Bypass", "-File", script_path],
        creationflags=flags,
        close_fds=True,
    )


def download_and_apply_update(release_info, app_dir=None, installed=None, timeout=90):
    """Download update asset + SHA256SUMS.txt, verify SHA-256, and launch installer/swapper.

    Returns {"ok": True, "mode": "installer"|"portable", "version": tag} on success,
    or {"ok": False, "error": "..."} on failure (without modifying the current app).
    """
    if not getattr(sys, "frozen", False) and installed is None:
        return {"ok": False, "error": "In-app update is only available in packaged Windows builds."}

    assets = (release_info or {}).get("assets") or {}
    tag = str((release_info or {}).get("latest") or "latest").strip()
    checksums_url = str(assets.get("checksums_url") or "").strip()
    use_installer = is_installed_copy(app_dir=app_dir) if installed is None else bool(installed)

    if use_installer and assets.get("setup_url"):
        asset_name = SETUP_ASSET_NAME
        asset_url = str(assets["setup_url"]).strip()
        mode = "installer"
    elif assets.get("portable_url"):
        asset_name = PORTABLE_ASSET_NAME
        asset_url = str(assets["portable_url"]).strip()
        mode = "portable"
    else:
        return {"ok": False, "error": "No compatible download asset found in this GitHub Release."}

    if not is_allowed_release_url(asset_url) or not is_allowed_release_url(checksums_url):
        return {"ok": False, "error": "Update URL blocked: missing allowlisted GitHub Release or SHA256SUMS.txt."}

    safe_tag = re.sub(r"[^0-9A-Za-z._-]", "_", tag)
    work_dir = tempfile.mkdtemp(prefix=f"EpicAutoClaim-Update-{safe_tag}-")
    checksums_path = os.path.join(work_dir, CHECKSUMS_ASSET_NAME)
    asset_path = os.path.join(work_dir, asset_name)

    try:
        _download_file(checksums_url, checksums_path, timeout=30)
        with open(checksums_path, "r", encoding="utf-8", errors="replace") as fh:
            sums = parse_sha256sums(fh.read())
        expected_hash = sums.get(asset_name)
        if not expected_hash:
            return {"ok": False, "error": f"SHA-256 entry for {asset_name} not found in SHA256SUMS.txt."}

        _download_file(asset_url, asset_path, timeout=timeout)
        if not verify_file_sha256(asset_path, expected_hash):
            try:
                os.remove(asset_path)
            except OSError:
                pass
            return {"ok": False, "error": "SHA-256 checksum mismatch! Update aborted for security."}

        if mode == "installer":
            flags = getattr(subprocess, "CREATE_NO_WINDOW", 0) | getattr(subprocess, "DETACHED_PROCESS", 0)
            subprocess.Popen(
                [asset_path, "/VERYSILENT", "/SUPPRESSMSGBOXES", "/NORESTART", "/CLOSEAPPLICATIONS"],
                creationflags=flags,
                close_fds=True,
            )
        else:
            target_dir = app_dir or os.path.dirname(sys.executable)
            _launch_portable_swap(asset_path, target_dir, os.getpid())

        return {"ok": True, "mode": mode, "version": tag}
    except Exception as exc:
        return {"ok": False, "error": str(exc)}
