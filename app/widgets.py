"""自绘控件。颜色只引用 theme 令牌；按钮、芯片、搜索框圆角 6，触控高不低于 44。"""
from __future__ import annotations

import math
import tkinter as tk
import tkinter.font as tkfont
from typing import Callable, Optional

from . import records, theme

_PRESS_MS = 90
_SEARCH_DEBOUNCE_MS = 80
_font_obj_cache: dict = {}


def _text_width(text: str, font_spec, widget) -> int:
    root = widget.winfo_toplevel()
    spec_key = tuple(font_spec) if isinstance(font_spec, (list, tuple)) else font_spec
    key = (str(root), spec_key)
    font = _font_obj_cache.get(key)
    if font is not None:
        try:
            return font.measure(text)
        except tk.TclError:
            font = None
    font = tkfont.Font(master=root, font=font_spec)
    _font_obj_cache[key] = font
    return font.measure(text)


def _parent_bg(master, fallback: str) -> str:
    try:
        return str(master.cget("bg"))
    except Exception:
        return fallback


def _rounded_rect(canvas, x1, y1, x2, y2, radius, *, fill, outline, width=1, tags=()):
    """圆角矩形。Tk 无抗锯齿，逐点连弧；描边恒 1px，无阴影。"""
    r = max(0.0, min(float(radius), (x2 - x1) / 2, (y2 - y1) / 2))
    points = []
    corners = (
        (x2 - r, y1 + r, -90),
        (x2 - r, y2 - r, 0),
        (x1 + r, y2 - r, 90),
        (x1 + r, y1 + r, 180),
    )
    for cx, cy, start in corners:
        for step in range(7):
            angle = math.radians(start + step * 15)
            points.extend((cx + r * math.cos(angle), cy + r * math.sin(angle)))
    return canvas.create_polygon(
        points, fill=fill, outline=outline, width=width, tags=tags
    )


def apply_card_corners(card, *, outside: str, line: str, radius: int) -> None:
    """给方形书页容器盖四角：角外填窗口底色，弧线 1px 墨线，卡片圆角。"""
    r = radius
    for relx, rely, anchor, start in (
        (0, 0, "nw", 90),
        (1, 0, "ne", 0),
        (1, 1, "se", 270),
        (0, 1, "sw", 180),
    ):
        corner = tk.Canvas(
            card, width=r, height=r, bg=outside, bd=0, highlightthickness=0,
            takefocus=False,
        )
        # 弧外区域：整角填底色，再用容器面色圆扇盖回弧内，只留弧外底色。
        corner.create_oval(
            (0 if relx == 0 else -r),
            (0 if rely == 0 else -r),
            (2 * r if relx == 0 else r),
            (2 * r if rely == 0 else r),
            fill=theme.SURFACE,
            outline="",
        )
        corner.create_arc(
            (0 if relx == 0 else -r),
            (0 if rely == 0 else -r),
            (2 * r if relx == 0 else r),
            (2 * r if rely == 0 else r),
            start=start,
            extent=90,
            style="arc",
            outline=line,
            width=theme.HAIRLINE,
        )
        corner.place(relx=relx, rely=rely, anchor=anchor)
        tk.Misc.lift(corner)


def state_color(state: str) -> str:
    """列表、册页、状态字共用这一处颜色。"""
    if state == "已消失":
        return theme.UPDATE
    if state == "还在":
        return theme.OK
    return theme.MUTED


