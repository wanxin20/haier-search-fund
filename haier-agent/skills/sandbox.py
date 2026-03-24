"""Subprocess sandbox for internal skill execution.

Provides cross-platform resource monitoring:
- Windows: _monitor_process (periodic polling via psutil)
- Unix: _set_resource_limits (via resource module in preexec_fn)
"""

from __future__ import annotations

import asyncio
import json
import os
import platform
import subprocess
import sys
from typing import Any

from ..utils.logger import get_logger

logger = get_logger(__name__)

IS_WINDOWS = platform.system() == "Windows"


async def run_in_sandbox(
    script_path: str,
    input_data: dict[str, Any],
    timeout: int = 30,
    cwd: str | None = None,
    max_memory_mb: int = 512,
) -> str:
    """Execute a Python script in a subprocess, passing input via stdin JSON.

    Returns the stdout output as a string.
    """
    payload = json.dumps(input_data, ensure_ascii=False)

    if IS_WINDOWS:
        return await _run_windows(script_path, payload, timeout, cwd, max_memory_mb)
    else:
        return await _run_unix(script_path, payload, timeout, cwd, max_memory_mb)


# ------------------------------------------------------------------
# Windows implementation
# ------------------------------------------------------------------

async def _run_windows(
    script_path: str,
    payload: str,
    timeout: int,
    cwd: str | None,
    max_memory_mb: int,
) -> str:
    proc = await asyncio.create_subprocess_exec(
        sys.executable, script_path,
        stdin=asyncio.subprocess.PIPE,
        stdout=asyncio.subprocess.PIPE,
        stderr=asyncio.subprocess.PIPE,
        cwd=cwd,
    )

    # Start a background monitoring task
    monitor_task = asyncio.create_task(
        _monitor_process_windows(proc.pid, max_memory_mb)
    )

    try:
        stdout, stderr = await asyncio.wait_for(
            proc.communicate(input=payload.encode("utf-8")),
            timeout=timeout,
        )
    except asyncio.TimeoutError:
        proc.kill()
        await proc.wait()
        raise RuntimeError(f"技能执行超时 ({timeout}s)")
    finally:
        monitor_task.cancel()
        try:
            await monitor_task
        except asyncio.CancelledError:
            pass

    if proc.returncode != 0:
        err = stderr.decode("utf-8", errors="replace").strip()
        raise RuntimeError(f"技能脚本执行失败 (code={proc.returncode}): {err}")

    return stdout.decode("utf-8", errors="replace").strip()


async def _monitor_process_windows(pid: int, max_memory_mb: int) -> None:
    """Periodically check memory usage of the subprocess on Windows."""
    try:
        import psutil  # type: ignore[import-untyped]
    except ImportError:
        return  # No psutil — skip monitoring

    try:
        p = psutil.Process(pid)
    except psutil.NoSuchProcess:
        return

    while True:
        await asyncio.sleep(1.0)
        try:
            mem = p.memory_info().rss / (1024 * 1024)
            if mem > max_memory_mb:
                logger.warning(
                    "sandbox_memory_exceeded",
                    pid=pid,
                    mem_mb=round(mem, 1),
                    limit_mb=max_memory_mb,
                )
                p.kill()
                return
        except psutil.NoSuchProcess:
            return


# ------------------------------------------------------------------
# Unix implementation
# ------------------------------------------------------------------

async def _run_unix(
    script_path: str,
    payload: str,
    timeout: int,
    cwd: str | None,
    max_memory_mb: int,
) -> str:

    def _preexec():
        _set_resource_limits(max_memory_mb)

    proc = await asyncio.create_subprocess_exec(
        sys.executable, script_path,
        stdin=asyncio.subprocess.PIPE,
        stdout=asyncio.subprocess.PIPE,
        stderr=asyncio.subprocess.PIPE,
        cwd=cwd,
        preexec_fn=_preexec,
    )

    try:
        stdout, stderr = await asyncio.wait_for(
            proc.communicate(input=payload.encode("utf-8")),
            timeout=timeout,
        )
    except asyncio.TimeoutError:
        proc.kill()
        await proc.wait()
        raise RuntimeError(f"技能执行超时 ({timeout}s)")

    if proc.returncode != 0:
        err = stderr.decode("utf-8", errors="replace").strip()
        raise RuntimeError(f"技能脚本执行失败 (code={proc.returncode}): {err}")

    return stdout.decode("utf-8", errors="replace").strip()


def _set_resource_limits(max_memory_mb: int) -> None:
    """Set memory and CPU time limits on Unix systems."""
    try:
        import resource

        mem_bytes = max_memory_mb * 1024 * 1024
        # Virtual memory limit
        resource.setrlimit(resource.RLIMIT_AS, (mem_bytes, mem_bytes))
        # CPU time limit (seconds)
        resource.setrlimit(resource.RLIMIT_CPU, (60, 60))
    except (ImportError, ValueError, OSError):
        pass  # Not available on this platform
