"""
app/api/location.py — Optional GPS reverse-geocoding & manual Indian location search.

Uses OpenStreetMap Nominatim with no API key required.
Privacy: Does not store coordinates or expose them in conversation history.
"""

import logging
from typing import List, Optional

import requests
from fastapi import APIRouter, Depends, HTTPException, Query, status
from pydantic import BaseModel

from app.core.auth import AuthenticatedUser, get_current_user

logger = logging.getLogger(__name__)
router = APIRouter(prefix="/api/location", tags=["location"])

_NOMINATIM_HEADERS = {
    "User-Agent": "QueueMitra/1.0 (https://github.com/queuemitra; civic-assistant)",
    "Accept-Language": "en-IN,en;q=0.9",
}


class LocationMatch(BaseModel):
    label: str
    locality: Optional[str] = None
    city: Optional[str] = None
    district: Optional[str] = None
    state: Optional[str] = None
    postcode: Optional[str] = None


def _parse_nominatim_address(item: dict) -> LocationMatch:
    addr = item.get("address") or {}
    locality = (
        addr.get("village")
        or addr.get("suburb")
        or addr.get("neighbourhood")
        or addr.get("hamlet")
        or addr.get("town")
    )
    city = addr.get("city") or addr.get("town") or addr.get("municipality")
    district = (
        addr.get("state_district")
        or addr.get("county")
        or addr.get("district")
        or city
    )
    if district:
        district = district.replace(" District", "").strip()
    state = addr.get("state")
    postcode = addr.get("postcode")

    parts = [p for p in [locality or city, district, state] if p]
    deduped: List[str] = []
    for p in parts:
        if p not in deduped:
            deduped.append(p)

    label = ", ".join(deduped) or item.get("display_name", "Unknown location")
    return LocationMatch(
        label=label,
        locality=locality,
        city=city,
        district=district,
        state=state,
        postcode=postcode,
    )


@router.get("/reverse", response_model=LocationMatch)
async def reverse_geocode(
    lat: float = Query(..., ge=-90, le=90),
    lon: float = Query(..., ge=-180, le=180),
    _current_user: AuthenticatedUser = Depends(get_current_user),
) -> LocationMatch:
    """Reverse-geocode GPS coordinates into locality, city, district, and state."""
    try:
        resp = requests.get(
            "https://nominatim.openstreetmap.org/reverse",
            params={
                "format": "jsonv2",
                "lat": lat,
                "lon": lon,
                "addressdetails": 1,
                "zoom": 14,
            },
            headers=_NOMINATIM_HEADERS,
            timeout=8,
        )
        resp.raise_for_status()
        data = resp.json()
        return _parse_nominatim_address(data)
    except Exception as exc:
        logger.warning("reverse_geocode_failed | error=%s", type(exc).__name__)
        raise HTTPException(
            status_code=status.HTTP_502_BAD_GATEWAY,
            detail="Could not resolve coordinates to a place name. Please search manually.",
        ) from exc


@router.get("/search", response_model=List[LocationMatch])
async def search_locations(
    q: str = Query(..., min_length=2, max_length=120),
    _current_user: AuthenticatedUser = Depends(get_current_user),
) -> List[LocationMatch]:
    """Search Indian villages, towns, cities, districts, states, or PIN codes."""
    try:
        resp = requests.get(
            "https://nominatim.openstreetmap.org/search",
            params={
                "format": "jsonv2",
                "q": q.strip(),
                "countrycodes": "in",
                "addressdetails": 1,
                "limit": 5,
            },
            headers=_NOMINATIM_HEADERS,
            timeout=8,
        )
        resp.raise_for_status()
        items = resp.json()
        if not isinstance(items, list):
            return []
        return [_parse_nominatim_address(item) for item in items]
    except Exception as exc:
        logger.warning("location_search_failed | error=%s", type(exc).__name__)
        raise HTTPException(
            status_code=status.HTTP_502_BAD_GATEWAY,
            detail="Location search is temporarily unavailable. You can enter your state and district in chat.",
        ) from exc

