# -*- mode: python ; coding: utf-8 -*-
from PyInstaller.utils.hooks import collect_submodules,collect_dynamic_libs
a=Analysis(['lanlan_desktop.py'],pathex=[],binaries=collect_dynamic_libs('winrt'),
    datas=[('assets/spritesheet.png', 'assets'), ('assets/desktop_extras.png', 'assets'), ('assets/desktop_extras.json', 'assets'), ('assets/reclining.png', 'assets'), ('assets/cloud_companion.png', 'assets'), ('assets/lanlan.ico', 'assets'), ('assets/cyber_icon.png', 'assets'), ('assets/sigil_wire_dashed.png', 'assets'), ('assets/sigil_wire_glow.png', 'assets'), ('assets/boot_full.png', 'assets')],hiddenimports=collect_submodules('winrt'),hookspath=[],hooksconfig={},runtime_hooks=[],excludes=[],noarchive=False,optimize=0)
pyz=PYZ(a.pure)
exe=EXE(pyz,a.scripts,a.binaries,a.datas,[],name='GPT桌宠',debug=False,bootloader_ignore_signals=False,strip=False,upx=False,console=False,disable_windowed_traceback=False,icon=['assets/lanlan.ico'])
