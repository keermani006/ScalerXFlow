"""
tests/test_two_users_e2e.py

Live two-user end-to-end verification against Supabase Auth + RLS + FastAPI + LangGraph.
Requires:
  1. backend/supabase/migrations/001_auth_conversations_messages.sql applied in Supabase.
  2. Real SUPABASE_URL, SUPABASE_KEY, GROQ_API_KEY, TAVILY_API_KEY in backend/.env.
  3. Email confirmation disabled in Supabase Auth (or pre-confirmed test accounts)
     so sign_up / sign_in_with_password returns an active session.

Run:
  .venv/bin/python tests/test_two_users_e2e.py
"""

import os
import sys
import uuid
from pathlib import Path

from fastapi.testclient import TestClient
from supabase import create_client

sys.path.insert(0, str(Path(__file__).resolve().parent.parent))

from app.core.config import get_settings
from app.main import app


def sign_up_or_sign_in(sb, email: str, password: str) -> str:
    try:
        res = sb.auth.sign_up({"email": email, "password": password})
        if res.session and res.session.access_token:
            return res.session.access_token
    except Exception:
        pass

    res = sb.auth.sign_in_with_password({"email": email, "password": password})
    if not res.session or not res.session.access_token:
        raise RuntimeError(
            f"Could not obtain session for {email}. Ensure Supabase Auth email confirmation is disabled for instant sign-up."
        )
    return res.session.access_token


def main():
    s = get_settings()
    sb = create_client(s.supabase_url, s.supabase_key)

    suffix = uuid.uuid4().hex[:8]
    email_a = f"queuemitra.usera.{suffix}@example.com"
    email_b = f"queuemitra.userb.{suffix}@example.com"
    pw = "QueueMitraTest123!"

    print(f"Registering User A: {email_a}")
    token_a = sign_up_or_sign_in(sb, email_a, pw)
    headers_a = {"Authorization": f"Bearer {token_a}"}

    print(f"Registering User B: {email_b}")
    token_b = sign_up_or_sign_in(sb, email_b, pw)
    headers_b = {"Authorization": f"Bearer {token_b}"}

    with TestClient(app) as client:
        # Test A: User A creates a conversation & runs multi-turn clarification + follow-up
        r_conv_a = client.post("/api/conversations", headers=headers_a, json={})
        assert r_conv_a.status_code == 201, r_conv_a.text
        conv_a_id = r_conv_a.json()["id"]

        r_q1 = client.post(
            "/api/chat",
            headers=headers_a,
            json={
                "conversation_id": conv_a_id,
                "query": "I need an income certificate. Where should I apply?",
                "voice_input": True,
            },
        )
        assert r_q1.status_code == 200, r_q1.text
        print("User A Turn 1 status:", r_q1.json()["status"])

        r_q2 = client.post(
            "/api/chat/continue",
            headers=headers_a,
            json={
                "conversation_id": conv_a_id,
                "query": "Tamil Nadu, Tiruvallur district",
                "voice_input": True,
            },
        )
        assert r_q2.status_code == 200, r_q2.text
        print("User A Turn 2 answer len:", len(r_q2.json()["answer"]))

        r_msgs_a = client.get(f"/api/conversations/{conv_a_id}/messages", headers=headers_a)
        assert r_msgs_a.status_code == 200
        assert len(r_msgs_a.json()) == 4  # 2 user + 2 assistant

        # Test B: User B creates a conversation & sees only their own
        r_q_b = client.post(
            "/api/chat",
            headers=headers_b,
            json={"query": "How do I renew my driving licence in Maharashtra?", "voice_input": False},
        )
        assert r_q_b.status_code == 200, r_q_b.text
        conv_b_id = r_q_b.json()["conversation_id"]

        convs_b = client.get("/api/conversations", headers=headers_b).json()
        assert all(c["id"] != conv_a_id for c in convs_b)
        assert any(c["id"] == conv_b_id for c in convs_b)

        # Test C: Isolation — User B cannot read, message, rename, or delete User A's conversation
        assert client.get(f"/api/conversations/{conv_a_id}", headers=headers_b).status_code == 404
        assert client.get(f"/api/conversations/{conv_a_id}/messages", headers=headers_b).status_code == 404
        assert client.patch(f"/api/conversations/{conv_a_id}", headers=headers_b, json={"title": "X"}).status_code == 404
        assert client.delete(f"/api/conversations/{conv_a_id}", headers=headers_b).status_code == 404
        assert client.post("/api/chat", headers=headers_b, json={"query": "hi", "conversation_id": conv_a_id}).status_code == 404

        # Test D: Conversation management (rename + delete)
        assert client.patch(f"/api/conversations/{conv_a_id}", headers=headers_a, json={"title": "TN Income Cert"}).status_code == 200
        assert client.delete(f"/api/conversations/{conv_a_id}", headers=headers_a).status_code == 204
        assert client.delete(f"/api/conversations/{conv_b_id}", headers=headers_b).status_code == 204

    print("ALL TWO-USER & RLS ISOLATION TESTS PASSED!")


if __name__ == "__main__":
    main()