class FlatButton(tk.Canvas):
    """普通 / ghost / accent，圆角 6 自绘。按下后松开且指针仍在按钮内才执行。"""

    def __init__(
        self,
        master,
        text: str,
        command: Optional[Callable] = None,
        *,
        accent: bool = False,
        ghost: bool = False,
        fixed_h: Optional[int] = None,
        base_bg: Optional[str] = None,
        hover_fg: Optional[str] = None,
        text_padx: Optional[int] = None,
        anchor: str = "center",
    ) -> None:
        self._cmd = command
        self._accent = accent
        self._ghost = ghost
        self._enabled = True
        self._hover = False
        self._pressed = False
        self._active = False
        self._focused = False
        self._base_bg = base_bg or _parent_bg(master, theme.BG)
        self._hover_fg = hover_fg
        self._text = text
        self._fg = theme.INK
        self._anchor = anchor
        self._font = theme.font_cjk(theme.TYPE_CAPTION if ghost else theme.TYPE_BODY)
        padx = text_padx if text_padx is not None else (theme.GHOST_X if ghost else theme.BTN_X)
        self._padx = padx
        height = fixed_h if fixed_h is not None else theme.TOUCH_MIN
        super().__init__(
            master,
            width=_text_width(text, self._font, master) + padx * 2 + 2,
            height=height,
            bg=self._base_bg,
            bd=0,
            highlightthickness=0,
            cursor="hand2",
            takefocus=True,
        )
        self.bind("<ButtonPress-1>", self._press)
        self.bind("<ButtonRelease-1>", self._release)
        self.bind("<Enter>", self._in)
        self.bind("<Leave>", self._out)
        self.bind("<Configure>", lambda _event: self._paint())
        self.bind("<FocusIn>", self._focus_in)
        self.bind("<FocusOut>", self._focus_out)
        self.bind("<Return>", self._key_activate)
        self.bind("<space>", self._key_activate)
        self._paint()

    def configure(self, cnf=None, **kw):  # type: ignore[override]
        if cnf:
            kw.update(cnf)
        if "text" in kw:
            self._text = kw.pop("text")
            kw.setdefault(
                "width", _text_width(self._text, self._font, self) + self._padx * 2 + 2
            )
        for key in ("fg", "foreground"):
            if key in kw:
                self._fg = kw.pop(key)
        if "font" in kw:
            self._font = kw.pop("font")
        result = super().configure(**kw) if kw else None
        if hasattr(self, "_text"):
            self._paint()
        return result

    config = configure

    def cget(self, key):  # type: ignore[override]
        if key == "text":
            return self._text
        if key in ("fg", "foreground"):
            return self._fg
        return super().cget(key)

    def set_enabled(self, enabled: bool) -> None:
        self._enabled = bool(enabled)
        cursor = "hand2" if self._enabled else ""
        super().configure(takefocus=self._enabled, cursor=cursor)
        if not self._enabled:
            self._hover = False
            self._pressed = False
            self._focused = False
            try:
                if self.focus_get() is self:
                    self.master.focus_set()
            except Exception:
                pass
        self._paint()

    def set_muted(self, muted: bool) -> None:
        self.set_enabled(not muted)

    def _inside(self) -> bool:
        x, y = self.winfo_pointerxy()
        return (
            self.winfo_rootx() <= x < self.winfo_rootx() + self.winfo_width()
            and self.winfo_rooty() <= y < self.winfo_rooty() + self.winfo_height()
        )

    def _colors(self) -> tuple[str, str]:
        if not self._enabled:
            bg = theme.SELECT if self._accent else (self._base_bg if self._ghost else theme.SURFACE)
            return bg, theme.FAINT
        if self._accent:
            if self._pressed:
                return theme.INK, theme.ON_ACCENT
            return (theme.ACCENT_HOVER if self._hover else theme.ACCENT), theme.ON_ACCENT
        if self._ghost:
            if self._pressed:
                return theme.SELECT, (self._hover_fg or theme.ACCENT)
            if self._hover:
                return theme.ACCENT_SOFT, (self._hover_fg or theme.ACCENT)
            return self._base_bg, (theme.ACCENT if self._active else theme.INK)
        if self._pressed:
            return theme.ACCENT_SOFT, theme.INK
        return (theme.SELECT if self._hover else theme.SURFACE), theme.INK

    def _paint(self) -> None:
        if not hasattr(self, "_text"):
            return
        width = max(int(super().cget("width")), 1)
        height = max(int(super().cget("height")), 1)
        bg, fg = self._colors()
        self._fg = fg
        border = theme.LINE if (not self._accent and not self._ghost) else bg
        if self._focused and self._enabled:
            border = theme.ACCENT
        self.delete("all")
        super().configure(bg=self._base_bg)
        _rounded_rect(
            self, 0.5, 0.5, width - 0.5, height - 0.5, theme.RADIUS_CONTROL,
            fill=bg, outline=border, width=theme.HAIRLINE,
        )
        if self._anchor == "w":
            self.create_text(
                self._padx, height / 2, text=self._text, font=self._font,
                fill=fg, anchor="w",
            )
        else:
            self.create_text(
                width / 2, height / 2, text=self._text, font=self._font,
                fill=fg, anchor="center",
            )

    def _focus_in(self, _event=None) -> None:
        self._focused = True
        self._paint()

    def _focus_out(self, _event=None) -> None:
        self._focused = False
        self._paint()

    def _in(self, _event=None) -> None:
        if self._enabled:
            self._hover = True
            self._paint()

    def _out(self, _event=None) -> None:
        if self._inside():
            return
        self._hover = False
        self._pressed = False
        self._paint()

    def _press(self, _event=None) -> str:
        if not self._enabled:
            return "break"
        self.focus_set()
        self._pressed = True
        self._paint()
        return "break"

    def _release(self, _event=None) -> str:
        was = self._pressed
        self._pressed = False
        self._paint()
        if not self._enabled or not was or not self._inside():
            return "break"
        if self._cmd:
            self._cmd()
        return "break"

    def _key_activate(self, _event=None) -> str:
        if not self._enabled:
            return "break"
        self._pressed = True
        self._paint()
        self.after(_PRESS_MS, self._key_release)
        if self._cmd:
            self._cmd()
        return "break"

    def _key_release(self) -> None:
        self._pressed = False
        if self.winfo_exists():
            self._paint()


