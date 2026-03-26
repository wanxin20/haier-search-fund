"""Tests for /agent/files API endpoints."""

import pytest
from unittest.mock import patch
from httpx import AsyncClient, ASGITransport

from haier_agent.server.app import create_app


@pytest.fixture
def app_with_settings(mock_settings):
    """Create app with mocked settings pointing to tmp directories."""
    with patch("haier_agent.api.files.get_settings", return_value=mock_settings):
        with patch("haier_agent.server.security.get_settings", return_value=mock_settings):
            yield create_app()


@pytest.mark.asyncio
async def test_list_files_empty_root(app_with_settings, tmp_data_dir):
    """Listing the root data dir returns subdirectory entries (projects, uploads, cache)."""
    transport = ASGITransport(app=app_with_settings)
    async with AsyncClient(transport=transport, base_url="http://test") as client:
        resp = await client.get("/agent/files")

    assert resp.status_code == 200
    items = resp.json()
    assert isinstance(items, list)
    names = {item["name"] for item in items}
    # The data dir has projects, uploads, cache subdirs created by fixture
    assert "projects" in names
    assert "uploads" in names


@pytest.mark.asyncio
async def test_list_files_subdir(app_with_settings, tmp_data_dir):
    """Listing a specific subdirectory works and returns its contents."""
    # Create a file in uploads for the test
    (tmp_data_dir / "uploads" / "sample.txt").write_text("hello", encoding="utf-8")

    transport = ASGITransport(app=app_with_settings)
    async with AsyncClient(transport=transport, base_url="http://test") as client:
        resp = await client.get("/agent/files", params={"path": "uploads"})

    assert resp.status_code == 200
    items = resp.json()
    names = [item["name"] for item in items]
    assert "sample.txt" in names


@pytest.mark.asyncio
async def test_list_files_nonexistent_dir_returns_404(app_with_settings):
    """Listing a non-existent directory returns 404."""
    transport = ASGITransport(app=app_with_settings)
    async with AsyncClient(transport=transport, base_url="http://test") as client:
        resp = await client.get("/agent/files", params={"path": "does_not_exist"})

    assert resp.status_code == 404


@pytest.mark.asyncio
async def test_list_files_path_traversal_rejected(app_with_settings):
    """Path traversal attempts are rejected with 403."""
    transport = ASGITransport(app=app_with_settings)
    async with AsyncClient(transport=transport, base_url="http://test") as client:
        resp = await client.get("/agent/files", params={"path": "../../etc/passwd"})

    assert resp.status_code == 403


@pytest.mark.asyncio
async def test_read_file_returns_content(app_with_settings, tmp_data_dir):
    """Reading a text file returns its content."""
    (tmp_data_dir / "uploads" / "hello.txt").write_text("world", encoding="utf-8")

    transport = ASGITransport(app=app_with_settings)
    async with AsyncClient(transport=transport, base_url="http://test") as client:
        resp = await client.get("/agent/files/read", params={"path": "uploads/hello.txt"})

    assert resp.status_code == 200
    data = resp.json()
    assert data["content"] == "world"
    assert "uploads/hello.txt" in data["path"]


@pytest.mark.asyncio
async def test_read_file_missing_returns_404(app_with_settings):
    """Reading a non-existent file returns 404."""
    transport = ASGITransport(app=app_with_settings)
    async with AsyncClient(transport=transport, base_url="http://test") as client:
        resp = await client.get("/agent/files/read", params={"path": "uploads/missing.txt"})

    assert resp.status_code == 404


@pytest.mark.asyncio
async def test_delete_file(app_with_settings, tmp_data_dir):
    """Deleting an existing file returns ok=True."""
    target = tmp_data_dir / "uploads" / "to_delete.txt"
    target.write_text("bye", encoding="utf-8")

    transport = ASGITransport(app=app_with_settings)
    async with AsyncClient(transport=transport, base_url="http://test") as client:
        resp = await client.delete("/agent/files", params={"path": "uploads/to_delete.txt"})

    assert resp.status_code == 200
    assert resp.json()["ok"] is True
    assert not target.exists()


@pytest.mark.asyncio
async def test_delete_file_missing_returns_404(app_with_settings):
    """Deleting a non-existent file returns 404."""
    transport = ASGITransport(app=app_with_settings)
    async with AsyncClient(transport=transport, base_url="http://test") as client:
        resp = await client.delete("/agent/files", params={"path": "uploads/ghost.txt"})

    assert resp.status_code == 404
