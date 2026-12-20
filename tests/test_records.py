"""回归：还在的程序不能被当成已消失，选中的身份不能串到另一条。"""
from __future__ import annotations

import os
import stat
import struct
import threading
import time
import unittest
import unittest.mock
import winreg

from app import records, theme

_GUID = "{1AC14E77-02E7-4E5D-B744-2EB1AE5198B7}"


def _file(_path):
    class Info:
        st_mode = stat.S_IFREG

    return Info()


def _directory(_path):
    class Info:
        st_mode = stat.S_IFDIR

    return Info()


def _missing(path):
    raise FileNotFoundError(2, "missing", path)


def _denied(path):
    raise PermissionError(13, "denied", path)


def _network(path):
    err = OSError(53, "network", path)
    err.winerror = 53
    raise err


def _png(width: int, height: int) -> bytes:
    return _PNG_SIG + struct.pack(">I", 13) + b"IHDR" + struct.pack(">II", width, height)


_PNG_SIG = b"\x89PNG\r\n\x1a\n"


class PresenceTests(unittest.TestCase):
    def test_unresolved_known_folder_is_unknown(self) -> None:
        view = records.expand_path(_GUID + r"\app.exe", folder_lookup=lambda _text: None)
        self.assertFalse(view.checked)
        self.assertEqual(records.presence(view), "未知")

    def test_lookup_error_keeps_the_tooltip(self) -> None:
        def boom(_text):
            raise ValueError("bad guid")

        items = records.records_from_entries(
            [
                {
                    "key": "k",
                    "path_kind": winreg.REG_SZ,
                    "path": "{" + ("Z" * 36) + r"}\app.exe",
                    "tip_kind": winreg.REG_SZ,
                    "tip": "还要看得见",
                }
            ],
            stat_fn=_missing,
            folder_lookup=boom,
        )
        self.assertEqual(items[0].name, "还要看得见")
        self.assertEqual(items[0].state, "未知")

    def test_unexpanded_env_is_unknown(self) -> None:
        view = records.expand_path(r"%NOT_A_REAL_ICON_VAR%\app.exe")
        self.assertIn("%", view.text)
        self.assertFalse(view.checked)
        self.assertEqual(records.presence(view), "未知")

    def test_permission_error_is_unknown(self) -> None:
        view = records.PathView(r"C:\Windows\System32\notepad.exe", True)
        self.assertEqual(records.presence(view, stat_fn=_denied), "未知")

    def test_network_error_is_unknown(self) -> None:
        view = records.PathView(r"\\server\share\app.exe", True)
        self.assertEqual(records.presence(view, stat_fn=_network), "未知")

    def test_directory_is_unknown(self) -> None:
        view = records.PathView(r"C:\Windows", True)
        self.assertEqual(records.presence(view, stat_fn=_directory), "未知")

    def test_relative_path_is_unknown(self) -> None:
        view = records.expand_path("notepad.exe")
        self.assertFalse(view.checked)
        self.assertEqual(records.presence(view, stat_fn=_missing), "未知")

    def test_missing_file_on_a_trusted_path_is_gone(self) -> None:
        view = records.PathView(r"C:\no\such\traydex-missing.exe", True)
        self.assertEqual(records.presence(view, stat_fn=_missing), "已消失")

    def test_existing_file_is_present(self) -> None:
        view = records.PathView(r"C:\Windows\System32\notepad.exe", True)
        self.assertEqual(records.presence(view, stat_fn=_file), "还在")

    def test_plain_path_does_not_consult_known_folders(self) -> None:
        def boom(_text):
            raise AssertionError("普通路径不应查已知文件夹")

        view = records.expand_path(r"C:\no\such\{not-a-folder}\app.exe", folder_lookup=boom)
        self.assertTrue(view.checked)
        self.assertEqual(records.presence(view, stat_fn=_missing), "已消失")

    def test_system_notepad_is_present(self) -> None:
        view = records.expand_path(r"%SystemRoot%\System32\notepad.exe")
        self.assertEqual(records.presence(view), "还在")

    def test_missing_under_system_root_is_gone(self) -> None:
        view = records.expand_path(r"%SystemRoot%\System32\no-such-traydex-file.exe")
        self.assertEqual(records.presence(view), "已消失")

    def test_known_folder_notepad_is_present(self) -> None:
        view = records.expand_path(_GUID + r"\notepad.exe")
        self.assertTrue(view.checked)
        self.assertEqual(records.presence(view), "还在")


