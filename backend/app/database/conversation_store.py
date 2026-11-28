"""
app/database/conversation_store.py

Persistent, user-scoped Supabase conversation & message store.
Every database query runs through the authenticated user's Supabase client
so PostgreSQL Row Level Security (RLS) enforces strict multi-user isolation.
"""

import logging
import re
import uuid
from typing import Any, Dict, List, Optional

from app.core.auth import AuthenticatedUser, get_user_supabase_client

logger = logging.getLogger(__name__)

_FILLER_PREFIXES = re.compile(
    r"^(?:i need|i want to apply for|i want|how do i apply for|how to apply for|"
    r"how can i|where can i|where should i apply for|what documents do i need for|"
    r"what documents should i carry for|tell me about|can you help me with|"
    r"please tell me about|mujhe|muze)\s+",
    re.IGNORECASE,
)


def is_valid_uuid(value: str) -> bool:
    try:
        uuid.UUID(str(value))
        return True
    except (ValueError, TypeError, AttributeError):
        return False


def generate_title_from_query(query: str, service: Optional[str] = None) -> str:
    """Create a short, readable conversation title from the first query or service."""
    if service and service.strip():
        cleaned = service.strip()
        return cleaned[:60].title()

    text = " ".join(query.strip().split())
    text = _FILLER_PREFIXES.sub("", text).strip(" ?!.,")
    # Remove leading article
    text = re.sub(r"^(?:an?|the)\s+", "", text, flags=re.IGNORECASE).strip()

    if not text:
        return "New Conversation"

    words = text.split()[:6]
    title = " ".join(words).rstrip("?!.,")
    return (title[:57] + "...") if len(title) > 60 else title.title()


# ---------------------------------------------------------------------------
# Conversations CRUD (RLS-enforced)
# ---------------------------------------------------------------------------

def create_conversation(
    user: AuthenticatedUser,
    title: Optional[str] = None,
) -> Dict[str, Any]:
    db = get_user_supabase_client(user)
    clean_title = (title or "New Conversation").strip() or "New Conversation"
    result = (
        db.table("conversations")
        .insert({"user_id": user.id, "title": clean_title[:120]})
        .execute()
    )
    if not result.data:
        raise RuntimeError("Failed to create conversation in Supabase.")
    return result.data[0]


def list_conversations(user: AuthenticatedUser) -> List[Dict[str, Any]]:
    db = get_user_supabase_client(user)
    result = (
        db.table("conversations")
        .select("id, user_id, title, created_at, updated_at")
        .order("updated_at", desc=True)
        .execute()
    )
    return result.data or []


def get_conversation(
    user: AuthenticatedUser,
    conversation_id: str,
) -> Optional[Dict[str, Any]]:
    if not is_valid_uuid(conversation_id):
        return None
    db = get_user_supabase_client(user)
    result = (
        db.table("conversations")
        .select("id, user_id, title, created_at, updated_at")
        .eq("id", conversation_id)
        .limit(1)
        .execute()
    )
    rows = result.data or []
    return rows[0] if rows else None


def update_conversation_title(
    user: AuthenticatedUser,
    conversation_id: str,
    title: str,
) -> Optional[Dict[str, Any]]:
    if not is_valid_uuid(conversation_id):
        return None
    db = get_user_supabase_client(user)
    clean_title = title.strip()[:120]
    if not clean_title:
        return None
    result = (
        db.table("conversations")
        .update({"title": clean_title})
        .eq("id", conversation_id)
        .execute()
    )
    rows = result.data or []
    return rows[0] if rows else None


def delete_conversation(
    user: AuthenticatedUser,
    conversation_id: str,
) -> bool:
    if not is_valid_uuid(conversation_id):
        return False
    db = get_user_supabase_client(user)
    result = (
        db.table("conversations")
        .delete()
        .eq("id", conversation_id)
        .execute()
    )
    return bool(result.data)


