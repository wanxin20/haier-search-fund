"""WebSocket push channel for real-time notifications.

Phase 1: Stub endpoint that accepts connections and sends heartbeats.
Phase 2: Integrate with Redis Pub/Sub for announcements, force-logout, skill-update events.
"""
from __future__ import annotations

import asyncio
import json

from fastapi import APIRouter, WebSocket, WebSocketDisconnect

router = APIRouter()

_connections: set[WebSocket] = set()


@router.websocket("/ws")
async def websocket_endpoint(ws: WebSocket):
    await ws.accept()
    _connections.add(ws)
    try:
        while True:
            await asyncio.sleep(30)
            await ws.send_text(json.dumps({"type": "ping"}))
    except WebSocketDisconnect:
        pass
    except Exception:
        pass
    finally:
        _connections.discard(ws)


async def broadcast(event: dict):
    """Broadcast event to all connected clients."""
    text = json.dumps(event)
    dead: list[WebSocket] = []
    for ws in _connections:
        try:
            await asyncio.wait_for(ws.send_text(text), timeout=5.0)
        except Exception:
            dead.append(ws)
    for ws in dead:
        _connections.discard(ws)
