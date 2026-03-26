import pytest
from httpx import AsyncClient, ASGITransport
from haier_agent.server.app import create_app

@pytest.mark.asyncio
async def test_websocket_endpoint_exists():
    """Verify the /ws endpoint is registered (connection test requires real WebSocket client)."""
    app = create_app()
    # Just verify the route exists in the app
    routes = [r.path for r in app.routes]
    assert "/ws" in routes or any("/ws" in str(r) for r in app.routes)
