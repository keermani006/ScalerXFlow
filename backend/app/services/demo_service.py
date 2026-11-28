"""
app/services/demo_service.py — Server-side Demo Login, rate limiting, and RLS-scoped seeding.

Security guarantees:
- Demo credentials remain strictly on the backend and are never exposed in
  API responses, frontend bundles, or logs.
- All database reads/writes use the authenticated demo user's RLS-scoped
  Supabase client (get_user_supabase_client); RLS is never bypassed.
"""

import logging
import time
from collections import defaultdict, deque
from typing import Any, Deque, Dict, List

from fastapi import HTTPException, status

from app.core.auth import AuthenticatedUser, _create_anon_client
from app.core.config import get_settings
from app.database.conversation_store import (
    create_conversation,
    delete_conversation,
    list_conversations,
    save_message,
)
from app.database.visit_kit_store import delete_visit_kit, list_visit_kits

logger = logging.getLogger(__name__)

DEMO_SAMPLE_PREFIX = "[Example]"

# In-memory sliding-window rate limiter (per key, 60s window)
_RATE_BUCKETS: Dict[str, Deque[float]] = defaultdict(deque)


def check_rate_limit(bucket_key: str, max_per_minute: int) -> None:
    """Raise HTTP 429 if bucket_key exceeds max_per_minute in the last 60 seconds."""
    if max_per_minute <= 0:
        return
    now = time.monotonic()
    cutoff = now - 60.0
    q = _RATE_BUCKETS[bucket_key]
    while q and q[0] < cutoff:
        q.popleft()
    if len(q) >= max_per_minute:
        raise HTTPException(
            status_code=status.HTTP_429_TOO_MANY_REQUESTS,
            detail="Too many demo requests. Please wait a moment and try again.",
        )
    q.append(now)


