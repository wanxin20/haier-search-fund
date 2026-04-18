# -*- mode: python ; coding: utf-8 -*-
"""macOS 打包配置 —— 产出 newclaw.app bundle。

【前置条件】
    - 必须在 macOS 机器上执行（PyInstaller 不支持从 Windows 交叉编译 Mac 包）
    - 已安装 Python 3.10+、pyinstaller、项目依赖
    - 已安装 claude CLI（Mach-O 原生版本，非 Windows 版）
    - 前端产物已存在：haier_agent/server/static/index.html

【用法】
    cd <repo-root>

    # 方式 1：直接调用 PyInstaller（推荐）
    pyinstaller haier_agent/packaging/haier-agent-mac.spec \\
        --clean --noconfirm --distpath dist --workpath build

    # 方式 2：复用 build.py 的前端构建步骤 + 手动调 pyinstaller
    python haier_agent/packaging/build.py --skip-web   # 会调 Win spec，忽略/中止
    # 然后手动跑方式 1 的命令

【产物】
    dist/newclaw.app                             .app bundle（可 Finder 双击启动）
    dist/newclaw.app/Contents/MacOS/newclaw      真正的可执行文件
    dist/newclaw.app/Contents/Info.plist         元数据

【打包后必做】
    # ad-hoc 签名（本机开发/测试够用；其他机器可能被 Gatekeeper 拦截）
    codesign --deep --force --sign - dist/newclaw.app

    # 正式分发流程（需要 Apple Developer 账号 $99/年）：
    # 1. 用 Developer ID Application 证书签名
    codesign --deep --force --timestamp --options=runtime \\
        --sign "Developer ID Application: newclaw (TEAMID)" \\
        dist/newclaw.app
    # 2. 打 DMG
    hdiutil create -volname "newclaw" -srcfolder dist/newclaw.app \\
        -ov -format UDZO dist/newclaw.dmg
    # 3. 公证（Apple 审核放行）
    xcrun notarytool submit dist/newclaw.dmg \\
        --apple-id <email> --team-id <TEAMID> --password <app-specific-pw> --wait
    # 4. 装订公证票据到 DMG
    xcrun stapler staple dist/newclaw.dmg

【CPU 架构】
    target_arch=None     → 当前机器架构（Intel Mac 出 x86_64，M 系列出 arm64）
    target_arch='universal2' → 同时支持两者（体积翻倍；只能在 M 系列 + Xcode 下打）
"""
import shutil
import subprocess
import sys
import tempfile
from pathlib import Path


# ── 平台守卫 ──────────────────────────────────────────────────
if sys.platform != "darwin":
    raise SystemExit(
        f"haier-agent-mac.spec 仅支持 macOS，当前平台：{sys.platform}。\n"
        f"Windows 请使用 haier-agent.spec。"
    )


block_cipher = None
root = Path(SPECPATH).parent.parent


# ── Claude CLI 重命名为 newclaw-engine ────────────────────────────
# macOS 无 PE 版本资源，进程名即文件名。Activity Monitor 显示的就是这个名字。
CLAUDE_CLI = shutil.which('claude')
RENAMED_CLI = None
if CLAUDE_CLI:
    _tmp = Path(tempfile.mkdtemp()) / 'newclaw-engine'
    shutil.copy2(CLAUDE_CLI, _tmp)
    _tmp.chmod(0o755)

    # Mach-O 二进制复制后原签名失效，必须 re-sign（ad-hoc），否则 Gatekeeper
    # 在 .app 启动时拒绝加载该子进程，对话会卡在"调用工具"状态。
    try:
        subprocess.run(
            ['codesign', '--force', '--sign', '-', str(_tmp)],
            check=False, capture_output=True,
        )
        print(f'  Claude CLI re-signed as newclaw-engine: {_tmp}')
    except FileNotFoundError:
        print('  Warning: codesign 命令未找到，子进程可能被 Gatekeeper 拦截')

    RENAMED_CLI = str(_tmp)
else:
    print('  Warning: 未找到 claude CLI，打包后用户需自行安装 Claude Code')


# ── 图标（可选）────────────────────────────────────────────────
# 放置 icon.icns 到 haier_agent/packaging/ 目录即自动使用；不存在则用默认图标。
# 生成 .icns：1024×1024 PNG → iconutil -c icns icon.iconset
_icon_path = root / 'haier_agent' / 'packaging' / 'icon.icns'
ICON = str(_icon_path) if _icon_path.exists() else None
if not ICON:
    print('  Info: 未找到 icon.icns，将使用 PyInstaller 默认图标')


