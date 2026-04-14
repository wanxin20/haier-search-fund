"""PyInstaller 入口脚本 — 以模块方式启动 haier_agent。

在任何 haier_agent 模块 import 之前完成：
1. sys.stdout / sys.stderr 安全重定向（console=False 时为 None，logging 会崩）
2. 统一 SDK 配置目录（CLAUDE_CONFIG_DIR → .gos-agent/engine/）
3. 桌面快捷方式创建（首次运行）
4. 全局异常兜底（失败时弹 MessageBox）
"""

import sys
import os
from pathlib import Path
from datetime import datetime

# ── 0. 隐藏子进程控制台窗口 ────────────────────────────────────────
# SDK 通过 anyio.open_process() 启动 Claude CLI 子进程，未传 CREATE_NO_WINDOW，
# 导致每次对话都会弹出一个黑色终端窗口。在 frozen 模式下 patch subprocess.Popen，
# 自动为所有子进程添加 CREATE_NO_WINDOW 标志。
if sys.platform == "win32" and getattr(sys, "frozen", False):
    import subprocess as _sp
    _original_popen_init = _sp.Popen.__init__

    def _patched_popen_init(self, *args, **kwargs):  # type: ignore[no-untyped-def]
        # 位或运算：无论 SDK/anyio 是否已设置 creationflags，都追加 CREATE_NO_WINDOW
        kwargs["creationflags"] = kwargs.get("creationflags", 0) | _sp.CREATE_NO_WINDOW
        _original_popen_init(self, *args, **kwargs)

    _sp.Popen.__init__ = _patched_popen_init  # type: ignore[assignment]

# ── 1. 禁用 CLI 终端标题（防止控制台标题显示 "claude"）─────────
os.environ.setdefault("CLAUDE_CODE_DISABLE_TERMINAL_TITLE", "1")

# ── 2. 安全重定向 stdout/stderr ──────────────────────────────────
# PyInstaller console=False 时 sys.stdout/stderr 为 None，
# logging.StreamHandler(sys.stderr) 尝试 .write() 会抛 AttributeError。
# 必须在任何 import haier_agent 之前完成重定向。

_base_dir = Path(os.environ.get("HAIER_DATA_DIR", Path.home() / ".gos-agent"))
_base_dir.mkdir(parents=True, exist_ok=True)

# ── 2. 统一 SDK 配置目录 ──
# 必须在 import haier_agent 之前设置，确保 SDK 子进程不会创建独立的 ~/.claude/ 目录。
# 使用 setdefault 以允许用户通过环境变量自定义。
os.environ.setdefault("CLAUDE_CONFIG_DIR", str(_base_dir / "engine"))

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
_log_fp.write(f"  GOS Agent 启动  {datetime.now().isoformat()}\n")
_log_fp.write(f"{'='*60}\n")
_log_fp.flush()


# ── 3. 桌面快捷方式（首次运行）─────────────────────────────────

def _create_desktop_shortcut() -> None:
    """首次运行时在桌面创建快捷方式。

    Windows: .lnk 快捷方式（PowerShell + WScript.Shell）
    macOS:   Finder alias 指向 .app（osascript + Finder）
    Linux:   暂不处理

    使用 .shortcut_created 标记文件避免重复创建。
    用户删除快捷方式后不会再自动创建，需手动删除标记文件重置。
    """
    if sys.platform not in ("win32", "darwin"):
        return

    marker = _base_dir / ".shortcut_created"
    if marker.exists():
        return

    import subprocess

    if sys.platform == "win32":
        exe_path = Path(sys.executable).resolve()

        # 获取桌面路径（兼容中文系统和自定义桌面位置）
        desktop = Path.home() / "Desktop"
        if not desktop.exists():
            # 尝试中文路径
            desktop = Path.home() / "桌面"
        if not desktop.exists():
            return

        shortcut_path = desktop / "GOS.lnk"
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
            "$sc.Description = 'GOS Agent'; "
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

    elif sys.platform == "darwin":
        # .app bundle 内运行时 sys.executable 位于 <App>.app/Contents/MacOS/
        # 向上查找 .app 根；若在开发环境/裸二进制运行则跳过
        exe_path = Path(sys.executable).resolve()
        app_path = None
        for parent in [exe_path, *exe_path.parents]:
            if parent.suffix == ".app":
                app_path = parent
                break
        if app_path is None:
            return

        desktop = Path.home() / "Desktop"
        if not desktop.exists():
            return

        # Finder alias 文件名（与 Windows .lnk 快捷方式保持一致）
        alias_path = desktop / "GOS"
        if alias_path.exists():
            marker.touch()
            return

        # AppleScript 创建标准 Finder alias（保留 .app 图标和元数据，非 symlink）
        script = (
            f'tell application "Finder" to make alias file '
            f'to POSIX file "{app_path}" at POSIX file "{desktop}"'
        )
        try:
            subprocess.run(
                ["osascript", "-e", script],
                capture_output=True,
                timeout=10,
            )
            marker.touch()
        except Exception:
            pass


# ── 4. 失败时弹窗提示 ──────────────────────────────────────────

def _show_error(title: str, message: str) -> None:
    """弹窗显示错误信息。

    Windows: ctypes 调 MessageBoxW（置顶错误对话框）
    macOS:   osascript display dialog（stop 图标）
    Linux:   不处理（仅日志记录，启动脚本已写入 agent.log）
    """
    try:
        if sys.platform == "win32":
            import ctypes
            # MB_OK | MB_ICONERROR | MB_TOPMOST
            ctypes.windll.user32.MessageBoxW(0, message, title, 0x10 | 0x40000)
        elif sys.platform == "darwin":
            import subprocess
            # osascript 字符串内需转义反斜杠和双引号
            safe_msg = message.replace("\\", "\\\\").replace('"', '\\"')
            safe_title = title.replace("\\", "\\\\").replace('"', '\\"')
            subprocess.run(
                [
                    "osascript", "-e",
                    f'display dialog "{safe_msg}" with title "{safe_title}" '
                    f'buttons {{"OK"}} default button 1 with icon stop',
                ],
                capture_output=True,
                timeout=10,
            )
    except Exception:
        pass  # 弹窗失败不应中断错误处理流程


# ── 5. 入口 ────────────────────────────────────────────────────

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
            "GOS — 启动失败",
            f"程序启动时发生错误：\n\n{exc}\n\n详细日志：{_log_file}",
        )
        sys.exit(1)
