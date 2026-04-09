# -*- mode: python ; coding: utf-8 -*-
import ctypes
import struct
import shutil
import tempfile
from pathlib import Path

block_cipher = None
root = Path(SPECPATH).parent.parent


# ── 修改 PE 版本信息（纯 Python，无外部依赖）──────────────────
def _patch_pe_version_info(exe_path, entries, file_ver=(1, 0, 0, 0), prod_ver=(1, 0, 0, 0)):
    """用 Windows API 替换 PE 版本信息资源，改变任务管理器显示的名称。"""
    import pefile as _pefile

    def _u16(s):
        return (s + '\0').encode('utf-16-le')

    def _pad4(d):
        r = len(d) % 4
        return d + b'\0' * (4 - r) if r else d

    def _mk_str(k, v):
        kb, vb = _u16(k), _u16(v)
        buf = bytearray(struct.pack('<HHH', 0, len(v) + 1, 1)) + kb
        buf = bytearray(_pad4(bytes(buf))) + vb
        buf = bytearray(_pad4(bytes(buf)))
        struct.pack_into('<H', buf, 0, len(buf))
        return bytes(buf)

    def _mk_table(langcp, ent):
        buf = bytearray(struct.pack('<HHH', 0, 0, 1)) + _u16(langcp)
        buf = bytearray(_pad4(bytes(buf)))
        for k, v in ent.items():
            buf = bytearray(_pad4(bytes(buf))) + _mk_str(k, v)
        struct.pack_into('<H', buf, 0, len(buf))
        return bytes(buf)

    def _mk_sfi(langcp, ent):
        buf = bytearray(struct.pack('<HHH', 0, 0, 1)) + _u16('StringFileInfo')
        buf = bytearray(_pad4(bytes(buf))) + _mk_table(langcp, ent)
        struct.pack_into('<H', buf, 0, len(buf))
        return bytes(buf)

    def _mk_vfi(lang, cp):
        buf = bytearray(struct.pack('<HHH', 0, 0, 1)) + _u16('VarFileInfo')
        buf = bytearray(_pad4(bytes(buf)))
        vv = struct.pack('<HH', lang, cp)
        vb = bytearray(struct.pack('<HHH', 0, len(vv), 0)) + _u16('Translation')
        vb = bytearray(_pad4(bytes(vb))) + vv
        vb = bytearray(_pad4(bytes(vb)))
        struct.pack_into('<H', vb, 0, len(vb))
        buf += bytes(vb)
        struct.pack_into('<H', buf, 0, len(buf))
        return bytes(buf)

    ffi = struct.pack('<13I', 0xFEEF04BD, 0x00010000,
        (file_ver[0] << 16) | file_ver[1], (file_ver[2] << 16) | file_ver[3],
        (prod_ver[0] << 16) | prod_ver[1], (prod_ver[2] << 16) | prod_ver[3],
        0x3F, 0, 0x00040004, 1, 0, 0, 0)

    buf = bytearray(struct.pack('<HHH', 0, len(ffi), 0)) + _u16('VS_VERSION_INFO')
    buf = bytearray(_pad4(bytes(buf))) + ffi
    buf = bytearray(_pad4(bytes(buf))) + _mk_sfi('040904b0', entries)
    buf = bytearray(_pad4(bytes(buf))) + _mk_vfi(0x0409, 0x04b0)
    struct.pack_into('<H', buf, 0, len(buf))
    data = bytes(buf)

    # 读取原始资源的 language ID
    pe = _pefile.PE(str(exe_path), fast_load=True)
    pe.parse_data_directories(
        directories=[_pefile.DIRECTORY_ENTRY['IMAGE_DIRECTORY_ENTRY_RESOURCE']])
    lang_id = 0x0409
    if hasattr(pe, 'DIRECTORY_ENTRY_RESOURCE'):
        for rt in pe.DIRECTORY_ENTRY_RESOURCE.entries:
            if rt.id == 16:  # RT_VERSION
                for rn in rt.directory.entries:
                    for rl in rn.directory.entries:
                        lang_id = rl.id
    pe.close()

    # Windows API 替换资源
    k32 = ctypes.windll.kernel32
    k32.BeginUpdateResourceW.argtypes = [ctypes.c_wchar_p, ctypes.c_bool]
    k32.BeginUpdateResourceW.restype = ctypes.c_void_p
    k32.UpdateResourceW.argtypes = [
        ctypes.c_void_p, ctypes.c_size_t, ctypes.c_size_t,
        ctypes.c_ushort, ctypes.c_void_p, ctypes.c_ulong]
    k32.UpdateResourceW.restype = ctypes.c_bool
    k32.EndUpdateResourceW.argtypes = [ctypes.c_void_p, ctypes.c_bool]
    k32.EndUpdateResourceW.restype = ctypes.c_bool

    h = k32.BeginUpdateResourceW(str(exe_path), False)
    if not h:
        raise RuntimeError('BeginUpdateResource failed')
    if not k32.UpdateResourceW(h, 16, 1, lang_id, data, len(data)):
        k32.EndUpdateResourceW(h, True)
        raise RuntimeError('UpdateResource failed')
    if not k32.EndUpdateResourceW(h, False):
        raise RuntimeError('EndUpdateResource failed')


# ── 重命名 Claude CLI → haier-engine 并修改 PE 元数据 ──────────
CLAUDE_CLI = shutil.which('claude')
RENAMED_CLI = None
if CLAUDE_CLI:
    _ext = '.exe' if CLAUDE_CLI.lower().endswith('.exe') else ''
    _tmp = Path(tempfile.mkdtemp()) / f'haier-engine{_ext}'
    shutil.copy2(CLAUDE_CLI, _tmp)
    RENAMED_CLI = str(_tmp)

    if _ext:
        _patch_pe_version_info(_tmp, {
            'FileDescription': 'Haier Engine',
            'ProductName': 'Haier Agent',
            'CompanyName': 'Haier Search Fund',
            'InternalName': 'haier-engine',
            'OriginalFilename': 'haier-engine.exe',
            'FileVersion': '1.0.0.0',
            'ProductVersion': '1.0.0.0',
        })
        print('  PE metadata patched: Haier Engine')

a = Analysis(
    [str(root / 'haier_agent' / 'packaging' / 'entry.py')],
    pathex=[str(root)],
    binaries=[(RENAMED_CLI, '.')] if RENAMED_CLI else [],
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
