"""
app/api/health.py — GET /api/health endpoint.
"""

import logging

from fastapi import APIRouter

from app.models.schemas import HealthResponse

logger = logging.getLogger(__name__)
router = APIRouter(prefix="/api", tags=["health"])


@router.get("/health", response_model=HealthResponse, summary="Service health check")
async def health() -> HealthResponse:
    """
    Check availability of the backend and its critical external dependencies.
    """

    groq_status = "unknown"
    tavily_status = "unknown"
    supabase_status = "unconfigured"

    # --- Groq ping -----------------------------------------------------------
    try:
        from app.services.llm import get_groq_client

        client = get_groq_client()
        # A minimal model list call is a cheap availability check
        client.models.list()
        groq_status = "ok"
    except Exception as exc:
        groq_status = f"error: {exc}"
        logger.warning("health | groq check failed: %s", exc)

    # --- Tavily ping ---------------------------------------------------------
    try:
        from app.services.search import get_tavily_client

        client = get_tavily_client()
        # A single-result search is the cheapest meaningful Tavily check
        client.search(
            query="India government",
            max_results=1,
            search_depth="basic",
            timeout=10,
        )
        tavily_status = "ok"
    except Exception as exc:
        tavily_status = f"error: {exc}"
        logger.warning("health | tavily check failed: %s", exc)

    # --- Supabase ping -------------------------------------------------------
    try:
        from app.core.config import get_settings

        s = get_settings()

        if s.supabase_url and s.supabase_key:
            from supabase import create_client

            db = create_client(s.supabase_url, s.supabase_key)
            # Lightweight round-trip
            db.table("conversations").select("id").limit(1).execute()
            supabase_status = "ok"
        else:
            supabase_status = "unconfigured"
    except Exception as exc:
        supabase_status = f"error: {exc}"
        logger.warning("health | supabase check failed: %s", exc)

    overall = (
        "ok"
        if groq_status == "ok" and tavily_status == "ok"
        else "degraded"
    )

    return HealthResponse(
        status=overall,
        groq=groq_status,
        tavily=tavily_status,
        supabase=supabase_status,
        version="1.0.0",
    )

