# -*- mode: python ; coding: utf-8 -*-
"""Windows single-file graphical build: python -m PyInstaller ROGMINAL.spec."""
from pathlib import Path


project_root = Path(SPECPATH).resolve()
data_folders = ("toi", "chare_static", "assets/audio", "assets/guardian")
data_files = (
    "dungeonui.v1.png", "CREDITS.md", "DungeonFont.ttf", "README.md",
    "ASSET_MAPPING.md", "TODO_ASSETS.md", "PERSISTENCE.md",
    "warrior-items__asset.png", "xevin-wizard-items__asset.png",
)
# Bundle only the runtime atlases we distribute. Optional local imports
# (including the full DantePixels sheet) must remain source-only.
atlas_files = ("equipment.png", "terrain.png", "weapons.png")
datas = [(str(project_root / folder), folder) for folder in data_folders]
datas += [(str(project_root / "assets" / "atlases" / name), "assets/atlases") for name in atlas_files]
datas += [(str(project_root / name), str(Path(name).parent)) for name in data_files]

a = Analysis(
    [str(project_root / "main.py")],
    pathex=[str(project_root)],
    binaries=[],
    datas=datas,
    hiddenimports=[],
    hookspath=[],
    hooksconfig={},
    runtime_hooks=[],
    excludes=[],
    # Extract modules into the session's private _MEIPASS directory at startup.
    # Lazy imports must not reopen an executable that an update may replace.
    noarchive=True,
)
pyz = PYZ(a.pure)
exe = EXE(
    pyz,
    a.scripts,
    a.binaries,
    a.datas,
    [],
    name="ROGMINAL",
    debug=False,
    bootloader_ignore_signals=False,
    strip=False,
    upx=False,
    console=False,
    disable_windowed_traceback=False,
    argv_emulation=False,
    target_arch=None,
    codesign_identity=None,
    entitlements_file=None,
)