_SAMPLE_CONVERSATIONS: List[Dict[str, Any]] = [
    {
        "title": "[Example] Income Certificate",
        "user_query": "How do I apply for an Income Certificate in Anantapur, Andhra Pradesh?",
        "assistant_content": (
            "> **Example Demonstration Guide** — Sample conversation for hackathon evaluation, "
            "not an official submission.\n\n"
            "To obtain an **Income Certificate** in **Anantapur, Andhra Pradesh**, you can apply "
            "through your nearest **MeeSeva / Grama Sachivalayam** centre or the AP MeeSeva portal.\n\n"
            "### Required Documents\n"
            "- **Aadhaar Card** (identity verification)\n"
            "- **Ration Card / Address Proof** (local residence verification)\n"
            "- **Salary Slip / Self-Declaration of Family Income** (for income assessment)\n"
            "- **Passport-size Photograph**\n\n"
            "### Steps\n"
            "1. Visit a **MeeSeva** or **Grama / Ward Sachivalayam** centre in Anantapur.\n"
            "2. Submit the Income Certificate application form with supporting documents.\n"
            "3. Collect the acknowledgement receipt to track verification by the **Tahsildar / MRO**.\n"
            "4. Download or collect the digitally signed certificate once approved.\n\n"
            "Always confirm exact fees and processing timelines on the official portal."
        ),
        "service": "Income Certificate",
        "state_name": "Andhra Pradesh",
        "district": "Anantapur",
        "sources": [
            {
                "title": "AP MeeSeva Portal",
                "url": "https://ap.meeseva.gov.in",
                "official_domain": True,
                "score": 0.92,
            }
        ],
    },
    {
        "title": "[Example] Old-Age Pension",
        "user_query": "What is the process for Old-Age Pension in Pune, Maharashtra?",
        "assistant_content": (
            "> **Example Demonstration Guide** — Sample conversation for hackathon evaluation, "
            "not an official submission.\n\n"
            "In **Pune, Maharashtra**, senior citizens can apply for state/central **Old-Age Pension** "
            "schemes (such as Sanjay Gandhi Niradhar / Indira Gandhi National Old Age Pension) via "
            "**Aaple Sarkar** or the local **Setu / Tehsil office**.\n\n"
            "### Required Documents\n"
            "- **Age Proof** (Aadhaar Card, Birth Certificate, or School Leaving Certificate)\n"
            "- **Income Certificate** (confirming eligibility threshold)\n"
            "- **Domicile / Residence Proof** in Maharashtra\n"
            "- **Bank Passbook** (for Direct Benefit Transfer)\n\n"
            "### Steps\n"
            "1. Check eligibility and register on the **Aaple Sarkar** portal or visit a Setu Kendra.\n"
            "2. Upload or submit age, income, residence, and bank details.\n"
            "3. Track application verification through the District Social Welfare / Tehsil office."
        ),
        "service": "Old-Age Pension",
        "state_name": "Maharashtra",
        "district": "Pune",
        "sources": [
            {
                "title": "Aaple Sarkar — Maharashtra",
                "url": "https://aaplesarkar.mahaonline.gov.in",
                "official_domain": True,
                "score": 0.90,
            }
        ],
    },
    {
        "title": "[Example] Ration Card",
        "user_query": "How do I apply for a new Ration Card in Lucknow, Uttar Pradesh?",
        "assistant_content": (
            "> **Example Demonstration Guide** — Sample conversation for hackathon evaluation, "
            "not an official submission.\n\n"
            "For a **Ration Card** in **Lucknow, Uttar Pradesh**, applications are handled through "
            "the **UP Food & Civil Supplies (FCS)** portal or an authorised **Jan Seva Kendra (CSC)**.\n\n"
            "### Required Documents\n"
            "- **Aadhaar Cards** of all family members\n"
            "- **Address Proof** (electricity bill, voter ID, or rent agreement)\n"
            "- **Head of Family Passport-size Photograph**\n"
            "- **Bank Account Details** & **Income Certificate**\n\n"
            "### Steps\n"
            "1. Visit a **Jan Seva Kendra** in Lucknow or apply via the UP FCS portal.\n"
            "2. Enter household member details and upload KYC documents.\n"
            "3. Retain the application slip for Food & Civil Supplies verification."
        ),
        "service": "Ration Card",
        "state_name": "Uttar Pradesh",
        "district": "Lucknow",
        "sources": [
            {
                "title": "UP Food and Civil Supplies Portal",
                "url": "https://fcs.up.gov.in",
                "official_domain": True,
                "score": 0.91,
            }
        ],
    },
]


def ensure_demo_seed_data(demo_user: AuthenticatedUser, force: bool = False) -> int:
    """Seed sample example conversations for the demo user if empty (or forced)."""
    settings = get_settings()
    if not settings.demo_seed_enabled:
        return 0

    if not force:
        existing = list_conversations(demo_user)
        if existing:
            return 0

    seeded_count = 0
    for sample in _SAMPLE_CONVERSATIONS:
        conv = create_conversation(demo_user, title=sample["title"])
        conv_id = conv["id"]
        save_message(
            user=demo_user,
            conversation_id=conv_id,
            role="user",
            content=sample["user_query"],
            metadata={
                "original_text": sample["user_query"],
                "detected_language": "en",
                "preferred_language": "en",
                "is_demo_sample": True,
            },
        )
        save_message(
            user=demo_user,
            conversation_id=conv_id,
            role="assistant",
            content=sample["assistant_content"],
            sources=sample["sources"],
            metadata={
                "status": "ok",
                "service": sample["service"],
                "intent": "procedure_and_documents",
                "state_name": sample["state_name"],
                "district": sample["district"],
                "response_language": "en",
                "needs_clarification": False,
                "is_demo_sample": True,
            },
        )
        seeded_count += 1

    logger.info("demo_seed_complete | user=%s seeded=%d", demo_user.id, seeded_count)
    return seeded_count


def reset_demo_workspace(demo_user: AuthenticatedUser) -> int:
    """Delete all conversations and Visit Kits owned by the demo user and re-seed examples."""
    if not demo_user.is_demo:
        raise HTTPException(
            status_code=status.HTTP_403_FORBIDDEN,
            detail="Demo reset is restricted to the demonstration account.",
        )

    for kit in list_visit_kits(demo_user):
        delete_visit_kit(demo_user, kit["id"])

    for conv in list_conversations(demo_user):
        delete_conversation(demo_user, conv["id"])

    return ensure_demo_seed_data(demo_user, force=True)


