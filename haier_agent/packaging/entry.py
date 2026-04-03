"""PyInstaller 入口脚本 — 以模块方式启动 haier_agent。

在任何 haier_agent 模块 import 之前完成：
1. sys.stdout / sys.stderr 安全重定向（console=False 时为 None，logging 会崩）
2. 桌面快捷方式创建（首次运行）
3. 全局异常兜底（失败时弹 MessageBox）
"""

import sys
import os
from pathlib import Path
from datetime import datetime

# ── 1. 安全重定向 stdout/stderr ──────────────────────────────────
# PyInstaller console=False 时 sys.stdout/stderr 为 None，
# logging.StreamHandler(sys.stderr) 尝试 .write() 会抛 AttributeError。
# 必须在任何 import haier_agent 之前完成重定向。

_base_dir = Path(os.environ.get("HAIER_DATA_DIR", Path.home() / ".haier-agent"))
_base_dir.mkdir(parents=True, exist_ok=True)

# 日志文件放在 exe 同级目录，方便客户查看
if getattr(sys, "frozen", False):
    _log_file = Path(sys.executable).parent / "agent.log"
else:
    _log_file = _base_dir / "agent.log"

try:
    # 超过 5 MB 时截断，避免日志无限增长
    if _log_file.exists() and _log_file.stat().st_size > 5 * 1024 * 1024:
        _log_file.write_text("", encoding="utf-8")
    _log_fp = open(_log_file, "a", encoding="utf-8")  # noqa: SIM115
except Exception:
    _log_fp = open(os.devnull, "w")  # noqa: SIM115

if sys.stdout is None:
    sys.stdout = _log_fp
if sys.stderr is None:
    sys.stderr = _log_fp

# 写入启动分隔符，方便定位每次启动的日志
_log_fp.write(f"\n{'='*60}\n")
_log_fp.write(f"  Haier Agent 启动  {datetime.now().isoformat()}\n")
_log_fp.write(f"{'='*60}\n")
_log_fp.flush()


# ── 2. 桌面快捷方式（首次运行）─────────────────────────────────

def _create_desktop_shortcut() -> None:
    """首次运行时在桌面创建快捷方式（仅 Windows）。

    使用 .shortcut_created 标记文件避免重复创建。
    用户删除快捷方式后不会再自动创建，需手动删除标记文件重置。
    """
    if sys.platform != "win32":
        return

    marker = _base_dir / ".shortcut_created"
    if marker.exists():
        return

    import subprocess

    exe_path = Path(sys.executable).resolve()

    # 获取桌面路径（兼容中文系统和自定义桌面位置）
    desktop = Path.home() / "Desktop"
    if not desktop.exists():
        # 尝试中文路径
        desktop = Path.home() / "桌面"
    if not desktop.exists():
        return

    shortcut_path = desktop / "海尔智搜.lnk"
    if shortcut_path.exists():
        # 快捷方式已存在（可能是手动创建的），标记并跳过
        marker.touch()
        return

    # PowerShell 创建 .lnk 快捷方式
    # -ExecutionPolicy Bypass 防止企业环境下被执行策略拦截
    ps_script = (
        "$ws = New-Object -ComObject WScript.Shell; "
        f"$sc = $ws.CreateShortcut('{shortcut_path}'); "
        f"$sc.TargetPath = '{exe_path}'; "
        f"$sc.WorkingDirectory = '{exe_path.parent}'; "
        "$sc.Description = '海尔智搜基金'; "
        "$sc.Save()"
    )

    try:
        subprocess.run(
            ["powershell", "-ExecutionPolicy", "Bypass", "-Command", ps_script],
            capture_output=True,
            timeout=10,
        )
        marker.touch()
    except Exception:
        pass  # 快捷方式创建失败不影响正常启动


# ── 3. 失败时弹窗提示 ──────────────────────────────────────────

def _show_error(title: str, message: str) -> None:
    """通过 Windows MessageBox 显示错误信息（仅 Windows）。"""
    if sys.platform != "win32":
        return
    try:
        import ctypes
        # MB_OK | MB_ICONERROR | MB_TOPMOST
        ctypes.windll.user32.MessageBoxW(0, message, title, 0x10 | 0x40000)
    except Exception:
        pass


# ── 4. 入口 ────────────────────────────────────────────────────

if __name__ == "__main__":
    try:
        _create_desktop_shortcut()

        from haier_agent.main import start
        start()
    except Exception as exc:
        import traceback
        error_detail = traceback.format_exc()

        try:
            _log_fp.write(f"\nSTARTUP CRASH:\n{error_detail}\n")
            _log_fp.flush()
        except Exception:
            pass

        _show_error(
            "海尔智搜 — 启动失败",
            f"程序启动时发生错误：\n\n{exc}\n\n详细日志：{_log_file}",
        )
        sys.exit(1)
