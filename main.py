#!/usr/bin/env python
# -*- coding: utf-8 -*-
"""ADB Workflow Studio - entry point.

Run from source:  python main.py
Build one-file:   pyinstaller -F -w main.py
"""
from __future__ import annotations

import sys

from core.paths import ensure_runtime_dirs


def main() -> int:
    ensure_runtime_dirs()
    try:
        from PySide6.QtWidgets import QApplication
        from ui.main_window import run_app
    except ImportError as exc:
        # Friendly message when dependencies are missing in a source run.
        print(f"缺少依赖：{exc}\n请先安装：pip install PySide6 PyYAML", file=sys.stderr)
        try:
            from tkinter import messagebox

            messagebox.showerror(
                "缺少依赖",
                f"缺少依赖：{exc}\n\n请先运行：\npip install PySide6 PyYAML",
            )
        except Exception:
            pass
        return 1
    return run_app()


if __name__ == "__main__":
    sys.exit(main())
