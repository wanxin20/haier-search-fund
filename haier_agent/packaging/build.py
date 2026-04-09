"""客户端打包脚本 — 构建前端 + PyInstaller 打包为单个可执行文件。

用法::

    python haier_agent/packaging/build.py            # 完整打包（含前端构建）
    python haier_agent/packaging/build.py --skip-web  # 跳过前端构建（已有 static）
"""

import argparse
import shutil
import subprocess
import sys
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
    dest = ROOT / "dist" / ("haier-engine.exe" if sys.platform == "win32" else "haier-engine")
    _shutil.copy2(cli_path, dest)
    size_mb = dest.stat().st_size / 1024 / 1024
    print(f"  已捆绑 Claude CLI: {dest} ({size_mb:.0f} MB)")


def build_exe() -> None:
    """使用 PyInstaller 打包为可执行文件。"""
    step("3/3  PyInstaller 打包")

    if not SPEC_FILE.exists():
        print(f"Error: {SPEC_FILE} not found")
        sys.exit(1)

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

    exe_path = ROOT / "dist" / "haier-agent.exe"
    if exe_path.exists():
        size_mb = exe_path.stat().st_size / 1024 / 1024
        print(f"\n  打包完成: {exe_path} ({size_mb:.1f} MB)")
    else:
        print(f"\n  打包完成: {ROOT / 'dist' / 'haier-agent'}")


def main() -> None:
    parser = argparse.ArgumentParser(description="客户端打包脚本")
    parser.add_argument("--skip-web", action="store_true", help="跳过前端构建")
    args = parser.parse_args()

    if not args.skip_web:
        build_web()
    else:
        if not (STATIC_DIR / "index.html").exists():
            print(f"Warning: {STATIC_DIR / 'index.html'} 不存在，打包后将使用 fallback UI")
        step("跳过前端构建 (--skip-web)")

    build_exe()


if __name__ == "__main__":
    main()
