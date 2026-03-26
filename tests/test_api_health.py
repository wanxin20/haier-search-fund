"""Tests for GET /health endpoint."""

import pytest
from httpx import AsyncClient, ASGITransport

from haier_agent.server.app import create_app


@pytest.mark.asyncio
async def test_health_returns_ok():
    """Health endpoint returns status=ok and a version string."""
    app = create_app()
    transport = ASGITransport(app=app)
    async with AsyncClient(transport=transport, base_url="http://test") as client:
        resp = await client.get("/health")

    assert resp.status_code == 200
    data = resp.json()
    assert data["status"] == "ok"
    assert "version" in data
    assert isinstance(data["version"], str)
