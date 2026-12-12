# -*- mode: python ; coding: utf-8 -*-
from pathlib import Path

from PyInstaller.utils.hooks import collect_data_files, collect_submodules

root = Path(SPECPATH).parent

hiddenimports = collect_submodules('uvicorn')
hiddenimports += collect_submodules('webview')
hiddenimports += collect_submodules('sqlalchemy')
hiddenimports += collect_submodules('jinja2')
hiddenimports += collect_submodules('multipart')
hiddenimports += collect_submodules('PIL')
hiddenimports += collect_submodules('playwright')
hiddenimports += [
    'app.models', 'app.models.appointment', 'app.models.client', 'app.models.diagnostic_report',
    'app.models.invoice', 'app.models.quote', 'app.models.service_catalog', 'app.models.vehicle',
    'aiosqlite',
]

datas = [
    (str(root / 'app/templates'), 'app/templates'),
    (str(root / 'app/static'), 'app/static'),
    (str(root / 'app/documents/default_layout.json'), 'app/documents'),
    (str(root / 'migrations'), 'migrations'),
    (str(root / 'alembic.ini'), '.'),
]
datas += collect_data_files('playwright')

a = Analysis(
    [str(root / 'app/desktop.py')],
    pathex=[str(root)],
    binaries=[],
    datas=datas,
    hiddenimports=hiddenimports,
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
    [],
    exclude_binaries=True,
    name='RPMGARAGE',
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
    icon=None,
)
coll = COLLECT(
    exe,
    a.binaries,
    a.datas,
    strip=False,
    upx=False,
    upx_exclude=[],
    name='RPMGARAGE',
)
