# -*- mode: python ; coding: utf-8 -*-
# PyInstaller build definition for Mini IDM (downloader.py).
# Build with:  build.bat   (or:  py -m PyInstaller --noconfirm --clean downloader.spec)
# If ffmpeg.exe is in this folder it gets packed INSIDE the exe,
# so the exe merges sound+video on any PC without an ffmpeg install.
# (downloader.py already looks for a bundled ffmpeg next to the exe
#  and inside the PyInstaller bundle folder, so no extra setup needed.)
import os

block_cipher = None

# Bundle ffmpeg if present: ffmpeg.exe on Windows, ffmpeg on Linux/macOS
ffmpeg_binaries = []
for _ffmpeg_name in ('ffmpeg.exe', 'ffmpeg'):
    if os.path.exists(os.path.join(os.getcwd(), _ffmpeg_name)):
        ffmpeg_binaries = [(_ffmpeg_name, '.')]
        break

a = Analysis(
    ['downloader.py'],
    pathex=[],
    binaries=ffmpeg_binaries,
    datas=[],
    hiddenimports=[],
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
    name='MiniIDM',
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
)
