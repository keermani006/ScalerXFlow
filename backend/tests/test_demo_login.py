"""
tests/test_demo_login.py — Tests for Hackathon Demo Login, RLS isolation, safeguards, and reset.
"""

from types import SimpleNamespace
from unittest.mock import MagicMock, patch

from fastapi.testclient import TestClient

from app.core.auth import AuthenticatedUser, get_current_user
from app.core.config import get_settings
from app.main import app
from app.services import demo_service


def _clear_rate_limits():
    demo_service._RATE_BUCKETS.clear()


def test_demo_login_returns_valid_session_and_never_leaks_password():
    _clear_rate_limits()
    fake_session = SimpleNamespace(
        access_token="demo-jwt-token-123",
        refresh_token="demo-refresh-token-456",
        expires_in=3600,
        token_type="bearer",
    )
    fake_user = SimpleNamespace(id="demo-user-uuid", email="demo@queuemitra.in")
    fake_auth_res = SimpleNamespace(session=fake_session, user=fake_user)

    mock_client = MagicMock()
    mock_client.auth.sign_in_with_password.return_value = fake_auth_res

    with patch.object(get_settings(), "demo_mode_enabled", True), \
         patch.object(get_settings(), "demo_user_email", "demo@queuemitra.in"), \
         patch.object(get_settings(), "demo_user_password", "super-secret-demo-pw"), \
         patch("app.services.demo_service._create_anon_client", return_value=mock_client), \
         patch("app.services.demo_service.ensure_demo_seed_data", return_value=3):
        client = TestClient(app)
        res = client.post("/api/auth/demo-login")

    assert res.status_code == 200
    body = res.json()
    assert body["access_token"] == "demo-jwt-token-123"
    assert body["refresh_token"] == "demo-refresh-token-456"
    assert body["is_demo"] is True
    assert body["user"]["email"] == "demo@queuemitra.in"
    assert "super-secret-demo-pw" not in res.text


def test_demo_login_unconfigured_returns_503_without_secrets():
    _clear_rate_limits()
    with patch.object(get_settings(), "demo_mode_enabled", True), \
         patch.object(get_settings(), "demo_user_email", ""), \
         patch.object(get_settings(), "demo_user_password", ""):
        client = TestClient(app)
        res = client.post("/api/auth/demo-login")

    assert res.status_code == 503
    assert "not configured" in res.json()["detail"].lower()


def test_demo_login_rate_limit_enforced():
    _clear_rate_limits()
    fake_session = SimpleNamespace(
        access_token="tok",
        refresh_token="ref",
        expires_in=3600,
        token_type="bearer",
    )
    fake_user = SimpleNamespace(id="demo-id", email="demo@queuemitra.in")
    mock_client = MagicMock()
    mock_client.auth.sign_in_with_password.return_value = SimpleNamespace(
        session=fake_session, user=fake_user
    )

    with patch.object(get_settings(), "demo_mode_enabled", True), \
         patch.object(get_settings(), "demo_user_email", "demo@queuemitra.in"), \
         patch.object(get_settings(), "demo_user_password", "pw"), \
         patch.object(get_settings(), "demo_rate_limit_per_minute", 2), \
         patch("app.services.demo_service._create_anon_client", return_value=mock_client), \
         patch("app.services.demo_service.ensure_demo_seed_data", return_value=0):
        client = TestClient(app)
        assert client.post("/api/auth/demo-login").status_code == 200
        assert client.post("/api/auth/demo-login").status_code == 200
        res3 = client.post("/api/auth/demo-login")
        assert res3.status_code == 429


def test_auth_me_identifies_demo_vs_regular_user():
    demo_user = AuthenticatedUser(
        id="demo-1", email="demo@queuemitra.in", access_token="t1", is_demo=True
    )
    regular_user = AuthenticatedUser(
        id="user-2", email="citizen@example.com", access_token="t2", is_demo=False
    )

    app.dependency_overrides[get_current_user] = lambda: demo_user
    client = TestClient(app)
    res_demo = client.get("/api/auth/me")
    assert res_demo.status_code == 200
    assert res_demo.json()["is_demo"] is True

    app.dependency_overrides[get_current_user] = lambda: regular_user
    res_reg = client.get("/api/auth/me")
    assert res_reg.status_code == 200
    assert res_reg.json()["is_demo"] is False
    app.dependency_overrides.clear()


