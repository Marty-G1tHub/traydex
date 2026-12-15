"""左目录、右册页。操作只出现在选中之后。"""
from __future__ import annotations

import base64
import tkinter as tk
from tkinter import BooleanVar, StringVar, messagebox

from . import records, theme
from .identity import APP_NAME, APP_NAME_ZH, APP_TAGLINE, APP_TITLE, VERSION
from .widgets import Chip, FlatButton, Hairline, SearchField, TrayList


class App(tk.Tk):
    def __init__(self) -> None:
        super().__init__()
        self.title(APP_TITLE)
        self.geometry("1100x720")
        self.minsize(980, 600)
        self.configure(bg=theme.BG)
        self.items: list[records.TrayRecord] = []
        self.filter_text = StringVar(value="")
        self.only_gone = BooleanVar(value=False)
        self.status = StringVar(value="")
        self.path_text = StringVar(value="")
        self._icon_image = None
        theme.apply(self)
        self._build()
        self.after(200, self.refresh)

    def _build(self) -> None:
        pad = 32
        self.columnconfigure(0, weight=1)
        self.rowconfigure(3, weight=1)

        head = tk.Frame(self, bg=theme.BG)
        head.grid(row=0, column=0, sticky="ew", padx=pad, pady=(22, 12))
        tk.Label(head, text=APP_NAME, bg=theme.BG, fg=theme.INK, font=theme.font_display(26)).pack(
            side="left", anchor="s"
        )
        tk.Label(head, text=APP_NAME_ZH, bg=theme.BG, fg=theme.MUTED, font=theme.font_cjk(11)).pack(
            side="left", anchor="s", padx=(12, 0), pady=(0, 4)
        )
        tk.Label(
            head, text=f"{VERSION}   {APP_TAGLINE}", bg=theme.BG, fg=theme.FAINT, font=theme.font_cjk(9)
        ).pack(side="right", anchor="s", pady=(0, 4))

        Hairline(self).grid(row=1, column=0, sticky="ew", padx=pad)

        tools = tk.Frame(self, bg=theme.BG)
        tools.grid(row=2, column=0, sticky="ew", padx=pad, pady=(12, 12))
        FlatButton(tools, "刷新", self.refresh, accent=True).pack(side="left")
        SearchField(tools, self.filter_text, on_change=self.apply_filter).pack(side="right")
        Chip(tools, "已消失", self.only_gone, command=self.apply_filter).pack(side="right", padx=(0, 10), pady=4)

        body = tk.Frame(self, bg=theme.BG)
        body.grid(row=3, column=0, sticky="nsew", padx=pad)
        body.columnconfigure(0, weight=1)
        body.columnconfigure(1, minsize=300, weight=0)
        body.rowconfigure(0, weight=1)

        left = tk.Frame(body, bg=theme.SURFACE, highlightthickness=1, highlightbackground=theme.LINE)
        left.grid(row=0, column=0, sticky="nsew")
        left.columnconfigure(0, weight=1)
        left.rowconfigure(0, weight=1)
        self.catalog = TrayList(left, on_select=self._show)
        self.catalog.grid(row=0, column=0, sticky="nsew")
        bar = tk.Scrollbar(left, width=10, troughcolor=theme.SURFACE, bg=theme.HAIR, bd=0, highlightthickness=0)
        bar.grid(row=0, column=1, sticky="ns")
        self.catalog.attach_scrollbar(bar)

        right = tk.Frame(body, bg=theme.BG, width=300)
        right.grid(row=0, column=1, sticky="nsew", padx=(20, 0))
        right.grid_propagate(False)
        self._build_page(right)

        self.rule = tk.Frame(self, bg=theme.LINE, height=1)
        self.rule.grid(row=4, column=0, sticky="ew", padx=pad, pady=(10, 0))
        self.rule.grid_propagate(False)

        paths = tk.Frame(self, bg=theme.BG)
        paths.grid(row=5, column=0, sticky="ew", padx=pad, pady=(10, 4))
        tk.Label(paths, text="路径", bg=theme.BG, fg=theme.FAINT, font=theme.font_cjk(9), width=4, anchor="w").pack(
            side="left"
        )
        tk.Label(
            paths, textvariable=self.path_text, bg=theme.BG, fg=theme.MUTED,
            font=theme.font_mono(8), anchor="w",
        ).pack(side="left", fill="x", expand=True, padx=8)

        foot = tk.Frame(self, bg=theme.BG)
        foot.grid(row=6, column=0, sticky="ew", padx=pad, pady=(4, 16))
        tk.Label(foot, textvariable=self.status, bg=theme.BG, fg=theme.FAINT, font=theme.font_cjk(9)).pack(side="left")

    def _build_page(self, host: tk.Frame) -> None:
        host.columnconfigure(0, weight=1)
        host.rowconfigure(0, weight=1)
        wrap = 276
        info = tk.Frame(host, bg=theme.BG)
        info.grid(row=0, column=0, sticky="new")
        info.columnconfigure(0, weight=1)
        self.page_icon = tk.Label(info, bg=theme.BG, anchor="w")
        self.page_icon.grid(row=0, column=0, sticky="w", pady=(0, 8))
        self.page_icon.grid_remove()
        self.page_name = tk.Label(
            info, text="未选择", bg=theme.BG, fg=theme.INK, font=theme.font_cjk(15),
            anchor="w", justify="left", wraplength=wrap,
        )
        self.page_name.grid(row=1, column=0, sticky="ew", pady=(2, 6))
        self.page_meta = tk.Label(
            info, text="从左侧点选一项", bg=theme.BG, fg=theme.FAINT, font=theme.font_cjk(9),
            anchor="nw", justify="left", wraplength=wrap,
        )
        self.page_meta.grid(row=2, column=0, sticky="ew")
        Hairline(info).grid(row=3, column=0, sticky="ew", pady=14)
        self.page_state = tk.Label(info, text="", bg=theme.BG, fg=theme.MUTED, font=theme.font_cjk(10), anchor="w")
        self.page_state.grid(row=4, column=0, sticky="ew")
        self.page_key = tk.Label(
            info, text="", bg=theme.BG, fg=theme.MUTED, font=theme.font_mono(9),
            anchor="w", justify="left", wraplength=wrap,
        )
        self.page_key.grid(row=5, column=0, sticky="ew", pady=(8, 0))

        acts = tk.Frame(host, bg=theme.BG)
        acts.grid(row=1, column=0, sticky="sew")
        Hairline(acts).pack(fill="x", pady=(14, 10))
        self.btn_gone = FlatButton(acts, "删除已消失", self.delete_gone, ghost=True)
        self.btn_gone.pack(anchor="w")
        self.btn_restart = FlatButton(acts, "重开资源管理器", self.restart_shell, ghost=True)
        self.btn_restart.pack(anchor="w", pady=(6, 0))
        self.btn_delete = FlatButton(acts, "删除记录", self.delete_selected, accent=True)
        self.btn_delete.pack(anchor="w", pady=(12, 0))
        self.btn_delete.set_muted(True)

    def _set_icon(self, blob: bytes) -> None:
        self._icon_image = None
        self.page_icon.configure(image="", text="")
        self.page_icon.grid_remove()
        size = records.png_size(blob)
        if not size:
            return
        try:
            image = tk.PhotoImage(data=base64.b64encode(blob).decode("ascii"))
            factor = records.fit_factor(*size)
            if factor > 1:
                image = image.subsample(factor, factor)
            self._icon_image = image
            self.page_icon.configure(image=image)
            self.page_icon.grid()
        except Exception:
            self._icon_image = None
            self.page_icon.configure(image="", text="")
            self.page_icon.grid_remove()

    def _show(self, item: records.TrayRecord | None) -> None:
        if item is None:
            self._set_icon(b"")
            self.page_name.configure(text="未选择")
            self.page_meta.configure(text="从左侧点选一项")
            self.page_state.configure(text="")
            self.page_key.configure(text="")
            self.path_text.set("")
            self.btn_delete.set_muted(True)
            return
        color = theme.UPDATE if item.state == "已消失" else (theme.OK if item.state == "还在" else theme.MUTED)
        self._set_icon(item.snapshot)
        self.page_name.configure(text=item.name)
        self.page_meta.configure(text=item.path or "路径未知")
        self.page_state.configure(text=item.state, fg=color)
        self.page_key.configure(text=item.identity_text())
        self.path_text.set(item.path or "")
        self.btn_delete.set_muted(not records.can_delete(item))

    def apply_filter(self) -> None:
        query = self.filter_text.get().strip()
        only_gone = bool(self.only_gone.get())
        if not query and not only_gone:
            rows = self.items
        else:
            rows = [item for item in self.items if records.matches(item, query, only_gone)]
        current = self.catalog.current()
        keep = current.key if current else ""
        self.catalog.set_items(rows, keep_key=keep)
        missing = sum(1 for item in self.items if item.state == "已消失")
        self.btn_gone.set_muted(missing == 0)
        self.status.set(f"{len(rows)} / {len(self.items)}      已消失 {missing}")

    def refresh(self) -> None:
        self.rule.configure(bg=theme.ACCENT)
        self.status.set("正在读取…")
        self.update_idletasks()
        self.items = records.load_records()
        self.apply_filter()
        self.rule.configure(bg=theme.LINE)

    def delete_selected(self) -> None:
        item = self.catalog.current()
        if item is None:
            messagebox.showinfo(APP_TITLE, "先在左侧点一项。", parent=self)
            return
        if not records.can_delete(item):
            messagebox.showinfo(APP_TITLE, "只有确认文件已消失的记录才可删除", parent=self)
            return
        if not messagebox.askyesno(
            APP_TITLE,
            f"删除「{item.confirm_name()}」这条记录？\n\n只去掉 Windows 记住的、文件已经不在的图标。",
            parent=self,
        ):
            return
        try:
            records.delete_keys([item.key])
        except OSError as exc:
            messagebox.showerror(APP_TITLE, f"没有删掉。\n{exc}", parent=self)
            return
        self.refresh()

    def delete_gone(self) -> None:
        keys = [item.key for item in self.items if item.state == "已消失"]
        if not keys:
            messagebox.showinfo(APP_TITLE, "没有已消失的记录。", parent=self)
            return
        if not messagebox.askyesno(APP_TITLE, f"删除 {len(keys)} 条已消失的记录？", parent=self):
            return
        try:
            removed = records.delete_keys(keys)
        except OSError as exc:
            messagebox.showerror(APP_TITLE, f"没有删完。\n{exc}", parent=self)
            self.refresh()
            return
        self.refresh()
        self.status.set(f"已删除 {removed} 条")

    def restart_shell(self) -> None:
        if not messagebox.askyesno(
            APP_TITLE,
            "重开资源管理器后，任务栏才会丢掉已删的图标。打开的文件夹窗口会关掉。",
            parent=self,
        ):
            return
        records.restart_explorer()
