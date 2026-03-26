# -*- mode: python ; coding: utf-8 -*-
from pathlib import Path

block_cipher = None
root = Path(SPECPATH).parent.parent

a = Analysis(
    [str(root / 'haier_agent' / 'main.py')],
    pathex=[str(root)],
    binaries=[],
    datas=[
        (str(root / 'shared'), 'shared'),
        (str(root / 'haier_agent' / 'db' / 'migrations'), 'haier_agent/db/migrations'),
    ],
    hiddenimports=[
        'haier_agent',
        'haier_agent.api',
        'haier_agent.server',
        'haier_agent.engine',
        'haier_agent.memory',
        'haier_agent.rag',
        'haier_agent.skills',
        'haier_agent.sync',
        'haier_agent.db',
        'haier_agent.utils',
        'uvicorn.logging',
        'uvicorn.protocols.http.auto',
        'uvicorn.protocols.http.h11_impl',
        'uvicorn.lifespan.on',
        'uvicorn.lifespan.off',
    ],
    hookspath=[],
    runtime_hooks=[],
    excludes=['tkinter', 'matplotlib', 'scipy', 'IPython', 'jupyter'],
    cipher=block_cipher,
)

pyz = PYZ(a.pure, cipher=block_cipher)

exe = EXE(
    pyz,
    a.scripts,
    a.binaries,
    a.datas,
    [],
    name='haier-agent',
    debug=False,
    bootloader_ignore_signals=False,
    strip=False,
    upx=True,
    console=True,
)
