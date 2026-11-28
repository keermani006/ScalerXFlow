"""
tests/test_unit.py

Unit tests that mock external dependencies (Groq, Tavily, Supabase).
These can run WITHOUT real API keys or a live database.
"""

import uuid
import pytest
from unittest.mock import patch, MagicMock
from fastapi.testclient import TestClient

from app.core.auth import AuthenticatedUser, get_current_user


MOCK_LLM_UNDERSTAND_RESPONSE = """{
  "is_government_related": true,
  "intent": "documents",
  "service": "income certificate",
  "state_name": "Tamil Nadu",
  "district": "Tiruvallur",
  "locality": "",
  "needs_clarification": false,
  "clarification": "",
  "search_queries": [
    "income certificate Tamil Nadu Tiruvallur official government",
    "income certificate application process documents Tamil Nadu government portal",
    "income certificate responsible department office Tiruvallur official"
  ]
}"""

MOCK_LLM_ANSWER_RESPONSE = """**Income Certificate – Tamil Nadu (Tiruvallur District)**

**Where to Apply**
Apply at the Tahsildar office (Revenue Division) in Tiruvallur district [1]."""

MOCK_TAVILY_RESPONSE = {
    "results": [
        {
            "title": "Tamil Nadu Revenue Department – Income Certificate",
            "url": "https://tndistricts.tn.gov.in/income-certificate",
            "content": "Income certificates are issued by the Tahsildar office...",
            "raw_content": "Income certificates are issued by the Tahsildar office in Tamil Nadu. Required documents: Aadhaar, Ration Card.",
            "score": 0.92,
        }
    ]
}


def _mock_llm_text(system_prompt, user_prompt, max_tokens=None, **kwargs):
    if "query understanding" in system_prompt.lower() or "is_government_related" in system_prompt:
        return MOCK_LLM_UNDERSTAND_RESPONSE
    return MOCK_LLM_ANSWER_RESPONSE


class _FakeStore:
    def __init__(self):
        self.convs = {}
        self.msgs = {}

    def create_conversation(self, user, title=None):
        cid = str(uuid.uuid4())
        row = {
            "id": cid,
            "user_id": user.id,
            "title": title or "New Conversation",
            "created_at": "2026-11-27T10:00:00Z",
            "updated_at": "2026-11-27T10:00:00Z",
        }
        self.convs[cid] = row
        self.msgs[cid] = []
        return row

    def list_conversations(self, user):
        return [c for c in self.convs.values() if c["user_id"] == user.id]

    def get_conversation(self, user, cid):
        c = self.convs.get(cid)
        if not c or c["user_id"] != user.id:
            return None
        return c

    def update_conversation_title(self, user, cid, title):
        c = self.get_conversation(user, cid)
        if not c:
            return None
        c["title"] = title
        return c

    def delete_conversation(self, user, cid):
        c = self.get_conversation(user, cid)
        if not c:
            return False
        del self.convs[cid]
        self.msgs.pop(cid, None)
        return True

    def list_messages(self, user, cid):
        if not self.get_conversation(user, cid):
            return []
        return self.msgs.get(cid, [])

    def save_message(self, user, conversation_id, role, content, sources=None, metadata=None):
        row = {
            "id": str(uuid.uuid4()),
            "conversation_id": conversation_id,
            "role": role,
            "content": content,
            "sources": sources,
            "metadata": metadata,
            "created_at": "2026-11-27T10:00:00Z",
        }
        self.msgs.setdefault(conversation_id, []).append(row)
        return row

    def load_langgraph_history(self, user, cid, max_turns=12):
        return [
            {"role": m["role"], "content": m["content"]}
            for m in self.list_messages(user, cid)[-max_turns:]
        ]


USER_A = AuthenticatedUser(id="11111111-1111-1111-1111-111111111111", email="a@example.com", access_token="tok-a")
USER_B = AuthenticatedUser(id="22222222-2222-2222-2222-222222222222", email="b@example.com", access_token="tok-b")


@pytest.fixture(scope="module")
def fake_store():
    return _FakeStore()


