"""
app/api/chat.py — Authenticated /api/chat, /api/chat/continue, and /api/chat/location routes.

Converges both structured location selection and natural-language location replies
onto the same authoritative backend location state and LangGraph workflow.
"""

import logging
from typing import Optional

from fastapi import APIRouter, Depends, HTTPException, status

from app.core.auth import AuthenticatedUser, get_current_user
from app.core.config import get_settings
from app.database.conversation_store import (
    create_conversation,
    generate_title_from_query,
    get_conversation,
    load_langgraph_history,
    load_pending_context,
    save_message,
    update_conversation_title,
)
from app.graph.workflow import queuemitra_graph
from app.models.schemas import (
    ChatRequest,
    ChatResponse,
    ContinueRequest,
    ContinueResponse,
    LocationUpdateRequest,
    LocationUpdateResponse,
    SourceRef,
)
from app.services.demo_service import check_rate_limit
from app.services.language import resolve_languages

logger = logging.getLogger(__name__)
router = APIRouter(prefix="/api/chat", tags=["chat"])
_settings = get_settings()


def _run_graph_and_persist(
    user: AuthenticatedUser,
    conversation_id: str,
    current_title: str,
    query: str,
    voice_input: bool = False,
    state_hint: Optional[str] = None,
    district_hint: Optional[str] = None,
    locality_hint: Optional[str] = None,
    hint_source: Optional[str] = None,
    save_user_message: bool = True,
    preferred_language: str = "en",
    explicit_response_language: Optional[str] = None,
) -> ChatResponse:
    """Load persisted history & pending clarification context, invoke LangGraph, and store messages."""
    if user.is_demo:
        check_rate_limit(f"demo_chat:{user.id}", 30)

    history = load_langgraph_history(
        user,
        conversation_id,
        max_turns=_settings.max_history_turns,
    )
    pending_ctx = load_pending_context(user, conversation_id)
    # Preserve conversation's established response_language across short replies
    # (e.g. "sare", "okay", "Anantapur") unless the user explicitly selected a non-default UI language.
    context_preferred = (
        preferred_language
        if preferred_language and preferred_language != "en"
        else (pending_ctx.get("last_response_language") or preferred_language)
    )
    langs = resolve_languages(
        query,
        preferred_language=context_preferred,
        explicit_response_language=explicit_response_language,
    )

    initial_state = {
        "query": query.strip(),
        "original_user_query": query.strip(),
        "history": history,
        "preferred_language": langs.preferred_language,
        "detected_language": langs.detected_language,
        "response_language": langs.response_language,
        "language_confidence": langs.confidence,
        "input_script": langs.input_script,
        "is_mixed_language": langs.is_mixed_language,
        "pending_clarification": pending_ctx["pending_clarification"],
        "original_query": pending_ctx["original_query"],
        "pending_service": pending_ctx["pending_service"],
        "pending_intent": pending_ctx["pending_intent"],
        "prior_state": pending_ctx["prior_state"],
        "prior_district": pending_ctx["prior_district"],
        "prior_locality": pending_ctx["prior_locality"],
    }

    if state_hint:
        initial_state["hint_state"] = state_hint
    if district_hint:
        initial_state["hint_district"] = district_hint
    if locality_hint:
        initial_state["hint_locality"] = locality_hint
    if hint_source:
        initial_state["hint_source"] = hint_source

    logger.info(
        "graph invoke | user=%s conv=%s pending=%s history_turns=%d query=%r",
        user.id,
        conversation_id,
        pending_ctx["pending_clarification"],
        len(history),
        query[:80],
    )

    try:
        result = queuemitra_graph.invoke(initial_state)
    except Exception as exc:
        logger.error("graph invoke failed | conv=%s error=%s", conversation_id, exc)
        raise HTTPException(
            status_code=status.HTTP_500_INTERNAL_SERVER_ERROR,
            detail=f"QueueMitra graph error: {exc}",
        ) from exc

    answer = result.get("answer", "I couldn't prepare an answer.")
    needs_clarification = bool(result.get("needs_clarification", False))

    sources = [
        SourceRef(
            title=s.get("title", ""),
            url=s.get("url", ""),
            official_domain=s.get("official_domain", False),
            score=float(s.get("score", 0)),
        )
        for s in result.get("sources", [])
    ]

    if not result.get("is_government_related", True):
        api_status = "out_of_scope"
    elif needs_clarification:
        api_status = "clarification_needed"
    else:
        api_status = "ok"

    # Persist user message (unless caller already saved a structured location message)
    if save_user_message:
        save_message(
            user=user,
            conversation_id=conversation_id,
            role="user",
            content=query.strip(),
            metadata={
                "voice_input": voice_input,
                "is_clarification_reply": bool(pending_ctx["pending_clarification"]),
                "detected_language": langs.detected_language,
                "preferred_language": langs.preferred_language,
                "response_language": langs.response_language,
                "language_confidence": langs.confidence,
                "input_script": langs.input_script,
                "is_mixed_language": langs.is_mixed_language,
            },
        )

    resolved_original_query = (
        pending_ctx["original_query"] or query.strip()
        if needs_clarification
        else None
    )

    final_detected = result.get("detected_language") or langs.detected_language
    final_preferred = result.get("preferred_language") or langs.preferred_language
    final_response = result.get("response_language") or langs.response_language

    assistant_metadata = {
        "needs_clarification": needs_clarification,
        "clarification_question": result.get("clarification") or None,
        "original_query": resolved_original_query,
        "service": result.get("service") or None,
        "intent": result.get("intent") or None,
        "state_name": result.get("service_state") or result.get("state_name") or None,
        "district": result.get("service_district") or result.get("district") or None,
        "locality": result.get("service_locality") or result.get("locality") or None,
        "location_source": result.get("location_source") or None,
        "location_confirmed": bool(result.get("location_confirmed", False)),
        "is_national_service": bool(result.get("is_national_service", False)),
        "detected_language": final_detected,
        "preferred_language": final_preferred,
        "response_language": final_response,
        "errors": result.get("errors", []),
        "status": api_status,
    }
    save_message(
        user=user,
        conversation_id=conversation_id,
        role="assistant",
        content=answer,
        sources=[s.model_dump() for s in sources],
        metadata=assistant_metadata,
    )

    if current_title == "New Conversation":
        new_title = generate_title_from_query(
            pending_ctx["original_query"] or query,
            service=result.get("service"),
        )
        update_conversation_title(user, conversation_id, new_title)

    return ChatResponse(
        conversation_id=conversation_id,
        answer=answer,
        needs_clarification=needs_clarification,
        clarification_question=result.get("clarification") or None,
        sources=sources,
        errors=result.get("errors", []),
        service=result.get("service") or None,
        intent=result.get("intent") or None,
        state_name=result.get("service_state") or result.get("state_name") or None,
        district=result.get("service_district") or result.get("district") or None,
        detected_language=final_detected,
        preferred_language=final_preferred,
        response_language=final_response,
        status=api_status,
    )