class EntryTests(unittest.TestCase):
    def test_expand_sz_path_stays_visible(self) -> None:
        items = records.records_from_entries(
            [
                {
                    "key": "k",
                    "path_kind": winreg.REG_EXPAND_SZ,
                    "path": r"C:\no\such\traydex-missing.exe",
                    "tip_kind": winreg.REG_SZ,
                    "tip": "Demo",
                }
            ],
            stat_fn=_missing,
        )
        self.assertEqual(items[0].path, r"C:\no\such\traydex-missing.exe")
        self.assertEqual(items[0].name, "Demo")
        self.assertEqual(items[0].state, "已消失")

    def test_one_bad_entry_does_not_hide_the_other(self) -> None:
        def boom(path):
            if str(path).endswith("bad.exe"):
                raise RuntimeError("boom")
            raise FileNotFoundError(path)

        items = records.records_from_entries(
            [
                {"key": "b", "path_kind": winreg.REG_SZ, "path": r"C:\gone\bad.exe", "tip": "B"},
                {"key": "a", "path_kind": winreg.REG_SZ, "path": r"C:\gone\ok.exe", "tip": "A"},
            ],
            stat_fn=boom,
        )
        states = {item.key: item.state for item in items}
        self.assertEqual(states["a"], "已消失")
        self.assertEqual(states["b"], "未知")

    def test_same_name_sorts_by_key(self) -> None:
        entries = [
            {
                "key": "b",
                "path_kind": winreg.REG_SZ,
                "path": r"C:\gone\a.exe",
                "tip_kind": winreg.REG_SZ,
                "tip": "Same",
            },
            {
                "key": "a",
                "path_kind": winreg.REG_SZ,
                "path": r"C:\gone\b.exe",
                "tip_kind": winreg.REG_SZ,
                "tip": "Same",
            },
        ]
        forward = records.records_from_entries(entries, stat_fn=_missing)
        backward = records.records_from_entries(list(reversed(entries)), stat_fn=_missing)
        self.assertEqual([item.key for item in forward], ["a", "b"])
        self.assertEqual([item.key for item in backward], ["a", "b"])

    def test_uid_is_part_of_the_visible_identity(self) -> None:
        png = _png(32, 32)
        items = records.records_from_entries(
            [
                {
                    "key": "{key}",
                    "path_kind": winreg.REG_SZ,
                    "path": r"C:\Windows\explorer.exe",
                    "tip_kind": winreg.REG_SZ,
                    "tip": "explorer.exe",
                    "uid_kind": winreg.REG_DWORD,
                    "uid": 7,
                    "snap_kind": winreg.REG_BINARY,
                    "snapshot": png,
                }
            ],
            stat_fn=_file,
        )
        item = items[0]
        self.assertEqual(item.uid, "7")
        self.assertIn("UID 7", item.list_pair())
        self.assertIn("UID 7", item.confirm_name())
        self.assertIn("{key}", item.identity_text())
        self.assertEqual(item.snapshot, png)
        self.assertTrue(records.matches(item, "uid 7", False))
        self.assertFalse(records.matches(item, "uid 8", False))
        self.assertFalse(records.matches(item, "", True))

    def test_non_png_snapshot_is_not_shown_as_an_icon(self) -> None:
        items = records.records_from_entries(
            [
                {
                    "key": "k",
                    "path_kind": winreg.REG_SZ,
                    "path": r"C:\Windows\explorer.exe",
                    "snap_kind": winreg.REG_BINARY,
                    "snapshot": b"GIF89a-not-a-png",
                }
            ],
            stat_fn=_file,
        )
        self.assertEqual(items[0].snapshot, b"")

    def test_unsafe_delete_writes_nothing(self) -> None:
        for bad in ("", ".", "..", "a\\b", "a/b", "a\x00b"):
            calls: list[str] = []
            with self.subTest(bad=bad):
                with self.assertRaises(OSError):
                    records.delete_keys(["{safe-first}", bad], deleter=calls.append)
                self.assertEqual(calls, [])

    def test_safe_delete_removes_only_the_named_key(self) -> None:
        calls: list[str] = []
        result = records.delete_keys(["{11111111-1111-1111-1111-111111111111}"], deleter=calls.append)
        self.assertEqual(result.removed, 1)
        self.assertEqual(result.failed, ())
        self.assertEqual(calls, ["{11111111-1111-1111-1111-111111111111}"])


class SnapshotTests(unittest.TestCase):
    def test_png_header_and_fit(self) -> None:
        blob = _png(96, 48)
        self.assertEqual(records.snapshot_png(blob), blob)
        self.assertEqual(records.png_size(blob), (96, 48))
        self.assertEqual(records.fit_factor(96, 48), 2)
        self.assertEqual(records.fit_factor(16, 16), 1)
        self.assertIsNone(records.snapshot_png(b"not a png"))
        self.assertIsNone(records.png_size(b"\x89PNG\r\n\x1a\n" + b"xxxx"))


class SelectionTests(unittest.TestCase):
    def test_missing_key_does_not_fall_through_to_another_row(self) -> None:
        self.assertEqual(records.selection_index(["a", "b"], "missing"), -1)

    def test_kept_key_stays_on_that_row(self) -> None:
        self.assertEqual(records.selection_index(["a", "b"], "b"), 1)

    def test_first_load_selects_the_first_row(self) -> None:
        self.assertEqual(records.selection_index(["a", "b"], ""), 0)

    def test_empty_list_selects_nothing(self) -> None:
        self.assertEqual(records.selection_index([], "a"), -1)


