# -*- mode: python ; coding: utf-8 -*-

a = Analysis(
    ['desktop_pet.py'],
    pathex=[],
    binaries=[],
    datas=[('assets/spritesheet.png', 'assets'),
           ('assets/desktop_extras.png', 'assets'),
           ('assets/desktop_extras.json', 'assets'),
           ('assets/cyber_icon.ico', 'assets'),
           ('assets/cyber_icon.png', 'assets'),
           ('assets/sigil_wire_dashed.png', 'assets'),
           ('assets/sigil_wire_solid.png', 'assets'),
           ('assets/sigil_wire_glow.png', 'assets'),
           ('assets/boot_full.png', 'assets'),
           ('assets/intro_particles.json', 'assets')],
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
    pyz, a.scripts, a.binaries, a.datas, [],
    name='桌面精灵_徽记汇聚版',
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
    icon=['assets/cyber_icon.ico'],
)
