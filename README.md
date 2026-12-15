# Traydex 徽目

Traydex lists the notification-area icons Windows has remembered for the current user. It shows each icon, the program it belongs to, and whether that program file is still on disk. A memory can be deleted only after that file is confirmed gone. Nothing is uploaded.

Traydex（徽目）用来查看 Windows 通知区域里已经记住的图标：这枚图标是什么、指向哪个程序、那个程序文件现在还在不在。确认文件已经不在磁盘上之后，可以删掉这一条记忆。删的是 Windows 记住的图标，不是卸载程序。

本地文件夹名是 `Traydex`。产品名是 Traydex，中文名是徽目，ASCII 标识是 `traydex`。仓库名是 `Marty-G1tHub/traydex`。

## 用途

程序读取当前用户注册表里的通知区图标登记，列在窗口左侧。右侧显示选中那一条的图标快照、名称、路径、还在或已消失、UID、图标 GUID 或注册表键。

同一个程序可以有多条登记。列表和删除确认会带上 UID、图标 GUID，或在两者都没有时带上注册表键，避免把另一条当成这一条。

「已消失」只表示路径已经解析，并且那个文件确认不存在。没解析开、没有权限、盘符不在、网络路径、重解析点或读失败的，标成「未知」。只有「已消失」可以删除。删除前会再按注册表里的当前路径核对一次磁盘。还在或未知的条目不能删。

关掉窗口不会改这些登记。删除和重开资源管理器都要先确认。重开资源管理器会关掉已经打开的文件夹窗口，任务栏才会丢掉刚删掉的图标。

## 隐私

图标登记留在本机，位置是：

`HKEY_CURRENT_USER\Control Panel\NotifyIconSettings`

程序不复制这些登记，不上传，也不另建数据库。图标快照只在窗口里显示，不另存文件。

启动失败时，错误文字写在程序旁边的 `traydex-error.log`。这里没有账号，也没有网络服务。

## 如何运行

在项目目录执行。优先用项目里的虚拟环境：

```
.\.venv\Scripts\python.exe main.py
```

没有虚拟环境时，用本机已经安装的 Python 3 执行 `python main.py`。需要已登录的 Windows 当前用户。界面使用标准库 tkinter。

## 如何构建

用项目虚拟环境里的 PyInstaller 和 `traydex.spec`：

```
.\.venv\Scripts\python.exe -m PyInstaller --noconfirm --workpath build\traydex-work --distpath dist traydex.spec
```

产物是 `dist\traydex.exe`。`--workpath` 单独放到 `build\traydex-work`，不会替换目录里已有的 `托盘记录.exe`，也不会清掉 `build\托盘记录`。

如果 `.venv\Scripts\pyinstaller.exe` 无法启动，改用上面的 `python -m PyInstaller`。

产品版本只写在 `app/identity.py`。spec 构建时把它填进清单，不在 spec 或清单里再写一份。

## 许可

这一版以 MIT 许可发布，见 `LICENSE`。
