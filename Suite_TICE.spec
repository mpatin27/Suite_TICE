# -*- mode: python ; coding: utf-8 -*-
# Suite TICE 5 : application unique, build "onedir".
#   python -m PyInstaller Suite_TICE.spec --noconfirm --clean --distpath Setup_exe/dist
import os
from PyInstaller.utils.hooks import collect_submodules

RES = os.path.join(SPECPATH, 'suite', 'ressources')

a = Analysis(
    [os.path.join(SPECPATH, 'suite', 'main.py')],
    pathex=[SPECPATH],
    binaries=[],
    datas=[(RES, 'ressources')],
    hiddenimports=collect_submodules('suite') + ['PyQt5.QtSvg', 'PyQt5.QtWebEngineWidgets'],
    hookspath=[],
    hooksconfig={},
    runtime_hooks=[],
    excludes=['tkinter'],
    noarchive=False,
    optimize=0,
)
pyz = PYZ(a.pure)

exe = EXE(
    pyz,
    a.scripts,
    [],
    exclude_binaries=True,
    name='Suite_TICE',
    debug=False,
    bootloader_ignore_signals=False,
    strip=False,
    upx=True,
    console=False,
    disable_windowed_traceback=False,
    argv_emulation=False,
    target_arch=None,
    codesign_identity=None,
    entitlements_file=None,
    icon=[os.path.join(RES, 'icone.ico')],
)
coll = COLLECT(
    exe,
    a.binaries,
    a.datas,
    strip=False,
    upx=True,
    upx_exclude=[],
    name='Suite_TICE',
)
