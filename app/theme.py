"""纸、墨、留白。色值只出现在这里，界面只引用令牌名。

2026-12-24 五层令牌定版：14 色不变；间距落九阶；按钮与输入圆角 6、
卡片圆角 12、1px 墨线无阴影；控件触控高不低于 44；字重只用 400/600
（Tk 无 500 档，bold 即 600 一档）。
"""
from __future__ import annotations

from tkinter import ttk

# 14 色锁死。色值只许出现在这里。
BG = "#EBE8E1"
SURFACE = "#F6F4EE"
INK = "#161513"
MUTED = "#7A756C"
FAINT = "#A8A398"
LINE = "#D4CFC5"
HAIR = "#C9C3B8"
ACCENT = "#243F38"
ACCENT_SOFT = "#E3E8E5"
ON_ACCENT = "#F4F1EA"
ACCENT_HOVER = "#1B322C"
UPDATE = "#8C4620"
OK = "#3A5A47"
SELECT = "#E4E7E1"

# 间距九阶。所有间距令牌只取阶梯值。
SPACE_SCALE = (4, 8, 12, 16, 24, 32, 48, 64, 96)

# 尺寸令牌。控件等高取触控下限，按钮、芯片、搜索框同高。
CONTROL_H = 44
TOUCH_MIN = 44
RADIUS_CONTROL = 6
RADIUS_CARD = 12
WINDOW_W = 1220
WINDOW_H = 760
WINDOW_MIN_W = 980
WINDOW_MIN_H = 600
DETAIL_W = 300
DETAIL_PAD = 24
DETAIL_WRAP = DETAIL_W - DETAIL_PAD * 2
ROW_H = 56
ROW_NAME_Y = 18
ROW_PAIR_Y = 40
STATE_COL_W = 96
SELECT_BAR_W = 3
HOVER_BAR_W = 2
HAIRLINE = 1
SEARCH_W = 22
SCROLLBAR_W = 8
VERSION_LABEL_W = 40
AUTO_SCAN_MS = 280
ERROR_MAX = 90

# 间距令牌。
PAGE_PAD = 32
HEAD_TOP = 24
HEAD_BOTTOM = 12
TOOL_TOP = 12
TOOL_BOTTOM = 12
BUSY_GAP = 12
FOOT_TOP = 4
FOOT_BOTTOM = 16
LAYER_GAP = 12
SECONDARY_GAP = 16
ROW_PAD_L = 24
ROW_PAD_R = 16
BTN_X = 16
GHOST_X = 12
CHIP_X = 12
TOOL_GAP = 8
CHIP_GAP = 12

# 字号令牌。
TYPE_DISPLAY = 26
TYPE_TITLE = 15
TYPE_ROW_NAME = 11
TYPE_BODY = 10
TYPE_CAPTION = 9
TYPE_MONO = 9
TYPE_MONO_DETAIL = 10
TYPE_MONO_PATH = 8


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
    for name in names:
        if name in available:
            chosen = name
            break
    _font_pick_cache[key] = chosen
    return chosen


def font_ui(size: int, weight: str = "normal") -> tuple:
    return (_pick("Segoe UI", "Microsoft YaHei UI", "TkDefaultFont"), size, weight)


def font_cjk(size: int, weight: str = "normal") -> tuple:
    return (_pick("Microsoft YaHei UI", "Microsoft YaHei", "Segoe UI"), size, weight)


def font_display(size: int) -> tuple:
    return (_pick("Segoe UI", "Microsoft YaHei UI", "TkDefaultFont"), size)


def font_mono(size: int, weight: str = "normal") -> tuple:
    return (_pick("Cascadia Mono", "Consolas", "Courier New"), size, weight)


def apply(root, style: ttk.Style | None = None) -> ttk.Style:
    root.configure(bg=BG)
    style = style or ttk.Style(root)
    try:
        style.theme_use("clam")
    except Exception:
        pass
    style.configure(".", background=BG, foreground=INK, font=font_cjk(TYPE_BODY))
    style.configure("TFrame", background=BG)
    style.configure("Surface.TFrame", background=SURFACE)
    style.configure("TLabel", background=BG, foreground=INK, font=font_cjk(TYPE_BODY))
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
        troughcolor=SURFACE,
        borderwidth=0,
        relief="flat",
        width=SCROLLBAR_W,
        arrowsize=0,
    )
    return style
