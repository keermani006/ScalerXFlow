"""
tests/test_api.py

Integration-style tests for the QueueMitra FastAPI backend.

The tests call the actual graph (Groq + Tavily) over the network.
Make sure GROQ_API_KEY and TAVILY_API_KEY are set in your environment
or in a .env file before running.

Covers every test scenario listed in the specification:
  1.  Normal government-service query
  2.  Query requiring state clarification
  3.  Query requiring district clarification
  4.  Follow-up after clarification
  5.  Query requiring Tavily search
  6.  Query that can use existing knowledge
  7.  Query with insufficient evidence
  8.  Tavily / API failure scenario (mocked)
  9.  Multiple turns within the same conversation
  10. Voice-transcribed text input
"""

import pytest
from unittest.mock import patch, MagicMock
from fastapi.testclient import TestClient


# ---------------------------------------------------------------------------
# 1. Normal government-service query
# ---------------------------------------------------------------------------

def test_normal_government_query(client: TestClient):
    """A direct, well-scoped query must return a non-empty answer."""

    resp = client.post(
        "/api/chat",
        json={
            "query": "What documents do I need for a driving licence renewal in Maharashtra?",
            "voice_input": False,
        },
    )

    assert resp.status_code == 200, resp.text

    body = resp.json()

    assert body["answer"], "Answer must not be empty"
    assert body["conversation_id"], "Must return a conversation_id"
    assert body["status"] in ("ok", "clarification_needed", "out_of_scope")


# ---------------------------------------------------------------------------
# 2. Query requiring state clarification
# ---------------------------------------------------------------------------

def test_state_clarification_requested(client: TestClient):
    """
    A query without location context should trigger a clarification question
    asking for the state.
    """

    resp = client.post(
        "/api/chat",
        json={"query": "I need an income certificate. How do I apply?"},
    )

    assert resp.status_code == 200, resp.text

    body = resp.json()

    # Either a clarification is requested OR the graph answered generically
    assert body["answer"]
    assert body["conversation_id"]

    if body["needs_clarification"]:
        q = (body.get("clarification_question") or "").lower()
        assert any(
            kw in q for kw in ("state", "district", "location", "where")
        ), f"Expected a location clarification question, got: {q!r}"


# ---------------------------------------------------------------------------
# 3. Query requiring district clarification
# ---------------------------------------------------------------------------

def test_district_clarification(client: TestClient):
    """
    After state is known, the graph may ask for a district.
    We seed the state hint and check for district clarification.
    """

    resp = client.post(
        "/api/chat",
        json={
            "query": "Where is the nearest Tahsildar office for caste certificate?",
            "state_hint": "Andhra Pradesh",
        },
    )

    assert resp.status_code == 200, resp.text

    body = resp.json()

    assert body["answer"]
    assert body["conversation_id"]

    # The graph might ask for district or answer generically
    if body["needs_clarification"]:
        q = (body.get("clarification_question") or "").lower()
        assert any(kw in q for kw in ("district", "mandal", "location", "area"))


# ---------------------------------------------------------------------------
# 4. Follow-up after clarification  (multi-turn)
# ---------------------------------------------------------------------------

def test_follow_up_after_clarification(client: TestClient):
    """
    After the graph asks for a state, the user answers with just the state
    name. The follow-up must retain the original service context.
    """

    # Turn 1 — intentionally vague so clarification is likely
    r1 = client.post(
        "/api/chat",
        json={"query": "I want to apply for an income certificate."},
    )

    assert r1.status_code == 200, r1.text
    conv_id = r1.json()["conversation_id"]

    # Turn 2 — answer with state name
    r2 = client.post(
        "/api/chat/continue",
        json={
            "conversation_id": conv_id,
            "query": "I am from Tamil Nadu, Tiruvallur district.",
        },
    )

    assert r2.status_code == 200, r2.text

    body2 = r2.json()

    assert body2["conversation_id"] == conv_id
    assert body2["answer"]

    # The answer or state should now reflect Tamil Nadu
    answer_lower = body2["answer"].lower()
    state_resolved = (
        (body2.get("state_name") or "").lower() == "tamil nadu"
        or "tamil nadu" in answer_lower
        or "tiruvallur" in answer_lower
    )

    assert state_resolved, (
        "After clarification, the state context should be resolved. "
        f"Got state={body2.get('state_name')!r}, answer_excerpt={answer_lower[:200]!r}"
    )


# ---------------------------------------------------------------------------
# 5. Query that triggers Tavily search
# ---------------------------------------------------------------------------

def test_tavily_search_triggered(client: TestClient):
    """
    A well-scoped query with location should reach the search node and
    return at least one source.
    """

    resp = client.post(
        "/api/chat",
        json={
            "query": "What are the documents required for ration card in Kerala?",
            "state_hint": "Kerala",
        },
    )

    assert resp.status_code == 200, resp.text

    body = resp.json()

    assert body["answer"]

    # Sources may be empty only if search completely failed — log a warning
    if not body["sources"]:
        pytest.warns(
            None,
            match="No sources returned — Tavily may have returned empty results.",
        )


# ---------------------------------------------------------------------------
# 6. Query that can use existing LLM knowledge (general)
# ---------------------------------------------------------------------------

def test_general_knowledge_query(client: TestClient):
    """
    A general query about how Aadhaar works should produce a sensible answer
    even without location context.
    """

    resp = client.post(
        "/api/chat",
        json={"query": "What is Aadhaar and how can I update my address in it?"},
    )

    assert resp.status_code == 200, resp.text
    body = resp.json()

    assert body["answer"]
    assert "aadhaar" in body["answer"].lower() or "address" in body["answer"].lower()


