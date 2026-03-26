"""Tests for /agent/memory API endpoints."""

import pytest
from unittest.mock import patch
from httpx import AsyncClient, ASGITransport

from haier_agent.server.app import create_app


@pytest.fixture
def app_with_settings(mock_settings):
    """Create app with mocked settings pointing to tmp directories."""
    with patch("haier_agent.api.memory.get_settings", return_value=mock_settings):
        with patch("haier_agent.server.security.get_settings", return_value=mock_settings):
            yield create_app()


@pytest.mark.asyncio
async def test_list_memory_empty(app_with_settings):
    """Listing memory on a fresh DB returns an empty list."""
    transport = ASGITransport(app=app_with_settings)
    async with AsyncClient(transport=transport, base_url="http://test") as client:
        resp = await client.get("/agent/memory")

    assert resp.status_code == 200
    assert resp.json() == []


@pytest.mark.asyncio
async def test_put_and_get_memory(app_with_settings):
    """Upserting a memory item then listing returns that item."""
    transport = ASGITransport(app=app_with_settings)
    async with AsyncClient(transport=transport, base_url="http://test") as client:
        # PUT a memory item
        put_resp = await client.put(
            "/agent/memory",
            json={"key": "name", "value": "Alice", "category": "user"},
        )
        assert put_resp.status_code == 200
        assert put_resp.json()["ok"] is True

        # GET all memory items
        get_resp = await client.get("/agent/memory")

    assert get_resp.status_code == 200
    items = get_resp.json()
    assert len(items) == 1
    assert items[0]["key"] == "name"
    assert items[0]["value"] == "Alice"
    assert items[0]["category"] == "user"


@pytest.mark.asyncio
async def test_put_memory_default_category(app_with_settings):
    """Memory upserted without explicit category defaults to 'general'."""
    transport = ASGITransport(app=app_with_settings)
    async with AsyncClient(transport=transport, base_url="http://test") as client:
        await client.put(
            "/agent/memory",
            json={"key": "foo", "value": "bar"},
        )
        resp = await client.get("/agent/memory")

    items = resp.json()
    assert items[0]["category"] == "general"


@pytest.mark.asyncio
async def test_list_memory_filter_by_category(app_with_settings):
    """Filtering memory by category returns only matching items."""
    transport = ASGITransport(app=app_with_settings)
    async with AsyncClient(transport=transport, base_url="http://test") as client:
        await client.put("/agent/memory", json={"key": "k1", "value": "v1", "category": "cat_a"})
        await client.put("/agent/memory", json={"key": "k2", "value": "v2", "category": "cat_b"})

        resp_a = await client.get("/agent/memory", params={"category": "cat_a"})
        resp_b = await client.get("/agent/memory", params={"category": "cat_b"})

    assert len(resp_a.json()) == 1
    assert resp_a.json()[0]["key"] == "k1"
    assert len(resp_b.json()) == 1
    assert resp_b.json()[0]["key"] == "k2"


@pytest.mark.asyncio
async def test_delete_memory(app_with_settings):
    """Deleting an existing memory key returns ok=True and removes the entry."""
    transport = ASGITransport(app=app_with_settings)
    async with AsyncClient(transport=transport, base_url="http://test") as client:
        await client.put("/agent/memory", json={"key": "to_del", "value": "v"})

        del_resp = await client.delete("/agent/memory", params={"key": "to_del"})
        assert del_resp.status_code == 200
        assert del_resp.json()["ok"] is True

        get_resp = await client.get("/agent/memory")

    assert get_resp.json() == []


@pytest.mark.asyncio
async def test_delete_memory_missing_returns_404(app_with_settings):
    """Deleting a non-existent key returns 404."""
    transport = ASGITransport(app=app_with_settings)
    async with AsyncClient(transport=transport, base_url="http://test") as client:
        resp = await client.delete("/agent/memory", params={"key": "nonexistent"})

    assert resp.status_code == 404


@pytest.mark.asyncio
async def test_upsert_memory_overwrites_value(app_with_settings):
    """Upserting the same key twice updates the value."""
    transport = ASGITransport(app=app_with_settings)
    async with AsyncClient(transport=transport, base_url="http://test") as client:
        await client.put("/agent/memory", json={"key": "k", "value": "old"})
        await client.put("/agent/memory", json={"key": "k", "value": "new"})
        resp = await client.get("/agent/memory")

    items = resp.json()
    assert len(items) == 1
    assert items[0]["value"] == "new"