class DeleteGuardTests(unittest.TestCase):
    def test_only_gone_records_can_be_deleted(self) -> None:
        gone = records.TrayRecord("g", "A", "已消失", r"C:\gone\a.exe")
        here = records.TrayRecord("h", "A", "还在", r"C:\Windows\notepad.exe")
        unknown = records.TrayRecord("u", "A", "未知", "")
        self.assertTrue(records.can_delete(gone))
        self.assertFalse(records.can_delete(here))
        self.assertFalse(records.can_delete(unknown))

    def test_icon_guid_distinguishes_a_record_without_uid(self) -> None:
        item = records.TrayRecord("k", "Same", "已消失", r"C:\gone\a.exe", icon_guid="{guid}")
        self.assertIn("{guid}", item.list_pair())
        self.assertEqual(item.confirm_name(), "Same（{guid}）")

    def test_key_distinguishes_same_name_when_uid_and_guid_are_empty(self) -> None:
        one = records.TrayRecord("key-a", "Same", "已消失", r"C:\gone\a.exe")
        two = records.TrayRecord("key-b", "Same", "已消失", r"C:\gone\b.exe")
        self.assertIn("key-a", one.list_pair())
        self.assertIn("key-b", two.list_pair())
        self.assertEqual(one.confirm_name(), "Same（key-a）")
        self.assertEqual(two.confirm_name(), "Same（key-b）")
        self.assertNotEqual(one.confirm_name(), two.confirm_name())
        self.assertNotEqual(one.list_pair(), two.list_pair())


class RegistryReadTests(unittest.TestCase):
    def test_one_subkey_open_error_keeps_the_rest_as_unknown(self) -> None:
        class Handle:
            def __enter__(self):
                return self

            def __exit__(self, *_args):
                return False

        def open_key(_key, subkey):
            if subkey == records.ROOT:
                return Handle()
            if subkey == "bad":
                raise OSError(5, "access", subkey)
            return Handle()

        def query(_key):
            return (2, 0, 0)

        def enum(_key, index):
            return ("good", "bad")[index]

        def read_value(key, name):
            if name == "ExecutablePath":
                return winreg.REG_SZ, r"C:\gone\ok.exe"
            return None, None

        with unittest.mock.patch("app.records.winreg.OpenKey", side_effect=open_key), unittest.mock.patch(
            "app.records.winreg.QueryInfoKey", side_effect=query
        ), unittest.mock.patch("app.records.winreg.EnumKey", side_effect=enum), unittest.mock.patch(
            "app.records._read_value", side_effect=read_value
        ):
            entries = records._read_entries()

        self.assertEqual([entry["key"] for entry in entries], ["good", "bad"])
        items = records.records_from_entries(entries, stat_fn=_missing)
        states = {item.key: item.state for item in items}
        self.assertEqual(states["good"], "已消失")
        self.assertEqual(states["bad"], "未知")

    def test_enum_error_keeps_keys_already_read(self) -> None:
        class Handle:
            def __enter__(self):
                return self

            def __exit__(self, *_args):
                return False

        def open_key(_key, subkey):
            return Handle()

        def query(_key):
            return (2, 0, 0)

        def enum(_key, index):
            if index == 1:
                raise OSError(234, "no more", None)
            return "good"

        def read_value(_key, name):
            if name == "ExecutablePath":
                return winreg.REG_SZ, r"C:\gone\ok.exe"
            return None, None

        with unittest.mock.patch("app.records.winreg.OpenKey", side_effect=open_key), unittest.mock.patch(
            "app.records.winreg.QueryInfoKey", side_effect=query
        ), unittest.mock.patch("app.records.winreg.EnumKey", side_effect=enum), unittest.mock.patch(
            "app.records._read_value", side_effect=read_value
        ):
            entries = records._read_entries()

        self.assertEqual([entry["key"] for entry in entries], ["good"])
        items = records.records_from_entries(entries, stat_fn=_missing)
        self.assertEqual(items[0].state, "已消失")


