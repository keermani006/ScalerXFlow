"""
app/database/visit_kit_store.py

User-scoped, RLS-enforced Supabase persistence for My Visit Kit and its checklists.
"""

from typing import Any, Dict, List, Optional

from app.core.auth import AuthenticatedUser, get_user_supabase_client
from app.database.conversation_store import is_valid_uuid


def create_visit_kit(
    user: AuthenticatedUser,
    conversation_id: Optional[str],
    title: str,
    service_name: str,
    service_data: Dict[str, Any],
    destination_data: Dict[str, Any],
    preparation_data: Dict[str, Any],
    uncertainties: List[str],
    sources: List[Dict[str, Any]],
    checklist_items: List[Dict[str, Any]],
) -> Dict[str, Any]:
    db = get_user_supabase_client(user)

    kit_payload = {
        "user_id": user.id,
        "conversation_id": conversation_id,
        "title": title[:120],
        "service_name": service_name[:120],
        "service_data": service_data,
        "destination_data": destination_data,
        "preparation_data": preparation_data,
        "uncertainties": uncertainties,
        "sources": sources,
    }
    kit_res = db.table("visit_kits").insert(kit_payload).execute()
    if not kit_res.data:
        raise RuntimeError("Failed to save Visit Kit in Supabase.")
    kit_row = kit_res.data[0]
    kit_id = kit_row["id"]

    saved_items: List[Dict[str, Any]] = []
    if checklist_items:
        rows_to_insert = [
            {
                "visit_kit_id": kit_id,
                "user_id": user.id,
                "item_type": item["item_type"],
                "item_name": item["item_name"][:240],
                "is_completed": bool(item.get("is_completed", False)),
                "verification_status": item.get("verification_status", "needs_confirmation"),
                "metadata": item.get("metadata", {}),
                "sort_order": idx,
            }
            for idx, item in enumerate(checklist_items)
        ]
        items_res = db.table("visit_kit_checklist").insert(rows_to_insert).execute()
        saved_items = items_res.data or []

    return _format_visit_kit(kit_row, saved_items)


def list_visit_kits(user: AuthenticatedUser) -> List[Dict[str, Any]]:
    db = get_user_supabase_client(user)
    res = (
        db.table("visit_kits")
        .select("id, conversation_id, title, service_name, service_data, created_at, updated_at")
        .order("updated_at", desc=True)
        .execute()
    )
    rows = res.data or []
    return [
        {
            "id": r["id"],
            "conversation_id": r.get("conversation_id"),
            "title": r["title"],
            "service_name": r["service_name"],
            "state": (r.get("service_data") or {}).get("state"),
            "district": (r.get("service_data") or {}).get("district"),
            "created_at": r["created_at"],
            "updated_at": r["updated_at"],
        }
        for r in rows
    ]


def get_visit_kit(user: AuthenticatedUser, visit_kit_id: str) -> Optional[Dict[str, Any]]:
    if not is_valid_uuid(visit_kit_id):
        return None
    db = get_user_supabase_client(user)
    kit_res = (
        db.table("visit_kits")
        .select("*")
        .eq("id", visit_kit_id)
        .limit(1)
        .execute()
    )
    if not kit_res.data:
        return None
    kit_row = kit_res.data[0]

    items_res = (
        db.table("visit_kit_checklist")
        .select("*")
        .eq("visit_kit_id", visit_kit_id)
        .order("sort_order", desc=False)
        .execute()
    )
    return _format_visit_kit(kit_row, items_res.data or [])


def toggle_checklist_item(
    user: AuthenticatedUser,
    visit_kit_id: str,
    item_id: str,
    is_completed: bool,
) -> Optional[Dict[str, Any]]:
    if not is_valid_uuid(visit_kit_id) or not is_valid_uuid(item_id):
        return None
    db = get_user_supabase_client(user)
    res = (
        db.table("visit_kit_checklist")
        .update({"is_completed": is_completed})
        .eq("id", item_id)
        .eq("visit_kit_id", visit_kit_id)
        .execute()
    )
    rows = res.data or []
    return rows[0] if rows else None


def delete_visit_kit(user: AuthenticatedUser, visit_kit_id: str) -> bool:
    if not is_valid_uuid(visit_kit_id):
        return False
    db = get_user_supabase_client(user)
    res = (
        db.table("visit_kits")
        .delete()
        .eq("id", visit_kit_id)
        .execute()
    )
    return bool(res.data)


def update_visit_kit_localized_content(
    user: AuthenticatedUser,
    visit_kit_id: str,
    title: str,
    destination_data: Dict[str, Any],
    preparation_data: Dict[str, Any],
    uncertainties: List[str],
    updated_items: List[Dict[str, Any]],
) -> Optional[Dict[str, Any]]:
    """
    Update Visit Kit text and checklist item labels/explanations in a new language
    while preserving every checklist item ID and is_completed state.
    """
    if not is_valid_uuid(visit_kit_id):
        return None
    db = get_user_supabase_client(user)
    kit_res = (
        db.table("visit_kits")
        .update(
            {
                "title": title[:120],
                "destination_data": destination_data,
                "preparation_data": preparation_data,
                "uncertainties": uncertainties,
            }
        )
        .eq("id", visit_kit_id)
        .execute()
    )
    if not kit_res.data:
        return None

    for item in updated_items:
        item_id = item.get("id")
        if not item_id:
            continue
        db.table("visit_kit_checklist").update(
            {
                "item_name": item["item_name"][:240],
                "metadata": item.get("metadata", {}),
            }
        ).eq("id", item_id).eq("visit_kit_id", visit_kit_id).execute()

    return get_visit_kit(user, visit_kit_id)


def _format_visit_kit(kit_row: Dict[str, Any], items: List[Dict[str, Any]]) -> Dict[str, Any]:
    service_data = kit_row.get("service_data") or {}
    destination_data = kit_row.get("destination_data") or {}
    prep_data = kit_row.get("preparation_data") or {}

    return {
        "id": kit_row["id"],
        "conversation_id": kit_row.get("conversation_id"),
        "title": kit_row["title"],
        "service_name": kit_row["service_name"],
        "service": {
            "name": service_data.get("name") or kit_row["service_name"],
            "state": service_data.get("state"),
            "district": service_data.get("district"),
            "locality": service_data.get("locality"),
            "delivery_mode": service_data.get("delivery_mode", "unknown"),
        },
        "destination": {
            "office_name": destination_data.get("office_name", ""),
            "office_type": destination_data.get("office_type", ""),
            "department": destination_data.get("department", ""),
            "state": destination_data.get("state") or service_data.get("state"),
            "district": destination_data.get("district") or service_data.get("district"),
            "locality": destination_data.get("locality") or service_data.get("locality"),
            "address": destination_data.get("address"),
            "latitude": destination_data.get("latitude"),
            "longitude": destination_data.get("longitude"),
            "contact": destination_data.get("contact"),
            "office_hours": destination_data.get("office_hours"),
            "verification_status": destination_data.get("verification_status", "unknown"),
            "confirmation_note": destination_data.get("confirmation_note"),
        },
        "summary": prep_data.get("summary"),
        "language": prep_data.get("language", "en"),
        "application_steps": prep_data.get("application_steps", []),
        "uncertainties": kit_row.get("uncertainties") or [],
        "sources": kit_row.get("sources") or [],
        "checklist_items": items,
        "created_at": kit_row["created_at"],
        "updated_at": kit_row["updated_at"],
    }

