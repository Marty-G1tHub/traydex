#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""Traydex 徽目 — 入口。"""
from __future__ import annotations

import sys
import traceback
from pathlib import Path


def _root() -> Path:
    if getattr(sys, "frozen", False):
        return Path(sys.executable).resolve().parent
    return Path(__file__).resolve().parent


ROOT = _root()
_HERE = Path(__file__).resolve().parent
if str(_HERE) not in sys.path:
    sys.path.insert(0, str(_HERE))

from app.identity import APP_ID, APP_TITLE

LOG = ROOT / f"{APP_ID}-error.log"


def _enable_dpi() -> None:
    """系统 DPI。必须在创建窗口之前调用。不用 Per-Monitor V2。"""
    try:
        import ctypes

        try:
            ctypes.windll.shcore.SetProcessDpiAwareness(1)
        except Exception:
            ctypes.windll.user32.SetProcessDPIAware()
    except Exception:
        pass


def _icon() -> Path | None:
    if getattr(sys, "frozen", False):
        candidate = Path(getattr(sys, "_MEIPASS", "")) / "tray.ico"
    else:
        candidate = _HERE / "tray.ico"
    return candidate if candidate.is_file() else None


def main() -> int:
    try:
        _enable_dpi()
        from app.gui import App

        window = App()
        icon = _icon()
        if icon is not None:
            try:
                window.iconbitmap(str(icon))
            except Exception:
                pass
        window.mainloop()
        return 0
    except Exception as exc:
        try:
            LOG.write_text(traceback.format_exc(), encoding="utf-8")
        except Exception:
            pass
        try:
            import tkinter as tk
            from tkinter import messagebox

            root = tk.Tk()
            root.withdraw()
            messagebox.showerror(APP_TITLE, f"启动失败:\n{exc}\n\n{LOG}")
            root.destroy()
        except Exception:
            traceback.print_exc()
        return 1


if __name__ == "__main__":
    raise SystemExit(main())
