# -*- mode: python ; coding: utf-8 -*-
"""PyInstaller spec file for ClipStack."""

import sys
from pathlib import Path

block_cipher = None

# Source package path
src_path = str(Path("src").resolve())

a = Analysis(
    ["src/clipstack/cli.py"],
    pathex=[src_path],
    binaries=[],
    datas=[],
    hiddenimports=[
        "clipstack",
        "clipstack.store",
        "clipstack.cli",
        "clipstack.sync",
        "clipstack.relay",
        "clipstack.clipboard",
    ],
    hookspath=[],
    hooksconfig={},
    runtime_hooks=[],
    excludes=[],
    win_no_prefer_redirects=False,
    win_private_assemblies=False,
    cipher=block_cipher,
    noarchive=False,
)

pyz = PYZ(a.pure, a.zipped_data, cipher=block_cipher)

exe = EXE(
    pyz,
    a.scripts,
    a.binaries,
    a.zipfiles,
    a.datas,
    [],
    name="clipstack",
    debug=False,
    bootloader_ignore_signals=False,
    strip=False,
    upx=True,
    upx_exclude=[],
    runtime_tmpdir=None,
    console=True,
    disable_windowed_traceback=False,
    argv_emulation=False,
    target_arch=None,
    codesign_identity=None,
    entitlements_file=None,
    icon=None,  # Add icon file path here if you have one
)
