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
        FALLBACK_HTML = """<!DOCTYPE html>
<html lang="zh-CN"><head><meta charset="UTF-8"><title>Haier Agent</title>
<style>body{font-family:system-ui;display:flex;justify-content:center;align-items:center;min-height:100vh;background:#09090b;color:#a1a1aa;margin:0}
.box{text-align:center;padding:2rem}.status{color:#22c55e;font-size:0.875rem;margin-top:1rem}code{background:#27272a;padding:2px 6px;border-radius:4px}</style></head>
<body><div class="box"><h1 style="color:#e4e4e7">Haier Agent</h1>
<p>API 服务运行中，前端尚未构建。</p>
<p class="status">✓ /health OK · /docs API 文档</p>
<p style="font-size:0.75rem;margin-top:2rem">运行 <code>cd web && npm run build</code> 构建前端</p>
</div></body></html>"""
        index_html = FALLBACK_HTML.replace(
            "</div></body>",
            f'<script>window.__AGENT_TOKEN__="{token}"</script></div></body>',
        )

    @app.get("/", response_class=HTMLResponse)
    async def serve_index():
        return index_html

    assets_dir = static_dir / "assets"
    if assets_dir.exists():
        app.mount("/assets", StaticFiles(directory=str(assets_dir)), name="assets")

    # --- API routes ---
    register_routes(app)

    # SPA fallback — serve index.html for any path not matched by API or assets
    @app.get("/{full_path:path}", response_class=HTMLResponse, include_in_schema=False)
    async def spa_fallback(full_path: str):
        return index_html

    return app
