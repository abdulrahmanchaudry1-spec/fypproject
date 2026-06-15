# -*- mode: python ; coding: utf-8 -*-


a = Analysis(
    ['E:\\last lasdy\\ur resturant\\RESTURANT\\New folder\\WAITERAPP\\waiterapp_launcher.py'],
    pathex=[],
    binaries=[],
    datas=[('E:\\last lasdy\\ur resturant\\RESTURANT\\New folder\\WAITERAPP\\app\\templates', 'app\\templates'), ('E:\\last lasdy\\ur resturant\\RESTURANT\\New folder\\WAITERAPP\\app\\static', 'app\\static')],
    hiddenimports=['pymysql', 'sqlalchemy.dialects.mysql', 'bcrypt', 'cryptography'],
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
    name='WaiterApp',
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
    icon=['E:\\last lasdy\\ur resturant\\RESTURANT\\New folder\\WAITERAPP\\app\\static\\icons\\ur.ico'],
)
