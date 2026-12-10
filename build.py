#!/usr/bin/env python
# -*- coding: utf-8 -*-
"""Build ADBWorkflowStudio.exe (single file, no Python needed on target PC)."""
from __future__ import annotations

import shutil
import subprocess
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parent
NAME = "ADBWorkflowStudio"


def main() -> int:
    try:
        import PyInstaller  # noqa: F401
    except ImportError:
        print("[INFO] PyInstaller not found, installing requirements...")
        subprocess.check_call([sys.executable, "-m", "pip", "install", "-r",
                               str(ROOT / "requirements.txt")])

    sep = ";" if sys.platform == "win32" else ":"
    cmd = [
        sys.executable, "-m", "PyInstaller",
        "-F", "-w", "--clean", "-n", NAME,
        "--add-data", f"config{sep}config",
        "--add-data", f"adb{sep}adb",
        "--add-data", f"plugins{sep}plugins",
        "--hidden-import", "yaml",
        "--hidden-import", "PySide6.QtCore",
        "--hidden-import", "PySide6.QtGui",
        "--hidden-import", "PySide6.QtWidgets",
        "main.py",
    ]
    print("[INFO] " + " ".join(cmd))
    subprocess.check_call(cmd, cwd=str(ROOT))

    exe = ROOT / "dist" / (NAME + (".exe" if sys.platform == "win32" else ""))
    if exe.exists():
        target = ROOT / (NAME + ".exe")
        shutil.copy2(exe, target)
        print(f"[DONE] {target}  ({exe.stat().st_size / 1024 / 1024:.1f} MB)")
    return 0


if __name__ == "__main__":
    sys.exit(main())