@pytest.fixture(scope="module")
def mock_client(fake_store):
    from app.main import app

    app.dependency_overrides[get_current_user] = lambda: USER_A

    with (
        patch("app.services.llm.get_groq_client") as mock_groq_factory,
        patch("app.services.search.get_tavily_client") as mock_tavily_factory,
        patch("app.services.search.fetch_page", return_value=""),
        patch("app.graph.nodes.ask_llm_text", side_effect=_mock_llm_text),
        patch("app.graph.nodes.ask_llm_json", side_effect=lambda s, u, **kw: __import__("json").loads(MOCK_LLM_UNDERSTAND_RESPONSE)),
        patch("app.api.chat.create_conversation", side_effect=fake_store.create_conversation),
        patch("app.api.chat.get_conversation", side_effect=fake_store.get_conversation),
        patch("app.api.chat.load_langgraph_history", side_effect=fake_store.load_langgraph_history),
        patch(
            "app.api.chat.load_pending_context",
            return_value={
                "pending_clarification": False,
                "original_query": None,
                "pending_service": None,
                "pending_intent": None,
                "prior_state": None,
                "prior_district": None,
                "prior_locality": None,
            },
        ),
        patch("app.api.chat.save_message", side_effect=fake_store.save_message),
        patch("app.api.chat.update_conversation_title", side_effect=fake_store.update_conversation_title),
        patch("app.api.conversations.create_conversation", side_effect=fake_store.create_conversation),
        patch("app.api.conversations.list_conversations", side_effect=fake_store.list_conversations),
        patch("app.api.conversations.get_conversation", side_effect=fake_store.get_conversation),
        patch("app.api.conversations.update_conversation_title", side_effect=fake_store.update_conversation_title),
        patch("app.api.conversations.delete_conversation", side_effect=fake_store.delete_conversation),
        patch("app.api.conversations.list_messages", side_effect=fake_store.list_messages),
    ):
        mock_groq = MagicMock()
        mock_groq.models.list.return_value = MagicMock(data=[])
        mock_groq_factory.return_value = mock_groq

        mock_tavily = MagicMock()
        mock_tavily.search.return_value = MOCK_TAVILY_RESPONSE
        mock_tavily_factory.return_value = mock_tavily

        with TestClient(app) as c:
            yield c

    app.dependency_overrides.clear()


def test_health_returns_200(mock_client):
    resp = mock_client.get("/api/health")
    assert resp.status_code == 200
    assert "status" in resp.json()


def test_unauthenticated_requests_rejected_401():
    from app.main import app
    saved = app.dependency_overrides.pop(get_current_user, None)
    try:
        with TestClient(app) as c:
            assert c.get("/api/conversations").status_code == 401
            assert c.post("/api/chat", json={"query": "Income certificate?"}).status_code == 401
    finally:
        if saved is not None:
            app.dependency_overrides[get_current_user] = saved


def test_chat_new_conversation_and_continue(mock_client):
    resp = mock_client.post(
        "/api/chat",
        json={"query": "What documents do I need for an income certificate in Tamil Nadu?"},
    )
    assert resp.status_code == 200
    body = resp.json()
    cid = body["conversation_id"]
    assert cid and body["answer"]

    r2 = mock_client.post(
        "/api/chat/continue",
        json={"conversation_id": cid, "query": "Tiruvallur district", "voice_input": True},
    )
    assert r2.status_code == 200
    assert r2.json()["conversation_id"] == cid


def test_cross_user_isolation(mock_client):
    from app.main import app

    # User A creates a conversation
    app.dependency_overrides[get_current_user] = lambda: USER_A
    r_create = mock_client.post("/api/conversations", json={"title": "User A Secret"})
    assert r_create.status_code == 201
    conv_a = r_create.json()["id"]

    # User B tries to access, list, rename, delete, or chat in User A's conversation
    app.dependency_overrides[get_current_user] = lambda: USER_B
    assert mock_client.get(f"/api/conversations/{conv_a}").status_code == 404
    assert mock_client.get(f"/api/conversations/{conv_a}/messages").status_code == 404
    assert mock_client.patch(f"/api/conversations/{conv_a}", json={"title": "Hacked"}).status_code == 404
    assert mock_client.delete(f"/api/conversations/{conv_a}").status_code == 404
    assert mock_client.post("/api/chat", json={"query": "hi", "conversation_id": conv_a}).status_code == 404
    assert all(c["id"] != conv_a for c in mock_client.get("/api/conversations").json())

    # Restore User A
    app.dependency_overrides[get_current_user] = lambda: USER_A


