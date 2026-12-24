"""左目录、右册页。操作只出现在选中之后。"""
from __future__ import annotations

import base64
import threading
import tkinter as tk
from tkinter import BooleanVar, StringVar, messagebox, ttk

from . import records, theme
from .identity import APP_NAME, APP_NAME_ZH, APP_TAGLINE, APP_TITLE, VERSION
from .widgets import (
    Chip,
    FlatButton,
    Hairline,
    SearchField,
    TrayList,
    apply_card_corners,
    state_color,
)

_POLL_MS = 30

_EMPTY_READY = "尚未读取，点击「刷新」"
_EMPTY_NONE = "没有记住的图标"
_EMPTY_FILTER = "没有符合条件的图标"


class App(tk.Tk):
    def __init__(self) -> None:
        super().__init__()
        self.title(APP_TITLE)
        self.geometry(f"{theme.WINDOW_W}x{theme.WINDOW_H}")
        self.minsize(theme.WINDOW_MIN_W, theme.WINDOW_MIN_H)
        self.configure(bg=theme.BG)
        self.items: list[records.TrayRecord] = []
        self.filter_text = StringVar(value="")
        self.only_gone = BooleanVar(value=False)
        self.status = StringVar(value="正在准备…")
        self._icon_image = None
        self._busy = False
        self._generation = 0
        self._loaded = False
        self._last_error = ""
        theme.apply(self)
        self._build()
        self.after(theme.AUTO_SCAN_MS, self.refresh)

    def _build(self) -> None:
        pad = theme.PAGE_PAD
        self.columnconfigure(0, weight=1)
        self.rowconfigure(3, weight=1)

        head = tk.Frame(self, bg=theme.BG)
        head.grid(row=0, column=0, sticky="ew", padx=pad, pady=(theme.HEAD_TOP, theme.HEAD_BOTTOM))
        tk.Label(head, text=APP_NAME, bg=theme.BG, fg=theme.INK, font=theme.font_display(theme.TYPE_DISPLAY)).pack(
            side="left", anchor="s"
        )
        tk.Label(
            head,
            text=APP_NAME_ZH,
            bg=theme.BG,
            fg=theme.MUTED,
            font=theme.font_cjk(theme.TYPE_ROW_NAME),
        ).pack(side="left", anchor="s", padx=(theme.CHIP_GAP, 0))
        tk.Label(
            head,
            text=f"{VERSION}   {APP_TAGLINE}",
            bg=theme.BG,
            fg=theme.FAINT,
            font=theme.font_ui(theme.TYPE_CAPTION),
        ).pack(side="right", anchor="s")

        Hairline(self).grid(row=1, column=0, sticky="ew", padx=pad)

        tools = tk.Frame(self, bg=theme.BG)
        tools.grid(row=2, column=0, sticky="ew", padx=pad, pady=(theme.TOOL_TOP, theme.TOOL_BOTTOM))
        self.btn_refresh = FlatButton(tools, "刷新", self.refresh, accent=True, fixed_h=theme.CONTROL_H)
        self.btn_refresh.pack(side="left")
        self.search = SearchField(
            tools,
            self.filter_text,
            on_change=self.apply_filter,
            on_escape=self._reset_filter,
            fixed_h=theme.CONTROL_H,
        )
        self.search.pack(side="right")
        self.chip = Chip(tools, "已消失 · 0", self.only_gone, command=self.apply_filter, fixed_h=theme.CONTROL_H)
        self.chip.pack(side="right", padx=(0, theme.CHIP_GAP))
        self.chip.set_count(0)
        self.bind("<Control-f>", self._focus_search)
        self.bind("<Control-F>", self._focus_search)
        self.bind("<MouseWheel>", self._wheel_path, add="+")

        book = tk.Frame(
            self,
            bg=theme.SURFACE,
            highlightthickness=theme.HAIRLINE,
            highlightbackground=theme.LINE,
            highlightcolor=theme.LINE,
            takefocus=False,
        )
        book.grid(row=3, column=0, sticky="nsew", padx=pad)
        self._book = book
        book.columnconfigure(0, weight=1)
        book.columnconfigure(1, minsize=theme.HAIRLINE, weight=0)
        book.columnconfigure(2, minsize=theme.DETAIL_W, weight=0)
        book.rowconfigure(0, weight=1)

        left = tk.Frame(book, bg=theme.SURFACE)
        left.grid(row=0, column=0, sticky="nsew")
        left.columnconfigure(0, weight=1)
        left.rowconfigure(0, weight=1)
        self.catalog = TrayList(left, on_select=self._show, on_activate=self._show)
        self.catalog.grid(row=0, column=0, sticky="nsew")
        bar = ttk.Scrollbar(left, style="Quiet.Vertical.TScrollbar", orient="vertical")
        bar.grid(row=0, column=1, sticky="ns")
        self.catalog.attach_scrollbar(bar)

        spine = tk.Frame(book, bg=theme.LINE, width=theme.HAIRLINE, highlightthickness=0)
        spine.grid(row=0, column=1, sticky="ns")
        spine.pack_propagate(False)
        spine.grid_propagate(False)

        right = tk.Frame(book, bg=theme.SURFACE)
        right.grid(row=0, column=2, sticky="nsew", padx=theme.DETAIL_PAD, pady=theme.DETAIL_PAD)
        self._build_page(right)
        apply_card_corners(
            book, outside=theme.BG, line=theme.LINE, radius=theme.RADIUS_CARD
        )

        self.rule = tk.Frame(self, bg=theme.LINE, height=theme.HAIRLINE)
        self.rule.grid(row=4, column=0, sticky="ew", padx=pad, pady=(theme.BUSY_GAP, 0))
        self.rule.pack_propagate(False)
        self.rule.grid_propagate(False)

        foot = tk.Frame(self, bg=theme.BG)
        foot.grid(row=5, column=0, sticky="ew", padx=pad, pady=(theme.FOOT_TOP, theme.FOOT_BOTTOM))
        tk.Label(
            foot,
            textvariable=self.status,
            bg=theme.BG,
            fg=theme.FAINT,
            font=theme.font_cjk(theme.TYPE_CAPTION),
        ).pack(side="left")

    def _ghost(self, parent, text: str, command, **kw) -> FlatButton:
        return FlatButton(
            parent,
            text,
            command,
            ghost=True,
            base_bg=theme.SURFACE,
            text_padx=0,
            anchor="w",
            fixed_h=theme.TOUCH_MIN,
            **kw,
        )

    def _build_page(self, host: tk.Frame) -> None:
        host.columnconfigure(0, weight=1)
        host.rowconfigure(1, weight=1, minsize=theme.TYPE_CAPTION * 2)
        wrap = theme.DETAIL_WRAP
        top = tk.Frame(host, bg=theme.SURFACE)
        top.grid(row=0, column=0, sticky="ew")
        self._title_row = top
        self.page_name = tk.Label(
            top,
            text="未选择",
            bg=theme.SURFACE,
            fg=theme.INK,
            font=theme.font_cjk(theme.TYPE_TITLE, "bold"),
            anchor="nw",
            justify="left",
            wraplength=wrap,
        )
        self.page_name.pack(side="left", anchor="n", fill="x", expand=True)
        self.page_meta = tk.Text(
            host,
            bg=theme.SURFACE,
            fg=theme.FAINT,
            font=theme.font_cjk(theme.TYPE_CAPTION),
            wrap="word",
            relief="flat",
            bd=0,
            highlightthickness=0,
            padx=0,
            pady=0,
            height=2,
            width=1,
            cursor="arrow",
            takefocus=False,
            insertwidth=0,
            selectbackground=theme.SELECT,
            selectforeground=theme.INK,
        )
        self.page_meta.grid(row=1, column=0, sticky="nsew")
        self.page_meta.bind("<Key>", self._path_key)
        self._set_meta("从左侧点选一项")

        ver = tk.Frame(host, bg=theme.SURFACE)
        ver.grid(row=2, column=0, sticky="ew")
        ver.columnconfigure(0, minsize=theme.VERSION_LABEL_W, weight=0)
        ver.columnconfigure(1, weight=1)
        self._ver = ver
        Hairline(ver).grid(row=0, column=0, columnspan=2, sticky="ew", pady=(theme.LAYER_GAP, theme.LAYER_GAP))
        tk.Label(
            ver,
            text="状态",
            bg=theme.SURFACE,
            fg=theme.FAINT,
            font=theme.font_cjk(theme.TYPE_CAPTION),
            anchor="w",
        ).grid(row=1, column=0, sticky="nw")
        self.page_state = tk.Label(
            ver,
            text="",
            bg=theme.SURFACE,
            fg=theme.MUTED,
            font=theme.font_cjk(theme.TYPE_BODY),
            anchor="w",
        )
        self.page_state.grid(row=1, column=1, sticky="ew")
        tk.Label(
            ver,
            text="标识",
            bg=theme.SURFACE,
            fg=theme.FAINT,
            font=theme.font_cjk(theme.TYPE_CAPTION),
            anchor="nw",
        ).grid(row=2, column=0, sticky="nw", pady=(theme.TOOL_GAP, 0))
        self.page_key = tk.Label(
            ver,
            text="",
            bg=theme.SURFACE,
            fg=theme.INK,
            font=theme.font_mono(theme.TYPE_MONO_DETAIL),
            anchor="w",
            justify="left",
            wraplength=wrap - theme.VERSION_LABEL_W,
        )
        self.page_key.grid(row=2, column=1, sticky="ew", pady=(theme.TOOL_GAP, 0))
        ver.grid_remove()
        self.page_icon = tk.Label(self._title_row, bg=theme.SURFACE, anchor="ne")

        acts = tk.Frame(host, bg=theme.SURFACE)
        acts.grid(row=3, column=0, sticky="sew")
        self._acts = acts
        Hairline(acts).pack(fill="x", pady=(0, theme.LAYER_GAP))
        row = tk.Frame(acts, bg=theme.SURFACE)
        row.pack(fill="x", anchor="w")
        self.btn_gone = self._ghost(row, "删除已消失", self.delete_gone)
        self.btn_gone.pack(side="left", padx=(0, theme.SECONDARY_GAP))
        self.btn_restart = self._ghost(row, "重开资源管理器", self.restart_shell)
        self.btn_restart.pack(side="left")
        bottom = tk.Frame(acts, bg=theme.SURFACE)
        bottom.pack(fill="x", pady=(theme.LAYER_GAP, 0))
        self.btn_delete = self._ghost(bottom, "删除记录", self.delete_selected, hover_fg=theme.UPDATE)
        self.btn_delete.pack(side="right")
        self.btn_delete.set_enabled(False)
        self.btn_gone.set_enabled(False)
        acts.grid_remove()

    def _focus_search(self, _event=None) -> str:
        self.search.focus()
        return "break"

    def _path_key(self, event) -> str:
        if event.state & 0x4 and str(event.keysym).lower() == "f":
            return self._focus_search()
        return "break"

    def _pointer_over(self, widget) -> bool:
        try:
            current = self.winfo_containing(self.winfo_pointerx(), self.winfo_pointery())
        except Exception:
            return False
        while current is not None:
            if current is widget:
                return True
            current = getattr(current, "master", None)
        return False

    def _wheel_path(self, event) -> str | None:
        if not self._pointer_over(self.page_meta):
            return None
        steps = int(-getattr(event, "delta", 0) / 120)
        if steps == 0:
            steps = -1 if getattr(event, "delta", 0) > 0 else 1
        self.page_meta.yview_scroll(steps, "units")
        return "break"

    def _set_meta(self, text: str) -> None:
        self.page_meta.configure(state="normal")
        self.page_meta.delete("1.0", "end")
        self.page_meta.insert("1.0", text)
        self.page_meta.configure(state="disabled")
        self.page_meta.yview_moveto(0)

    def _fit_name_wrap(self) -> None:
        extra = 0
        if self._icon_image is not None:
            extra = self._icon_image.width() + theme.TOOL_GAP
        self.page_name.configure(wraplength=max(theme.DETAIL_WRAP - extra, theme.VERSION_LABEL_W))

    def _reset_filter(self) -> None:
        self.filter_text.set("")
        if self.only_gone.get():
            self.only_gone.set(False)
        self.apply_filter()
        self.search.focus()

    def _set_icon(self, blob: bytes) -> None:
        self._icon_image = None
        self.page_icon.configure(image="", text="")
        self.page_icon.place_forget()
        size = records.png_size(blob)
        if not size:
            self._fit_name_wrap()
            return
        try:
            image = tk.PhotoImage(data=base64.b64encode(blob).decode("ascii"))
            factor = records.fit_factor(*size)
            if factor > 1:
                image = image.subsample(factor, factor)
            self._icon_image = image
            self.page_icon.configure(image=image)
            self.page_icon.place(relx=1, rely=0, anchor="ne")
        except Exception:
            self._icon_image = None
            self.page_icon.configure(image="", text="")
            self.page_icon.place_forget()
        self._fit_name_wrap()

    def _show(self, item: records.TrayRecord | None) -> None:
        if item is None:
            self._set_icon(b"")
            self.page_name.configure(text="未选择")
            self._set_meta("从左侧点选一项")
            self.page_state.configure(text="")
            self.page_key.configure(text="")
            self.btn_delete.set_enabled(False)
            self._ver.grid_remove()
            self._acts.grid_remove()
            return
        self._ver.grid()
        self._acts.grid()
        self._set_icon(item.snapshot)
        self.page_name.configure(text=item.name)
        self._set_meta(f"通知区图标\n{item.path or '路径未知'}")
        self.page_state.configure(text=item.state, fg=state_color(item.state))
        self.page_key.configure(text=item.identity_text())
        self.btn_delete.set_enabled(records.can_delete(item))

    def _empty_text(self, rows: list) -> str:
        if not self._loaded:
            return _EMPTY_READY
        if not self.items:
            return _EMPTY_NONE
        if not rows:
            return _EMPTY_FILTER
        return _EMPTY_NONE

    def apply_filter(self) -> None:
        query = self.filter_text.get().strip()
        only_gone = bool(self.only_gone.get())
        if not query and not only_gone:
            rows = self.items
        else:
            rows = [item for item in self.items if records.matches(item, query, only_gone)]
        current = self.catalog.current()
        keep = current.key if current else ""
        self.catalog.set_items(rows, keep_key=keep, empty_text=self._empty_text(rows))
        gone = sum(1 for item in self.items if item.state == "已消失")
        self.chip.set_count(gone)
        self.btn_gone.set_enabled(gone > 0)
        self.status.set(f"{len(rows)} / {len(self.items)}    已消失 {gone}")

    def _notice(self, msg: str) -> None:
        self.status.set(msg)

    def _fail(self, msg: str) -> None:
        self._last_error = msg
        first = (msg or "出错").strip().splitlines()[0]
        if len(first) > theme.ERROR_MAX:
            first = first[: theme.ERROR_MAX - 1] + "…"
        self.status.set(f"出错：{first}")

    def _begin(self) -> int | None:
        if self._busy:
            return None
        self._busy = True
        self._generation += 1
        self.rule.configure(bg=theme.ACCENT)
        return self._generation

    def _end(self, generation: int) -> None:
        if not self.winfo_exists() or generation != self._generation:
            return
        self._busy = False
        self.rule.configure(bg=theme.LINE)

    def _run_bg(self, work, done) -> None:
        """工作放在后台。后台不碰控件；主线程轮询，窗口还在时才回写。"""
        box: dict = {"ready": False, "payload": None, "error": None}

        def runner() -> None:
            try:
                payload = work()
                error = None
            except Exception as exc:
                payload = None
                error = exc
            box["payload"] = payload
            box["error"] = error
            box["ready"] = True

        def poll() -> None:
            try:
                alive = bool(self.winfo_exists())
            except tk.TclError:
                return
            if not alive:
                return
            if not box["ready"]:
                self.after(_POLL_MS, poll)
                return
            done(box["payload"], box["error"])

        threading.Thread(target=runner, daemon=True, name="traydex-work").start()
        self.after(_POLL_MS, poll)

    def _apply_items(self, items) -> None:
        if items is None:
            return
        self.items = items
        self._loaded = True
        self.apply_filter()

    def refresh(self) -> None:
        generation = self._begin()
        if generation is None:
            return
        self.status.set("正在读取…")

        def work():
            return records.load_records()

        def done(items, error) -> None:
            if generation != self._generation:
                return
            try:
                if error is not None:
                    self._fail(str(error))
                    return
                self._apply_items(items)
            finally:
                self._end(generation)

        self._run_bg(work, done)

    def _gone_keys(self) -> list[str]:
        return [item.key for item in self.items if item.state == "已消失"]

    def _delete_confirm(self, keys: list[str]) -> str:
        query = self.filter_text.get().strip()
        if not query:
            return f"删除 {len(keys)} 条已消失的记录？"
        visible = {
            item.key
            for item in self.items
            if item.state == "已消失" and records.matches(item, query, False)
        }
        hidden = len([key for key in keys if key not in visible])
        if hidden:
            return f"删除全部 {len(keys)} 条已消失记录（包含当前筛选外的 {hidden} 条）？"
        return f"删除 {len(keys)} 条已消失的记录？"

    def _report_delete(self, plan: records.DeletePlan, result: records.DeleteResult | None) -> None:
        removed = result.removed if result is not None else 0
        failed = result.failed if result is not None else ()
        if len(plan.skipped) == 1 and not plan.delete and not failed:
            state = plan.skipped[0][1]
            self.status.set(f"没有删除：复核后是「{state}」，已跳过。")
            return
        bits: list[str] = []
        if removed:
            bits.append(f"已删除 {removed} 条")
        if plan.skipped:
            bits.append(f"跳过 {len(plan.skipped)} 条（已恢复或无法确认）")
        if failed:
            bits.append(f"{len(failed)} 条没删掉")
        text = "，".join(bits) if bits else "没有删除。"
        if failed:
            self._fail(text + "\n" + failed[0][1])
            return
        self.status.set(text)

    def _delete_keys(self, keys: list[str]) -> None:
        generation = self._begin()
        if generation is None:
            return
        self.status.set("正在复核…")
        snapshot = list(keys)

        def work():
            plan = records.plan_deletes(snapshot)
            result = records.delete_keys(list(plan.delete)) if plan.delete else records.DeleteResult(0, ())
            load_error = None
            items = None
            try:
                items = records.load_records()
            except Exception as exc:
                load_error = exc
            return plan, result, items, load_error

        def done(payload, error) -> None:
            if generation != self._generation:
                return
            try:
                if error is not None:
                    self._fail(f"没有删掉。\n{error}")
                    return
                plan, result, items, load_error = payload
                self._apply_items(items)
                self._report_delete(plan, result)
                if load_error is not None:
                    self._fail(f"{self.status.get()} 重新读取失败。\n{load_error}")
            finally:
                self._end(generation)

        self._run_bg(work, done)

    def delete_selected(self) -> None:
        if self._busy:
            return
        item = self.catalog.current()
        if item is None:
            self._notice("先在左侧点一项。")
            return
        if not records.can_delete(item):
            self._notice("只有确认文件已消失的记录才可删除")
            return
        if not messagebox.askyesno(
            APP_TITLE,
            f"删除「{item.confirm_name()}」这条记录？\n\n只去掉 Windows 记住的、文件已经不在的图标。",
            parent=self,
        ):
            return
        self._delete_keys([item.key])

    def delete_gone(self) -> None:
        if self._busy:
            return
        keys = self._gone_keys()
        if not keys:
            self._notice("没有已消失的记录。")
            return
        if not messagebox.askyesno(APP_TITLE, self._delete_confirm(keys), parent=self):
            return
        self._delete_keys(keys)

    def restart_shell(self) -> None:
        if self._busy:
            return
        if not messagebox.askyesno(
            APP_TITLE,
            "重开资源管理器后，任务栏才会丢掉已删的图标。打开的文件夹窗口会关掉。",
            parent=self,
        ):
            return
        generation = self._begin()
        if generation is None:
            return
        self.status.set("正在重开资源管理器…")

        def work():
            records.restart_explorer()
            return None

        def done(_payload, error) -> None:
            if generation != self._generation:
                return
            try:
                if error is not None:
                    self._fail(str(error))
                    return
                self.status.set("已重开资源管理器")
            finally:
                self._end(generation)

        self._run_bg(work, done)