class GuiGuardTests(unittest.TestCase):
    def _settle(self, app, timeout: float = 2.0) -> None:
        deadline = time.time() + timeout
        while app._busy and time.time() < deadline:
            app.update()
            time.sleep(0.01)
        app.update()

    def _app(self):
        try:
            from app.gui import App
        except ModuleNotFoundError:
            self.skipTest("tkinter is not installed")

        with unittest.mock.patch("app.records.load_records", return_value=[]):
            app = App()
        app.withdraw()
        for after_id in app.tk.call("after", "info"):
            app.after_cancel(after_id)
        return app

    def test_missing_selection_clears_the_page(self) -> None:
        app = self._app()
        try:
            item = records.TrayRecord("k1", "A", "已消失", r"C:\gone\a.exe")
            app.items = [item]
            app.catalog.set_items([item], keep_key="k1")
            self.assertEqual(app.catalog.current().key, "k1")
            app.catalog.set_items([], keep_key="k1")
            self.assertIsNone(app.catalog.current())
            self.assertEqual(app.page_name.cget("text"), "未选择")
            self.assertEqual(app.btn_delete.cget("fg"), theme.FAINT)
        finally:
            app.destroy()

    def test_present_or_unknown_selection_does_not_delete(self) -> None:
        app = self._app()
        try:
            for state in ("还在", "未知"):
                item = records.TrayRecord("k", "A", state, r"C:\Windows\notepad.exe")
                app.items = [item]
                app.catalog.set_items([item], keep_key="k")
                with unittest.mock.patch("app.gui.records.delete_keys") as delete, unittest.mock.patch(
                    "app.gui.messagebox.askyesno"
                ) as ask, unittest.mock.patch("app.gui.messagebox.showinfo") as info:
                    app.delete_selected()
                delete.assert_not_called()
                ask.assert_not_called()
                info.assert_not_called()
                self.assertIn("只有确认文件已消失的记录才可删除", app.status.get())
                app.catalog._activate()
                delete.assert_not_called()
        finally:
            app.destroy()

    def test_chip_count_and_actions_follow_the_selection(self) -> None:
        app = self._app()
        try:
            gone = records.TrayRecord("g", "Gone", "已消失", r"C:\gone\a.exe")
            here = records.TrayRecord("h", "Here", "还在", r"C:\Windows\notepad.exe")
            self.assertEqual(app.catalog.empty_text, "尚未读取，点击「刷新」")
            self.assertFalse(app._acts.winfo_manager())
            app._loaded = True
            app.items = [gone, here]
            app.apply_filter()
            self.assertEqual(app.chip.cget("text"), "已消失 · 1")
            self.assertEqual(app.chip.cget("fg"), theme.MUTED)
            self.assertEqual(app._acts.winfo_manager(), "grid")
            app.catalog.set_items([], keep_key="missing")
            self.assertFalse(app._acts.winfo_manager())
            self.assertEqual(app.page_name.cget("text"), "未选择")
            self.assertEqual(app.btn_delete.cget("fg"), theme.FAINT)
            app.catalog.set_items([here], keep_key="h")
            self.assertEqual(app.btn_delete.cget("fg"), theme.FAINT)
            self.assertIn("通知区图标", app.page_meta.get("1.0", "end"))
            app.catalog.set_items([gone], keep_key="g")
            self.assertNotEqual(app.btn_delete.cget("fg"), theme.FAINT)
            app.filter_text.set("no-such-icon")
            app.only_gone.set(True)
            app._reset_filter()
            self.assertEqual(app.filter_text.get(), "")
            self.assertFalse(app.only_gone.get())
            app.items = []
            app.apply_filter()
            self.assertEqual(app.catalog.empty_text, "没有记住的图标")
            self.assertEqual(app.chip.cget("text"), "已消失 · 0")
            self.assertEqual(app.chip.cget("fg"), theme.FAINT)
            app.items = [here]
            app.filter_text.set("missing-token")
            app.apply_filter()
            self.assertEqual(app.catalog.empty_text, "没有符合条件的图标")
            app.update_idletasks()
            heights = (
                app.btn_refresh.winfo_reqheight(),
                app.chip.winfo_reqheight(),
                app.search.winfo_reqheight(),
            )
            self.assertEqual(len(set(heights)), 1)
            self.assertEqual(app._book.cget("bg"), theme.SURFACE)
        finally:
            app.destroy()

    def test_short_window_keeps_state_above_actions(self) -> None:
        app = self._app()
        try:
            item = records.TrayRecord(
                "k",
                "Bitdefender Endpoint Security Tools",
                "还在",
                r"C:\Program Files (x86)\Bitdefender\Endpoint Security\UI\EPSSecurityConsole.exe",
                uid="32769",
            )
            app._loaded = True
            app.items = [item]
            app.geometry("1220x600+40+40")
            app.deiconify()
            app.apply_filter()
            app.update()
            self.assertTrue(app._ver.winfo_ismapped())
            self.assertGreaterEqual(app._acts.winfo_y(), app._ver.winfo_y() + app._ver.winfo_height() - 1)
            host = app._acts.master
            self.assertLessEqual(app._acts.winfo_y() + app._acts.winfo_height(), host.winfo_height() + 1)
            self.assertGreater(app.page_state.winfo_height(), 0)
        finally:
            app.withdraw()
            app.destroy()

    def test_large_catalog_draws_one_screen(self) -> None:
        try:
            app = self._app()
        except ModuleNotFoundError:
            self.skipTest("tkinter is not installed")
            return
        try:
            items = [
                records.TrayRecord(f"k{i}", f"Name {i}", "还在", r"C:\App\a.exe", uid=str(i))
                for i in range(3800)
            ]
            app.catalog.configure(width=700, height=640)
            app.update_idletasks()
            app.catalog.set_items(items, keep_key="k0")
            drawn = len(app.catalog.find_all())
            self.assertGreater(drawn, 0)
            self.assertLess(drawn, 400)
            self.assertEqual(app.catalog.current().key, "k0")
            app.catalog.yview_moveto(0.9)
            app.catalog._draw()
            self.assertLess(len(app.catalog.find_all()), 400)
            self.assertEqual(app.catalog.current().key, "k0")
        finally:
            app.destroy()

    def test_search_write_filters_without_a_key_event(self) -> None:
        app = self._app()
        try:
            gone = records.TrayRecord("g", "Gone", "已消失", r"C:\gone\a.exe")
            here = records.TrayRecord("h", "Here", "还在", r"C:\Windows\notepad.exe")
            app._loaded = True
            app.items = [gone, here]
            app.apply_filter()
            app.filter_text.set("Gone")
            self.assertEqual([item.key for item in app.catalog.items], ["g", "h"])
            self.assertIsNotNone(app.search._debounce)
            time.sleep(0.12)
            app.update()
            self.assertEqual([item.key for item in app.catalog.items], ["g"])
        finally:
            app.destroy()

    def test_filtered_delete_names_rows_outside_the_filter(self) -> None:
        app = self._app()
        try:
            shown = records.TrayRecord("a", "Alpha", "已消失", r"C:\gone\a.exe")
            hidden = records.TrayRecord("b", "Beta", "已消失", r"C:\gone\b.exe")
            app._loaded = True
            app.items = [shown, hidden]
            app.filter_text.set("Alpha")
            app.apply_filter()
            seen: dict[str, str] = {}

            def ask(_title, text, parent=None):
                seen["text"] = text
                return False

            with unittest.mock.patch("app.gui.messagebox.askyesno", side_effect=ask):
                app.delete_gone()
            self.assertIn("全部 2 条", seen["text"])
            self.assertIn("筛选外", seen["text"])
            self.assertFalse(app._busy)
        finally:
            app.destroy()

    def test_delete_selected_skips_a_file_that_came_back(self) -> None:
        app = self._app()
        try:
            item = records.TrayRecord("k", "A", "已消失", r"C:\gone\a.exe")
            app._loaded = True
            app.items = [item]
            app.catalog.set_items([item], keep_key="k")
            plan = records.DeletePlan((), (("k", "还在"),))
            with unittest.mock.patch("app.gui.messagebox.askyesno", return_value=True), unittest.mock.patch(
                "app.gui.records.plan_deletes", return_value=plan
            ), unittest.mock.patch("app.gui.records.delete_keys") as delete, unittest.mock.patch(
                "app.gui.records.load_records",
                return_value=[records.TrayRecord("k", "A", "还在", r"C:\App\a.exe")],
            ):
                app.delete_selected()
                self._settle(app)
            delete.assert_not_called()
            self.assertIn("已跳过", app.status.get())
            self.assertIn("还在", app.status.get())
        finally:
            app.destroy()

    def test_delete_gone_keeps_a_key_that_came_back(self) -> None:
        app = self._app()
        try:
            gone = records.TrayRecord("gone", "Gone", "已消失", r"C:\gone\a.exe")
            back = records.TrayRecord("back", "Back", "已消失", r"C:\gone\b.exe")
            app._loaded = True
            app.items = [gone, back]
            app.catalog.set_items([gone, back], keep_key="gone")
            plan = records.DeletePlan(("gone",), (("back", "还在"),))
            with unittest.mock.patch("app.gui.messagebox.askyesno", return_value=True), unittest.mock.patch(
                "app.gui.records.plan_deletes", return_value=plan
            ), unittest.mock.patch(
                "app.gui.records.delete_keys", return_value=records.DeleteResult(1, ())
            ) as delete, unittest.mock.patch("app.gui.records.load_records", return_value=[]):
                app.delete_gone()
                self._settle(app)
            delete.assert_called_once_with(["gone"])
            self.assertIn("已删除 1 条", app.status.get())
            self.assertIn("跳过 1 条", app.status.get())
        finally:
            app.destroy()

    def test_refresh_returns_while_the_disk_check_is_still_running(self) -> None:
        app = self._app()
        release = threading.Event()
        try:
            started = threading.Event()

            def slow():
                started.set()
                if not release.wait(2):
                    raise TimeoutError("release")
                return []

            with unittest.mock.patch("app.gui.records.load_records", side_effect=slow):
                app.refresh()
                self.assertTrue(app._busy)
                self.assertTrue(started.wait(1))
                release.set()
                self._settle(app)
            self.assertFalse(app._busy)
            self.assertTrue(app._loaded)
            self.assertEqual(app.rule.cget("bg"), theme.LINE)
        finally:
            release.set()
            app.destroy()

    def test_refresh_while_busy_does_not_start_another_load(self) -> None:
        app = self._app()
        release = threading.Event()
        try:
            started = threading.Event()
            calls: list[int] = []

            def slow():
                calls.append(1)
                started.set()
                if not release.wait(2):
                    raise TimeoutError("release")
                return []

            with unittest.mock.patch("app.gui.records.load_records", side_effect=slow):
                app.refresh()
                self.assertTrue(started.wait(1))
                app.refresh()
                release.set()
                self._settle(app)
            self.assertEqual(calls, [1])
        finally:
            release.set()
            app.destroy()

    def test_restart_returns_before_explorer_finishes(self) -> None:
        app = self._app()
        release = threading.Event()
        try:
            started = threading.Event()

            def slow():
                started.set()
                if not release.wait(2):
                    raise TimeoutError("release")

            with unittest.mock.patch("app.gui.messagebox.askyesno", return_value=True), unittest.mock.patch(
                "app.gui.records.restart_explorer", side_effect=slow
            ):
                app.restart_shell()
                self.assertTrue(started.wait(1))
                self.assertTrue(app._busy)
                release.set()
                self._settle(app)
            self.assertFalse(app._busy)
            self.assertEqual(app.status.get(), "已重开资源管理器")
        finally:
            release.set()
            app.destroy()


