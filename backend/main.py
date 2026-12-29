"""HIMSHIELD AI — FastAPI Application Entrypoint."""
from __future__ import annotations

import logging
from contextlib import asynccontextmanager
from pathlib import Path

from fastapi import FastAPI, Request, WebSocket, WebSocketDisconnect
from fastapi.middleware.cors import CORSMiddleware
from fastapi.responses import FileResponse, JSONResponse
from fastapi.staticfiles import StaticFiles

from backend.api import admin, auth, dashboard, incidents, intelligence
from backend.api.deps import api_rate_limiter, get_client_ip
from backend.core.config import get_settings
from backend.core.database import init_db
from backend.core.websocket import realtime_manager
from backend.services.repository import seed_database_if_needed

logging.basicConfig(level=logging.INFO, format="%(asctime)s [%(levelname)s] %(name)s: %(message)s")
logger = logging.getLogger("himshield")


@asynccontextmanager
async def lifespan(app: FastAPI):
    init_db()
    seed_database_if_needed()
    logger.info("HIMSHIELD AI backend initialized (db=%s).", get_settings().safe_public_status()["database_mode"])
    yield


def create_app() -> FastAPI:
    settings = get_settings()
    app = FastAPI(
        title="HIMSHIELD AI API",
        description=(
            "Decision-support and hazard awareness API for Himachal Pradesh landslides and mountain highways. "
            "NOT a certified landslide prediction or emergency dispatch service."
        ),
        version=settings.app_version,
        lifespan=lifespan,
    )

    app.add_middleware(
        CORSMiddleware,
        allow_origins=settings.cors_origin_list,
        allow_credentials=True,
        allow_methods=["*"],
        allow_headers=["*"],
    )

    @app.middleware("http")
    async def rate_limit_and_security_headers(request: Request, call_next):
        if request.url.path.startswith("/api/") and request.url.path != "/api/health":
            ip = get_client_ip(request)
            allowed, retry = api_rate_limiter.check(f"api:{ip}")
            if not allowed:
                return JSONResponse(
                    status_code=429,
                    content={"detail": f"Rate limit exceeded. Retry in {retry}s."},
                    headers={"Retry-After": str(retry)},
                )
        response = await call_next(request)
        response.headers["X-Content-Type-Options"] = "nosniff"
        response.headers["X-Frame-Options"] = "DENY"
        response.headers["Referrer-Policy"] = "strict-origin-when-cross-origin"
        return response

    app.include_router(auth.router)
    app.include_router(dashboard.router)
    app.include_router(intelligence.router)
    app.include_router(incidents.router)
    app.include_router(admin.router)

    @app.websocket("/ws/live")
    async def websocket_live(websocket: WebSocket):
        await realtime_manager.connect(websocket)
        try:
            while True:
                msg = await websocket.receive_text()
                if msg.strip().lower() == "ping":
                    await realtime_manager.send_personal(websocket, {"event": "pong"})
        except WebSocketDisconnect:
            realtime_manager.disconnect(websocket)
        except Exception:
            realtime_manager.disconnect(websocket)

    # Optionally serve built frontend SPA if frontend/dist exists (great for single-server demo)
    dist_dir = Path(__file__).resolve().parent.parent / "frontend" / "dist"
    if dist_dir.exists() and (dist_dir / "index.html").exists():
        assets_dir = dist_dir / "assets"
        if assets_dir.exists():
            app.mount("/assets", StaticFiles(directory=str(assets_dir)), name="assets")

        @app.get("/{full_path:path}", include_in_schema=False)
        def serve_spa(full_path: str):
            if full_path.startswith("api/") or full_path.startswith("ws/"):
                return JSONResponse(status_code=404, content={"detail": "Not found"})
            candidate = (dist_dir / full_path).resolve()
            if dist_dir.resolve() in candidate.parents and candidate.is_file():
                return FileResponse(str(candidate))
            return FileResponse(str(dist_dir / "index.html"))

    return app


app = create_app()