def test_demo_safeguard_blocks_deleting_example_conversations_only():
    demo_user = AuthenticatedUser(
        id="demo-1", email="demo@queuemitra.in", access_token="t1", is_demo=True
    )
    app.dependency_overrides[get_current_user] = lambda: demo_user
    client = TestClient(app)

    with patch(
        "app.api.conversations.get_conversation",
        return_value={"id": "conv-ex", "title": "[Example] Income Certificate"},
    ):
        res_sample = client.delete("/api/conversations/conv-ex")
    assert res_sample.status_code == 403

    with patch(
        "app.api.conversations.get_conversation",
        return_value={"id": "conv-own", "title": "My Custom Query"},
    ), patch("app.api.conversations.delete_conversation", return_value=True):
        res_own = client.delete("/api/conversations/conv-own")
    assert res_own.status_code == 204
    app.dependency_overrides.clear()


def test_demo_reset_restricted_to_demo_user_and_reseeds():
    _clear_rate_limits()
    regular_user = AuthenticatedUser(
        id="user-2", email="citizen@example.com", access_token="t2", is_demo=False
    )
    demo_user = AuthenticatedUser(
        id="demo-1", email="demo@queuemitra.in", access_token="t1", is_demo=True
    )

    app.dependency_overrides[get_current_user] = lambda: regular_user
    client = TestClient(app)
    assert client.post("/api/auth/demo-reset").status_code == 403

    app.dependency_overrides[get_current_user] = lambda: demo_user
    with patch("app.api.auth.reset_demo_workspace", return_value=3) as mock_reset:
        res = client.post("/api/auth/demo-reset")
    assert res.status_code == 200
    assert res.json() == {"status": "ok", "seeded_conversations": 3}
    mock_reset.assert_called_once_with(demo_user)
    app.dependency_overrides.clear()


def test_jwt_verification_es256_valid_expired_and_anonymous():
    """Verify local ES256 JWT validation, expiry rejection (401), and anonymous claim."""
    import time
    import jwt as pyjwt
    from cryptography.hazmat.primitives.asymmetric import ec
    from fastapi.security import HTTPAuthorizationCredentials

    private_key = ec.generate_private_key(ec.SECP256R1())
    public_key = private_key.public_key()
    supa_url = "https://example.supabase.co"

    valid_payload = {
        "sub": "anon-user-uuid-123",
        "role": "authenticated",
        "aud": "authenticated",
        "iss": f"{supa_url}/auth/v1",
        "is_anonymous": True,
        "exp": int(time.time()) + 300,
    }
    valid_token = pyjwt.encode(valid_payload, private_key, algorithm="ES256", headers={"kid": "k1"})

    expired_payload = {**valid_payload, "exp": int(time.time()) - 60}
    expired_token = pyjwt.encode(expired_payload, private_key, algorithm="ES256", headers={"kid": "k1"})

    fake_jwk_client = MagicMock()
    fake_jwk_client.get_signing_key_from_jwt.return_value = SimpleNamespace(key=public_key)

    with patch.object(get_settings(), "supabase_url", supa_url), \
         patch.object(get_settings(), "supabase_key", "sb_publishable_test"), \
         patch("app.core.auth._get_jwk_client", return_value=fake_jwk_client):
        user = get_current_user(HTTPAuthorizationCredentials(scheme="Bearer", credentials=valid_token))
        assert user.id == "anon-user-uuid-123"
        assert user.is_anonymous is True
        assert user.is_demo is True

        import pytest
        from fastapi import HTTPException
        with pytest.raises(HTTPException) as exc_info:
            get_current_user(HTTPAuthorizationCredentials(scheme="Bearer", credentials=expired_token))
        assert exc_info.value.status_code == 401


