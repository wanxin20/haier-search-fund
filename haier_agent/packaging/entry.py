"""PyInstaller 入口脚本 — 以模块方式启动 haier_agent。

在任何 haier_agent 模块 import 之前完成：
1. sys.stdout / sys.stderr 安全重定向（console=False 时为 None，logging 会崩）
2. 统一 SDK 配置目录（CLAUDE_CONFIG_DIR → .newclaw/engine/）
3. 单实例锁 + 启动中浏览器 Loading 页（防止用户重复点击产生多进程）
4. 桌面快捷方式创建（首次运行）
5. 全局异常兜底（失败时弹 MessageBox）
"""

import sys
import os
import webbrowser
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

# 数据根目录优先级：NEWCLAW_DATA_DIR > GOS_DATA_DIR > HAIER_DATA_DIR > ~/.newclaw
# 不存在则新建，不从任何老目录迁移/改名
_override = (
    os.environ.get("NEWCLAW_DATA_DIR")
    or os.environ.get("GOS_DATA_DIR")
    or os.environ.get("HAIER_DATA_DIR")
)
_base_dir = Path(_override) if _override else Path.home() / ".newclaw"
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
_log_fp.write(f"  newclaw 启动  {datetime.now().isoformat()}\n")
_log_fp.write(f"{'='*60}\n")
_log_fp.flush()


# ── 3. 单实例锁 + Loading 页 ──────────────────────────────────
# 背景：PyInstaller --onefile 首次启动需要 10-30 秒解压到 _MEIxxxx 临时目录，
# 期间无任何 UI 反馈，用户容易重复双击 EXE 导致多个进程同时启动。
#
# 三层防护：
# 1. Named Mutex 锁（内核对象，进程退出 OS 自动回收）— 确保只有一个 Python 进
#    入业务逻辑
# 2. 立即打开浏览器 Loading 页 — 用户点击 2-3 秒内看到反馈，不会再焦虑点击
# 3. Loading 页 JS 轮询 /health，服务就绪后自动跳转到 app
#
# 局限：bootloader 解压阶段（10-30秒）无法拦截，最多 N 个 bootloader 同时解压；
# 但只有第一个 Python 进程能进入 uvicorn.run()，其余会快速退出，不会抢端口。


def _read_port_from_env() -> int:
    """读取 HAIER_PORT 环境变量，失败时返回默认值 8765。

    在 AppSettings 加载之前就要决定 Loading 页的目标端口，这里只做最小解析，
    不引用 config.py 避免 import haier_agent。
    """
    raw = os.environ.get("HAIER_PORT", "").strip()
    if raw:
        try:
            v = int(raw)
            if 1024 <= v <= 65535:
                return v
        except ValueError:
            pass
    return 8765


_singleton_handle = None
_GOS_MUTEX_NAME = "Global\\NewClaw-Singleton-Mutex-v1"


def _acquire_singleton_lock() -> bool:
    """获取单实例锁。返回 True 表示当前是首个实例，False 表示已有实例在跑。

    Windows: Named Mutex（内核对象，进程退出自动回收，崩溃也不会残留）。
    macOS/Linux: fcntl flock 兜底，文件放在 _base_dir/.singleton.lock。
    其他平台：总是返回 True（不做限制）。
    """
    global _singleton_handle

    if sys.platform == "win32":
        try:
            import ctypes
            from ctypes import wintypes

            k32 = ctypes.WinDLL("kernel32", use_last_error=True)
            k32.CreateMutexW.argtypes = [ctypes.c_void_p, wintypes.BOOL, wintypes.LPCWSTR]
            k32.CreateMutexW.restype = wintypes.HANDLE

            # 第二个参数 bInitialOwner=False：不抢占所有权，只做存在性检测
            handle = k32.CreateMutexW(None, False, _GOS_MUTEX_NAME)
            last_err = ctypes.get_last_error()
            ERROR_ALREADY_EXISTS = 183
            if last_err == ERROR_ALREADY_EXISTS:
                # 已有实例，句柄仍要持有以便后续需要时使用；此处直接关闭
                if handle:
                    ctypes.windll.kernel32.CloseHandle(handle)
                return False
            _singleton_handle = handle  # 持有到进程退出，OS 自动回收
            return True
        except Exception:
            # 任何异常都降级为"允许启动"，不阻塞用户
            return True

    # 非 Windows：文件锁
    try:
        import fcntl

        lock_path = _base_dir / ".singleton.lock"
        fp = open(lock_path, "w")  # noqa: SIM115 — 句柄需持有到进程退出
        try:
            fcntl.flock(fp.fileno(), fcntl.LOCK_EX | fcntl.LOCK_NB)
        except (OSError, BlockingIOError):
            fp.close()
            return False
        _singleton_handle = fp
        return True
    except Exception:
        return True


