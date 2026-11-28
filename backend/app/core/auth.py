"""
app/core/auth.py — Supabase JWT verification and user-scoped Supabase client.

Security rules:
- Verifies the Bearer JWT on every protected request using Supabase's JWKS
  (asymmetric ES256/RS256) or optional HS256 secret, validating signature,
  expiration, issuer, audience, and subject.
- Falls back to Supabase Auth get_user only when JWKS is unavailable.
- Distinguishes invalid/expired tokens (401) from upstream outages (503).
- Derives user_id strictly from the verified JWT (never from request body).
- Never logs raw access tokens or secrets.
- Provides a user-scoped Supabase client so PostgREST enforces RLS (auth.uid()).
"""

import logging
from dataclasses import dataclass
from functools import lru_cache
from typing import Any, Dict, Optional

import jwt
from fastapi import Depends, HTTPException, status
from fastapi.security import HTTPAuthorizationCredentials, HTTPBearer
from jwt import PyJWKClient
from supabase import Client, create_client

from app.core.config import get_settings

logger = logging.getLogger(__name__)
_bearer_scheme = HTTPBearer(auto_error=False)


@dataclass(frozen=True)
class AuthenticatedUser:
    id: str
    email: Optional[str]
    access_token: str
    is_demo: bool = False
    is_anonymous: bool = False


def _create_anon_client() -> Client:
    s = get_settings()
    if not s.supabase_url or not s.supabase_key:
        raise HTTPException(
            status_code=status.HTTP_503_SERVICE_UNAVAILABLE,
            detail="Supabase authentication is not configured on the server.",
        )
    return create_client(s.supabase_url, s.supabase_key)


@lru_cache(maxsize=4)
def _get_jwk_client(jwks_url: str) -> PyJWKClient:
    return PyJWKClient(jwks_url, cache_keys=True, lifespan=3600, timeout=8)


def _decode_supabase_jwt(token: str) -> Dict[str, Any]:
    """
    Verify a Supabase user access token locally via JWKS (ES256/RS256) or HS256 secret.
    Raises jwt.PyJWTError for invalid/expired tokens, or RuntimeError for infra/JWKS errors.
    """
    s = get_settings()
    if not s.supabase_url:
        raise RuntimeError("SUPABASE_URL is not configured.")

    base_url = s.supabase_url.rstrip("/")
    expected_issuer = f"{base_url}/auth/v1"
    header = jwt.get_unverified_header(token)
    alg = str(header.get("alg") or "").upper()

    if alg.startswith("HS"):
        if not s.supabase_jwt_secret:
            raise RuntimeError("HS256 token received but SUPABASE_JWT_SECRET is not configured.")
        return jwt.decode(
            token,
            s.supabase_jwt_secret,
            algorithms=[alg],
            audience="authenticated",
            issuer=expected_issuer,
            options={"require": ["exp", "sub", "iss"]},
        )

    jwks_url = f"{expected_issuer}/.well-known/jwks.json"
    jwk_client = _get_jwk_client(jwks_url)
    signing_key = jwk_client.get_signing_key_from_jwt(token)
    return jwt.decode(
        token,
        signing_key.key,
        algorithms=["ES256", "RS256", "EdDSA"],
        audience="authenticated",
        issuer=expected_issuer,
        options={"require": ["exp", "sub", "iss"]},
    )


def _build_authenticated_user(
    user_id: str,
    user_email: Optional[str],
    token: str,
    is_anonymous: bool = False,
) -> AuthenticatedUser:
    s = get_settings()
    is_demo_email = bool(
        s.demo_mode_enabled
        and s.demo_user_email
        and user_email
        and user_email.strip().lower() == s.demo_user_email.strip().lower()
    )
    return AuthenticatedUser(
        id=user_id,
        email=user_email,
        access_token=token,
        is_demo=is_anonymous or is_demo_email,
        is_anonymous=is_anonymous,
    )


def get_current_user(
    credentials: Optional[HTTPAuthorizationCredentials] = Depends(_bearer_scheme),
) -> AuthenticatedUser:
    """Validate Supabase access token and return the verified user."""
    if not credentials or credentials.scheme.lower() != "bearer" or not credentials.credentials:
        raise HTTPException(
            status_code=status.HTTP_401_UNAUTHORIZED,
            detail="Authentication required. Provide a valid Bearer token.",
            headers={"WWW-Authenticate": "Bearer"},
        )

    token = credentials.credentials.strip()
    s = get_settings()
    if not s.supabase_url or not s.supabase_key:
        raise HTTPException(
            status_code=status.HTTP_503_SERVICE_UNAVAILABLE,
            detail="Supabase authentication is not configured on the server.",
        )

    # 1. Primary: Local cryptographic verification via Supabase JWKS (ES256/RS256)
    try:
        claims = _decode_supabase_jwt(token)
        sub = str(claims.get("sub") or "").strip()
        role = str(claims.get("role") or "").strip()
        if not sub or role not in ("authenticated", ""):
            raise jwt.InvalidTokenError("Token does not represent an authenticated user.")
        return _build_authenticated_user(
            user_id=sub,
            user_email=claims.get("email"),
            token=token,
            is_anonymous=bool(claims.get("is_anonymous", False)),
        )
    except jwt.ExpiredSignatureError as exc:
        logger.info("auth_token_expired")
        raise HTTPException(
            status_code=status.HTTP_401_UNAUTHORIZED,
            detail="Invalid or expired authentication token.",
            headers={"WWW-Authenticate": "Bearer"},
        ) from exc
    except jwt.PyJWTError as exc:
        logger.warning("auth_jwt_invalid | reason=%s", type(exc).__name__)
        raise HTTPException(
            status_code=status.HTTP_401_UNAUTHORIZED,
            detail="Invalid or expired authentication token.",
            headers={"WWW-Authenticate": "Bearer"},
        ) from exc
    except Exception as jwks_exc:
        # 2. Fallback: Verify via Supabase Auth API if JWKS fetch/client failed
        logger.warning("auth_jwks_fallback | reason=%s", type(jwks_exc).__name__)

    try:
        client = _create_anon_client()
        user_response = client.auth.get_user(token)
        user = getattr(user_response, "user", None)
        if not user or not getattr(user, "id", None):
            raise HTTPException(
                status_code=status.HTTP_401_UNAUTHORIZED,
                detail="Invalid or expired authentication token.",
                headers={"WWW-Authenticate": "Bearer"},
            )
        return _build_authenticated_user(
            user_id=str(user.id),
            user_email=getattr(user, "email", None),
            token=token,
            is_anonymous=bool(getattr(user, "is_anonymous", False)),
        )
    except HTTPException:
        raise
    except Exception as exc:
        exc_name = type(exc).__name__
        if "AuthApiError" in exc_name or "AuthInvalidJwtError" in exc_name:
            logger.warning("auth_failed | reason=%s", exc_name)
            raise HTTPException(
                status_code=status.HTTP_401_UNAUTHORIZED,
                detail="Invalid or expired authentication token.",
                headers={"WWW-Authenticate": "Bearer"},
            ) from exc
        logger.error("auth_upstream_unavailable | reason=%s", exc_name)
        raise HTTPException(
            status_code=status.HTTP_503_SERVICE_UNAVAILABLE,
            detail="Authentication service is temporarily unreachable. Please try again.",
        ) from exc


def get_user_supabase_client(user: AuthenticatedUser) -> Client:
    """
    Return a Supabase client authenticated as the verified user so that
    PostgreSQL Row Level Security (auth.uid()) is enforced on every query.
    """
    client = _create_anon_client()
    client.postgrest.auth(user.access_token)
    return client
