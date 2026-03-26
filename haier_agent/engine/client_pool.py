"""ClaudeSDKClient lifecycle management.

Phase 1: per-request create/destroy (current behavior, extracted).
Phase 2: per-session pool with TTL and reuse.
"""
from __future__ import annotations

from contextlib import asynccontextmanager
from typing import AsyncIterator

from claude_agent_sdk import ClaudeSDKClient
from claude_agent_sdk.types import ClaudeAgentOptions

from ..utils.logger import get_logger

logger = get_logger(__name__)


@asynccontextmanager
async def get_client(options: ClaudeAgentOptions) -> AsyncIterator[ClaudeSDKClient]:
    """Acquire a ClaudeSDKClient. Currently creates fresh per request.

    Phase 2: will look up existing client by session_id,
    create only if not pooled, and manage TTL.
    """
    client = ClaudeSDKClient(options=options)
    try:
        await client.connect()
        yield client
    finally:
        try:
            await client.disconnect()
        except Exception:
            pass