class Chip(tk.Canvas):
    """过滤芯片，圆角 6 自绘。文案由派生计数写入，开关不改变描边厚度。"""

    def __init__(
        self,
        master,
        text: str,
        variable: tk.BooleanVar,
        command=None,
        *,
        prefix: str = "已消失",
        fixed_h: Optional[int] = None,
    ) -> None:
        self._var = variable
        self._cmd = command
        self._prefix = prefix
        self._text = text
        self._dim = False
        self._focused = False
        self._base_bg = _parent_bg(master, theme.BG)
        self._font = theme.font_cjk(theme.TYPE_CAPTION)
        height = fixed_h if fixed_h is not None else theme.TOUCH_MIN
        super().__init__(
            master,
            width=_text_width(text, self._font, master) + theme.CHIP_X * 2 + 2,
            height=height,
            bg=self._base_bg,
            bd=0,
            highlightthickness=0,
            cursor="hand2",
            takefocus=True,
        )
        self.bind("<Button-1>", self._toggle)
        self.bind("<Return>", self._toggle)
        self.bind("<space>", self._toggle)
        self.bind("<Configure>", lambda _event: self._paint())
        self.bind("<FocusIn>", self._focus_in)
        self.bind("<FocusOut>", self._focus_out)
        variable.trace_add("write", lambda *_args: self._paint())
        self._paint()

    def _want_width(self) -> int:
        return _text_width(self._text, self._font, self) + theme.CHIP_X * 2 + 2

    def cget(self, key):  # type: ignore[override]
        if key == "text":
            return self._text
        if key in ("fg", "foreground"):
            return self._colors()[1]
        return super().cget(key)

    def set_count(self, count: int) -> None:
        self._text = f"{self._prefix} · {count}"
        self._dim = count == 0
        super().configure(width=self._want_width())
        self._paint()

    def _toggle(self, _event=None) -> str:
        self.focus_set()
        self._var.set(not self._var.get())
        if self._cmd:
            self._cmd()
        return "break"

    def _colors(self) -> tuple[str, str]:
        if bool(self._var.get()):
            return theme.ACCENT, theme.ON_ACCENT
        if self._dim:
            return theme.SURFACE, theme.FAINT
        return theme.SURFACE, theme.MUTED

    def _paint(self) -> None:
        if not hasattr(self, "_text"):
            return
        width = max(int(super().cget("width")), 1)
        height = max(int(super().cget("height")), 1)
        bg, fg = self._colors()
        border = theme.ACCENT if (self._focused or bool(self._var.get())) else theme.LINE
        self.delete("all")
        super().configure(bg=self._base_bg)
        _rounded_rect(
            self, 0.5, 0.5, width - 0.5, height - 0.5, theme.RADIUS_CONTROL,
            fill=bg, outline=border, width=theme.HAIRLINE,
        )
        self.create_text(
            width / 2, height / 2, text=self._text, font=self._font,
            fill=fg, anchor="center",
        )

    def _focus_in(self, _event=None) -> None:
        self._focused = True
        self._paint()

    def _focus_out(self, _event=None) -> None:
        self._focused = False
        self._paint()