# ---------------------------------------------------------------------------
# Messages CRUD (RLS-enforced)
# ---------------------------------------------------------------------------

def list_messages(
    user: AuthenticatedUser,
    conversation_id: str,
) -> List[Dict[str, Any]]:
    if not is_valid_uuid(conversation_id):
        return []
    db = get_user_supabase_client(user)
    result = (
        db.table("messages")
        .select("id, conversation_id, role, content, sources, metadata, created_at")
        .eq("conversation_id", conversation_id)
        .order("created_at", desc=False)
        .execute()
    )
    return result.data or []


def save_message(
    user: AuthenticatedUser,
    conversation_id: str,
    role: str,
    content: str,
    sources: Optional[List[Dict[str, Any]]] = None,
    metadata: Optional[Dict[str, Any]] = None,
) -> Dict[str, Any]:
    db = get_user_supabase_client(user)
    payload: Dict[str, Any] = {
        "conversation_id": conversation_id,
        "user_id": user.id,
        "role": role,
        "content": content,
        "sources": sources,
        "metadata": metadata,
    }
    result = db.table("messages").insert(payload).execute()
    if not result.data:
        raise RuntimeError("Failed to persist message in Supabase.")
    return result.data[0]


def load_langgraph_history(
    user: AuthenticatedUser,
    conversation_id: str,
    max_turns: int = 12,
) -> List[Dict[str, str]]:
    """
    Load recent conversation turns from Supabase for LangGraph's history state,
    preserving clarification and location context across sessions/logouts.
    """
    rows = list_messages(user, conversation_id)
    history = [
        {"role": row["role"], "content": row["content"]}
        for row in rows
        if row.get("role") in ("user", "assistant") and row.get("content")
    ]
    return history[-max_turns:]


def load_pending_context(
    user: AuthenticatedUser,
    conversation_id: str,
) -> Dict[str, Any]:
    """
    Inspect persisted Supabase messages for this conversation to restore:
    - Whether the conversation is waiting on a location clarification
    - The original user query that needs to be resumed
    - Any previously confirmed state/district/locality for this conversation
    """
    rows = list_messages(user, conversation_id)
    pending_clarification = False
    original_query: Optional[str] = None
    pending_service: Optional[str] = None
    pending_intent: Optional[str] = None
    prior_state: Optional[str] = None
    prior_district: Optional[str] = None
    prior_locality: Optional[str] = None
    last_user_query: Optional[str] = None
    last_response_language: Optional[str] = None
    last_preferred_language: Optional[str] = None

    for row in rows:
        role = row.get("role")
        content = (row.get("content") or "").strip()
        meta = row.get("metadata") or {}

        if meta.get("response_language"):
            last_response_language = meta["response_language"]
        if meta.get("preferred_language"):
            last_preferred_language = meta["preferred_language"]

        if role == "user":
            if not meta.get("location_submission") and not meta.get("is_clarification_reply") and content:
                last_user_query = content
            if meta.get("state_name") and meta.get("location_confirmed"):
                prior_state = meta["state_name"]
                prior_district = meta.get("district") or prior_district
                prior_locality = meta.get("locality") or prior_locality
        elif role == "assistant":
            if meta.get("service"):
                pending_service = meta["service"]
            if meta.get("intent"):
                pending_intent = meta["intent"]
            if meta.get("state_name"):
                prior_state = meta["state_name"]
            if meta.get("district"):
                prior_district = meta["district"]
            if meta.get("locality"):
                prior_locality = meta["locality"]

            if meta.get("needs_clarification"):
                pending_clarification = True
                original_query = meta.get("original_query") or last_user_query
            else:
                pending_clarification = False

    return {
        "pending_clarification": pending_clarification,
        "original_query": original_query,
        "pending_service": pending_service,
        "pending_intent": pending_intent,
        "prior_state": prior_state,
        "prior_district": prior_district,
        "prior_locality": prior_locality,
        "last_response_language": last_response_language,
        "last_preferred_language": last_preferred_language,
    }
