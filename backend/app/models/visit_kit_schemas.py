"""
app/models/visit_kit_schemas.py — Pydantic models for My Visit Kit.
"""

from typing import Any, Dict, List, Literal, Optional
from pydantic import BaseModel, Field

from app.models.schemas import SourceRef


class VisitKitGenerateRequest(BaseModel):
    conversation_id: str = Field(..., description="Source conversation UUID.")
    current_location_label: Optional[str] = Field(
        default=None,
        max_length=160,
        description="Optional current city/district for nearby-office discovery (never overrides service jurisdiction).",
    )
    language: Optional[str] = Field(
        default=None,
        description="Optional target language code (en, te, hi). Defaults to conversation language.",
    )


class VisitKitLanguageRequest(BaseModel):
    language: str = Field(..., description="Target language code (en, te, hi).")


class VisitKitChecklistToggleRequest(BaseModel):
    is_completed: bool


class VisitKitServiceInfo(BaseModel):
    name: str
    state: Optional[str] = None
    district: Optional[str] = None
    locality: Optional[str] = None
    delivery_mode: Literal["in_person", "online_and_in_person", "online_only", "unknown"] = "unknown"


class VisitKitDestination(BaseModel):
    office_name: str = ""
    office_type: str = ""
    department: str = ""
    state: Optional[str] = None
    district: Optional[str] = None
    locality: Optional[str] = None
    address: Optional[str] = None
    latitude: Optional[float] = None
    longitude: Optional[float] = None
    contact: Optional[str] = None
    office_hours: Optional[str] = None
    verification_status: Literal["verified", "category_only", "unknown"] = "unknown"
    confirmation_note: Optional[str] = None


class VisitKitChecklistItemOut(BaseModel):
    id: str
    visit_kit_id: str
    item_type: Literal["document", "pre_visit"]
    item_name: str
    is_completed: bool = False
    verification_status: Literal["verified", "conditional", "needs_confirmation"] = "needs_confirmation"
    metadata: Dict[str, Any] = Field(default_factory=dict)
    sort_order: int = 0


class VisitKitOut(BaseModel):
    id: str
    conversation_id: Optional[str] = None
    title: str
    service_name: str
    service: VisitKitServiceInfo
    destination: VisitKitDestination
    summary: Optional[str] = None
    language: str = "en"
    application_steps: List[str] = Field(default_factory=list)
    uncertainties: List[str] = Field(default_factory=list)
    sources: List[SourceRef] = Field(default_factory=list)
    checklist_items: List[VisitKitChecklistItemOut] = Field(default_factory=list)
    created_at: str
    updated_at: str


class VisitKitSummaryOut(BaseModel):
    id: str
    conversation_id: Optional[str] = None
    title: str
    service_name: str
    state: Optional[str] = None
    district: Optional[str] = None
    created_at: str
    updated_at: str

