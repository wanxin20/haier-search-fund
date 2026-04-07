"""统一开发启动脚本 — 同时启动云端服务 + 客户端Agent + Web前端。

用法:
    python dev.py          启动全部
    python dev.py server   仅云端 (8000)
    python dev.py agent    仅客户端 Agent (8765)
    python dev.py web      仅前端 (3000)
    python dev.py stop     停止全部
"""

from __future__ import annotations

import os
import signal
import socket
import subprocess
import sys
import time
from pathlib import Path

ROOT = Path(__file__).resolve().parent
PIDS_FILE = ROOT / ".dev-pids"

# Windows 下用 taskkill 强杀进程
IS_WIN = sys.platform == "win32"


def log(msg: str) -> None:
    print(f"[dev] {msg}")


def ok(msg: str) -> None:
    print(f"  [OK] {msg}")


def err(msg: str) -> None:
    print(f"  [!!] {msg}", file=sys.stderr)


def port_in_use(port: int) -> bool:
    with socket.socket(socket.AF_INET, socket.SOCK_STREAM) as s:
        return s.connect_ex(("127.0.0.1", port)) == 0


def kill_port(port: int) -> None:
    """释放占用指定端口的进程（Windows）。"""
    if not IS_WIN:
        return
    try:
        result = subprocess.run(
            ["netstat", "-ano"],
            capture_output=True, text=True, timeout=5,
        )
        pids: set[str] = set()
        for line in result.stdout.splitlines():
            if f":{port} " in line and "LISTENING" in line:
                parts = line.split()
                if parts:
                    pids.add(parts[-1])
        for pid in pids:
            if pid and pid != "0":
                subprocess.run(
                    ["taskkill", "/F", "/PID", pid],
                    capture_output=True, timeout=5,
                )
                ok(f"已释放端口 {port} (PID {pid})")
    except Exception:
        pass


def save_pid(pid: int) -> None:
    with open(PIDS_FILE, "a") as f:
        f.write(f"{pid}\n")


def stop_all() -> None:
    log("正在停止服务...")
    if PIDS_FILE.exists():
        for line in PIDS_FILE.read_text().splitlines():
            pid = line.strip()
            if not pid:
                continue
            try:
                if IS_WIN:
                    subprocess.run(
                        ["taskkill", "/F", "/T", "/PID", pid],
                        capture_output=True, timeout=5,
                    )
                else:
                    os.kill(int(pid), signal.SIGTERM)
            except Exception:
                pass
        PIDS_FILE.unlink(missing_ok=True)

    time.sleep(2)
    kill_port(8000)
    kill_port(8765)
    kill_port(3000)
    time.sleep(1)
    ok("所有服务已停止")


def start_server() -> subprocess.Popen | None:
    kill_port(8000)
    log("启动云端服务 (apps/server) → http://localhost:8000")
    try:
        proc = subprocess.Popen(
            [sys.executable, "-m", "uvicorn", "apps.server.main:app", "--reload", "--port", "8000"],
            cwd=str(ROOT),
        )
        save_pid(proc.pid)
        ok(f"云端服务 PID: {proc.pid}")
        return proc
    except Exception as e:
        err(f"云端服务启动失败: {e}")
        return None


def start_agent() -> subprocess.Popen | None:
    kill_port(8765)
    log("启动客户端 Agent (haier_agent) → http://localhost:8765")
    try:
        proc = subprocess.Popen(
            [sys.executable, "-m", "haier_agent.main"],
            cwd=str(ROOT),
        )
        save_pid(proc.pid)
        ok(f"客户端 Agent PID: {proc.pid}")
        return proc
    except Exception as e:
        err(f"Agent 启动失败: {e}")
        return None


def start_web() -> subprocess.Popen | None:
    kill_port(3000)
    log("启动 Web 前端 (web) → http://localhost:3000")
    web_dir = ROOT / "web"
    if not (web_dir / "node_modules").is_dir():
        err("web/node_modules 不存在，请先运行: cd web && npm install")
        return None
    # 直接调用 node_modules/.bin/vite.cmd，避免 npx 在 Git Bash 下的兼容问题
    if IS_WIN:
        vite_cmd = str(web_dir / "node_modules" / ".bin" / "vite.cmd")
    else:
        vite_cmd = str(web_dir / "node_modules" / ".bin" / "vite")
    try:
        proc = subprocess.Popen(
            [vite_cmd, "--port", "3000"],
            cwd=str(web_dir),
        )
        save_pid(proc.pid)
        ok(f"Web 前端 PID: {proc.pid}")
        return proc
    except Exception as e:
        err(f"Web 前端启动失败: {e}")
        return None


def main() -> None:
    args = sys.argv[1:] or ["all"]

    if "stop" in args:
        stop_all()
        return

    stop_all()
    PIDS_FILE.unlink(missing_ok=True)

    log(f"Python: {sys.executable} ({sys.version.split()[0]})")
    print()

    procs: list[subprocess.Popen] = []

    targets = ["server", "agent", "web"] if "all" in args else args

    print("=" * 45)
    print("  Haier Search Fund — 开发环境启动")
    print("=" * 45)
    print()

    for t in targets:
        if t == "server":
            p = start_server()
        elif t == "agent":
            p = start_agent()
        elif t == "web":
            p = start_web()
        else:
            err(f"未知目标: {t}")
            print("用法: python dev.py [all|server|agent|web|stop]")
            sys.exit(1)
        if p:
            procs.append(p)
        time.sleep(2)

    print()
    print("=" * 45)
    if "server" in targets:
        print(f"  云端服务:  http://localhost:8000")
    if "agent" in targets:
        print(f"  Agent:     http://localhost:8765")
    if "web" in targets:
        print(f"  前端:      http://localhost:3000")
    print("=" * 45)
    print()
    log("按 Ctrl+C 停止全部服务")
    print()

    try:
        # 等待任意子进程退出
        while procs:
            for p in procs[:]:
                ret = p.poll()
                if ret is not None:
                    procs.remove(p)
            time.sleep(1)
    except KeyboardInterrupt:
        print()
        stop_all()


if __name__ == "__main__":
    main()
