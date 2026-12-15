"""少量自绘控件，避开 ttk 的系统皮肤。"""
from __future__ import annotations

import tkinter as tk
import tkinter.font as tkfont
from typing import Callable, Optional

from . import records, theme


class FlatButton(tk.Label):
    def __init__(
        self,
        master,
        text: str,
        command: Optional[Callable] = None,
        *,
        accent: bool = False,
        ghost: bool = False,
    ) -> None:
        self._cmd = command
        self._accent = accent
        self._ghost = ghost
        self._muted = False
        bg = theme.ACCENT if accent else (theme.BG if ghost else theme.SURFACE)
        fg = "#F4F1EA" if accent else theme.INK
        self._fg = fg
        pady = 5 if ghost else 8
        padx = 10 if ghost else 16
        super().__init__(
            master,
            text=text,
            bg=bg,
            fg=fg,
            font=theme.font_cjk(9 if ghost else 10),
            padx=padx,
            pady=pady,
            cursor="hand2",
        )
        if not accent and not ghost:
            self.configure(highlightthickness=1, highlightbackground=theme.LINE, highlightcolor=theme.LINE)
        else:
            self.configure(highlightthickness=0)
        self.bind("<Button-1>", self._click)
        self.bind("<Enter>", self._in)
        self.bind("<Leave>", self._out)

    def _in(self, _e=None) -> None:
        if self._muted:
            return
        if self._accent:
            self.configure(bg="#1B322C")
        elif self._ghost:
            self.configure(fg=theme.ACCENT)
        else:
            self.configure(bg=theme.SELECT)

    def _out(self, _e=None) -> None:
        if self._muted:
            return
        if self._accent:
            self.configure(bg=theme.ACCENT)
        elif self._ghost:
            self.configure(fg=self._fg)
        else:
            self.configure(bg=theme.SURFACE)

    def set_muted(self, muted: bool) -> None:
        self._muted = muted
        if muted:
            self._fg = theme.MUTED
            if self._accent:
                self.configure(bg=theme.ACCENT_SOFT, fg=theme.MUTED, cursor="arrow")
            else:
                self.configure(fg=theme.FAINT, cursor="arrow")
            return
        self._fg = "#F4F1EA" if self._accent else theme.INK
        if self._accent:
            self.configure(bg=theme.ACCENT, fg=self._fg, cursor="hand2")
        elif self._ghost:
            self.configure(fg=theme.INK, cursor="hand2")
        else:
            self.configure(fg=theme.INK, cursor="hand2")

    def _click(self, _e=None) -> None:
        if self._cmd:
            self._cmd()


class Chip(tk.Label):
    """轻量开关。"""

    def __init__(self, master, text: str, variable: tk.BooleanVar, command=None) -> None:
        self._var = variable
        self._cmd = command
        super().__init__(
            master,
            text=text,
            font=theme.font_cjk(9),
            padx=12,
            pady=5,
            cursor="hand2",
        )
        self.bind("<Button-1>", self._toggle)
        variable.trace_add("write", lambda *_: self._paint())
        self._paint()

    def _toggle(self, _e=None) -> None:
        self._var.set(not self._var.get())
        if self._cmd:
            self._cmd()

    def _paint(self) -> None:
        on = bool(self._var.get())
        self.configure(highlightthickness=1, highlightbackground=theme.LINE, highlightcolor=theme.LINE)
        if on:
            self.configure(bg=theme.ACCENT, fg="#F4F1EA")
        else:
            self.configure(bg=theme.SURFACE, fg=theme.MUTED)


class Hairline(tk.Frame):
    def __init__(self, master, **kw) -> None:
        super().__init__(master, bg=theme.LINE, height=1, highlightthickness=0, **kw)
        self.pack_propagate(False)
        self.grid_propagate(False)


class SearchField(tk.Frame):
    def __init__(self, master, textvariable: tk.StringVar, on_change=None) -> None:
        super().__init__(master, bg=theme.SURFACE, highlightthickness=1, highlightbackground=theme.LINE)
        self._on = on_change
        tk.Label(self, text="搜", bg=theme.SURFACE, fg=theme.FAINT, font=theme.font_cjk(9), padx=10).pack(
            side="left", pady=6
        )
        ent = tk.Entry(
            self,
            textvariable=textvariable,
            bg=theme.SURFACE,
            fg=theme.INK,
            insertbackground=theme.INK,
            relief="flat",
            font=theme.font_cjk(10),
            bd=0,
            width=22,
        )
        ent.pack(side="left", fill="x", expand=True, padx=(0, 12), pady=8)
        ent.bind("<KeyRelease>", lambda e: on_change() if on_change else None)