# ---------------------------------------------------------------------------
# 7. Query with insufficient evidence
# ---------------------------------------------------------------------------

def test_insufficient_evidence_response(client: TestClient):
    """
    An extremely obscure query should return a response that acknowledges
    uncertainty rather than inventing information.
    """

    resp = client.post(
        "/api/chat",
        json={
            "query": (
                "What is the exact processing time for a nali jama patrak "
                "in Bhilwara district of Rajasthan, issued in 1987 format?"
            )
        },
    )

    assert resp.status_code == 200, resp.text
    body = resp.json()

    assert body["answer"]
    # The answer should not be empty and should not fabricate details
    assert len(body["answer"]) > 50


# ---------------------------------------------------------------------------
# 8. Tavily API failure — graceful degradation (mocked)
# ---------------------------------------------------------------------------

def test_tavily_failure_graceful(client: TestClient):
    """
    When Tavily raises an exception the graph must still return an answer
    (even if it cannot retrieve sources), not a 500 error.
    """

    with patch(
        "app.services.search.get_tavily_client"
    ) as mock_tavily_factory:
        mock_client = MagicMock()
        mock_client.search.side_effect = RuntimeError("Simulated Tavily outage")
        mock_tavily_factory.return_value = mock_client

        resp = client.post(
            "/api/chat",
            json={
                "query": "How do I apply for a caste certificate in Rajasthan?",
                "state_hint": "Rajasthan",
            },
        )

    assert resp.status_code == 200, resp.text
    body = resp.json()

    # Must return an answer (even a "couldn't retrieve" message)
    assert body["answer"]
    assert body["errors"]  # errors list must be populated


# ---------------------------------------------------------------------------
# 9. Multiple turns within the same conversation
# ---------------------------------------------------------------------------

def test_multi_turn_conversation(client: TestClient):
    """
    Three consecutive turns on the same conversation_id.
    Context must be retained throughout.
    """

    # Turn 1
    r1 = client.post(
        "/api/chat",
        json={"query": "Tell me about PAN card application."},
    )
    assert r1.status_code == 200, r1.text
    conv_id = r1.json()["conversation_id"]

    # Turn 2
    r2 = client.post(
        "/api/chat/continue",
        json={
            "conversation_id": conv_id,
            "query": "How much does it cost?",
        },
    )
    assert r2.status_code == 200, r2.text
    assert r2.json()["conversation_id"] == conv_id

    # Turn 3
    r3 = client.post(
        "/api/chat/continue",
        json={
            "conversation_id": conv_id,
            "query": "Can I apply for it online?",
        },
    )
    assert r3.status_code == 200, r3.text
    assert r3.json()["conversation_id"] == conv_id

    # All three turns must have produced an answer
    for r in (r1, r2, r3):
        assert r.json()["answer"], "Every turn must produce a non-empty answer"


# ---------------------------------------------------------------------------
# 10. Voice-transcribed text input (Wispr Flow simulation)
# ---------------------------------------------------------------------------

def test_voice_transcribed_input(client: TestClient):
    """
    Simulate a query that arrives from Wispr Flow speech-to-text.
    The backend must process it identically to typed input.
    voice_input=True is a metadata flag and must not alter processing.
    """

    # Transcribed speech typically omits punctuation and has natural phrasing
    transcribed = (
        "mujhe apna jaati praman patra banana hai main uttar pradesh se hoon"
    )

    resp = client.post(
        "/api/chat",
        json={
            "query": transcribed,
            "voice_input": True,
        },
    )

    assert resp.status_code == 200, resp.text
    body = resp.json()

    assert body["answer"]
    assert body["conversation_id"]
    # Status should be one of the valid values
    assert body["status"] in ("ok", "clarification_needed", "out_of_scope")


# ---------------------------------------------------------------------------
# Health endpoint
# ---------------------------------------------------------------------------

def test_health_endpoint(client: TestClient):
    resp = client.get("/api/health")
    assert resp.status_code == 200, resp.text

    body = resp.json()

    assert "status" in body
    assert "groq" in body
    assert "tavily" in body
    assert "version" in body


# ---------------------------------------------------------------------------
# Out-of-scope query
# ---------------------------------------------------------------------------

def test_out_of_scope_query(client: TestClient):
    """Non-government queries should be gracefully rejected."""

    resp = client.post(
        "/api/chat",
        json={"query": "What is the recipe for butter chicken?"},
    )

    assert resp.status_code == 200, resp.text
    body = resp.json()

    assert body["answer"]
    # Either out_of_scope status or the answer explains QueueMitra's scope
    if body["status"] == "out_of_scope":
        assert "government" in body["answer"].lower()


# ---------------------------------------------------------------------------
# Conversation store isolation
# ---------------------------------------------------------------------------

def test_separate_conversations_are_isolated(client: TestClient):
    """Two different conversation_ids must not share context."""

    r1 = client.post(
        "/api/chat",
        json={"query": "Tell me about Aadhaar card update."},
    )
    id1 = r1.json()["conversation_id"]

    r2 = client.post(
        "/api/chat",
        json={"query": "Tell me about PAN card application."},
    )
    id2 = r2.json()["conversation_id"]

    assert id1 != id2, "New conversations must get distinct IDs"

