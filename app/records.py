"""读取 Windows 通知区域记住的图标。只有明确删除时才改注册表。"""
from __future__ import annotations

import ctypes
import os
import stat
import struct
import subprocess
import time
import uuid
import winreg
from ctypes import wintypes
from dataclasses import dataclass, field

ROOT = r"Control Panel\NotifyIconSettings"
_PNG = b"\x89PNG\r\n\x1a\n"


class GUID(ctypes.Structure):
    _fields_ = [
        ("Data1", wintypes.DWORD),
        ("Data2", wintypes.WORD),
        ("Data3", wintypes.WORD),
        ("Data4", ctypes.c_ubyte * 8),
    ]


_shell = ctypes.windll.shell32
_ole = ctypes.windll.ole32
_shell.SHGetKnownFolderPath.argtypes = [
    ctypes.POINTER(GUID),
    wintypes.DWORD,
    wintypes.HANDLE,
    ctypes.POINTER(ctypes.c_void_p),
]
_shell.SHGetKnownFolderPath.restype = ctypes.HRESULT
_ole.CoTaskMemFree.argtypes = [ctypes.c_void_p]


def _guid(text: str) -> GUID:
    value = uuid.UUID(text)
    return GUID.from_buffer_copy(value.bytes_le)


def known_folder(text: str) -> str | None:
    try:
        folder = _guid(text)
    except (ValueError, AttributeError):
        return None
    ptr = ctypes.c_void_p()
    try:
        hr = _shell.SHGetKnownFolderPath(ctypes.byref(folder), 0, None, ctypes.byref(ptr))
    except OSError:
        return None
    if hr != 0 or not ptr.value:
        return None
    try:
        return ctypes.wstring_at(ptr)
    finally:
        _ole.CoTaskMemFree(ptr)


@dataclass(frozen=True)
class PathView:
    text: str
    checked: bool


def _strip_path(path: str) -> str:
    text = (path or "").strip().strip('"').strip()
    while len(text) > 3 and text[-1] in "\\/":
        text = text[:-1]
    return text


def _is_absolute(path: str) -> bool:
    if path.startswith("\\\\"):
        return len(path) > 2
    return len(path) >= 3 and path[1] == ":" and path[2] in "\\/"


def expand_path(path: str, *, folder_lookup=known_folder) -> PathView:
    """展开登记里的路径。checked 为假时，不能把找不到当成程序已消失。"""
    raw = _strip_path(os.path.expandvars(_strip_path(path)))
    if not raw or "%" in raw:
        return PathView(raw, False)
    if len(raw) > 38 and raw[0] == "{" and raw[37] == "}":
        rest = raw[38:].lstrip("\\/")
        try:
            root = folder_lookup(raw[1:37])
        except (ValueError, OSError):
            root = None
        if not root:
            return PathView(raw, False)
        full = os.path.join(root, rest) if rest else root
        return PathView(full, _is_absolute(full))
    if not _is_absolute(raw):
        return PathView(raw, False)
    return PathView(raw, True)


def presence(view: PathView, *, stat_fn=os.stat) -> str:
    """只有解析成功，并且确认没有这个文件，才是已消失。"""
    if not view.checked or not view.text:
        return "未知"
    try:
        info = stat_fn(view.text)
    except FileNotFoundError:
        return "已消失"
    except OSError:
        return "未知"
    if stat.S_ISREG(getattr(info, "st_mode", 0)):
        return "还在"
    return "未知"


def snapshot_png(blob: bytes) -> bytes | None:
    if not isinstance(blob, bytes) or len(blob) < 24 or not blob.startswith(_PNG):
        return None
    if blob[12:16] != b"IHDR":
        return None
    return blob


def png_size(blob: bytes) -> tuple[int, int] | None:
    png = snapshot_png(blob)
    if png is None:
        return None
    width, height = struct.unpack(">II", png[16:24])
    if width <= 0 or height <= 0:
        return None
    return width, height