class TrayList(tk.Canvas):
    """目录行：名称 + 文件名 + 状态。"""

    ROW = 56
    WINDOW = 240

    def __init__(self, master, on_select=None) -> None:
        super().__init__(master, bg=theme.SURFACE, highlightthickness=0, bd=0)
        self.items: list = []
        self.selected = -1
        self._on_select = on_select
        self._yscroll = None
        self._last_size = (0, 0)
        self._font_cache: dict = {}
        self._ellipsis_cache: dict = {}
        self.configure(yscrollincrement=self.ROW, takefocus=True)
        self.bind("<Configure>", self._on_configure)
        self.bind("<Button-1>", self._click)
        self.bind("<Up>", self._up)
        self.bind("<Down>", self._down)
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

    def set_items(self, items: list, keep_key: str = "") -> None:
        self.items = list(items)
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

    def _click(self, event) -> None:
        self.focus_set()
        y = self.canvasy(event.y)
        index = int(y // self.ROW)
        if 0 <= index < len(self.items):
            self.selected = index
            self._draw()
            if self._on_select:
                self._on_select(self.items[index])

    def _on_configure(self, event) -> None:
        size = (int(event.width), int(event.height))
        if size == self._last_size or event.width < 2:
            return
        self._last_size = size
        self._draw()

    def _on_global_wheel(self, event) -> None:
        try:
            widget = self.winfo_containing(event.x_root, event.y_root)
        except Exception:
            return
        current = widget
        while current is not None:
            if current is self:
                self._wheel(event)
                return "break"
            current = getattr(current, "master", None)

    def _wheel(self, event) -> None:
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

    def _up(self, _event=None) -> None:
        if self.selected > 0:
            self.selected -= 1
            self._reveal()
            self._draw()
            if self._on_select:
                self._on_select(self.items[self.selected])

    def _down(self, _event=None) -> None:
        if self.selected + 1 < len(self.items):
            self.selected += 1
            self._reveal()
            self._draw()
            if self._on_select:
                self._on_select(self.items[self.selected])

    def _reveal(self) -> None:
        if self.selected < 0:
            return
        y0 = self.selected * self.ROW
        y1 = y0 + self.ROW
        top = self.canvasy(0)
        bot = top + max(self.winfo_height(), 1)
        if len(self.items) > self.WINDOW:
            total = float(max(len(self.items) * self.ROW, int(self.winfo_height()) or 1))
        else:
            box = self.bbox("all")
            total = float(box[3]) if box else float(y1)
        if total <= 0:
            return
        if y0 < top:
            self.yview_moveto(y0 / total)
        elif y1 > bot:
            self.yview_moveto(max((y1 - (bot - top)) / total, 0))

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
            parts = [int(float(x)) for x in str(self.cget("scrollregion")).replace(",", " ").split() if x]
            if len(parts) == 4:
                return tuple(parts)  # type: ignore[return-value]
        except Exception:
            pass
        return None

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

        status_w = 96
        left_pad = 20
        right_pad = 16
        text_max = max(width - left_pad - status_w - right_pad, 40)
        name_font = theme.font_cjk(11)
        pair_font = theme.font_mono(9)
        st_font = theme.font_cjk(9)

        for index in range(first, last):
            item = self.items[index]
            y = index * self.ROW
            selected = index == self.selected
            bg = theme.SELECT if selected else theme.SURFACE
            self.create_rectangle(0, y, width, y + self.ROW, fill=bg, outline="")
            if selected:
                self.create_rectangle(0, y, 3, y + self.ROW, fill=theme.ACCENT, outline="")
            self.create_line(left_pad, y + self.ROW - 1, width - right_pad, y + self.ROW - 1, fill=theme.LINE)
            name = self._ellipsize(item.name or "—", name_font, text_max)
            pair = self._ellipsize(item.list_pair(), pair_font, text_max)
            state = item.state or ""
            color = theme.MUTED
            if state == "已消失":
                color = theme.UPDATE
            elif state == "还在":
                color = theme.OK
            self.create_text(left_pad, y + 18, text=name, anchor="w", fill=theme.INK, font=name_font)
            self.create_text(left_pad, y + 40, text=pair, anchor="w", fill=theme.MUTED, font=pair_font)
            self.create_text(width - right_pad, y + self.ROW / 2, text=state, anchor="e", fill=color, font=st_font)