class ScaleTests(unittest.TestCase):
    def test_one_thousand_duplicate_paths_stat_once(self) -> None:
        calls: list[str] = []

        def stat(path):
            calls.append(path)
            raise FileNotFoundError(2, "missing", path)

        entries = [
            {
                "key": f"k{i}",
                "path_kind": winreg.REG_SZ,
                "path": r"C:\gone\same.exe",
                "tip_kind": winreg.REG_SZ,
                "tip": "Same",
            }
            for i in range(1000)
        ]
        items = records.records_from_entries(entries, stat_fn=stat)
        self.assertEqual(len(calls), 1)
        self.assertEqual(len(items), 1000)
        self.assertTrue(all(item.state == "已消失" for item in items))
        self.assertTrue(all(records.can_delete(item) for item in items))

    def test_refresh_checks_the_disk_again(self) -> None:
        calls: list[str] = []

        def check(path):
            calls.append(path)
            if len(calls) == 1:
                raise FileNotFoundError(2, "missing", path)
            return _file(path)

        entry = {
            "key": "a",
            "path_kind": winreg.REG_SZ,
            "path": r"C:\App\a.exe",
            "tip_kind": winreg.REG_SZ,
            "tip": "A",
        }
        first = records.records_from_entries([entry], stat_fn=check)
        second = records.records_from_entries([entry], stat_fn=check)
        self.assertEqual(first[0].state, "已消失")
        self.assertEqual(second[0].state, "还在")
        self.assertFalse(records.can_delete(second[0]))
        self.assertEqual(len(calls), 2)

    def test_different_missing_files_are_checked_separately(self) -> None:
        calls: list[str] = []

        def stat(path):
            calls.append(path)
            raise FileNotFoundError(2, "missing", path)

        items = records.records_from_entries(
            [
                {"key": "a", "path_kind": winreg.REG_SZ, "path": r"C:\gone\a.exe"},
                {"key": "b", "path_kind": winreg.REG_SZ, "path": r"C:\gone\b.exe"},
            ],
            stat_fn=stat,
        )
        self.assertEqual(calls, [r"C:\gone\a.exe", r"C:\gone\b.exe"])
        self.assertEqual({item.state for item in items}, {"已消失"})

    def test_cached_permission_error_stays_unknown(self) -> None:
        calls: list[str] = []

        def stat(path):
            calls.append(path)
            raise PermissionError(13, "denied", path)

        items = records.records_from_entries(
            [
                {"key": "a", "path_kind": winreg.REG_SZ, "path": r"C:\secret\a.exe", "tip": "A"},
                {"key": "b", "path_kind": winreg.REG_SZ, "path": r"C:\secret\a.exe", "tip": "B"},
            ],
            stat_fn=stat,
        )
        self.assertEqual(len(calls), 1)
        self.assertEqual([item.state for item in items], ["未知", "未知"])
        self.assertFalse(any(records.can_delete(item) for item in items))

    def test_repeated_known_folder_is_resolved_once(self) -> None:
        calls: list[str] = []

        def lookup(text):
            calls.append(text)
            return r"C:\Windows\System32"

        path = _GUID + r"\notepad.exe"
        items = records.records_from_entries(
            [
                {"key": "a", "path_kind": winreg.REG_SZ, "path": path, "tip_kind": winreg.REG_SZ, "tip": "A"},
                {"key": "b", "path_kind": winreg.REG_SZ, "path": path, "tip_kind": winreg.REG_SZ, "tip": "B"},
            ],
            stat_fn=_file,
            folder_lookup=lookup,
        )
        self.assertEqual(calls, [_GUID[1:-1]])
        self.assertEqual([item.state for item in items], ["还在", "还在"])

    def test_search_blob_uses_the_visible_fields(self) -> None:
        item = records.TrayRecord("k", "Name", "还在", r"C:\App\a.exe", uid="3", icon_guid="{g}")
        blob = " ".join(
            (item.name, item.path, item.list_pair(), item.state, item.uid, item.icon_guid, item.key)
        ).casefold()
        self.assertEqual(item.search_blob(), blob)
        self.assertEqual(item.search_blob(), blob)
        self.assertTrue(records.matches(item, "name", False))
        self.assertTrue(records.matches(item, "{g}", False))
        self.assertFalse(records.matches(item, "missing-token", False))

    def test_a_thousand_times_more_rows_still_span_one_screen(self) -> None:
        count = 38 * 1000
        row = 56
        height = 640
        for top in (0, 1, 55, 56, 5600, 10000.5, row * count):
            first, last = records.visible_row_range(top, height, row, count)
            self.assertGreaterEqual(first, 0)
            self.assertLessEqual(last, count)
            self.assertLessEqual(last - first, 20)
            self.assertGreaterEqual(count / 20, 1000)

    def test_visible_range_covers_the_viewport(self) -> None:
        row, height, count = 56, 640, 38000
        limit = count * row
        for top in (0, 1, 55, 56, 5600, 10000.5, limit - 10):
            first, last = records.visible_row_range(top, height, row, count, pad=0)
            self.assertLessEqual(first * row, top)
            self.assertGreaterEqual(last * row, min(top + height, limit))