def sign_in_demo_user(client_ip: str = "unknown") -> Dict[str, Any]:
    """
    Authenticate the dedicated demo user via Supabase Auth on the backend
    and return a legitimate Supabase session (never exposing the password).
    """
    settings = get_settings()
    if not settings.demo_mode_enabled:
        raise HTTPException(
            status_code=status.HTTP_403_FORBIDDEN,
            detail="Demo mode is currently disabled.",
        )

    if not settings.demo_user_email or not settings.demo_user_password:
        raise HTTPException(
            status_code=status.HTTP_503_SERVICE_UNAVAILABLE,
            detail="Demo login is not configured on the server.",
        )

    check_rate_limit(f"demo_login:{client_ip}", settings.demo_rate_limit_per_minute)

    try:
        client = _create_anon_client()
        auth_response = client.auth.sign_in_with_password(
            {
                "email": settings.demo_user_email.strip(),
                "password": settings.demo_user_password,
            }
        )
    except HTTPException:
        raise
    except Exception as exc:
        err_code = getattr(exc, "code", None)
        err_msg = str(exc)
        logger.warning(
            "demo_login_signin_failed | type=%s code=%s message=%s",
            type(exc).__name__,
            err_code,
            err_msg,
        )
        # If the configured demo user does not exist yet in Supabase Auth,
        # attempt one-time provisioning via sign_up (works when mailer_autoconfirm is enabled).
        if err_code == "invalid_credentials" or "Invalid login credentials" in err_msg:
            try:
                auth_response = client.auth.sign_up(
                    {
                        "email": settings.demo_user_email.strip(),
                        "password": settings.demo_user_password,
                    }
                )
                logger.info("demo_user_auto_provisioned_via_signup")
            except Exception as signup_exc:
                signup_code = getattr(signup_exc, "code", None)
                logger.warning(
                    "demo_login_signup_failed | type=%s code=%s message=%s",
                    type(signup_exc).__name__,
                    signup_code,
                    str(signup_exc),
                )
                raise HTTPException(
                    status_code=status.HTTP_503_SERVICE_UNAVAILABLE,
                    detail=(
                        f"Demo account sign-in failed ({err_code or type(exc).__name__}). "
                        "Enable Anonymous Sign-Ins in Supabase Auth or verify the demo user in Supabase Users."
                    ),
                ) from signup_exc
        else:
            raise HTTPException(
                status_code=status.HTTP_503_SERVICE_UNAVAILABLE,
                detail=(
                    f"Demo authentication failed ({err_code or type(exc).__name__}): {err_msg}"
                ),
            ) from exc

    session = getattr(auth_response, "session", None)
    user = getattr(auth_response, "user", None)
    if not session or not getattr(session, "access_token", None) or not getattr(session, "refresh_token", None) or not user:
        logger.warning("demo_login_missing_session")
        raise HTTPException(
            status_code=status.HTTP_503_SERVICE_UNAVAILABLE,
            detail="Demo authentication did not return a valid session.",
        )

    demo_user = AuthenticatedUser(
        id=str(user.id),
        email=getattr(user, "email", None),
        access_token=session.access_token,
        is_demo=True,
    )

    try:
        ensure_demo_seed_data(demo_user, force=False)
    except Exception as exc:
        logger.warning("demo_seed_skipped | reason=%s", type(exc).__name__)

    logger.info("demo_login_success | user=%s", demo_user.id)
    return {
        "access_token": session.access_token,
        "refresh_token": session.refresh_token,
        "expires_in": getattr(session, "expires_in", 3600) or 3600,
        "token_type": getattr(session, "token_type", "bearer") or "bearer",
        "is_demo": True,
        "user": {
            "id": str(user.id),
            "email": getattr(user, "email", None),
        },
    }

