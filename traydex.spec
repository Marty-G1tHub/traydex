# -*- mode: python ; coding: utf-8 -*-
import ast
from pathlib import Path

root = Path(SPECPATH)
version = None
for node in ast.parse((root / "app" / "identity.py").read_text(encoding="utf-8")).body:
    if isinstance(node, ast.Assign):
        for target in node.targets:
            if isinstance(target, ast.Name) and target.id == "VERSION":
                version = ast.literal_eval(node.value)
if not isinstance(version, str) or not version:
    raise SystemExit("app/identity.py 里没有可用的 VERSION")

parts = version.split(".")
while len(parts) < 4:
    parts.append("0")
manifest_text = (root / "dpi.manifest").read_text(encoding="utf-8").replace(
    "@@VERSION@@", ".".join(parts[:4])
)
manifest_path = root / "build" / "traydex.manifest"
manifest_path.parent.mkdir(exist_ok=True)
manifest_path.write_text(manifest_text, encoding="utf-8")

a = Analysis(
    [str(root / "main.py")],
    pathex=[str(root)],
    binaries=[],
    datas=[(str(root / "tray.ico"), ".")],
    hiddenimports=[],
    hookspath=[],
    hooksconfig={},
    runtime_hooks=[],
    excludes=[],
    noarchive=False,
    optimize=0,
)
pyz = PYZ(a.pure)

exe = EXE(
    pyz,
    a.scripts,
    a.binaries,
    a.datas,
    [],
    name="traydex",
    debug=False,
    bootloader_ignore_signals=False,
    strip=False,
    upx=True,
    upx_exclude=[],
    runtime_tmpdir=None,
    console=False,
    disable_windowed_traceback=False,
    argv_emulation=False,
    target_arch=None,
    codesign_identity=None,
    entitlements_file=None,
    icon=[str(root / "tray.ico")],
    manifest=str(manifest_path),
)
