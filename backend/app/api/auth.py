"""
app/api/auth.py — Authentication helper endpoints (backend-mediated Demo Login & session info).
"""

import logging
from typing import Optional

from fastapi import APIRouter, Depends, HTTPException, Request, status
from pydantic import BaseModel

from app.core.auth import AuthenticatedUser, get_current_user
from app.core.config import get_settings
from app.services.demo_service import check_rate_limit, reset_demo_workspace, sign_in_demo_user

logger = logging.getLogger(__name__)
router = APIRouter(prefix="/api/auth", tags=["auth"])


class DemoUserInfo(BaseModel):
    id: str
    email: Optional[str] = None


class DemoLoginResponse(BaseModel):
    access_token: str
    refresh_token: str
    expires_in: int = 3600
    token_type: str = "bearer"
    is_demo: bool = True
    user: DemoUserInfo


class AuthMeResponse(BaseModel):
    id: str
    email: Optional[str] = None
    is_demo: bool = False
    is_anonymous: bool = False


class DemoResetResponse(BaseModel):
    status: str = "ok"
    seeded_conversations: int


@router.post("/demo-login", response_model=DemoLoginResponse)
async def demo_login(request: Request) -> DemoLoginResponse:
    """Establish a legitimate Supabase session for the shared hackathon demo account."""
    client_ip = request.client.host if request.client else "unknown"
    data = sign_in_demo_user(client_ip=client_ip)
    return DemoLoginResponse(**data)


@router.get("/me", response_model=AuthMeResponse)
async def auth_me(
    current_user: AuthenticatedUser = Depends(get_current_user),
) -> AuthMeResponse:
    """Return the authenticated user's identity and whether this is a Demo Mode session."""
    return AuthMeResponse(
        id=current_user.id,
        email=current_user.email,
        is_demo=current_user.is_demo,
        is_anonymous=current_user.is_anonymous,
    )


@router.post("/demo-reset", response_model=DemoResetResponse)
async def demo_reset(
    current_user: AuthenticatedUser = Depends(get_current_user),
) -> DemoResetResponse:
    """Reset the demo workspace to its clean initial sample conversations."""
    if not current_user.is_demo:
        raise HTTPException(
            status_code=status.HTTP_403_FORBIDDEN,
            detail="Demo reset is only available in Demo Mode.",
        )
    settings = get_settings()
    check_rate_limit(f"demo_reset:{current_user.id}", min(settings.demo_rate_limit_per_minute, 6))
    seeded = reset_demo_workspace(current_user)
    return DemoResetResponse(status="ok", seeded_conversations=seeded)

