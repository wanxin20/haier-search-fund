"""客户端打包脚本 — 构建前端 + PyInstaller 打包为可执行文件夹（onedir）。

【打包模式：onedir（文件夹）】
与历史的 --onefile 单 EXE 不同，现采用 onedir 布局，产出 `dist/newclaw/` 文件夹：
    dist/newclaw/
    ├── newclaw.exe          ~1 MB 引导器
    └── _internal/            Python 运行时 + 依赖 + 内嵌资源
        ├── newclaw-engine.exe   Claude CLI
        ├── gitbash/         Git for Windows
        └── ...

优势：首次启动从 10-30s 压缩到 <1s（免 bootloader 解压到 %TEMP% 的阶段）。
代价：分发形式变为文件夹，默认会自动打 zip 方便传输。

用法::

    python haier_agent/packaging/build.py              # 完整打包 + 打 zip
    python haier_agent/packaging/build.py --skip-web   # 跳过前端构建
    python haier_agent/packaging/build.py --skip-zip   # 跳过打包 zip 步骤
"""

import argparse
import shutil
import subprocess
import sys
import zipfile
from pathlib import Path


ROOT = Path(__file__).resolve().parents[2]
WEB_DIR = ROOT / "web"
STATIC_DIR = ROOT / "haier_agent" / "server" / "static"
SPEC_FILE = Path(__file__).parent / "haier-agent.spec"


def step(msg: str) -> None:
    print(f"\n{'='*60}\n  {msg}\n{'='*60}")


def build_web() -> None:
    """构建前端并复制到 haier_agent/server/static/。"""
    step("1/3  构建前端 (npm run build)")

    if not (WEB_DIR / "package.json").exists():
        print(f"Error: {WEB_DIR / 'package.json'} not found")
        sys.exit(1)

    # npm install（确保依赖完整）
    subprocess.run(["npm", "install"], cwd=str(WEB_DIR), check=True, shell=True)
    # npm run build
    subprocess.run(["npm", "run", "build"], cwd=str(WEB_DIR), check=True, shell=True)

    web_dist = WEB_DIR / "dist"
    if not web_dist.exists():
        print(f"Error: 前端构建产物 {web_dist} 不存在")
        sys.exit(1)

    step("2/3  复制前端产物到 static/")

    # 清空 static 目录（保留 .gitkeep）
    if STATIC_DIR.exists():
        for item in STATIC_DIR.iterdir():
            if item.name == ".gitkeep":
                continue
            if item.is_dir():
                shutil.rmtree(item)
            else:
                item.unlink()
    else:
        STATIC_DIR.mkdir(parents=True)

    # 复制 dist/ 内容到 static/
    for item in web_dist.iterdir():
        dest = STATIC_DIR / item.name
        if item.is_dir():
            shutil.copytree(item, dest)
        else:
            shutil.copy2(item, dest)

    file_count = sum(1 for _ in STATIC_DIR.rglob("*") if _.is_file())
    print(f"  已复制 {file_count} 个文件到 {STATIC_DIR}")


def bundle_claude_cli() -> None:
    """将 Claude Code CLI 复制到 dist/ 目录。"""
    import shutil as _shutil
    cli_path = _shutil.which("claude")
    if not cli_path:
        print("  Warning: 未找到 claude CLI，跳过捆绑。用户需自行安装 Claude Code。")
        return
    dest = ROOT / "dist" / ("newclaw-engine.exe" if sys.platform == "win32" else "newclaw-engine")
    _shutil.copy2(cli_path, dest)
    size_mb = dest.stat().st_size / 1024 / 1024
    print(f"  已捆绑 newclaw engine: {dest} ({size_mb:.0f} MB)")


def check_bundled_gitbash() -> None:
    """校验打包前 packaging/gitbash/ 的完整性。

    spec 文件以 if .exists() 条件打包该目录，但仅 bash.exe 不足以支撑
    Claude CLI 的 Bash 工具运行。检测到残缺 bundle 时直接报错，避免
    产出"能启动不能干活"的 bash，误导 _setup_git_bash_env 的查找逻辑。
    """
    gitbash_dir = ROOT / "haier_agent" / "packaging" / "gitbash"
    if not gitbash_dir.exists():
        print("  Info: 未内嵌 gitbash，客户端将依赖用户系统 Git 安装。")
        return

    # Git for Windows 完整安装的最低必需文件
    required = [
        "bin/bash.exe",
        "cmd/git.exe",
        "usr/bin/sh.exe",
        "mingw64/bin/git.exe",
    ]
    missing = [r for r in required if not (gitbash_dir / r).exists()]
    if missing:
        print(f"\n  Error: {gitbash_dir} 中 gitbash 内嵌不完整，缺失文件:")
        for m in missing:
            print(f"    - {m}")
        print("\n  处理方式二选一:")
        print(f"    1. 从 https://git-scm.com/download/win 下载 PortableGit，")
        print(f"       解压到 {gitbash_dir}（约 250MB）")
        print(f"    2. 删除 {gitbash_dir} 目录，让客户端依赖用户系统 Git")
        sys.exit(1)

    file_count = sum(1 for _ in gitbash_dir.rglob("*") if _.is_file())
    print(f"  bundled gitbash 校验通过 ({file_count} 个文件)")


