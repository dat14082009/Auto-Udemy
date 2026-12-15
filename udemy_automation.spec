# -*- mode: python ; coding: utf-8 -*-
import os
import sys
from PyInstaller.utils.hooks import collect_data_files, collect_submodules

block_cipher = None

# Collect Playwright driver files (node.exe, cli.js, package)
playwright_datas = collect_data_files('playwright')

# Collect CustomTkinter assets
customtkinter_datas = collect_data_files('customtkinter')

# Collect UI files
ui_datas = [
    ('ui/index.html', 'ui'),
    ('ui/style.css', 'ui'),
    ('ui/app.js', 'ui'),
    ('ui/three.min.js', 'ui'),
]

all_datas = playwright_datas + customtkinter_datas + ui_datas

all_hiddenimports = [
    'webview',
    'webview.platforms.winforms',
    'webview.platforms.edgechromium',
    'clr',
    'pythonnet',
    'customtkinter',
    'playwright',
    'playwright.sync_api',
    'playwright._impl._driver',
    'pyperclip',
    'core',
    'core.bot',
    'core.selectors',
    'gui',
    'gui.spatial_app',
    'gui.classic_gui',
] + collect_submodules('playwright') + collect_submodules('customtkinter')

a = Analysis(
    ['main.py'],
    pathex=['.'],
    binaries=[],
    datas=all_datas,
    hiddenimports=all_hiddenimports,
    hookspath=[],
    hooksconfig={},
    runtime_hooks=[],
    excludes=['pytest', 'unittest'],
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
    name='FPL_Udemy_Automation',
    debug=False,
    bootloader_ignore_signals=False,
    strip=False,
    upx=True,
    upx_exclude=[],
    runtime_tmpdir=None,
    console=True,  # Giữ console để xem log trực tiếp và kiểm tra khi chạy
    icon='icon.ico',
    disable_windowed_traceback=False,
    argv_emulation=False,
    target_arch=None,
    codesign_identity=None,
    entitlements_file=None,
)
