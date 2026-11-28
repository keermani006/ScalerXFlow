"""
tests/test_location_guardrails.py

Regression tests for strict location validation across the complete LangGraph
workflow, Tavily retrieval, answer generation, and My Visit Kit.
"""

from unittest.mock import patch

from app.graph.nodes import generate_answer, search_government_sources
from app.graph.workflow import queuemitra_graph
from app.services.visit_kit_generator import (
    InsufficientConversationError,
    generate_visit_kit_payload,
)


def test_1_and_2_no_location_income_certificate_asks_clarification_and_blocks_search():
    """
    Scenarios 1 & 2: User says 'I need an income certificate' with no location.
    Even if the LLM wrongly sets needs_clarification=False, backend guardrail
    must force clarification and NEVER call Tavily search.
    """
    llm_understand = {
        "is_government_related": True,
        "intent": "application",
        "service": "income certificate",
        "state_name": "",
        "district": "",
        "locality": "",
        "needs_clarification": False,  # Simulate LLM forgetting to ask!
        "clarification": "",
        "search_queries": ["income certificate apply"],
    }

    with (
        patch("app.graph.nodes.ask_llm_json", return_value=llm_understand),
        patch("app.graph.nodes.run_tavily_search") as mock_search,
    ):
        result = queuemitra_graph.invoke({"query": "I need an income certificate.", "history": []})

    mock_search.assert_not_called()
    assert result["needs_clarification"] is True
    assert result["service_state"] is None
    assert result["location_confirmed"] is False
    assert "state" in result["answer"].lower()


def test_3_user_provides_state_uses_confirmed_state():
    """Scenario 3: User provides state ('Andhra Pradesh') -> confirmed & searched."""
    llm_understand = {
        "is_government_related": True,
        "intent": "application",
        "service": "ration card",
        "state_name": "Andhra Pradesh",
        "district": "",
        "locality": "",
        "needs_clarification": False,
        "clarification": "",
        "search_queries": ["ration card apply Andhra Pradesh site:ap.gov.in"],
    }
    tavily_hits = [
        {
            "title": "AP Civil Supplies",
            "url": "https://civilsupplies.ap.gov.in/ration-card",
            "content": "Apply for a new ration card in Andhra Pradesh via Grama/Ward Sachivalayam or the AP Civil Supplies portal. Carry Aadhaar and address proof.",
            "snippet": "Apply via Sachivalayam",
            "score": 0.9,
            "official_domain": True,
        }
    ]

    with (
        patch("app.graph.nodes.ask_llm_json", return_value=llm_understand),
        patch("app.graph.nodes.run_tavily_search", return_value=(tavily_hits, [])) as mock_search,
        patch("app.graph.nodes.fetch_page", return_value=""),
        patch("app.graph.nodes.ask_llm_text", return_value="Apply via Grama/Ward Sachivalayam in Andhra Pradesh [1]."),
    ):
        result = queuemitra_graph.invoke({
            "query": "Andhra Pradesh",
            "history": [
                {"role": "user", "content": "How do I apply for a ration card?"},
                {"role": "assistant", "content": "Which state are you applying in?"},
            ],
        })

    mock_search.assert_called_once()
    assert result["service_state"] == "Andhra Pradesh"
    assert result["location_confirmed"] is True
    assert result["location_source"] == "conversation_history" or result["location_source"] == "user_message"
    assert "Andhra Pradesh" in result["answer"]


def test_4_service_requires_district_but_only_state_known_asks_district():
    """Scenario 4: User asks where the Tahsildar office is with only state known -> asks for district."""
    llm_understand = {
        "is_government_related": True,
        "intent": "office_location",
        "service": "income certificate",
        "state_name": "Andhra Pradesh",
        "district": "",
        "locality": "",
        "needs_clarification": False,
        "clarification": "",
        "search_queries": ["tahsildar office Andhra Pradesh"],
    }

    with (
        patch("app.graph.nodes.ask_llm_json", return_value=llm_understand),
        patch("app.graph.nodes.run_tavily_search") as mock_search,
    ):
        result = queuemitra_graph.invoke({
            "query": "Where is the Tahsildar office for income certificate in Andhra Pradesh?",
            "history": [],
        })

    mock_search.assert_not_called()
    assert result["needs_clarification"] is True
    assert result["service_state"] == "Andhra Pradesh"
    assert result["service_district"] is None
    assert "district" in result["answer"].lower()


def test_6_current_location_differs_from_service_jurisdiction():
    """Scenario 6: Current location is Chennai, service jurisdiction is Anantapur, AP."""
    llm_understand = {
        "is_government_related": True,
        "intent": "application",
        "service": "income certificate",
        "state_name": "Andhra Pradesh",
        "district": "Anantapur",
        "locality": "",
        "needs_clarification": False,
        "clarification": "",
        "search_queries": ["income certificate Anantapur Andhra Pradesh"],
    }

    with (
        patch("app.graph.nodes.ask_llm_json", return_value=llm_understand),
        patch("app.graph.nodes.run_tavily_search", return_value=([], [])),
    ):
        result = queuemitra_graph.invoke({
            "query": "I currently live in Chennai, but I need an income certificate in Anantapur, Andhra Pradesh.",
            "current_location": "Chennai, Tamil Nadu",
            "history": [],
        })

    assert result["service_state"] == "Andhra Pradesh"
    assert result["service_district"] == "Anantapur"
    assert result["location_source"] == "user_message"


