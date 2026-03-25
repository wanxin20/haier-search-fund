"""FastAPI application factory — serves the React UI and local API."""

from fastapi import FastAPI
from fastapi.staticfiles import StaticFiles
from fastapi.responses import HTMLResponse
from fastapi.middleware.cors import CORSMiddleware
from pathlib import Path

from .security import generate_local_token
from ..api.router import register_routes


def create_app() -> FastAPI:
    """Build and return the configured FastAPI application."""
    app = FastAPI(
        title="Haier Agent Local Service",
        version="0.1.0",
        docs_url="/docs",
        redoc_url=None,
    )

    # CORS — allow local dev servers
    app.add_middleware(
        CORSMiddleware,
        allow_origins=[
            "http://localhost:3000",
            "http://127.0.0.1:3000",
            "http://localhost:5173",
            "http://127.0.0.1:5173",
        ],
        allow_credentials=True,
        allow_methods=["*"],
        allow_headers=["*"],
    )

    # Generate a fresh local token for this run
    token = generate_local_token()

    # --- Static assets (React build) ---
    static_dir = Path(__file__).parent / "static"
    index_path = static_dir / "index.html"

    if index_path.exists():
        index_html = index_path.read_text(encoding="utf-8")
        index_html = index_html.replace(
            "<!-- AGENT_TOKEN -->",
            f'<script>window.__AGENT_TOKEN__="{token}"</script>',
        )
    else:
        index_html = (
            "<html><body><h1>Haier Agent</h1>"
            f'<script>window.__AGENT_TOKEN__=\'{token}\'</script>'
            "</body></html>"
        )

    @app.get("/", response_class=HTMLResponse)
    async def serve_index():
        return index_html

    assets_dir = static_dir / "assets"
    if assets_dir.exists():
        app.mount("/assets", StaticFiles(directory=str(assets_dir)), name="assets")

    # --- API routes ---
    register_routes(app)

    return app
