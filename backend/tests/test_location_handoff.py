"""
tests/test_location_handoff.py

End-to-end tests covering Tests A, B, C, D, E, and F for both:
- Structured location submission (POST /api/chat/location)
- Natural-language location replies (POST /api/chat/continue)
"""

import uuid
from unittest.mock import patch
from fastapi.testclient import TestClient

from app.core.auth import AuthenticatedUser, get_current_user

USER_A = AuthenticatedUser(id="11111111-1111-1111-1111-111111111111", email="a@example.com", access_token="tok-a")


class _HandoffStore:
    def __init__(self):
        self.convs = {}
        self.msgs = {}

    def create_conversation(self, user, title=None):
        cid = str(uuid.uuid4())
        row = {
            "id": cid,
            "user_id": user.id,
            "title": title or "New Conversation",
            "created_at": "2026-11-28T10:00:00Z",
            "updated_at": "2026-11-28T10:00:00Z",
        }
        self.convs[cid] = row
        self.msgs[cid] = []
        return row

    def get_conversation(self, user, cid):
        c = self.convs.get(cid)
        return c if c and c["user_id"] == user.id else None

    def update_conversation_title(self, user, cid, title):
        c = self.get_conversation(user, cid)
        if not c:
            return None
        c["title"] = title
        return c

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
            "metadata": metadata or {},
            "created_at": "2026-11-28T10:00:00Z",
        }
        self.msgs.setdefault(conversation_id, []).append(row)
        return row

    def load_langgraph_history(self, user, cid, max_turns=12):
        return [
            {"role": m["role"], "content": m["content"]}
            for m in self.list_messages(user, cid)[-max_turns:]
        ]

    def load_pending_context(self, user, cid):
        # Use the exact production load_pending_context logic against fake list_messages
        from app.database.conversation_store import load_pending_context as real_loader
        with patch("app.database.conversation_store.list_messages", side_effect=self.list_messages):
            return real_loader(user, cid)


def _tavily_for_state(queries):
    joined = " ".join(queries).lower()
    state = "Telangana" if "telangana" in joined else "Andhra Pradesh"
    return (
        [
            {
                "title": f"{state} Social Security Pension Portal",
                "url": f"https://pension.{ 'ts' if state == 'Telangana' else 'ap' }.gov.in",
                "content": f"Documents for pension application in {state}: Aadhaar card, age proof, income certificate, bank passbook.",
                "snippet": "Aadhaar, age proof, bank passbook",
                "score": 0.94,
                "official_domain": True,
            }
        ],
        [],
    )


def test_a_structured_location_submission_resumes_pending_query():
    """Test A: Ask pension question -> clarification -> POST /api/chat/location -> resumes original query."""
    from app.main import app

    store = _HandoffStore()
    app.dependency_overrides[get_current_user] = lambda: USER_A

    def fake_llm_json(sys_p, user_p, **kw):
        import json
        ctx = json.loads(user_p)
        if "user_selected_location_hint" in ctx:
            hint = ctx["user_selected_location_hint"]
            return {
                "is_government_related": True,
                "intent": "documents",
                "service": "pension application",
                "state_name": hint.get("state", ""),
                "district": hint.get("district", ""),
                "locality": "",
                "needs_clarification": False,
                "clarification": "",
                "search_queries": ["pension application documents Andhra Pradesh Anantapur"],
            }
        return {
            "is_government_related": True,
            "intent": "documents",
            "service": "pension application",
            "state_name": "",
            "district": "",
            "locality": "",
            "needs_clarification": True,
            "clarification": "Which state are you applying in?",
            "search_queries": [],
        }

    with (
        patch("app.api.chat.create_conversation", side_effect=store.create_conversation),
        patch("app.api.chat.get_conversation", side_effect=store.get_conversation),
        patch("app.api.chat.update_conversation_title", side_effect=store.update_conversation_title),
        patch("app.api.chat.save_message", side_effect=store.save_message),
        patch("app.api.chat.load_langgraph_history", side_effect=store.load_langgraph_history),
        patch("app.api.chat.load_pending_context", side_effect=store.load_pending_context),
        patch("app.graph.nodes.ask_llm_json", side_effect=fake_llm_json),
        patch("app.graph.nodes.run_tavily_search", side_effect=_tavily_for_state),
        patch("app.graph.nodes.fetch_page", return_value=""),
        patch("app.graph.nodes.ask_llm_text", return_value="For a pension in Andhra Pradesh (Anantapur), carry Aadhaar, age proof, and bank passbook [1]."),
    ):
        with TestClient(app) as client:
            r1 = client.post("/api/chat", json={"query": "What documents should I carry for a pension application?"})
            assert r1.status_code == 200
            assert r1.json()["needs_clarification"] is True
            cid = r1.json()["conversation_id"]

            r_loc = client.post(
                "/api/chat/location",
                json={
                    "conversation_id": cid,
                    "location_type": "service_jurisdiction",
                    "state": "Andhra Pradesh",
                    "district": "Anantapur",
                    "source": "manual_location_selector",
                },
            )
            assert r_loc.status_code == 200
            body = r_loc.json()
            assert body["location_confirmed"] is True
            assert body["service_state"] == "Andhra Pradesh"
            assert body["service_district"] == "Anantapur"
            assert body["resumed_chat"] is not None
            assert body["resumed_chat"]["needs_clarification"] is False
            assert "Andhra Pradesh" in body["resumed_chat"]["answer"]

    app.dependency_overrides.clear()


