"""
app/api/conversations.py — Authenticated CRUD endpoints for conversations and messages.
"""

import logging
from typing import List

from fastapi import APIRouter, Depends, HTTPException, Response, status

from app.core.auth import AuthenticatedUser, get_current_user
from app.database.conversation_store import (
    create_conversation,
    delete_conversation,
    get_conversation,
    list_conversations,
    list_messages,
    update_conversation_title,
)
from app.models.schemas import (
    ConversationCreate,
    ConversationOut,
    ConversationUpdate,
    MessageOut,
)

logger = logging.getLogger(__name__)
router = APIRouter(prefix="/api/conversations", tags=["conversations"])


@router.post("", response_model=ConversationOut, status_code=status.HTTP_201_CREATED)
async def create_new_conversation(
    payload: ConversationCreate | None = None,
    current_user: AuthenticatedUser = Depends(get_current_user),
) -> ConversationOut:
    """Create a new conversation owned by the authenticated user."""
    title = payload.title if payload else None
    row = create_conversation(current_user, title=title)
    logger.info("POST /api/conversations | user=%s conv=%s", current_user.id, row["id"])
    return ConversationOut(**row)


@router.get("", response_model=List[ConversationOut])
async def get_user_conversations(
    current_user: AuthenticatedUser = Depends(get_current_user),
) -> List[ConversationOut]:
    """List all conversations belonging to the authenticated user."""
    rows = list_conversations(current_user)
    return [ConversationOut(**r) for r in rows]


@router.get("/{conversation_id}", response_model=ConversationOut)
async def get_conversation_detail(
    conversation_id: str,
    current_user: AuthenticatedUser = Depends(get_current_user),
) -> ConversationOut:
    """Retrieve details for a single conversation owned by the authenticated user."""
    row = get_conversation(current_user, conversation_id)
    if not row:
        raise HTTPException(
            status_code=status.HTTP_404_NOT_FOUND,
            detail="Conversation not found.",
        )
    return ConversationOut(**row)


@router.patch("/{conversation_id}", response_model=ConversationOut)
async def rename_conversation(
    conversation_id: str,
    payload: ConversationUpdate,
    current_user: AuthenticatedUser = Depends(get_current_user),
) -> ConversationOut:
    """Update the title of a conversation owned by the authenticated user."""
    row = update_conversation_title(current_user, conversation_id, payload.title)
    if not row:
        raise HTTPException(
            status_code=status.HTTP_404_NOT_FOUND,
            detail="Conversation not found.",
        )
    return ConversationOut(**row)


@router.delete("/{conversation_id}", status_code=status.HTTP_204_NO_CONTENT)
async def remove_conversation(
    conversation_id: str,
    current_user: AuthenticatedUser = Depends(get_current_user),
) -> Response:
    """Delete a conversation owned by the authenticated user."""
    if current_user.is_demo:
        existing = get_conversation(current_user, conversation_id)
        if existing and str(existing.get("title", "")).startswith("[Example]"):
            raise HTTPException(
                status_code=status.HTTP_403_FORBIDDEN,
                detail="Sample demo conversations cannot be deleted in Demo Mode. Use 'Reset demo' to restore the workspace.",
            )
    deleted = delete_conversation(current_user, conversation_id)
    if not deleted:
        raise HTTPException(
            status_code=status.HTTP_404_NOT_FOUND,
            detail="Conversation not found.",
        )
    logger.info("DELETE /api/conversations/%s | user=%s", conversation_id, current_user.id)
    return Response(status_code=status.HTTP_204_NO_CONTENT)


@router.get("/{conversation_id}/messages", response_model=List[MessageOut])
async def get_conversation_messages(
    conversation_id: str,
    current_user: AuthenticatedUser = Depends(get_current_user),
) -> List[MessageOut]:
    """Retrieve all messages in a conversation owned by the authenticated user."""
    conv = get_conversation(current_user, conversation_id)
    if not conv:
        raise HTTPException(
            status_code=status.HTTP_404_NOT_FOUND,
            detail="Conversation not found.",
        )
    rows = list_messages(current_user, conversation_id)
    return [MessageOut(**r) for r in rows]

