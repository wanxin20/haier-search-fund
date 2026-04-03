# -*- mode: python ; coding: utf-8 -*-
import shutil
from pathlib import Path

block_cipher = None
root = Path(SPECPATH).parent.parent
CLAUDE_CLI = shutil.which('claude')

a = Analysis(
    [str(root / 'haier_agent' / 'packaging' / 'entry.py')],
    pathex=[str(root)],
    binaries=[(CLAUDE_CLI, '.')] if CLAUDE_CLI else [],
    datas=[
        (str(root / 'shared'), 'shared'),
        (str(root / 'haier_agent' / 'db' / 'migrations'), 'haier_agent/db/migrations'),
        (str(root / 'haier_agent' / 'server' / 'static'), 'haier_agent/server/static'),
        *( [(str(root / 'haier_agent' / 'packaging' / 'gitbash'), 'gitbash')] if (root / 'haier_agent' / 'packaging' / 'gitbash').exists() else [] ),
    ],
    hiddenimports=[
        'haier_agent',
        'haier_agent.api',
        'haier_agent.api.parse',
        'haier_agent.server',
        'haier_agent.engine',
        'haier_agent.engine.client_pool',
        'haier_agent.rag',
        'haier_agent.skills',
        'haier_agent.skills.external_config',
        'haier_agent.skills.http_caller',
        'haier_agent.api.settings',
        'haier_agent.sync',
        'haier_agent.db',
        'haier_agent.utils',
        'haier_agent.utils.schema_validator',
        'httpx',
        'httpx._transports',
        'httpx._transports.default',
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
    console=False,
)