def test_8_and_9_llm_hallucinates_location_blocked_by_validator():
    """
    Scenarios 8 & 9: LLM hallucinates 'Telangana' even though user never mentioned it
    and no hint/history contains it. Backend validator must strip it and ask clarification.
    """
    llm_hallucinating = {
        "is_government_related": True,
        "intent": "application",
        "service": "income certificate",
        "state_name": "Telangana",  # Hallucinated!
        "district": "Hyderabad",    # Hallucinated!
        "locality": "",
        "needs_clarification": False,
        "clarification": "",
        "search_queries": ["income certificate Telangana"],
    }

    with (
        patch("app.graph.nodes.ask_llm_json", return_value=llm_hallucinating),
        patch("app.graph.nodes.run_tavily_search") as mock_search,
    ):
        result = queuemitra_graph.invoke({"query": "How do I apply for an income certificate?", "history": []})

    mock_search.assert_not_called()
    assert result["service_state"] is None
    assert result["service_district"] is None
    assert result["location_confirmed"] is False
    assert result["needs_clarification"] is True


def test_direct_node_guardrails_block_unconfirmed_search_and_answer():
    """Verify search_government_sources and generate_answer refuse unconfirmed state."""
    unconfirmed_state = {
        "query": "How to apply for caste certificate?",
        "service": "caste certificate",
        "is_national_service": False,
        "location_confirmed": False,
        "service_state": None,
        "sources": [{"title": "Random State", "url": "https://example.gov.in", "official_domain": True, "score": 0.8, "content": "Random state procedure " * 10}],
    }
    search_out = search_government_sources(unconfirmed_state)
    assert search_out["sources"] == []

    answer_out = generate_answer(unconfirmed_state)
    assert answer_out["needs_clarification"] is True
    assert "state" in answer_out["answer"].lower()


def test_10_visit_kit_without_jurisdiction_requests_clarification():
    """Scenario 10: Visit Kit generation without confirmed state/district raises InsufficientConversationError."""
    messages = [
        {"role": "user", "content": "I need an income certificate."},
        {
            "role": "assistant",
            "content": "Here is general info.",
            "metadata": {"status": "ok", "service": "income certificate", "state_name": None, "district": None},
        },
    ]
    try:
        generate_visit_kit_payload(messages)
        assert False, "Expected InsufficientConversationError when state/district is missing"
    except InsufficientConversationError as exc:
        assert "state" in str(exc).lower() or "district" in str(exc).lower()


def test_11_user_changes_service_jurisdiction_updates_state():
    """Scenario 11: User switches jurisdiction from Tamil Nadu to Karnataka."""
    llm_understand = {
        "is_government_related": True,
        "intent": "application",
        "service": "income certificate",
        "state_name": "Karnataka",
        "district": "",
        "locality": "",
        "needs_clarification": False,
        "clarification": "",
        "search_queries": ["income certificate Karnataka Nadakacheri"],
    }

    with (
        patch("app.graph.nodes.ask_llm_json", return_value=llm_understand),
        patch("app.graph.nodes.run_tavily_search", return_value=([], [])),
    ):
        result = queuemitra_graph.invoke({
            "query": "Actually I need it in Karnataka, not Tamil Nadu.",
            "hint_state": "Tamil Nadu",
            "history": [{"role": "user", "content": "Income certificate in Tamil Nadu"}],
        })

    assert result["service_state"] == "Karnataka"
    assert result["location_source"] == "user_message"


def test_12_nationally_applicable_service_allowed_without_state():
    """Scenario 12: Aadhaar address update is nationally applicable and proceeds without state."""
    llm_understand = {
        "is_government_related": True,
        "intent": "procedure",
        "service": "Aadhaar address update",
        "state_name": "",
        "district": "",
        "locality": "",
        "needs_clarification": False,
        "clarification": "",
        "search_queries": ["Aadhaar address update online UIDAI official"],
    }
    tavily_hits = [
        {
            "title": "UIDAI MyAadhaar",
            "url": "https://myaadhaar.uidai.gov.in",
            "content": "Update your Aadhaar address online at myaadhaar.uidai.gov.in from anywhere in India using a valid proof of address document.",
            "snippet": "Update Aadhaar address online",
            "score": 0.95,
            "official_domain": True,
        }
    ]

    with (
        patch("app.graph.nodes.ask_llm_json", return_value=llm_understand),
        patch("app.graph.nodes.run_tavily_search", return_value=(tavily_hits, [])) as mock_search,
        patch("app.graph.nodes.fetch_page", return_value=""),
        patch("app.graph.nodes.ask_llm_text", return_value="Update your address online at myaadhaar.uidai.gov.in [1]."),
    ):
        result = queuemitra_graph.invoke({
            "query": "How do I update my address in Aadhaar?",
            "history": [],
        })

    mock_search.assert_called_once()
    assert result["is_national_service"] is True
    assert result["needs_clarification"] is False
    assert "myaadhaar" in result["answer"].lower()