def _write_loading_page(port: int) -> Path:
    """写入自包含 Loading HTML 到数据目录，返回路径。

    页面 JS 每 500ms 轮询 /health，就绪后自动跳转到 app。
    超时 60 秒后显示错误提示。
    """
    loading_path = _base_dir / "loading.html"
    log_hint = str(Path(sys.executable).parent / "agent.log") if getattr(sys, "frozen", False) \
        else str(_base_dir / "agent.log")

    html = f"""<!DOCTYPE html>
<html lang="zh-CN">
<head>
<meta charset="UTF-8">
<meta name="viewport" content="width=device-width,initial-scale=1">
<title>正在启动</title>
<style>
  html,body{{margin:0;padding:0;height:100%;background:#0b0d12;color:#e4e6eb;
    font-family:-apple-system,BlinkMacSystemFont,"Segoe UI","PingFang SC","Microsoft YaHei",sans-serif;}}
  .wrap{{min-height:100%;display:flex;align-items:center;justify-content:center;}}
  .card{{text-align:center;padding:40px 56px;border-radius:16px;
    background:linear-gradient(145deg,#141821,#0f1218);
    box-shadow:0 20px 60px rgba(0,0,0,.4),0 0 0 1px rgba(255,255,255,.04);
    max-width:440px;}}
  .logo{{font-size:22px;font-weight:600;letter-spacing:.5px;margin-bottom:28px;
    background:linear-gradient(135deg,#818cf8,#c084fc);-webkit-background-clip:text;
    background-clip:text;-webkit-text-fill-color:transparent;}}
  .spinner{{width:44px;height:44px;margin:0 auto 22px;border-radius:50%;
    border:3px solid rgba(129,140,248,.15);border-top-color:#818cf8;
    animation:spin 0.9s linear infinite;}}
  @keyframes spin{{to{{transform:rotate(360deg);}}}}
  .title{{font-size:16px;font-weight:500;color:#e4e6eb;margin-bottom:8px;}}
  #msg{{font-size:13px;color:#8b8f99;line-height:1.6;}}
  .elapsed{{font-size:11px;color:#5a5e68;margin-top:16px;font-variant-numeric:tabular-nums;}}
  .err{{color:#f87171;}}
  .log{{font-size:11px;color:#5a5e68;margin-top:12px;word-break:break-all;
    background:#0a0c10;padding:8px 10px;border-radius:6px;display:none;}}
</style>
</head>
<body>
<div class="wrap">
  <div class="card">
    <div class="logo">newclaw</div>
    <div class="spinner"></div>
    <div class="title">正在启动服务</div>
    <div id="msg">服务就绪后将自动跳转，通常 1-5 秒。请勿重复点击。</div>
    <div class="elapsed" id="elapsed">已等待 0 秒</div>
    <div class="log" id="log">日志：{log_hint}</div>
  </div>
</div>
<script>
(function(){{
  var port = {port};
  var target = 'http://localhost:' + port + '/';
  var healthUrl = 'http://127.0.0.1:' + port + '/health';
  var startedAt = Date.now();
  var timer;
  var timedOut = false;

  function updateElapsed(){{
    var s = Math.floor((Date.now()-startedAt)/1000);
    document.getElementById('elapsed').textContent = '已等待 ' + s + ' 秒';
  }}
  function showTimeout(){{
    timedOut = true;
    clearInterval(timer);
    var msg = document.getElementById('msg');
    msg.className = 'err';
    msg.textContent = '启动超时。可能被杀毒软件拦截，或端口 ' + port + ' 被占用。';
    document.getElementById('log').style.display = 'block';
  }}
  function tick(){{
    updateElapsed();
    if(timedOut) return;
    // file:// 源到 http:// 的 fetch 会被 CORS 拦截；用 no-cors 模式绕开：
    // - 服务未就绪：fetch 抛网络错误 → catch → 继续轮询
    // - 服务已就绪：fetch 返回 opaque response（无法读 body/status）→ 直接跳转
    // opaque 响应即使是 4xx/5xx 也 resolve，但这里语义上"能连上就算启动"，
    // 跳转后由 app 自己的错误处理接管。
    fetch(healthUrl, {{mode:'no-cors', cache:'no-store'}})
      .then(function(){{ clearInterval(timer); location.replace(target); }})
      .catch(function(){{}});
    if(Date.now()-startedAt > 60000) showTimeout();
  }}
  timer = setInterval(tick, 500);
  tick();
}})();
</script>
</body>
</html>
"""
    loading_path.write_text(html, encoding="utf-8")
    return loading_path


def _open_loading_page(port: int) -> None:
    """写入并用默认浏览器打开 Loading 页。失败时静默，不阻塞启动。"""
    try:
        path = _write_loading_page(port)
        # file:// URL，防止编码问题用 as_uri()
        webbrowser.open(path.as_uri())
    except Exception as exc:
        _log_fp.write(f"loading_page_open_failed: {exc}\n")
        _log_fp.flush()


def _handle_second_instance_and_exit(port: int) -> None:
    """第二实例：直接打开浏览器（Loading 页会自动跳转到 app），然后退出。

    不在这里检测 /health，让 Loading 页的 JS 轮询逻辑统一处理。
    这样即便首个实例还在启动中，第二次点击也能看到同样的"正在启动"反馈。
    """
    _log_fp.write("second_instance_detected_exiting\n")
    _log_fp.flush()
    _open_loading_page(port)
    sys.exit(0)


# ── 4. 桌面快捷方式（首次运行）─────────────────────────────────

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

        shortcut_path = desktop / "newclaw.lnk"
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
            "$sc.Description = 'newclaw'; "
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
        alias_path = desktop / "newclaw"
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


# ── 5. 失败时弹窗提示 ──────────────────────────────────────────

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


# ── 6. 入口 ────────────────────────────────────────────────────

if __name__ == "__main__":
    try:
        _port = _read_port_from_env()

        # 单实例检测：第二实例仅打开浏览器后退出，不进入重型 import
        if not _acquire_singleton_lock():
            _handle_second_instance_and_exit(_port)

        # 首实例：先给用户视觉反馈，再做重型启动
        _open_loading_page(_port)
        # 让 main.py 知道 Loading 页已接管浏览器打开，避免重复开窗
        os.environ["NEWCLAW_SKIP_BROWSER_OPEN"] = "1"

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
            "newclaw — 启动失败",
            f"程序启动时发生错误：\n\n{exc}\n\n详细日志：{_log_file}",
        )
        sys.exit(1)