class Hairline(tk.Frame):
    def __init__(self, master, **kw) -> None:
        super().__init__(master, bg=theme.LINE, height=theme.HAIRLINE, highlightthickness=0, **kw)
        self.pack_propagate(False)
        self.grid_propagate(False)


class SearchField(tk.Frame):
    """等高搜索框，圆角 6。清空位常驻，显隐不改变框宽。"""

    def __init__(
        self,
        master,
        textvariable: tk.StringVar,
        on_change=None,
        on_escape=None,
        *,
        fixed_h: Optional[int] = None,
    ) -> None:
        self._base_bg = _parent_bg(master, theme.BG)
        self._border = theme.LINE
        super().__init__(master, bg=self._base_bg, highlightthickness=0, bd=0)
        self._bg_canvas = tk.Canvas(
            self, bg=self._base_bg, bd=0, highlightthickness=0, takefocus=False
        )
        self._bg_canvas.place(x=0, y=0, relwidth=1, relheight=1)
        self.bind("<Configure>", lambda _event: self._paint_border())
        self._var = textvariable
        self._on = on_change
        self._on_escape = on_escape
        self._debounce = None
        tk.Label(
            self,
            text="搜",
            bg=theme.SURFACE,
            fg=theme.FAINT,
            font=theme.font_cjk(theme.TYPE_CAPTION),
            padx=theme.CHIP_GAP,
        ).pack(side="left", padx=(theme.RADIUS_CONTROL, 0), pady=theme.HAIRLINE)
        self.entry = tk.Entry(
            self,
            textvariable=textvariable,
            bg=theme.SURFACE,
            fg=theme.INK,
            insertbackground=theme.INK,
            relief="flat",
            font=theme.font_cjk(theme.TYPE_BODY),
            bd=0,
            width=theme.SEARCH_W,
            highlightthickness=0,
        )
        self.entry.pack(side="left", fill="both", expand=True, pady=theme.HAIRLINE)
        self._clear = tk.Label(
            self,
            text="",
            bg=theme.SURFACE,
            fg=theme.FAINT,
            font=theme.font_cjk(theme.TYPE_BODY),
            width=2,
            anchor="center",
        )
        self._clear.pack(side="right", fill="y", padx=(0, theme.RADIUS_CONTROL), pady=theme.HAIRLINE)
        self._clear.bind("<Button-1>", lambda _event: self.clear())
        self._clear.bind("<Enter>", lambda _event: self._clear_hover(True))
        self._clear.bind("<Leave>", lambda _event: self._clear_hover(False))
        self.entry.bind("<Escape>", self._escape)
        self.entry.bind("<FocusIn>", lambda _event: self._set_border(theme.ACCENT))
        self.entry.bind("<FocusOut>", lambda _event: self._set_border(theme.LINE))
        textvariable.trace_add("write", self._on_write)
        self._sync_clear()
        if fixed_h is not None:
            self.update_idletasks()
            width = max(self.winfo_reqwidth(), 1)
            self.pack_propagate(False)
            self.grid_propagate(False)
            self.configure(height=fixed_h, width=width)
        self._paint_border()

    def _set_border(self, color: str) -> None:
        self._border = color
        self._paint_border()

    def _paint_border(self) -> None:
        if not hasattr(self, "_bg_canvas"):
            return
        width = max(self.winfo_width(), int(self.cget("width") or 1), 1)
        height = max(self.winfo_height(), int(self.cget("height") or 1), 1)
        self._bg_canvas.delete("all")
        _rounded_rect(
            self._bg_canvas, 0.5, 0.5, width - 0.5, height - 0.5,
            theme.RADIUS_CONTROL, fill=theme.SURFACE, outline=self._border,
            width=theme.HAIRLINE,
        )
        tk.Misc.lower(self._bg_canvas)

    def _on_write(self, *_args) -> None:
        try:
            alive = bool(self.winfo_exists())
        except tk.TclError:
            return
        if not alive:
            return
        self._sync_clear()
        self._schedule()

    def _schedule(self) -> None:
        if self._debounce is not None:
            try:
                self.after_cancel(self._debounce)
            except tk.TclError:
                pass
            self._debounce = None
        try:
            self._debounce = self.after(_SEARCH_DEBOUNCE_MS, self._fire)
        except tk.TclError:
            self._debounce = None

    def _fire(self) -> None:
        self._debounce = None
        try:
            alive = bool(self.winfo_exists())
        except tk.TclError:
            return
        if not alive:
            return
        if self._on:
            self._on()

    def _sync_clear(self) -> None:
        active = bool(self._var.get())
        self._clear.configure(text="×" if active else "", cursor="hand2" if active else "")

    def _clear_hover(self, inside: bool) -> None:
        if self._var.get():
            self._clear.configure(fg=theme.INK if inside else theme.FAINT)

    def clear(self) -> str:
        if self._var.get():
            self._var.set("")
        self._clear.configure(fg=theme.FAINT)
        self.entry.focus_set()
        return "break"

    def destroy(self) -> None:
        if self._debounce is not None:
            try:
                self.after_cancel(self._debounce)
            except tk.TclError:
                pass
            self._debounce = None
        super().destroy()

    def _escape(self, _event=None) -> str:
        if self._on_escape:
            self._on_escape()
            return "break"
        return self.clear()

    def focus(self) -> None:
        self.entry.focus_set()
        self.entry.icursor("end")


