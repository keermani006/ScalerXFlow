"""
app/models/schemas.py — Pydantic request/response models.
"""

from typing import Any, Dict, List, Optional
from pydantic import BaseModel, Field


# ---------------------------------------------------------------------------
# Shared sub-models
# ---------------------------------------------------------------------------

class SourceRef(BaseModel):
    title: str = ""
    url: str = ""
    official_domain: bool = False
    score: float = 0.0


# ---------------------------------------------------------------------------
# Conversations & Messages
# ---------------------------------------------------------------------------

class ConversationCreate(BaseModel):
    title: Optional[str] = Field(
        default=None,
        max_length=120,
        description="Optional initial conversation title.",
    )


class ConversationUpdate(BaseModel):
    title: str = Field(
        ...,
        min_length=1,
        max_length=120,
        description="Updated conversation title.",
    )


class ConversationOut(BaseModel):
    id: str
    user_id: str
    title: str
    created_at: str
    updated_at: str


class MessageOut(BaseModel):
    id: str
    conversation_id: str
    role: str
    content: str
    sources: Optional[List[SourceRef]] = None
    metadata: Optional[Dict[str, Any]] = None
    created_at: str


# ---------------------------------------------------------------------------
# POST /api/chat  — initial query or follow-up
# ---------------------------------------------------------------------------

class ChatRequest(BaseModel):
    """
    Accepts a user query (text originating from Wispr Flow voice-to-text
    or typed input). The caller may optionally supply a conversation_id
    to continue an existing session and location hints.
    """

    query: str = Field(
        ...,
        min_length=1,
        max_length=4000,
        description="Natural-language query from the user (may be Wispr Flow transcribed speech).",
    )
    conversation_id: Optional[str] = Field(
        default=None,
        description="Existing conversation ID. Omit to start a new session.",
    )
    state_hint: Optional[str] = Field(default=None, description="State hint, e.g. 'Tamil Nadu'.")
    district_hint: Optional[str] = Field(default=None, description="District hint.")
    locality_hint: Optional[str] = Field(default=None, description="Village / ward hint.")
    voice_input: bool = Field(
        default=False,
        description="Set to true when the query was produced by Wispr Flow speech-to-text.",
    )
    preferred_language: str = Field(default="en", description="User preferred language code (en, te, hi).")
    response_language: Optional[str] = Field(default=None, description="Optional explicit response language override.")


class ChatResponse(BaseModel):
    conversation_id: str
    answer: str
    needs_clarification: bool = False
    clarification_question: Optional[str] = None
    sources: List[SourceRef] = []
    errors: List[str] = []
    service: Optional[str] = None
    intent: Optional[str] = None
    state_name: Optional[str] = None
    district: Optional[str] = None
    detected_language: str = "en"
    preferred_language: str = "en"
    response_language: str = "en"
    status: str = "ok"  # "ok" | "error" | "clarification_needed" | "out_of_scope"


# ---------------------------------------------------------------------------
# POST /api/chat/continue  — resume after clarification
# ---------------------------------------------------------------------------

class ContinueRequest(BaseModel):
    """
    Continue an existing conversation after the user answers a clarification
    question. The pending context is kept in Supabase.
    """

    conversation_id: str = Field(..., description="The conversation_id returned by /api/chat.")
    query: str = Field(
        ...,
        min_length=1,
        max_length=4000,
        description="The user's clarification answer or follow-up message.",
    )
    state_hint: Optional[str] = Field(default=None)
    district_hint: Optional[str] = Field(default=None)
    locality_hint: Optional[str] = Field(default=None)
    voice_input: bool = Field(default=False)
    preferred_language: str = Field(default="en")
    response_language: Optional[str] = Field(default=None)


ContinueResponse = ChatResponse


class LocationUpdateRequest(BaseModel):
    """
    Structured location submission from the Location Selector or GPS.
    Updates the authoritative conversation location state and resumes any
    pending clarification query.
    """

    conversation_id: str = Field(..., description="Existing conversation UUID.")
    location_type: str = Field(
        default="service_jurisdiction",
        description="'service_jurisdiction' or 'current_location'.",
    )
    state: Optional[str] = Field(default=None, max_length=120)
    district: Optional[str] = Field(default=None, max_length=120)
    locality: Optional[str] = Field(default=None, max_length=120)
    current_location_label: Optional[str] = Field(default=None, max_length=200)
    source: str = Field(
        default="manual_location_selector",
        description="'manual_location_selector' or 'gps_user_confirmed'.",
    )


class LocationUpdateResponse(BaseModel):
    conversation_id: str
    location_type: str
    service_state: Optional[str] = None
    service_district: Optional[str] = None
    service_locality: Optional[str] = None
    location_source: str
    location_confirmed: bool
    resumed_chat: Optional[ChatResponse] = None
    message: str


# ---------------------------------------------------------------------------
# GET /api/health
# ---------------------------------------------------------------------------

class HealthResponse(BaseModel):
    status: str = "ok"
    groq: str = "unknown"
    tavily: str = "unknown"
    supabase: str = "unknown"
    version: str = "1.0.0"