class VolumeTests(unittest.TestCase):
    def test_offline_root_is_unknown_and_not_deletable(self) -> None:
        calls: list[str] = []

        def stat(path):
            calls.append(path)
            err = FileNotFoundError(3, "The system cannot find the path specified", path)
            err.winerror = 3
            raise err

        view = records.PathView(r"E:\apps\traydex-missing.exe", True)
        state = records.presence(view, stat_fn=stat, volume_ready=lambda _root: False)
        self.assertEqual(state, "未知")
        self.assertEqual(calls, [])
        items = records.records_from_entries(
            [
                {
                    "key": "e",
                    "path_kind": winreg.REG_SZ,
                    "path": r"E:\apps\traydex-missing.exe",
                    "tip_kind": winreg.REG_SZ,
                    "tip": "移动盘",
                }
            ],
            stat_fn=stat,
            volume_ready=lambda _root: False,
        )
        self.assertEqual(items[0].state, "未知")
        self.assertFalse(records.can_delete(items[0]))
        self.assertEqual(calls, [])

    def test_missing_root_does_not_touch_the_disk(self) -> None:
        with unittest.mock.patch("app.records.drive_type", return_value=1), unittest.mock.patch(
            "app.records.os.stat"
        ) as stat_fn:
            self.assertFalse(records.drive_ready(r"Z:\\"))
        stat_fn.assert_not_called()

    def test_unreadable_root_is_not_ready(self) -> None:
        with unittest.mock.patch("app.records.drive_type", return_value=3), unittest.mock.patch(
            "app.records.os.stat", side_effect=OSError(21, "device not ready")
        ):
            self.assertFalse(records.drive_ready(r"E:\\"))

    def test_winerror_3_on_a_ready_volume_is_gone(self) -> None:
        def stat(path):
            err = FileNotFoundError(3, "The system cannot find the path specified", path)
            err.winerror = 3
            raise err

        view = records.PathView(r"C:\no\such\traydex-missing.exe", True)
        self.assertEqual(
            records.presence(view, stat_fn=stat, lstat_fn=stat, volume_ready=lambda _root: True),
            "已消失",
        )

    def test_other_winerror_stays_unknown(self) -> None:
        def stat(path):
            err = FileNotFoundError(2, "not ready", path)
            err.winerror = 21
            raise err

        view = records.PathView(r"C:\gone\a.exe", True)
        self.assertEqual(
            records.presence(view, stat_fn=stat, volume_ready=lambda _root: True),
            "未知",
        )

    def test_unc_is_unknown_without_a_probe(self) -> None:
        calls: list[str] = []

        def stat(path):
            calls.append(path)
            err = FileNotFoundError(3, "network", path)
            err.winerror = 3
            raise err

        view = records.PathView(r"\\server\share\app.exe", True)
        self.assertEqual(records.presence(view, stat_fn=stat), "未知")
        items = records.records_from_entries(
            [{"key": "u", "path_kind": winreg.REG_SZ, "path": r"\\server\share\app.exe", "tip": "U"}],
            stat_fn=stat,
        )
        self.assertEqual(items[0].state, "未知")
        self.assertFalse(records.can_delete(items[0]))
        self.assertEqual(calls, [])

    def test_reparse_point_is_not_gone(self) -> None:
        def missing(path):
            err = FileNotFoundError(2, "missing", path)
            err.winerror = 2
            raise err

        class Info:
            st_mode = stat.S_IFREG
            st_file_attributes = stat.FILE_ATTRIBUTE_REPARSE_POINT
            st_reparse_tag = 0x8000001B

        view = records.PathView(r"C:\Users\example\AppData\Local\Microsoft\WindowsApps\python.exe", True)
        state = records.presence(
            view,
            stat_fn=missing,
            lstat_fn=lambda _path: Info(),
            volume_ready=lambda _root: True,
        )
        self.assertEqual(state, "未知")
        self.assertFalse(records.can_delete(records.TrayRecord("k", "py", state, view.text)))

    def test_one_refresh_checks_an_offline_drive_once(self) -> None:
        roots: list[str] = []
        probed: list[str] = []

        def ready(root):
            roots.append(root)
            return False

        def stat(path):
            probed.append(path)
            err = FileNotFoundError(3, "missing", path)
            err.winerror = 3
            raise err

        items = records.records_from_entries(
            [
                {"key": "a", "path_kind": winreg.REG_SZ, "path": r"Z:\a.exe"},
                {"key": "b", "path_kind": winreg.REG_SZ, "path": r"Z:\b.exe"},
            ],
            stat_fn=stat,
            volume_ready=ready,
        )
        self.assertEqual(roots, ["Z:\\"])
        self.assertEqual(probed, [])
        self.assertEqual([item.state for item in items], ["未知", "未知"])
        self.assertFalse(any(records.can_delete(item) for item in items))


