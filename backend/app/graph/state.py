"""
app/graph/state.py — QueueMitraState TypedDict with explicit location tracking.
"""

from typing import Any, Dict, List, Optional, TypedDict


class QueueMitraState(TypedDict, total=False):

    # ---- Input -----------------------------------------------------------
    query: str
    original_user_query: str
    history: List[Dict[str, str]]

    # ---- Language context ------------------------------------------------
    preferred_language: str
    detected_language: str
    response_language: str
    language_confidence: str
    input_script: str
    is_mixed_language: bool

    # ---- Explicit location hints & pending clarification context ----------
    current_location: Optional[str]
    hint_state: Optional[str]
    hint_district: Optional[str]
    hint_locality: Optional[str]
    hint_source: Optional[str]
    pending_clarification: bool
    original_query: Optional[str]
    pending_service: Optional[str]
    pending_intent: Optional[str]
    prior_state: Optional[str]
    prior_district: Optional[str]
    prior_locality: Optional[str]

    # ---- Understanding output -------------------------------------------
    intent: str
    service: str
    is_government_related: bool
    is_national_service: bool

    # ---- Verified service jurisdiction (None when unknown) ---------------
    service_state: Optional[str]
    service_district: Optional[str]
    service_locality: Optional[str]
    location_source: Optional[str]
    location_confirmed: bool
    location_confirmation_required: bool

    # Legacy aliases kept in sync for API/compatibility
    state_name: Optional[str]
    district: Optional[str]
    locality: Optional[str]

    needs_clarification: bool
    clarification: str

    search_queries: List[str]

    # ---- Search / retrieval output --------------------------------------
    sources: List[Dict[str, Any]]
    errors: List[str]

    # ---- Final output ---------------------------------------------------
    answer: str