def update_service_location(
    user: AuthenticatedUser,
    payload: LocationUpdateRequest,
) -> LocationUpdateResponse:
    """
    Central structured location-update handler:
    - Verifies conversation ownership
    - Validates state/location_type server-side
    - Persists the user's location submission in Supabase
    - Resumes any pending clarification query through LangGraph
    """
    conv = get_conversation(user, payload.conversation_id)
    if not conv:
        raise HTTPException(
            status_code=status.HTTP_404_NOT_FOUND,
            detail="Conversation not found.",
        )

    allowed_sources = ("manual_location_selector", "gps_user_confirmed")
    source = payload.source if payload.source in allowed_sources else "manual_location_selector"

    if payload.location_type == "current_location":
        label = (payload.current_location_label or "").strip()
        if not label:
            raise HTTPException(
                status_code=status.HTTP_422_UNPROCESSABLE_ENTITY,
                detail="Current location label is required.",
            )
        save_message(
            user=user,
            conversation_id=conv["id"],
            role="user",
            content=f"Current location noted: {label}",
            metadata={
                "location_submission": True,
                "location_type": "current_location",
                "current_location": label,
                "source": source,
            },
        )
        return LocationUpdateResponse(
            conversation_id=conv["id"],
            location_type="current_location",
            location_source=source,
            location_confirmed=False,
            resumed_chat=None,
            message=f"Current location noted as {label}. Service jurisdiction remains separate.",
        )

    # Service jurisdiction submission
    clean_state = (payload.state or "").strip()
    clean_district = (payload.district or "").strip() or None
    clean_locality = (payload.locality or "").strip() or None

    if not clean_state:
        raise HTTPException(
            status_code=status.HTTP_422_UNPROCESSABLE_ENTITY,
            detail="Please provide a valid state for the service jurisdiction.",
        )

    loc_parts = [p for p in [clean_locality, clean_district, clean_state] if p]
    loc_display = ", ".join(loc_parts)

    pending_ctx = load_pending_context(user, conv["id"])

    # Persist the explicit location submission as a user turn
    save_message(
        user=user,
        conversation_id=conv["id"],
        role="user",
        content=f"Service location: {loc_display}",
        metadata={
            "location_submission": True,
            "location_type": "service_jurisdiction",
            "state_name": clean_state,
            "district": clean_district,
            "locality": clean_locality,
            "location_confirmed": True,
            "source": source,
        },
    )

    resumed_chat: Optional[ChatResponse] = None
    if pending_ctx["pending_clarification"] and pending_ctx["original_query"]:
        resumed_chat = _run_graph_and_persist(
            user=user,
            conversation_id=conv["id"],
            current_title=conv["title"],
            query=pending_ctx["original_query"],
            voice_input=False,
            state_hint=clean_state,
            district_hint=clean_district,
            locality_hint=clean_locality,
            hint_source=source,
            save_user_message=False,
        )
    else:
        save_message(
            user=user,
            conversation_id=conv["id"],
            role="assistant",
            content=f"Service jurisdiction set to **{loc_display}**. Ask your government-service question whenever you are ready.",
            metadata={
                "needs_clarification": False,
                "state_name": clean_state,
                "district": clean_district,
                "locality": clean_locality,
                "location_source": source,
                "location_confirmed": True,
                "status": "ok",
            },
        )

    return LocationUpdateResponse(
        conversation_id=conv["id"],
        location_type="service_jurisdiction",
        service_state=clean_state,
        service_district=clean_district,
        service_locality=clean_locality,
        location_source=source,
        location_confirmed=True,
        resumed_chat=resumed_chat,
        message=f"Service jurisdiction confirmed: {loc_display}.",
    )