def test_conversation_crud_and_messages(mock_client):
    r1 = mock_client.post("/api/conversations", json={"title": "Driving Licence Renewal"})
    assert r1.status_code == 201
    cid = r1.json()["id"]

    r_rename = mock_client.patch(f"/api/conversations/{cid}", json={"title": "DL Renewal TN"})
    assert r_rename.status_code == 200
    assert r_rename.json()["title"] == "DL Renewal TN"

    r_del = mock_client.delete(f"/api/conversations/{cid}")
    assert r_del.status_code == 204
    assert mock_client.get(f"/api/conversations/{cid}").status_code == 404


def test_empty_query_rejected(mock_client):
    resp = mock_client.post("/api/chat", json={"query": ""})
    assert resp.status_code == 422


def test_token_budget_evidence_extraction_reduces_large_page():
    from app.services.token_budget import extract_relevant_evidence, estimate_tokens

    large_page = (
        "Home\nAbout Us\nSkip to main content\n"
        + ("Random footer links and navigation noise.\n" * 120)
        + "To apply for an income certificate in Tamil Nadu, visit the e-District portal or Tahsildar office.\n"
        + "Required documents: Aadhaar card, Ration card, and self-declaration.\n"
        + "Application fee is Rs. 60.\n"
    )
    extracted, was_reduced = extract_relevant_evidence(
        large_page,
        query="income certificate documents",
        service="income certificate",
        state_name="Tamil Nadu",
        max_chars=1200,
    )
    assert was_reduced is True
    assert len(extracted) <= 1200
    assert "Aadhaar" in extracted
    assert estimate_tokens(extracted) < 500


def test_history_summarization_preserves_recent_and_location():
    from app.services.token_budget import summarize_history_for_context

    long_history = [
        {"role": "user", "content": "I need an income certificate."},
        {"role": "assistant", "content": "Which state are you applying from? " + ("x" * 1500)},
        {"role": "user", "content": "Tamil Nadu"},
        {"role": "assistant", "content": "Which district? " + ("y" * 1500)},
        {"role": "user", "content": "Tiruvallur"},
    ]
    compact, reduced = summarize_history_for_context(long_history, max_tokens=400)
    assert reduced is True
    joined = " ".join(m["content"] for m in compact)
    assert "Tamil Nadu" in joined
    assert "Tiruvallur" in joined


def test_generate_answer_413_triggers_batch_consolidation():
    from app.graph.nodes import generate_answer
    from app.services.llm import PayloadTooLargeError

    state = {
        "query": "How to get an income certificate in Tamil Nadu?",
        "intent": "application",
        "service": "income certificate",
        "state_name": "Tamil Nadu",
        "service_state": "Tamil Nadu",
        "district": "Tiruvallur",
        "service_district": "Tiruvallur",
        "location_confirmed": True,
        "sources": [
            {
                "title": f"Source {i}",
                "url": f"https://tn.gov.in/doc/{i}",
                "official_domain": True,
                "score": 0.9,
                "content": "Income certificate requires Aadhaar and Ration card. " * 20,
            }
            for i in range(1, 5)
        ],
    }

    call_nodes = []

    def fake_ask_llm_text(system_prompt, user_prompt, max_tokens=None, node_name="unknown"):
        call_nodes.append(node_name)
        if node_name == "generate_answer":
            raise PayloadTooLargeError("413 Request too large")
        if node_name == "generate_answer_batch":
            return "- Requires Aadhaar and Ration card [1]."
        return "Apply via Tamil Nadu e-Sevai / Tahsildar office [1]."

    with patch("app.graph.nodes.ask_llm_text", side_effect=fake_ask_llm_text):
        with patch("app.graph.nodes.time.sleep"):
            out = generate_answer(state)

    assert "generate_answer" in call_nodes
    assert "generate_answer_batch" in call_nodes
    assert "generate_answer_consolidate" in call_nodes
    assert "Tahsildar" in out["answer"]
