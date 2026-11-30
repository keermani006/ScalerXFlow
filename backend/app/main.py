"""
app/main.py — FastAPI application entry point.
"""

import logging
from contextlib import asynccontextmanager
from pathlib import Path

from fastapi import FastAPI, HTTPException, Request
from fastapi.middleware.cors import CORSMiddleware
from fastapi.responses import FileResponse, JSONResponse
from fastapi.staticfiles import StaticFiles
from postgrest.exceptions import APIError as PostgrestAPIError

from app.api.auth import router as auth_router
from app.api.chat import router as chat_router
from app.api.conversations import router as conversations_router
from app.api.health import router as health_router
from app.api.location import router as location_router
from app.api.visit_kits import router as visit_kits_router
from app.core.config import get_settings
from app.core.logging import setup_logging

# Initialise logging before anything else
setup_logging()

logger = logging.getLogger(__name__)


# ---------------------------------------------------------------------------
# Lifespan (startup / shutdown)
# ---------------------------------------------------------------------------

@asynccontextmanager
async def lifespan(app: FastAPI):
    logger.info("QueueMitra API starting up…")
    # Warm the graph at startup so the first request doesn't pay
    # the compilation cost.
    from app.graph.workflow import queuemitra_graph  # noqa: F401
    logger.info("QueueMitra API ready.")
    yield
    logger.info("QueueMitra API shutting down.")


# ---------------------------------------------------------------------------
# Application factory
# ---------------------------------------------------------------------------

def create_app() -> FastAPI:

    app = FastAPI(
        title="QueueMitra API",
        description=(
            "Voice-first Indian government service assistant. "
            "Built for the Scaler × Wispr Flow — Build for Bharat hackathon."
        ),
        version="1.0.0",
        docs_url="/docs",
        redoc_url="/redoc",
        lifespan=lifespan,
    )

    settings = get_settings()
    configured_origins = [
        o.strip().rstrip("/")
        for o in settings.cors_origins.split(",")
        if o.strip()
    ]
    if settings.environment == "development":
        app.add_middleware(
            CORSMiddleware,
            allow_origins=configured_origins,
            allow_origin_regex=r"^https?://(localhost|127\.0\.0\.1|10\.\d{1,3}\.\d{1,3}\.\d{1,3}|172\.(1[6-9]|2\d|3[01])\.\d{1,3}\.\d{1,3}|192\.168\.\d{1,3}\.\d{1,3})(:\d+)?$|^https://[a-zA-Z0-9-]+\.[a-zA-Z0-9.-]*devtunnels\.ms$",
            allow_credentials=True,
            allow_methods=["*"],
            allow_headers=["*"],
        )
    else:
        allowed = configured_origins or ["http://localhost:5173"]
        app.add_middleware(
            CORSMiddleware,
            allow_origins=allowed,
            allow_credentials=True,
            allow_methods=["GET", "POST", "PATCH", "DELETE", "OPTIONS"],
            allow_headers=["Authorization", "Content-Type"],
        )

    app.include_router(health_router)
    app.include_router(auth_router)
    app.include_router(conversations_router)
    app.include_router(chat_router)
    app.include_router(location_router)
    app.include_router(visit_kits_router)

    # Serve the built React frontend (frontend/dist) from the same server/port
    dist_dir = Path(__file__).resolve().parents[2] / "frontend" / "dist"
    if dist_dir.is_dir():
        assets_dir = dist_dir / "assets"
        if assets_dir.is_dir():
            app.mount("/assets", StaticFiles(directory=str(assets_dir)), name="frontend-assets")
        images_dir = dist_dir / "images"
        if images_dir.is_dir():
            app.mount("/images", StaticFiles(directory=str(images_dir)), name="frontend-images")

        dist_resolved = dist_dir.resolve()
        index_html = dist_dir / "index.html"

        @app.get("/{full_path:path}", include_in_schema=False)
        async def serve_spa(full_path: str):
            if full_path.startswith("api/") or full_path in ("api", "docs", "redoc", "openapi.json"):
                raise HTTPException(status_code=404, detail="Not found")
            if full_path:
                candidate = (dist_dir / full_path).resolve()
                if candidate.is_file() and candidate.is_relative_to(dist_resolved):
                    return FileResponse(str(candidate))
            return FileResponse(str(index_html))

    @app.exception_handler(PostgrestAPIError)
    async def postgrest_exception_handler(_request: Request, exc: PostgrestAPIError) -> JSONResponse:
        msg = str(exc)
        if "PGRST205" in msg or "schema cache" in msg:
            return JSONResponse(
                status_code=503,
                content={
                    "detail": (
                        "Supabase tables (conversations/messages) are not created yet. "
                        "Run backend/supabase/migrations/001_auth_conversations_messages.sql in the Supabase SQL Editor."
                    )
                },
            )
        return JSONResponse(status_code=500, content={"detail": f"Database error: {msg}"})

    return app


app = create_app()


# ---------------------------------------------------------------------------
# Dev entry point: python -m app.main  or  uvicorn app.main:app --reload
# ---------------------------------------------------------------------------

if __name__ == "__main__":
    import uvicorn

    uvicorn.run(
        "app.main:app",
        host="0.0.0.0",
        port=8000,
        reload=True,
        log_level="info",
    )