@router.post("/location", response_model=LocationUpdateResponse, summary="Submit structured location")
async def submit_location(
    request: LocationUpdateRequest,
    current_user: AuthenticatedUser = Depends(get_current_user),
) -> LocationUpdateResponse:
    """Submit structured location from the UI Location Selector and resume pending clarification."""
    logger.info(
        "POST /api/chat/location | user=%s conv=%s type=%s source=%s",
        current_user.id,
        request.conversation_id,
        request.location_type,
        request.source,
    )
    return update_service_location(current_user, request)


@router.post("", response_model=ChatResponse, summary="Start or continue a conversation")
async def chat(
    request: ChatRequest,
    current_user: AuthenticatedUser = Depends(get_current_user),
) -> ChatResponse:
    """
    Accept a natural-language query (may be Wispr Flow transcribed speech)
    from an authenticated user and return a QueueMitra response.
    """

    if request.conversation_id:
        conv = get_conversation(current_user, request.conversation_id)
        if not conv:
            raise HTTPException(
                status_code=status.HTTP_404_NOT_FOUND,
                detail="Conversation not found.",
            )
        conv_id = conv["id"]
        conv_title = conv["title"]
    else:
        conv = create_conversation(
            current_user,
            title=generate_title_from_query(request.query),
        )
        conv_id = conv["id"]
        conv_title = conv["title"]

    logger.info(
        "POST /api/chat | user=%s conv=%s voice=%s query=%r",
        current_user.id,
        conv_id,
        request.voice_input,
        request.query[:80],
    )

    return _run_graph_and_persist(
        user=current_user,
        conversation_id=conv_id,
        current_title=conv_title,
        query=request.query,
        voice_input=request.voice_input,
        state_hint=request.state_hint,
        district_hint=request.district_hint,
        locality_hint=request.locality_hint,
        hint_source="manual_location_selector" if request.state_hint else None,
        preferred_language=request.preferred_language,
        explicit_response_language=request.response_language,
    )


@router.post(
    "/continue",
    response_model=ContinueResponse,
    summary="Continue an existing conversation",
)
async def chat_continue(
    request: ContinueRequest,
    current_user: AuthenticatedUser = Depends(get_current_user),
) -> ContinueResponse:
    """
    Resume an existing conversation owned by the authenticated user
    after answering a clarification question or asking a follow-up.
    """

    conv = get_conversation(current_user, request.conversation_id)
    if not conv:
        raise HTTPException(
            status_code=status.HTTP_404_NOT_FOUND,
            detail="Conversation not found.",
        )

    logger.info(
        "POST /api/chat/continue | user=%s conv=%s voice=%s query=%r",
        current_user.id,
        conv["id"],
        request.voice_input,
        request.query[:80],
    )

    return _run_graph_and_persist(
        user=current_user,
        conversation_id=conv["id"],
        current_title=conv["title"],
        query=request.query,
        voice_input=request.voice_input,
        state_hint=request.state_hint,
        district_hint=request.district_hint,
        locality_hint=request.locality_hint,
        hint_source="manual_location_selector" if request.state_hint else None,
        preferred_language=request.preferred_language,
        explicit_response_language=request.response_language,
    )
