"""Per-session ClaudeSDKClient 连接池 — 复用 CLI 进程，避免每轮对话重复启停。

架构：
- 每个会话保持一个长驻 CLI 进程，多轮对话复用同一进程
- 通过 acquire / release 管理"使用中"状态
- 支持 alias（correlation_id / actual_session_id 指向同一 entry）
- 后台定时扫描：空闲超时自动断开，释放系统资源
- 应用退出时 shutdown 优雅关闭所有连接
"""

from __future__ import annotations

import asyncio
import time
from dataclasses import asdict, dataclass, field

from claude_agent_sdk import ClaudeSDKClient
from claude_agent_sdk.types import ClaudeAgentOptions

from ..utils.logger import get_logger

logger = get_logger(__name__)

# 默认空闲超时 5 分钟：无新消息则断开 CLI 进程
DEFAULT_IDLE_TTL = 300


@dataclass
class PoolStats:
    """连接池累计指标。"""

    total_acquires: int = 0
    total_reuses: int = 0
    total_creates: int = 0
    total_evictions: int = 0


@dataclass
class PoolEntry:
    """池中的一个客户端条目。"""

    client: ClaudeSDKClient
    keys: set[str] = field(default_factory=set)   # 所有指向此条目的 key
    last_active: float = field(default_factory=time.monotonic)
    in_use: bool = False


class ClientPool:
    """会话级 ClaudeSDKClient 连接池。

    同一会话的多轮对话复用同一个 CLI 进程，
    空闲超时自动断开，释放系统资源。
    """

    def __init__(self, idle_ttl: int = DEFAULT_IDLE_TTL) -> None:
        self._idle_ttl = idle_ttl
        self._pool: dict[str, PoolEntry] = {}
        self._cleanup_task: asyncio.Task[None] | None = None
        self._stats = PoolStats()

    # ── 生命周期 ──────────────────────────────────────────────────

    def start(self) -> None:
        """启动后台清理任务。在 FastAPI lifespan startup 阶段调用。"""
        if self._cleanup_task is None or self._cleanup_task.done():
            self._cleanup_task = asyncio.create_task(self._cleanup_loop())

    async def shutdown(self) -> None:
        """关闭所有池中客户端。在 FastAPI lifespan shutdown 阶段调用。"""
        if self._cleanup_task and not self._cleanup_task.done():
            self._cleanup_task.cancel()
            try:
                await self._cleanup_task
            except asyncio.CancelledError:
                pass
            self._cleanup_task = None

        seen: set[int] = set()
        for entry in self._pool.values():
            eid = id(entry)
            if eid in seen:
                continue
            seen.add(eid)
            await self._disconnect(entry, reason="shutdown")
        self._pool.clear()
        logger.info("pool_shutdown_complete")

    # ── 核心 API ──────────────────────────────────────────────────

    async def acquire(
        self,
        session_id: str,
        options: ClaudeAgentOptions,
    ) -> ClaudeSDKClient:
        """获取或创建 session 对应的客户端。复用时 options 被忽略。"""
        self._stats.total_acquires += 1
        entry = self._pool.get(session_id)

        if entry is not None and not entry.in_use:
            if self._is_alive(entry):
                entry.in_use = True
                entry.last_active = time.monotonic()
                self._stats.total_reuses += 1
                logger.info("pool_reuse", session_id=session_id)
                return entry.client
            logger.warning("pool_dead_client", session_id=session_id)
            await self._evict_entry(entry)

        client = ClaudeSDKClient(options=options)
        try:
            await client.connect()
        except Exception:
            try:
                await client.disconnect()
            except Exception:
                pass
            raise

        new_entry = PoolEntry(
            client=client,
            keys={session_id},
            in_use=True,
        )
        self._pool[session_id] = new_entry
        self._stats.total_creates += 1
        logger.info("pool_create", session_id=session_id)
        return client

    def release(self, session_id: str) -> None:
        """标记客户端为空闲（本轮对话结束后调用），不断开连接。"""
        entry = self._pool.get(session_id)
        if entry:
            entry.in_use = False
            entry.last_active = time.monotonic()

    def register_alias(self, alias_id: str, primary_id: str) -> None:
        """为已有条目添加别名。

        典型场景：actual_session_id（SDK 返回的真实 ID）指向
        correlation_id（请求开始时生成的临时 ID）所对应的条目。
        """
        entry = self._pool.get(primary_id)
        if entry and alias_id not in self._pool:
            entry.keys.add(alias_id)
            self._pool[alias_id] = entry

    async def evict(self, session_id: str) -> None:
        """强制断开并移除指定会话的客户端。"""
        entry = self._pool.get(session_id)
        if entry:
            await self._evict_entry(entry)

    def get_client(self, session_id: str) -> ClaudeSDKClient | None:
        """按 session_id 查找正在使用中的客户端（供 interrupt 端点调用）。"""
        entry = self._pool.get(session_id)
        return entry.client if entry and entry.in_use else None

    def get_stats(self) -> dict[str, int]:
        """返回连接池运行指标，供 /health 端点使用。"""
        unique_entries = {id(e): e for e in self._pool.values()}
        in_use = sum(1 for e in unique_entries.values() if e.in_use)
        return {
            "pool_size": len(unique_entries),
            "in_use": in_use,
            **asdict(self._stats),
        }

    # ── 内部方法 ──────────────────────────────────────────────────

    @staticmethod
    def _is_alive(entry: PoolEntry) -> bool:
        """检测底层 CLI 进程是否仍在运行。

        通过 subprocess 的 returncode 判断：为 None 表示仍在运行。
        访问了 SDK 的内部属性（_transport._process），但这是检测
        进程存活的唯一可靠方式。
        """
        try:
            transport = entry.client._transport
            if transport and hasattr(transport, "_process"):
                proc = transport._process
                if hasattr(proc, "returncode") and proc.returncode is not None:
                    return False
            return True
        except Exception:
            return False

    async def _disconnect(self, entry: PoolEntry, reason: str = "") -> None:
        sid = next(iter(entry.keys), "?")
        try:
            await entry.client.disconnect()
        except Exception:
            pass
        logger.info("pool_disconnect", session_id=sid, reason=reason)

    async def _evict_entry(self, entry: PoolEntry) -> None:
        """断开连接并从池中移除该条目的所有 key。"""
        await self._disconnect(entry, reason="evict")
        for key in list(entry.keys):
            self._pool.pop(key, None)
        self._stats.total_evictions += 1

    async def _cleanup_loop(self) -> None:
        """后台定期扫描，断开空闲超时的客户端。每 60 秒检查一次。"""
        try:
            while True:
                await asyncio.sleep(60)
                now = time.monotonic()
                to_evict: list[PoolEntry] = []
                seen: set[int] = set()
                for entry in self._pool.values():
                    eid = id(entry)
                    if eid in seen:
                        continue
                    seen.add(eid)
                    if not entry.in_use and (now - entry.last_active) > self._idle_ttl:
                        to_evict.append(entry)
                for entry in to_evict:
                    sid = next(iter(entry.keys), "?")
                    idle_sec = int(now - entry.last_active)
                    logger.info("pool_idle_evict", session_id=sid, idle_seconds=idle_sec)
                    await self._evict_entry(entry)
        except asyncio.CancelledError:
            pass


# ── 模块级单例 ────────────────────────────────────────────────────
# 在 main.py 的 lifespan 中调用 pool.start() / pool.shutdown()
pool = ClientPool()