def test_b_c_d_natural_language_partial_location_and_persistence():
    """
    Tests B, C, D:
    - Natural language reply ("Andhra Pradesh") after clarification -> asks district if needed
    - Next reply ("Anantapur") combines with prior_state="Andhra Pradesh" & resumes original query
    - Pending context persists across separate requests (simulating browser refresh)
    """
    from app.main import app

    store = _HandoffStore()
    app.dependency_overrides[get_current_user] = lambda: USER_A

    def fake_llm_json(sys_p, user_p, **kw):
        import json
        ctx = json.loads(user_p)
        msg = ctx["current_message"].lower()
        if "anantapur" in msg:
            return {
                "is_government_related": True,
                "intent": "office_location",
                "service": "pension application",
                "state_name": "",  # LLM only extracts district from "Anantapur"
                "district": "Anantapur",
                "locality": "",
                "needs_clarification": False,
                "clarification": "",
                "search_queries": ["pension office Anantapur Andhra Pradesh"],
            }
        if "andhra pradesh" in msg:
            return {
                "is_government_related": True,
                "intent": "office_location",
                "service": "pension application",
                "state_name": "Andhra Pradesh",
                "district": "",
                "locality": "",
                "needs_clarification": False,
                "clarification": "",
                "search_queries": [],
            }
        return {
            "is_government_related": True,
            "intent": "office_location",
            "service": "pension application",
            "state_name": "",
            "district": "",
            "locality": "",
            "needs_clarification": True,
            "clarification": "Which state are you applying in?",
            "search_queries": [],
        }

    with (
        patch("app.api.chat.create_conversation", side_effect=store.create_conversation),
        patch("app.api.chat.get_conversation", side_effect=store.get_conversation),
        patch("app.api.chat.update_conversation_title", side_effect=store.update_conversation_title),
        patch("app.api.chat.save_message", side_effect=store.save_message),
        patch("app.api.chat.load_langgraph_history", side_effect=store.load_langgraph_history),
        patch("app.api.chat.load_pending_context", side_effect=store.load_pending_context),
        patch("app.graph.nodes.ask_llm_json", side_effect=fake_llm_json),
        patch("app.graph.nodes.run_tavily_search", side_effect=_tavily_for_state),
        patch("app.graph.nodes.fetch_page", return_value=""),
        patch("app.graph.nodes.ask_llm_text", return_value="Visit the Mandal Parishad / Ward Secretariat office in Anantapur, Andhra Pradesh [1]."),
    ):
        with TestClient(app) as client:
            r1 = client.post("/api/chat", json={"query": "Where do I apply for a pension application?"})
            cid = r1.json()["conversation_id"]
            assert r1.json()["needs_clarification"] is True

            # Partial location: only state provided -> asks for district
            r2 = client.post("/api/chat/continue", json={"conversation_id": cid, "query": "Andhra Pradesh"})
            assert r2.status_code == 200
            assert r2.json()["needs_clarification"] is True
            assert r2.json()["state_name"] == "Andhra Pradesh"
            assert "district" in r2.json()["answer"].lower()

            # Follow-up: only district provided -> combines with Andhra Pradesh & resumes original query
            r3 = client.post("/api/chat/continue", json={"conversation_id": cid, "query": "Anantapur"})
            assert r3.status_code == 200
            assert r3.json()["needs_clarification"] is False
            assert r3.json()["state_name"] == "Andhra Pradesh"
            assert r3.json()["district"] == "Anantapur"
            assert "Anantapur" in r3.json()["answer"]

    app.dependency_overrides.clear()


def test_e_and_f_conversation_isolation_and_location_switching():
    """
    Tests E & F:
    - Two separate conversations keep independent locations
    - Changing location on a conversation updates state deliberately
    """
    from app.main import app

    store = _HandoffStore()
    app.dependency_overrides[get_current_user] = lambda: USER_A

    def fake_llm_json(sys_p, user_p, **kw):
        import json
        ctx = json.loads(user_p)
        hint = ctx.get("user_selected_location_hint", {})
        state = hint.get("state") or ("Telangana" if "telangana" in ctx["current_message"].lower() else "Andhra Pradesh")
        return {
            "is_government_related": True,
            "intent": "documents",
            "service": "pension application",
            "state_name": state,
            "district": hint.get("district", ""),
            "locality": "",
            "needs_clarification": False,
            "clarification": "",
            "search_queries": [f"pension {state}"],
        }

    with (
        patch("app.api.chat.create_conversation", side_effect=store.create_conversation),
        patch("app.api.chat.get_conversation", side_effect=store.get_conversation),
        patch("app.api.chat.update_conversation_title", side_effect=store.update_conversation_title),
        patch("app.api.chat.save_message", side_effect=store.save_message),
        patch("app.api.chat.load_langgraph_history", side_effect=store.load_langgraph_history),
        patch("app.api.chat.load_pending_context", side_effect=store.load_pending_context),
        patch("app.graph.nodes.ask_llm_json", side_effect=fake_llm_json),
        patch("app.graph.nodes.run_tavily_search", side_effect=_tavily_for_state),
        patch("app.graph.nodes.fetch_page", return_value=""),
        patch("app.graph.nodes.ask_llm_text", return_value="Verified pension guidance [1]."),
    ):
        with TestClient(app) as client:
            c1 = client.post("/api/chat", json={"query": "Pension in Andhra Pradesh"}).json()["conversation_id"]
            c2 = client.post("/api/chat", json={"query": "Pension in Telangana"}).json()["conversation_id"]
            assert c1 != c2

            # Switch c1 to Telangana
            r_switch = client.post(
                "/api/chat/location",
                json={
                    "conversation_id": c1,
                    "location_type": "service_jurisdiction",
                    "state": "Telangana",
                    "district": "Hyderabad",
                    "source": "manual_location_selector",
                },
            )
            assert r_switch.status_code == 200
            assert r_switch.json()["service_state"] == "Telangana"
            assert r_switch.json()["service_district"] == "Hyderabad"

    app.dependency_overrides.clear()