class DeletePlanTests(unittest.TestCase):
    def test_restored_file_is_not_deleted(self) -> None:
        def read_path(_key):
            return r"C:\App\restored.exe"

        plan = records.plan_deletes(
            ["{key}"],
            read_path=read_path,
            stat_fn=_file,
            volume_ready=lambda _root: True,
        )
        self.assertEqual(plan.delete, ())
        self.assertEqual(plan.skipped, (("{key}", "还在"),))

    def test_file_that_is_still_gone_can_be_deleted(self) -> None:
        def read_path(_key):
            return r"C:\gone\a.exe"

        def missing(path):
            err = FileNotFoundError(2, "missing", path)
            err.winerror = 2
            raise err

        plan = records.plan_deletes(
            ["{key}"],
            read_path=read_path,
            stat_fn=missing,
            lstat_fn=missing,
            volume_ready=lambda _root: True,
        )
        self.assertEqual(plan.delete, ("{key}",))
        self.assertEqual(plan.skipped, ())

    def test_only_the_key_that_came_back_is_skipped(self) -> None:
        def read_path(key):
            if key == "back":
                return r"C:\App\back.exe"
            return r"C:\gone\a.exe"

        def stat(path):
            if str(path).endswith("back.exe"):
                return _file(path)
            err = FileNotFoundError(2, "missing", path)
            err.winerror = 2
            raise err

        plan = records.plan_deletes(
            ["gone", "back"],
            read_path=read_path,
            stat_fn=stat,
            lstat_fn=stat,
            volume_ready=lambda _root: True,
        )
        self.assertEqual(plan.delete, ("gone",))
        self.assertEqual(plan.skipped, (("back", "还在"),))

    def test_unreadable_key_is_skipped(self) -> None:
        def read_path(_key):
            raise OSError("missing key")

        plan = records.plan_deletes(["{key}"], read_path=read_path)
        self.assertEqual(plan.delete, ())
        self.assertEqual(plan.skipped, (("{key}", "未知"),))

    def test_one_failure_still_reports_deletes_that_worked(self) -> None:
        def deleter(name):
            if name == "b":
                raise OSError("nested")

        result = records.delete_keys(["a", "b", "c"], deleter=deleter)
        self.assertEqual(result.removed, 2)
        self.assertEqual([name for name, _msg in result.failed], ["b"])

    def test_nested_key_is_removed_child_first(self) -> None:
        parent = records.ROOT + r"\parent"
        order: list[str] = []
        children = {parent: ["child"], parent + r"\child": []}
        records._delete_tree(
            parent,
            list_children=lambda path: list(children.get(path, [])),
            remove=order.append,
        )
        self.assertEqual(order, [parent + r"\child", parent])

    def test_unsafe_child_does_not_remove_the_parent(self) -> None:
        parent = records.ROOT + r"\parent"
        order: list[str] = []
        with self.assertRaises(OSError):
            records._delete_tree(
                parent,
                list_children=lambda path: ["a\\b"] if path == parent else [],
                remove=order.append,
            )
        self.assertEqual(order, [])