def _dir_size_mb(path: Path) -> float:
    """计算目录总大小（MB），排除软链接避免重复统计。"""
    total = 0
    for f in path.rglob("*"):
        if f.is_file() and not f.is_symlink():
            try:
                total += f.stat().st_size
            except OSError:
                pass
    return total / 1024 / 1024


def build_exe() -> Path | None:
    """使用 PyInstaller 打包为 onedir 文件夹。

    返回打包产物根目录（dist/newclaw/），失败返回 None。
    """
    step("3/3  PyInstaller 打包（onedir 模式）")

    check_bundled_gitbash()

    if not SPEC_FILE.exists():
        print(f"Error: {SPEC_FILE} not found")
        sys.exit(1)

    # 清理旧 dist/newclaw/ 避免脏数据（--noconfirm 只处理 PyInstaller 已知产物）
    gos_dir = ROOT / "dist" / "newclaw"
    if gos_dir.exists():
        print(f"  清理旧产物: {gos_dir}")
        shutil.rmtree(gos_dir, ignore_errors=True)

    cmd = [
        sys.executable, "-m", "PyInstaller",
        str(SPEC_FILE),
        "--clean",
        "--noconfirm",
        "--distpath", str(ROOT / "dist"),
        "--workpath", str(ROOT / "build"),
    ]
    print(f"  {' '.join(cmd)}")
    result = subprocess.run(cmd)
    if result.returncode != 0:
        sys.exit(result.returncode)

    exe_path = gos_dir / "newclaw.exe"
    if not exe_path.exists():
        # macOS 走 BUNDLE，不会产出 newclaw/newclaw.exe；让 mac spec 自己报
        print(f"\n  Warning: 未找到 {exe_path}，可能是非 Windows 平台或 spec 配置异常")
        return None

    size_mb = _dir_size_mb(gos_dir)
    print(f"\n  打包完成: {gos_dir}")
    print(f"  引导器: {exe_path} ({exe_path.stat().st_size / 1024 / 1024:.1f} MB)")
    print(f"  总大小: {size_mb:.1f} MB（整个 newclaw/ 文件夹，用于分发）")
    return gos_dir


def package_zip(gos_dir: Path) -> None:
    """将 dist/newclaw/ 打包为 dist/newclaw.zip，方便单文件分发。

    使用 ZIP_DEFLATED 标准压缩，兼容 Windows 自带解压，用户解压后双击
    newclaw/newclaw.exe 即可运行。
    """
    step("4/4  打包 zip（分发包）")

    zip_path = ROOT / "dist" / "newclaw.zip"
    if zip_path.exists():
        zip_path.unlink()

    file_count = 0
    with zipfile.ZipFile(zip_path, "w", zipfile.ZIP_DEFLATED, compresslevel=6) as zf:
        for f in gos_dir.rglob("*"):
            if not f.is_file():
                continue
            # arcname 以 "newclaw/" 为根，用户解压后得到 newclaw/ 文件夹
            arcname = f.relative_to(gos_dir.parent).as_posix()
            zf.write(f, arcname)
            file_count += 1

    zip_mb = zip_path.stat().st_size / 1024 / 1024
    print(f"  {zip_path} ({zip_mb:.1f} MB, {file_count} 个文件)")
    print(f"\n  分发提示：把 {zip_path.name} 发给用户，用户解压后双击 newclaw/newclaw.exe 即可运行。")


def main() -> None:
    parser = argparse.ArgumentParser(description="客户端打包脚本")
    parser.add_argument("--skip-web", action="store_true", help="跳过前端构建")
    parser.add_argument("--skip-zip", action="store_true", help="跳过打 zip 分发包步骤")
    args = parser.parse_args()

    if not args.skip_web:
        build_web()
    else:
        if not (STATIC_DIR / "index.html").exists():
            print(f"Warning: {STATIC_DIR / 'index.html'} 不存在，打包后将使用 fallback UI")
        step("跳过前端构建 (--skip-web)")

    gos_dir = build_exe()

    if not args.skip_zip and gos_dir is not None:
        package_zip(gos_dir)


if __name__ == "__main__":
    main()
