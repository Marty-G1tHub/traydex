"""Verdex 视觉：纸、墨、留白。不靠渐变和装饰，靠比例与字重。"""
from __future__ import annotations

from tkinter import ttk

# 比上一版更沉的纸，避免发灰发廉价
BG = "#EBE8E1"
SURFACE = "#F6F4EE"
INK = "#161513"
MUTED = "#7A756C"
FAINT = "#A8A398"
LINE = "#D4CFC5"
HAIR = "#C9C3B8"
ACCENT = "#243F38"
ACCENT_SOFT = "#E3E8E5"
UPDATE = "#8C4620"
OK = "#3A5A47"
SELECT = "#E4E7E1"


_font_pick_cache: dict[tuple[str, ...], str] = {}


def _pick(*names: str) -> str:
    key = names
    if key in _font_pick_cache:
        return _font_pick_cache[key]
    try:
        import tkinter.font as tkfont

        available = set(tkfont.families())
    except Exception:
        available = set()
    chosen = names[-1]
    for n in names:
        if n in available:
            chosen = n
            break
    _font_pick_cache[key] = chosen
    return chosen


def font_ui(size: int, weight: str = "normal") -> tuple:
    return (_pick("Segoe UI", "Microsoft YaHei UI", "TkDefaultFont"), size, weight)


def font_cjk(size: int, weight: str = "normal") -> tuple:
    return (_pick("Microsoft YaHei UI", "Microsoft YaHei", "Segoe UI"), size, weight)


def font_display(size: int) -> tuple:
    return (_pick("Segoe UI Light", "Segoe UI", "Microsoft YaHei UI"), size)


def font_mono(size: int) -> tuple:
    return (_pick("Cascadia Mono", "Consolas", "Courier New"), size)


def apply(root, style: ttk.Style | None = None) -> ttk.Style:
    root.configure(bg=BG)
    style = style or ttk.Style(root)
    try:
        style.theme_use("clam")
    except Exception:
        pass
    style.configure(".", background=BG, foreground=INK, font=font_cjk(10))
    style.configure("TFrame", background=BG)
    style.configure("Surface.TFrame", background=SURFACE)
    style.configure("TLabel", background=BG, foreground=INK, font=font_cjk(10))
    style.configure(
        "Vertical.TScrollbar",
        background=BG,
        troughcolor=BG,
        bordercolor=BG,
        arrowcolor=FAINT,
        relief="flat",
    )
    style.layout(
        "Quiet.Vertical.TScrollbar",
        [
            (
                "Vertical.Scrollbar.trough",
                {
                    "children": [("Vertical.Scrollbar.thumb", {"expand": 1, "sticky": "nswe"})],
                    "sticky": "ns",
                },
            )
        ],
    )
    style.configure(
        "Quiet.Vertical.TScrollbar",
        background=HAIR,
        troughcolor=BG,
        borderwidth=0,
        relief="flat",
        width=8,
        arrowsize=0,
    )
    return style