class RestartTests(unittest.TestCase):
    def test_console_stays_hidden_when_explorer_returns(self) -> None:
        calls: list[tuple[str, int]] = []

        def run(args, **kwargs):
            calls.append((args[0], kwargs.get("creationflags")))

            class Done:
                stdout = b"explorer.exe\r\n" if args[0] == "tasklist" else b""
                stderr = b""

            return Done()

        spawned: list = []
        records.restart_explorer(run=run, spawn=lambda *args, **kwargs: spawned.append(kwargs), sleep=lambda _delay: None)
        self.assertEqual(spawned, [])
        self.assertEqual([name for name, _flag in calls], ["taskkill", "tasklist"])
        self.assertNotEqual(records._NO_WINDOW, 0)
        self.assertTrue(all(flag == records._NO_WINDOW for _name, flag in calls))

    def test_explorer_is_started_only_if_it_stays_gone(self) -> None:
        spawned: list[tuple[list[str], int]] = []

        def run(_args, **_kwargs):
            class Done:
                stdout = b""
                stderr = b""

            return Done()

        def spawn(args, **kwargs):
            spawned.append((list(args), kwargs.get("creationflags")))

        records.restart_explorer(run=run, spawn=spawn, sleep=lambda _delay: None)
        self.assertEqual(spawned, [(["explorer.exe"], records._NO_WINDOW)])


@unittest.skipUnless(
    os.environ.get("TRAYDEX_LIVE_REGISTRY") == "1",
    "set TRAYDEX_LIVE_REGISTRY=1 to check the live registry",
)
class LiveRegistryTests(unittest.TestCase):
    def test_states_match_the_disk(self) -> None:
        items = records.load_records()
        self.assertGreater(len(items), 0)
        for item in items:
            if item.state == "已消失":
                self.assertFalse(os.path.isfile(item.path), item.pair)
            elif item.state == "还在":
                self.assertTrue(item.path)
                self.assertTrue(os.path.isfile(item.path), item.pair)
            if item.snapshot:
                self.assertIsNotNone(records.png_size(item.snapshot), item.pair)


if __name__ == "__main__":
    unittest.main()