def fit_factor(width: int, height: int, limit: int = 48) -> int:
    side = max(int(width), int(height), 1)
    return max(1, (side + limit - 1) // limit)


def reg_text(kind: int | None, value) -> str:
    if kind in (winreg.REG_SZ, winreg.REG_EXPAND_SZ) and isinstance(value, str):
        return value
    return ""


def uid_text(kind: int | None, value) -> str:
    if kind == winreg.REG_DWORD and isinstance(value, int):
        return str(value & 0xFFFFFFFF)
    return ""


def snapshot_bytes(kind: int | None, value) -> bytes:
    if kind != winreg.REG_BINARY or not isinstance(value, (bytes, bytearray)):
        return b""
    return snapshot_png(bytes(value)) or b""


@dataclass(slots=True)
class TrayRecord:
    key: str
    name: str
    state: str
    path: str
    uid: str = ""
    icon_guid: str = ""
    snapshot: bytes = b""
    search_text: str = field(init=False, repr=False, default="")

    def search_blob(self) -> str:
        """过滤用的文本只拼一次。空查询不会走到这里。"""
        text = self.search_text
        if text:
            return text
        text = " ".join(
            (
                self.name,
                self.path,
                self.list_pair(),
                self.state,
                self.uid,
                self.icon_guid,
                self.key,
            )
        ).casefold()
        self.search_text = text
        return text

    @property
    def pair(self) -> str:
        if not self.path:
            return "—"
        base = os.path.basename(self.path)
        return base or self.path

    def list_pair(self) -> str:
        mark = f"UID {self.uid}" if self.uid else (self.icon_guid or self.key)
        base = self.pair
        if base == "—":
            return mark or base
        if mark:
            return f"{base}  {mark}"
        return base

    def confirm_name(self) -> str:
        if self.uid:
            return f"{self.name}（UID {self.uid}）"
        if self.icon_guid:
            return f"{self.name}（{self.icon_guid}）"
        if self.key:
            return f"{self.name}（{self.key}）"
        return self.name

    def identity_text(self) -> str:
        lines: list[str] = []
        if self.uid:
            lines.append(f"UID {self.uid}")
        if self.icon_guid:
            lines.append(self.icon_guid)
        if self.key:
            lines.append(self.key)
        return "\n".join(lines)


def _remembering(func):
    """同一轮读取内，相同参数只调用一次。下一轮刷新会新建缓存。"""
    cache: dict[str, tuple[bool, object]] = {}

    def wrapped(value: str):
        found = cache.get(value)
        if found is not None:
            ok, payload = found
            if ok:
                return payload
            raise payload
        try:
            result = func(value)
        except Exception as exc:
            cache[value] = (False, exc)
            raise
        cache[value] = (True, result)
        return result

    return wrapped


def _record_from_entry(entry: dict, *, stat_fn, expand) -> TrayRecord:
    key_name = str(entry.get("key") or "")
    executable = reg_text(entry.get("path_kind"), entry.get("path"))
    tooltip = reg_text(entry.get("tip_kind"), entry.get("tip")).strip()
    view = expand(executable)
    state = presence(view, stat_fn=stat_fn)
    shown = view.text or executable
    base = os.path.basename(shown) if shown else ""
    name = tooltip or base or key_name or "—"
    return TrayRecord(
        key_name,
        name,
        state,
        shown,
        uid=uid_text(entry.get("uid_kind"), entry.get("uid")),
        icon_guid=reg_text(entry.get("guid_kind"), entry.get("icon_guid")).strip(),
        snapshot=snapshot_bytes(entry.get("snap_kind"), entry.get("snapshot")),
    )


def records_from_entries(entries, *, stat_fn=os.stat, folder_lookup=known_folder) -> list[TrayRecord]:
    stat_fn = _remembering(stat_fn)
    folder_lookup = _remembering(folder_lookup)
    views: dict[str, PathView] = {}

    def expand(path: str) -> PathView:
        view = views.get(path)
        if view is None:
            view = expand_path(path, folder_lookup=folder_lookup)
            views[path] = view
        return view

    found: list[TrayRecord] = []
    for entry in entries:
        key_name = str((entry or {}).get("key") or "")
        try:
            found.append(_record_from_entry(entry, stat_fn=stat_fn, expand=expand))
        except Exception:
            found.append(TrayRecord(key_name, key_name or "—", "未知", ""))
    rank = {"已消失": 0, "未知": 1}
    found.sort(key=lambda item: (rank.get(item.state, 2), item.name.casefold(), item.key.casefold()))
    return found


def _read_value(key, name: str):
    try:
        value, kind = winreg.QueryValueEx(key, name)
    except OSError:
        return None, None
    return kind, value


def _entry_from_key(key_name: str, key) -> dict:
    path_kind, path = _read_value(key, "ExecutablePath")
    tip_kind, tip = _read_value(key, "InitialTooltip")
    uid_kind, uid = _read_value(key, "UID")
    guid_kind, icon_guid = _read_value(key, "IconGuid")
    snap_kind, snapshot = _read_value(key, "IconSnapshot")
    return {
        "key": key_name,
        "path_kind": path_kind,
        "path": path,
        "tip_kind": tip_kind,
        "tip": tip,
        "uid_kind": uid_kind,
        "uid": uid,
        "guid_kind": guid_kind,
        "icon_guid": icon_guid,
        "snap_kind": snap_kind,
        "snapshot": snapshot,
    }


def _read_entries() -> list[dict]:
    try:
        root = winreg.OpenKey(winreg.HKEY_CURRENT_USER, ROOT)
    except OSError:
        return []
    found: list[dict] = []
    with root:
        count, _, _ = winreg.QueryInfoKey(root)
        for index in range(count):
            try:
                key_name = winreg.EnumKey(root, index)
            except OSError:
                continue
            try:
                with winreg.OpenKey(root, key_name) as sub:
                    found.append(_entry_from_key(key_name, sub))
            except OSError:
                found.append({"key": key_name})
    return found


def load_records() -> list[TrayRecord]:
    return records_from_entries(_read_entries())


def can_delete(item: TrayRecord) -> bool:
    """只有确认文件已经不在磁盘上，才可以删掉这一条记忆。"""
    return item.state == "已消失"


def visible_row_range(
    top: float, height: int, row: int, count: int, pad: int = 2
) -> tuple[int, int]:
    """返回目录里应该绘制的行区间。区间外的行不在这一屏里。"""
    if count <= 0 or row <= 0:
        return (0, 0)
    if top < 0:
        top = 0.0
    if height < 0:
        height = 0
    first = int(top // row) - pad
    if first < 0:
        first = 0
    if first > count:
        first = count
    last = int((top + height) // row) + pad + 1
    if last > count:
        last = count
    if last < first:
        last = first
    return first, last


def selection_index(keys: list[str], keep_key: str) -> int:
    """选中的键已经不在列表里时保持未选择，不改落到另一条。"""
    if not keys:
        return -1
    if keep_key:
        try:
            return keys.index(keep_key)
        except ValueError:
            return -1
    return 0


def matches(item: TrayRecord, query: str, only_gone: bool) -> bool:
    if only_gone and item.state != "已消失":
        return False
    text = (query or "").strip().casefold()
    if not text:
        return True
    return text in item.search_blob()


def _safe_key(name: str) -> bool:
    if not isinstance(name, str) or not name or name in (".", ".."):
        return False
    return not any(ch in name for ch in "\\/\x00")


def _delete_key(name: str) -> None:
    winreg.DeleteKey(winreg.HKEY_CURRENT_USER, ROOT + "\\" + name)


def delete_keys(keys: list[str], *, deleter=None) -> int:
    names = list(keys)
    for name in names:
        if not _safe_key(name):
            raise OSError(f"拒绝删除不安全的登记名: {name!r}")
    delete = deleter or _delete_key
    removed = 0
    for name in names:
        delete(name)
        removed += 1
    return removed


def restart_explorer() -> None:
    subprocess.run(
        ["taskkill", "/F", "/IM", "explorer.exe"],
        capture_output=True,
        check=False,
    )
    time.sleep(0.7)
    probe = subprocess.run(
        ["tasklist", "/NH", "/FI", "IMAGENAME eq explorer.exe"],
        capture_output=True,
        check=False,
    )
    if b"explorer.exe" not in probe.stdout.lower():
        subprocess.Popen(["explorer.exe"])
