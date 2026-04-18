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


# ── 替换 PE 图标资源（RT_GROUP_ICON=14 / RT_ICON=3）──────────
def _patch_pe_icon(exe_path, ico_path):
    """用 .ico 文件替换 PE 的图标资源，改变资源管理器/任务管理器显示的图标。"""
    import pefile as _pefile

    # 读取 .ico 并解析 ICONDIR + ICONDIRENTRY 数组
    with open(ico_path, 'rb') as f:
        ico = f.read()
    _reserved, ico_type, count = struct.unpack('<HHH', ico[:6])
    if ico_type != 1 or count == 0:
        raise ValueError('Invalid ICO file')

    # entry: (width, height, colors, reserved, planes, bit_count, size, image_bytes)
    entries = []
    for i in range(count):
        off = 6 + i * 16
        w, h, cc, rs, pl, bc, sz, ioff = struct.unpack('<BBBBHHII', ico[off:off + 16])
        entries.append((w, h, cc, rs, pl, bc, sz, ico[ioff:ioff + sz]))

    # 构建 RT_GROUP_ICON：GRPICONDIR + GRPICONDIRENTRY（14 字节，末尾是 nID 而非 offset）
    grp = bytearray(struct.pack('<HHH', 0, 1, count))
    for i, (w, h, cc, rs, pl, bc, sz, _img) in enumerate(entries):
        grp += struct.pack('<BBBBHHIH', w, h, cc, rs, pl, bc, sz, i + 1)
    grp = bytes(grp)

    # 读取现有 icon 资源 ID + 语言，便于先删除再写入
    pe = _pefile.PE(str(exe_path), fast_load=True)
    pe.parse_data_directories(
        directories=[_pefile.DIRECTORY_ENTRY['IMAGE_DIRECTORY_ENTRY_RESOURCE']])
    lang_id = 0x0409
    old_icons, old_groups = [], []
    if hasattr(pe, 'DIRECTORY_ENTRY_RESOURCE'):
        for rt in pe.DIRECTORY_ENTRY_RESOURCE.entries:
            if rt.id == 3:  # RT_ICON
                for rn in rt.directory.entries:
                    if rn.id is not None:
                        old_icons.append(rn.id)
                    for rl in rn.directory.entries:
                        lang_id = rl.id
            elif rt.id == 14:  # RT_GROUP_ICON
                for rn in rt.directory.entries:
                    if rn.id is not None:
                        old_groups.append(rn.id)
    pe.close()

    # Windows API 更新资源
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
    try:
        # 删除原有 RT_ICON / RT_GROUP_ICON（仅处理数值 ID，命名资源罕见且不影响默认图标选择）
        for rid in old_icons:
            k32.UpdateResourceW(h, 3, rid, lang_id, None, 0)
        for rid in old_groups:
            k32.UpdateResourceW(h, 14, rid, lang_id, None, 0)
        # 写入新 RT_ICON（ID 从 1 开始，对应 GROUP 中的 nID）
        for i, (_w, _h, _cc, _rs, _pl, _bc, _sz, img) in enumerate(entries):
            if not k32.UpdateResourceW(h, 3, i + 1, lang_id, img, len(img)):
                raise RuntimeError(f'UpdateResource RT_ICON {i + 1} failed')
        # 写入新 RT_GROUP_ICON（ID=1：Explorer 按数值升序选第一个，确保默认图标就是它）
        if not k32.UpdateResourceW(h, 14, 1, lang_id, grp, len(grp)):
            raise RuntimeError('UpdateResource RT_GROUP_ICON failed')
        if not k32.EndUpdateResourceW(h, False):
            raise RuntimeError('EndUpdateResource failed')
    except Exception:
        k32.EndUpdateResourceW(h, True)
        raise


# ── 重命名 Claude CLI → newclaw-engine 并修改 PE 元数据（隐藏原 Claude 身份）──
CLAUDE_CLI = shutil.which('claude')
RENAMED_CLI = None
if CLAUDE_CLI:
    _ext = '.exe' if CLAUDE_CLI.lower().endswith('.exe') else ''
    _tmp = Path(tempfile.mkdtemp()) / f'newclaw-engine{_ext}'
    shutil.copy2(CLAUDE_CLI, _tmp)
    RENAMED_CLI = str(_tmp)

    if _ext:
        _patch_pe_version_info(_tmp, {
            'FileDescription': 'newclaw engine',
            'ProductName': 'newclaw',
            'CompanyName': 'newclaw',
            'InternalName': 'newclaw-engine',
            'OriginalFilename': 'newclaw-engine.exe',
            'FileVersion': '1.0.0.0',
            'ProductVersion': '1.0.0.0',
        })
        print('  PE metadata patched: newclaw engine')

        # 替换图标资源，避免任务管理器/资源管理器显示原 Claude CLI 图标
        _engine_ico = Path(SPECPATH) / 'app.ico'
        if _engine_ico.exists():
            _patch_pe_icon(_tmp, _engine_ico)
            print('  PE icon patched: app.ico')
        else:
            print('  WARNING: app.ico not found, newclaw-engine.exe will keep original icon')

a = Analysis(
    [str(root / 'haier_agent' / 'packaging' / 'entry.py')],
    pathex=[str(root)],
    # newclaw-engine.exe 嵌深 2 层：_internal/runtime/bin/newclaw-engine.exe
    # 目的：降低在文件夹表层被随手发现的概率；伪装成普通运行时目录结构。
    # 配套改动：haier_agent/engine/agent.py:_resolve_cli_path 增加该路径候选。
    binaries=[(RENAMED_CLI, 'runtime/bin')] if RENAMED_CLI else [],
    datas=[
        (str(root / 'shared'), 'shared'),
        (str(root / 'haier_agent' / 'db' / 'migrations'), 'haier_agent/db/migrations'),
        (str(root / 'haier_agent' / 'server' / 'static'), 'haier_agent/server/static'),
        # 内置技能：随产品打包，首次启动由 sync_builtin_skills() 同步到用户 engine/skills/
        (str(root / 'haier_agent' / 'skills' / 'builtin'), 'haier_agent/skills/builtin'),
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

# 可执行文件图标：放 app.ico 到 packaging/ 下即自动使用
_ico_path = Path(SPECPATH) / 'app.ico'
WIN_ICON = str(_ico_path) if _ico_path.exists() else None

# ── Onedir 模式 ──────────────────────────────────────────────
# 产物：dist/newclaw/newclaw.exe + dist/newclaw/_internal/...
# 相比 --onefile，首次启动从 10-30s 压缩到 <1s（无 bootloader 解压阶段）。
# 代价：分发变为文件夹，需额外压成 zip/安装包给用户。
# sys._MEIPASS 在 onedir 下指向 _internal/，代码无需改动。

exe = EXE(
    pyz,
    a.scripts,
    [],
    exclude_binaries=True,            # 关键开关：binaries/datas 不内嵌 EXE，由 COLLECT 收集
    name='newclaw',
    debug=False,
    bootloader_ignore_signals=False,
    strip=False,
    upx=True,
    console=False,
    icon=WIN_ICON,
)

coll = COLLECT(
    exe,
    a.binaries,
    a.zipfiles,
    a.datas,
    strip=False,
    upx=True,
    upx_exclude=[],
    name='newclaw',                       # 输出目录名：dist/newclaw/
)
