r"""
Builds:
  1. docs/Wingame-logo.ico (multi-res Windows icon from Wingame-logo.png)
  2. dist/Wingame/Wingame.exe (--onedir build, fast startup, UAC Admin)
  3. dist/Wingame_Installer.exe (standalone Setup wizard installing to C:\Program Files (x86)\VIT THEO\Wingame)
"""

import os
import sys
import shutil
import zipfile
import subprocess
from PIL import Image, ImageDraw

ROOT = os.path.dirname(os.path.abspath(__file__))
LOGO_PNG = os.path.join(ROOT, "docs", "screenshots", "Wingame-logo.png")
LOGO_ICO = os.path.join(ROOT, "docs", "Wingame-logo.ico")
BUILD_DIR = os.path.join(ROOT, "build")
DIST_DIR = os.path.join(ROOT, "dist")
WINGAME_ONEDIR = os.path.join(DIST_DIR, "Wingame")
PAYLOAD_ZIP = os.path.join(BUILD_DIR, "wingame_payload.zip")


def generate_ico():
    print("[1/4] Generating multi-resolution Wingame-logo.ico...")
    img = Image.open(LOGO_PNG).convert("RGBA")
    size = min(img.size)
    # Center-crop to square
    left = (img.width - size) // 2
    top = (img.height - size) // 2
    img = img.crop((left, top, left + size, top + size)).resize((256, 256), Image.Resampling.LANCZOS)

    # Apply smooth rounded mask
    mask = Image.new("L", (256, 256), 0)
    draw = ImageDraw.Draw(mask)
    draw.rounded_rectangle((0, 0, 255, 255), radius=56, fill=255)
    rounded = Image.new("RGBA", (256, 256), (0, 0, 0, 0))
    rounded.paste(img, (0, 0), mask)

    os.makedirs(os.path.dirname(LOGO_ICO), exist_ok=True)
    rounded.save(
        LOGO_ICO,
        format="ICO",
        sizes=[(16, 16), (24, 24), (32, 32), (48, 48), (64, 64), (128, 128), (256, 256)],
    )
    print(f"    -> Saved {LOGO_ICO}")


def build_wingame_onedir():
    print("[2/4] Building Wingame (--onedir, NOT --onefile)...")
    if os.path.exists(WINGAME_ONEDIR):
        shutil.rmtree(WINGAME_ONEDIR, ignore_errors=True)

    cmd = [
        sys.executable, "-m", "PyInstaller",
        "--noconfirm",
        "--clean",
        "--onedir",
        "--windowed",
        "--uac-admin",
        "--name", "Wingame",
        "--icon", LOGO_ICO,
        "--add-data", f"{LOGO_PNG};docs/screenshots",
        "--collect-submodules", "core",
        "--collect-submodules", "ui",
        os.path.join(ROOT, "main.py"),
    ]
    subprocess.run(cmd, cwd=ROOT, check=True)
    assert os.path.exists(os.path.join(WINGAME_ONEDIR, "Wingame.exe")), "Wingame.exe missing!"
    print(f"    -> Built {WINGAME_ONEDIR}")


def pack_payload_zip():
    print("[3/4] Compressing --onedir payload into wingame_payload.zip...")
    os.makedirs(BUILD_DIR, exist_ok=True)
    if os.path.exists(PAYLOAD_ZIP):
        os.remove(PAYLOAD_ZIP)

    file_count = 0
    with zipfile.ZipFile(PAYLOAD_ZIP, "w", compression=zipfile.ZIP_DEFLATED, compresslevel=6) as zf:
        for dirpath, _dirnames, filenames in os.walk(WINGAME_ONEDIR):
            for fn in filenames:
                full = os.path.join(dirpath, fn)
                arcname = os.path.relpath(full, WINGAME_ONEDIR)
                zf.write(full, arcname)
                file_count += 1

    size_mb = os.path.getsize(PAYLOAD_ZIP) / (1024 * 1024)
    print(f"    -> Packed {file_count} files ({size_mb:.1f} MB) into {PAYLOAD_ZIP}")


def build_installer_exe():
    print("[4/4] Building standalone Wingame_Installer.exe...")
    cmd = [
        sys.executable, "-m", "PyInstaller",
        "--noconfirm",
        "--clean",
        "--onefile",
        "--windowed",
        "--uac-admin",
        "--name", "Wingame_Installer",
        "--icon", LOGO_ICO,
        "--add-data", f"{PAYLOAD_ZIP};.",
        "--add-data", f"{LOGO_PNG};.",
        "--add-data", f"{LOGO_ICO};.",
        "--exclude-module", "PyQt6",
        "--exclude-module", "PIL",
        "--exclude-module", "psutil",
        os.path.join(ROOT, "installer_app.py"),
    ]
    subprocess.run(cmd, cwd=ROOT, check=True)
    out_exe = os.path.join(DIST_DIR, "Wingame_Installer.exe")
    assert os.path.exists(out_exe), "Wingame_Installer.exe missing!"
    size_mb = os.path.getsize(out_exe) / (1024 * 1024)
    print(f"\n✓ SUCCESS! Installer ready: {out_exe} ({size_mb:.1f} MB)")


if __name__ == "__main__":
    generate_ico()
    build_wingame_onedir()
    pack_payload_zip()
    build_installer_exe()