class TrayList(tk.Canvas):
    """目录行。超过 WINDOW 条时只画当前这一屏。"""

    ROW = theme.ROW_H
    WINDOW = 240

    def __init__(self, master, on_select=None, on_activate=None) -> None:
        super().__init__(
            master,
            bg=theme.SURFACE,
            bd=0,
            highlightthickness=theme.HAIRLINE,
            highlightbackground=theme.SURFACE,
            highlightcolor=theme.ACCENT,
        )
        self.items: list = []
        self.selected = -1
        self._hover_row = -1
        self.empty_text = "尚未读取，点击「刷新」"
        self._on_select = on_select
        self._on_activate = on_activate
        self._yscroll = None
        self._last_size = (0, 0)
        self._font_cache: dict = {}
        self._ellipsis_cache: dict = {}
        self.configure(yscrollincrement=self.ROW, takefocus=True)
        self.bind("<Configure>", self._on_configure)
        self.bind("<Button-1>", self._click)
        self.bind("<Double-Button-1>", self._activate)
        self.bind("<Up>", self._up)
        self.bind("<Down>", self._down)
        self.bind("<Return>", self._activate)
        self.bind("<Motion>", self._motion)
        self.bind("<Leave>", self._leave)
        self.bind("<MouseWheel>", self._wheel)
        self._wheel_bind = self.winfo_toplevel().bind("<MouseWheel>", self._on_global_wheel, add="+")

    def attach_scrollbar(self, sb) -> None:
        self._yscroll = sb
        self.configure(yscrollcommand=sb.set)
        sb.configure(command=self._on_scroll)

    def _on_scroll(self, *args) -> None:
        self.yview(*args)
        if len(self.items) > self.WINDOW:
            self._draw()

    def current(self):
        if 0 <= self.selected < len(self.items):
            return self.items[self.selected]
        return None

    def set_items(self, items: list, keep_key: str = "", empty_text: str = "") -> None:
        if empty_text:
            self.empty_text = empty_text
        self.items = list(items)
        self._hover_row = -1
        self.selected = records.selection_index([item.key for item in self.items], keep_key)
        self._draw()
        top = float(self.canvasy(0)) if len(self.items) > self.WINDOW else None
        if self.selected >= 0:
            self._reveal()
        else:
            self.yview_moveto(0)
        if top is not None and abs(float(self.canvasy(0)) - top) > 0.5:
            self._draw()
        if self._on_select:
            self._on_select(self.current())

    def _row_at(self, y: float) -> int:
        index = int(y // self.ROW)
        if 0 <= index < len(self.items):
            return index
        return -1

    def _move_selection(self, index: int) -> None:
        old = self.selected
        if old == index:
            return
        self.selected = index
        moved = self._reveal()
        virtual = len(self.items) > self.WINDOW
        if virtual and (moved or not self.find_withtag(f"rowbg{index}")):
            self._draw()
        else:
            self._paint_row(old)
            self._paint_row(index)
            if not self.find_withtag(f"rowbg{index}"):
                self._draw()
        if self._on_select:
            self._on_select(self.current())

    def _click(self, event) -> str:
        self.focus_set()
        index = self._row_at(self.canvasy(event.y))
        if index >= 0:
            self._move_selection(index)
        return "break"

    def _motion(self, event) -> None:
        index = self._row_at(self.canvasy(event.y))
        if index == self._hover_row:
            return
        old = self._hover_row
        self._hover_row = index
        self._paint_row(old)
        self._paint_row(index)

    def _leave(self, _event=None) -> None:
        old = self._hover_row
        self._hover_row = -1
        self._paint_row(old)

    def _activate(self, _event=None) -> str:
        item = self.current()
        if item is not None and self._on_activate:
            self._on_activate(item)
        return "break"

    def _on_configure(self, event) -> None:
        size = (int(event.width), int(event.height))
        if size == self._last_size or event.width < 2:
            return
        self._last_size = size
        self._draw()

    def _on_global_wheel(self, event) -> str | None:
        try:
            widget = self.winfo_containing(event.x_root, event.y_root)
        except Exception:
            return None
        current = widget
        while current is not None:
            if current is self:
                self._wheel(event)
                return "break"
            current = getattr(current, "master", None)
        return None

    def _wheel(self, event) -> str:
        steps = int(-getattr(event, "delta", 0) / 120)
        if steps == 0:
            steps = -1 if getattr(event, "delta", 0) > 0 else 1
        self.yview_scroll(steps, "units")
        if len(self.items) > self.WINDOW:
            self._draw()
        return "break"

    def destroy(self) -> None:
        try:
            if getattr(self, "_wheel_bind", None):
                self.winfo_toplevel().unbind("<MouseWheel>", self._wheel_bind)
        except Exception:
            pass
        super().destroy()

    def _up(self, _event=None) -> str:
        if self.selected > 0:
            self._move_selection(self.selected - 1)
        return "break"

    def _down(self, _event=None) -> str:
        if self.selected + 1 < len(self.items):
            self._move_selection(self.selected + 1)
        return "break"

    def _reveal(self) -> bool:
        if self.selected < 0:
            return False
        before = float(self.canvasy(0))
        y0 = self.selected * self.ROW
        y1 = y0 + self.ROW
        top = before
        bot = top + max(self.winfo_height(), 1)
        if len(self.items) > self.WINDOW:
            total = float(max(len(self.items) * self.ROW, int(self.winfo_height()) or 1))
        else:
            box = self.bbox("all")
            total = float(box[3]) if box else float(y1)
        if total <= 0:
            return False
        if y0 < top:
            self.yview_moveto(y0 / total)
        elif y1 > bot:
            self.yview_moveto(max((y1 - (bot - top)) / total, 0))
        return abs(float(self.canvasy(0)) - before) > 0.5

    def _font(self, spec) -> tkfont.Font:
        key = tuple(spec) if not isinstance(spec, str) else spec
        if key not in self._font_cache:
            self._font_cache[key] = tkfont.Font(font=spec)
        return self._font_cache[key]

    def _ellipsize(self, text: str, font, max_w: int) -> str:
        text = text or ""
        key = (font, max_w, text)
        cached = self._ellipsis_cache.get(key)
        if cached is not None:
            return cached
        if max_w <= 12:
            self._ellipsis_cache[key] = ""
            return ""
        face = self._font(font)
        if face.measure(text) <= max_w:
            if len(self._ellipsis_cache) > 8192:
                self._ellipsis_cache.clear()
            self._ellipsis_cache[key] = text
            return text
        ell = "…"
        lo, hi = 0, len(text)
        while lo < hi:
            mid = (lo + hi) // 2
            if face.measure(text[:mid] + ell) <= max_w:
                lo = mid + 1
            else:
                hi = mid
        cut = max(lo - 1, 0)
        result = (text[:cut] + ell) if cut else ell
        if len(self._ellipsis_cache) > 8192:
            self._ellipsis_cache.clear()
        self._ellipsis_cache[key] = result
        return result

    def _scrollregion_tuple(self) -> tuple[int, int, int, int] | None:
        try:
            parts = [int(float(part)) for part in str(self.cget("scrollregion")).replace(",", " ").split() if part]
            if len(parts) == 4:
                return tuple(parts)  # type: ignore[return-value]
        except Exception:
            pass
        return None

    def _pair_fit(self, item, width: int, state: str) -> tuple[str, tuple]:
        state_w = self._font(theme.font_cjk(theme.TYPE_CAPTION)).measure(state) + theme.CHIP_X if state else 0
        pair_max = max(width - theme.ROW_PAD_L - theme.ROW_PAD_R - state_w, theme.VERSION_LABEL_W)
        text = item.list_pair() or "—"
        font = theme.font_mono(theme.TYPE_MONO)
        for size in (theme.TYPE_MONO, theme.TYPE_MONO - 1, theme.TYPE_MONO - 2):
            font = theme.font_mono(size)
            if self._font(font).measure(text) <= pair_max:
                return text, font
        return self._ellipsize(text, font, pair_max), font

    def _paint_row(self, index: int) -> None:
        if not (0 <= index < len(self.items)):
            return
        if not self.find_withtag(f"rowbg{index}"):
            return
        item = self.items[index]
        width = max(int(self.winfo_width()), 1)
        y = index * self.ROW
        selected = index == self.selected
        hover = index == self._hover_row
        self.itemconfig(f"rowbg{index}", fill=theme.SELECT if selected else theme.SURFACE)
        if selected:
            self.coords(f"rowbar{index}", 0, y, theme.SELECT_BAR_W, y + self.ROW)
            self.itemconfig(f"rowbar{index}", fill=theme.ACCENT, state="normal")
        elif hover:
            self.coords(f"rowbar{index}", 0, y, theme.HOVER_BAR_W, y + self.ROW)
            self.itemconfig(f"rowbar{index}", fill=theme.HAIR, state="normal")
        else:
            self.itemconfig(f"rowbar{index}", state="hidden")
        self.itemconfig(f"rowsep{index}", state="hidden" if selected else "normal")
        name_font = theme.font_cjk(theme.TYPE_ROW_NAME, "bold" if selected else "normal")
        text_max = max(width - theme.ROW_PAD_L - theme.STATE_COL_W - theme.ROW_PAD_R, theme.VERSION_LABEL_W)
        self.itemconfig(
            f"rowname{index}",
            font=name_font,
            text=self._ellipsize(item.name or "—", name_font, text_max),
        )

    def _draw(self) -> None:
        self.delete("all")
        width = max(int(self.winfo_width()), 1)
        view_h = max(int(self.winfo_height()), 1)
        count = len(self.items)
        total = max(count * self.ROW, view_h)
        region = (0, 0, width, total)
        if self._scrollregion_tuple() != region:
            self.configure(scrollregion=region)
        if count > self.WINDOW:
            top = float(self.canvasy(0))
            first, last = records.visible_row_range(top, view_h, self.ROW, count)
        else:
            first, last = 0, count
        name_limit = max(width - theme.ROW_PAD_L - theme.STATE_COL_W - theme.ROW_PAD_R, theme.VERSION_LABEL_W)
        state_font = theme.font_cjk(theme.TYPE_CAPTION)
        if count == 0:
            self.create_text(
                width / 2,
                view_h / 2,
                text=self.empty_text,
                anchor="center",
                fill=theme.FAINT,
                font=theme.font_cjk(theme.TYPE_BODY),
            )
        for index in range(first, last):
            item = self.items[index]
            y = index * self.ROW
            selected = index == self.selected
            hover = index == self._hover_row
            self.create_rectangle(0, y, width, y + self.ROW, fill=theme.SELECT if selected else theme.SURFACE, outline="", tags=(f"rowbg{index}",))
            if selected:
                bar_w, bar_fill, bar_state = theme.SELECT_BAR_W, theme.ACCENT, "normal"
            elif hover:
                bar_w, bar_fill, bar_state = theme.HOVER_BAR_W, theme.HAIR, "normal"
            else:
                bar_w, bar_fill, bar_state = theme.HOVER_BAR_W, theme.HAIR, "hidden"
            self.create_rectangle(0, y, bar_w, y + self.ROW, fill=bar_fill, outline="", state=bar_state, tags=(f"rowbar{index}",))
            self.create_line(
                theme.ROW_PAD_L,
                y + self.ROW - theme.HAIRLINE,
                width - theme.ROW_PAD_R,
                y + self.ROW - theme.HAIRLINE,
                fill=theme.LINE,
                state="hidden" if selected else "normal",
                tags=(f"rowsep{index}",),
            )
            state = item.state or ""
            name_font = theme.font_cjk(theme.TYPE_ROW_NAME, "bold" if selected else "normal")
            pair, pair_font = self._pair_fit(item, width, state)
            self.create_text(
                theme.ROW_PAD_L,
                y + theme.ROW_NAME_Y,
                text=self._ellipsize(item.name or "—", name_font, name_limit),
                anchor="w",
                fill=theme.INK,
                font=name_font,
                tags=(f"rowname{index}",),
            )
            self.create_text(
                theme.ROW_PAD_L,
                y + theme.ROW_PAIR_Y,
                text=pair,
                anchor="w",
                fill=theme.MUTED,
                font=pair_font,
                tags=(f"rowpair{index}",),
            )
            self.create_text(
                width - theme.ROW_PAD_R,
                y + self.ROW / 2,
                text=state,
                anchor="e",
                fill=state_color(state),
                font=state_font,
                tags=(f"rowst{index}",),
            )
