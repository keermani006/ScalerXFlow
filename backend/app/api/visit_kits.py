"""
app/api/visit_kits.py — Authenticated endpoints for My Visit Kit.
"""

import logging
from typing import List

from fastapi import APIRouter, Depends, HTTPException, Response, status

from app.core.auth import AuthenticatedUser, get_current_user
from app.database.conversation_store import get_conversation, list_messages
from app.database.visit_kit_store import (
    create_visit_kit,
    delete_visit_kit,
    get_visit_kit,
    list_visit_kits,
    toggle_checklist_item,
    update_visit_kit_localized_content,
)
from app.models.visit_kit_schemas import (
    VisitKitChecklistItemOut,
    VisitKitChecklistToggleRequest,
    VisitKitGenerateRequest,
    VisitKitLanguageRequest,
    VisitKitOut,
    VisitKitSummaryOut,
)
from app.services.demo_service import check_rate_limit
from app.services.visit_kit_generator import (
    InsufficientConversationError,
    generate_visit_kit_payload,
    translate_visit_kit_payload,
)

logger = logging.getLogger(__name__)
router = APIRouter(prefix="/api/visit-kits", tags=["visit-kits"])


@router.post("/generate", response_model=VisitKitOut, status_code=status.HTTP_201_CREATED)
async def generate_visit_kit(
    payload: VisitKitGenerateRequest,
    current_user: AuthenticatedUser = Depends(get_current_user),
) -> VisitKitOut:
    """Generate and persist a personalised Visit Kit from an owned conversation."""
    if current_user.is_demo:
        check_rate_limit(f"demo_visit_kit:{current_user.id}", 12)

    conv = get_conversation(current_user, payload.conversation_id)
    if not conv:
        raise HTTPException(
            status_code=status.HTTP_404_NOT_FOUND,
            detail="Conversation not found.",
        )

    messages = list_messages(current_user, payload.conversation_id)
    try:
        kit_data = generate_visit_kit_payload(
            messages,
            current_location_label=payload.current_location_label,
            language=payload.language,
        )
    except InsufficientConversationError as exc:
        raise HTTPException(
            status_code=status.HTTP_422_UNPROCESSABLE_ENTITY,
            detail=str(exc),
        ) from exc
    except Exception as exc:
        logger.error("visit_kit_generate_failed | conv=%s error=%s", payload.conversation_id, exc)
        raise HTTPException(
            status_code=status.HTTP_500_INTERNAL_SERVER_ERROR,
            detail=f"Failed to generate Visit Kit: {exc}",
        ) from exc

    saved = create_visit_kit(
        user=current_user,
        conversation_id=payload.conversation_id,
        **kit_data,
    )
    logger.info(
        "POST /api/visit-kits/generate | user=%s kit=%s conv=%s",
        current_user.id,
        saved["id"],
        payload.conversation_id,
    )
    return VisitKitOut(**saved)


@router.get("", response_model=List[VisitKitSummaryOut])
async def get_user_visit_kits(
    current_user: AuthenticatedUser = Depends(get_current_user),
) -> List[VisitKitSummaryOut]:
    """List saved Visit Kits belonging to the authenticated user."""
    rows = list_visit_kits(current_user)
    return [VisitKitSummaryOut(**r) for r in rows]


@router.get("/{visit_kit_id}", response_model=VisitKitOut)
async def get_visit_kit_detail(
    visit_kit_id: str,
    current_user: AuthenticatedUser = Depends(get_current_user),
) -> VisitKitOut:
    """Retrieve a saved Visit Kit and its checklist items."""
    kit = get_visit_kit(current_user, visit_kit_id)
    if not kit:
        raise HTTPException(
            status_code=status.HTTP_404_NOT_FOUND,
            detail="Visit Kit not found.",
        )
    return VisitKitOut(**kit)


@router.patch(
    "/{visit_kit_id}/checklist/{item_id}",
    response_model=VisitKitChecklistItemOut,
)
async def update_checklist_item(
    visit_kit_id: str,
    item_id: str,
    payload: VisitKitChecklistToggleRequest,
    current_user: AuthenticatedUser = Depends(get_current_user),
) -> VisitKitChecklistItemOut:
    """Toggle completion status of a document or pre-visit checklist item."""
    updated = toggle_checklist_item(
        current_user,
        visit_kit_id=visit_kit_id,
        item_id=item_id,
        is_completed=payload.is_completed,
    )
    if not updated:
        raise HTTPException(
            status_code=status.HTTP_404_NOT_FOUND,
            detail="Checklist item not found.",
        )
    return VisitKitChecklistItemOut(**updated)


@router.post("/{visit_kit_id}/language", response_model=VisitKitOut)
async def switch_visit_kit_language(
    visit_kit_id: str,
    payload: VisitKitLanguageRequest,
    current_user: AuthenticatedUser = Depends(get_current_user),
) -> VisitKitOut:
    """View/update an existing Visit Kit in another language without losing checklist progress."""
    existing = get_visit_kit(current_user, visit_kit_id)
    if not existing:
        raise HTTPException(
            status_code=status.HTTP_404_NOT_FOUND,
            detail="Visit Kit not found.",
        )

    translated = translate_visit_kit_payload(existing, payload.language)
    updated = update_visit_kit_localized_content(
        current_user,
        visit_kit_id=visit_kit_id,
        **translated,
    )
    if not updated:
        raise HTTPException(
            status_code=status.HTTP_404_NOT_FOUND,
            detail="Visit Kit not found.",
        )
    return VisitKitOut(**updated)


@router.delete("/{visit_kit_id}", status_code=status.HTTP_204_NO_CONTENT)
async def remove_visit_kit(
    visit_kit_id: str,
    current_user: AuthenticatedUser = Depends(get_current_user),
) -> Response:
    """Delete a saved Visit Kit owned by the authenticated user."""
    deleted = delete_visit_kit(current_user, visit_kit_id)
    if not deleted:
        raise HTTPException(
            status_code=status.HTTP_404_NOT_FOUND,
            detail="Visit Kit not found.",
        )
    return Response(status_code=status.HTTP_204_NO_CONTENT)