# ── Analysis：收集依赖 ────────────────────────────────────────
a = Analysis(
    [str(root / 'haier_agent' / 'packaging' / 'entry.py')],
    pathex=[str(root)],
    binaries=[(RENAMED_CLI, '.')] if RENAMED_CLI else [],
    datas=[
        (str(root / 'shared'), 'shared'),
        (str(root / 'haier_agent' / 'db' / 'migrations'), 'haier_agent/db/migrations'),
        (str(root / 'haier_agent' / 'server' / 'static'), 'haier_agent/server/static'),
        # 内置技能：随产品打包，首次启动由 sync_builtin_skills() 同步到用户 engine/skills/
        (str(root / 'haier_agent' / 'skills' / 'builtin'), 'haier_agent/skills/builtin'),
        # macOS 自带 /bin/bash + 完整 Unix 工具链，无需内嵌 gitbash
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


# ── EXE：生成 Mach-O 可执行文件 ────────────────────────────────
exe = EXE(
    pyz,
    a.scripts,
    a.binaries,
    a.datas,
    [],
    name='newclaw',                 # Activity Monitor 进程名；.app/Contents/MacOS/ 下的文件名
    debug=False,
    bootloader_ignore_signals=False,
    strip=False,
    upx=False,                        # macOS 禁用 UPX：会破坏 codesign 导致无法启动
    console=False,                    # 无 console 窗口（后台服务 + 浏览器 UI）
    disable_windowed_traceback=False,
    argv_emulation=False,             # True 可让 Finder 拖拽文件作为 argv，当前不需要
    target_arch=None,                 # None = 当前机器架构；改 'universal2' 打通用包
    codesign_identity=None,           # 填 Developer ID 可打包时自动签；None 则打包后手动 codesign
    entitlements_file=None,           # 如需相机/麦克风权限，指向 .entitlements plist
    icon=ICON,
)


# ── BUNDLE：包装为 .app ────────────────────────────────────────
# Finder 识别为应用、Dock 显示图标、用户可双击启动。
app = BUNDLE(
    exe,
    name='newclaw.app',
    icon=ICON,
    bundle_identifier='com.newclaw.app',
    info_plist={
        # ── 基础标识 ──
        'CFBundleName': 'newclaw',
        'CFBundleDisplayName': 'newclaw',                 # Dock / Finder 显示名
        'CFBundleExecutable': 'newclaw',
        'CFBundleIdentifier': 'com.newclaw.app',
        'CFBundleShortVersionString': '1.0.0',
        'CFBundleVersion': '1.0.0',
        'CFBundlePackageType': 'APPL',
        'CFBundleSignature': '????',

        # ── 系统要求 ──
        'LSMinimumSystemVersion': '11.0',                 # Big Sur+（PyInstaller 5+ 的下限）
        'NSHighResolutionCapable': True,                  # Retina 支持
        'LSApplicationCategoryType': 'public.app-category.productivity',

        # ── Dock / 后台行为 ──
        'LSUIElement': False,                             # False = 显示 Dock 图标；True = 纯后台
        'LSBackgroundOnly': False,

        # ── 网络（本地 FastAPI 服务 + 浏览器访问 http://localhost）──
        'NSAppTransportSecurity': {
            'NSAllowsArbitraryLoads': True,
            'NSAllowsLocalNetworking': True,
        },

        # ── 版权 ──
        'NSHumanReadableCopyright': 'Copyright © 2026 newclaw. All rights reserved.',

        # ── 自启动（可选，用户首次运行后持久化）──
        # 'LSApplicationSecondaryCategoryType': 'public.app-category.business',

        # ── 如果未来要做系统托盘 / 菜单栏图标，改为：
        # 'LSUIElement': True,   # 不在 Dock 显示，仅菜单栏

        # ── 文件关联（可选，让 .app 可作为 .md / .pdf 的打开方式）──
        # 'CFBundleDocumentTypes': [
        #     {
        #         'CFBundleTypeName': 'Markdown Document',
        #         'CFBundleTypeExtensions': ['md', 'markdown'],
        #         'CFBundleTypeRole': 'Viewer',
        #     },
        # ],
    },
)
