"""Build the downloadable desktop app for the OS this runs on (PyInstaller), packaged for
upload. Players don't need Python.

    python build_desktop.py        ->  build/downloads/PigeonLoss-<OS>.zip / .tar.gz

  Windows  PigeonLoss-Windows.zip          PigeonLoss.exe (one file, double-click it)
  macOS    PigeonLoss-macOS-<arch>.zip     PigeonLoss.app (unsigned: right-click > Open the first time)
  Linux    PigeonLoss-Linux.tar.gz         PigeonLoss (one file: run ./PigeonLoss)

PyInstaller can't cross-compile, so each OS's build has to run on that OS: the GitHub
Actions workflow (.github/workflows/downloads.yml) does all three and attaches them to a
GitHub Release.
"""
from __future__ import annotations

import os
import platform
import shutil
import subprocess
import sys
import tarfile
import zipfile
from pathlib import Path

ROOT = Path(__file__).resolve().parent
OUT = ROOT / "build" / "downloads"
WORK = ROOT / "build" / "pyinstaller"
NAME = "PigeonLoss"


def main() -> None:
    try:
        import PyInstaller  # noqa: F401
    except ImportError:
        subprocess.check_call([sys.executable, "-m", "pip", "install", "pyinstaller"])
    OUT.mkdir(parents=True, exist_ok=True)
    shutil.rmtree(WORK, ignore_errors=True)
    mac = sys.platform == "darwin"
    args = [
        sys.executable, "-m", "PyInstaller", str(ROOT / "main.py"),
        "--name", NAME, "--noconfirm", "--clean", "--windowed",
        "--onedir" if mac else "--onefile",  # a Mac app is a folder bundle anyway
        "--add-data", f"{ROOT / 'image.png'}{os.pathsep}.",  # the easter egg's picture
        "--add-data", f"{ROOT / 'assets' / 'icon' / 'icon.png'}{os.pathsep}assets/icon",  # the window icon
        "--distpath", str(WORK / "dist"), "--workpath", str(WORK / "work"), "--specpath", str(WORK),
    ]
    if mac:
        args += ["--osx-bundle-identifier", "io.github.camhack.pigeonloss",
                 "--icon", str(ROOT / "assets" / "icon" / "icon.icns")]
    elif sys.platform == "win32":
        args += ["--icon", str(ROOT / "assets" / "icon" / "icon.ico")]  # the .exe's icon
    subprocess.check_call(args, cwd=ROOT)

    dist = WORK / "dist"
    if sys.platform == "win32":
        target = OUT / f"{NAME}-Windows.zip"
        with zipfile.ZipFile(target, "w", zipfile.ZIP_DEFLATED) as z:
            z.write(dist / f"{NAME}.exe", f"{NAME}.exe")
    elif mac:
        arch = "AppleSilicon" if platform.machine() == "arm64" else "Intel"
        target = OUT / f"{NAME}-macOS-{arch}.zip"
        target.unlink(missing_ok=True)
        # ditto keeps the bundle's symlinks and permissions (a plain zip would break the app)
        subprocess.check_call(["ditto", "-c", "-k", "--keepParent", str(dist / f"{NAME}.app"), str(target)])
    else:
        target = OUT / f"{NAME}-Linux.tar.gz"
        with tarfile.open(target, "w:gz") as t:
            t.add(dist / NAME, NAME)  # keeps the executable bit
    print(f"\nBuilt {target}  ({target.stat().st_size / 1e6:.1f} MB)")


if __name__ == "__main__":
    main()
