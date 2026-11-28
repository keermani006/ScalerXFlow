"""
tests/test_visit_kit.py — Tests for My Visit Kit (Scenarios A, B, C, D).
"""

import uuid
from unittest.mock import patch
from fastapi.testclient import TestClient

from app.core.auth import AuthenticatedUser, get_current_user
from app.services.visit_kit_generator import (
    InsufficientConversationError,
    generate_visit_kit_payload,
)

USER_A = AuthenticatedUser(id="11111111-1111-1111-1111-111111111111", email="a@example.com", access_token="tok-a")
USER_B = AuthenticatedUser(id="22222222-2222-2222-2222-222222222222", email="b@example.com", access_token="tok-b")


def test_scenario_a_income_certificate_retains_location_and_no_fabricated_coords():
    messages = [
        {"role": "user", "content": "I need an income certificate in Andhra Pradesh, Anantapur, Bukkaraya Samudram."},
        {
            "role": "assistant",
            "content": "Apply at the Tahsildar office or MeeSeva centre in Bukkaraya Samudram, Anantapur [1]. Carry Aadhaar card and Ration card [1]. Fee not confirmed.",
            "sources": [{"title": "AP MeeSeva", "url": "https://ap.meeseva.gov.in", "official_domain": True, "score": 0.9}],
            "metadata": {
                "status": "ok",
                "service": "income certificate",
                "state_name": "Andhra Pradesh",
                "district": "Anantapur",
                "locality": "Bukkaraya Samudram",
            },
        },
    ]

    mock_llm_json = {
        "title": "Income Certificate — Bukkaraya Samudram, Anantapur",
        "service": {
            "name": "Income Certificate",
            "state": "Andhra Pradesh",
            "district": "Anantapur",
            "locality": "Bukkaraya Samudram",
            "delivery_mode": "online_and_in_person",
        },
        "summary": "Guidance for obtaining an income certificate in Bukkaraya Samudram, Anantapur.",
        "destination": {
            "office_name": "Tahsildar Office / MeeSeva Centre",
            "office_type": "Revenue Office",
            "department": "Revenue Department",
            "state": "Andhra Pradesh",
            "district": "Anantapur",
            "locality": "Bukkaraya Samudram",
            "address": None,
            "latitude": None,
            "longitude": None,
            "contact": None,
            "office_hours": None,
            "verification_status": "category_only",
            "confirmation_note": "Confirm exact MeeSeva branch address in Bukkaraya Samudram.",
        },
        "documents": [
            {
                "item_name": "Aadhaar Card",
                "verification_status": "verified",
                "explanation": "Identity proof",
                "why_needed": "Cited in [1]",
                "requirement_level": "mandatory",
                "original_required": "unknown",
                "photocopy_required": "unknown",
                "copy_count": None,
                "source_ref": "[1]",
            }
        ],
        "pre_visit_checklist": [
            {
                "item_name": "Confirm exact application fee",
                "verification_status": "needs_confirmation",
                "explanation": "Fee not confirmed in sources.",
            }
        ],
        "application_steps": ["Visit MeeSeva centre or Tahsildar office.", "Submit documents and keep acknowledgement."],
        "uncertainties": ["Exact street address not verified.", "Application fee not confirmed."],
    }

    with (
        patch("app.services.visit_kit_generator.ask_llm_json", return_value=mock_llm_json),
        patch("app.services.visit_kit_generator.run_tavily_search", return_value=([], [])),
    ):
        kit = generate_visit_kit_payload(messages)

    assert kit["service_data"]["state"] == "Andhra Pradesh"
    assert kit["service_data"]["district"] == "Anantapur"
    assert kit["service_data"]["locality"] == "Bukkaraya Samudram"
    assert kit["destination_data"]["address"] is None
    assert kit["destination_data"]["latitude"] is None
    assert kit["destination_data"]["longitude"] is None
    assert kit["destination_data"]["verification_status"] == "category_only"
    assert len(kit["uncertainties"]) >= 1


def test_scenario_b_driving_licence_renewal():
    messages = [
        {"role": "user", "content": "Where can I renew my driving licence in Maharashtra?"},
        {
            "role": "assistant",
            "content": "Renew via Parivahan Sewa or your local RTO in Maharashtra [1]. Carry existing DL and Form 1A if age 40+ [1].",
            "sources": [{"title": "Parivahan", "url": "https://parivahan.gov.in", "official_domain": True, "score": 0.95}],
            "metadata": {"status": "ok", "service": "driving licence renewal", "state_name": "Maharashtra"},
        },
    ]

    mock_llm_json = {
        "title": "Driving Licence Renewal — Maharashtra",
        "service": {"name": "Driving Licence Renewal", "state": "Maharashtra", "delivery_mode": "online_and_in_person"},
        "summary": "Renew your driving licence via Parivahan Sewa or local RTO.",
        "destination": {
            "office_name": "Regional Transport Office (RTO)",
            "office_type": "Transport Authority",
            "department": "Transport Department",
            "state": "Maharashtra",
            "address": None,
            "latitude": None,
            "longitude": None,
            "verification_status": "category_only",
        },
        "documents": [
            {
                "item_name": "Form 1A Medical Certificate",
                "verification_status": "conditional",
                "explanation": "Required if applicant is 40 years or older",
                "requirement_level": "conditional",
                "source_ref": "[1]",
            }
        ],
        "pre_visit_checklist": [],
        "application_steps": ["Apply on Parivahan Sewa.", "Visit RTO if biometrics are required."],
        "uncertainties": ["Exact renewal fee and slot availability should be confirmed on Parivahan."],
    }

    with (
        patch("app.services.visit_kit_generator.ask_llm_json", return_value=mock_llm_json),
        patch("app.services.visit_kit_generator.run_tavily_search", return_value=([], [])),
    ):
        kit = generate_visit_kit_payload(messages)

    assert "RTO" in kit["destination_data"]["office_name"]
    assert kit["checklist_items"][0]["metadata"]["requirement_level"] == "conditional"


def test_scenario_c_insufficient_conversation_raises():
    messages = [
        {"role": "user", "content": "I need a certificate."},
        {
            "role": "assistant",
            "content": "Which certificate and state do you need?",
            "metadata": {"status": "clarification_needed", "needs_clarification": True},
        },
    ]
    try:
        generate_visit_kit_payload(messages)
        assert False, "Expected InsufficientConversationError"
    except InsufficientConversationError:
        pass


def test_scenario_d_visit_kit_persistence_and_isolation():
    from app.main import app

    kits_db = {}
    items_db = {}

    def fake_create_visit_kit(user, conversation_id, **kwargs):
        kid = str(uuid.uuid4())
        items = []
        for idx, it in enumerate(kwargs["checklist_items"]):
            iid = str(uuid.uuid4())
            item_row = {
                "id": iid,
                "visit_kit_id": kid,
                "user_id": user.id,
                "item_type": it["item_type"],
                "item_name": it["item_name"],
                "is_completed": False,
                "verification_status": it["verification_status"],
                "metadata": it["metadata"],
                "sort_order": idx,
            }
            items_db[iid] = item_row
            items.append(item_row)
        kit = {
            "id": kid,
            "user_id": user.id,
            "conversation_id": conversation_id,
            "title": kwargs["title"],
            "service_name": kwargs["service_name"],
            "service": kwargs["service_data"],
            "destination": kwargs["destination_data"],
            "summary": kwargs["preparation_data"]["summary"],
            "application_steps": kwargs["preparation_data"]["application_steps"],
            "uncertainties": kwargs["uncertainties"],
            "sources": kwargs["sources"],
            "checklist_items": items,
            "created_at": "2026-11-27T10:00:00Z",
            "updated_at": "2026-11-27T10:00:00Z",
        }
        kits_db[kid] = kit
        return kit

    def fake_get_kit(user, kid):
        k = kits_db.get(kid)
        return k if k and k["user_id"] == user.id else None

    def fake_toggle(user, visit_kit_id, item_id, is_completed):
        k = fake_get_kit(user, visit_kit_id)
        if not k:
            return None
        it = items_db.get(item_id)
        if not it or it["visit_kit_id"] != visit_kit_id:
            return None
        it["is_completed"] = is_completed
        return it

    def fake_delete(user, kid):
        if not fake_get_kit(user, kid):
            return False
        del kits_db[kid]
        return True

    conv_id = str(uuid.uuid4())
    app.dependency_overrides[get_current_user] = lambda: USER_A

    with (
        patch("app.api.visit_kits.get_conversation", return_value={"id": conv_id, "user_id": USER_A.id}),
        patch("app.api.visit_kits.list_messages", return_value=[]),
        patch(
            "app.api.visit_kits.generate_visit_kit_payload",
            return_value={
                "title": "Income Certificate — Anantapur",
                "service_name": "Income Certificate",
                "service_data": {"name": "Income Certificate", "state": "Andhra Pradesh", "district": "Anantapur", "delivery_mode": "in_person"},
                "destination_data": {"office_name": "Tahsildar Office", "office_type": "Revenue", "department": "Revenue", "verification_status": "category_only"},
                "preparation_data": {"summary": "Summary", "application_steps": ["Step 1"]},
                "uncertainties": ["Address unverified"],
                "sources": [],
                "checklist_items": [
                    {"item_type": "document", "item_name": "Aadhaar Card", "verification_status": "verified", "metadata": {}}
                ],
            },
        ),
        patch("app.api.visit_kits.create_visit_kit", side_effect=fake_create_visit_kit),
        patch("app.api.visit_kits.get_visit_kit", side_effect=fake_get_kit),
        patch("app.api.visit_kits.toggle_checklist_item", side_effect=fake_toggle),
        patch("app.api.visit_kits.delete_visit_kit", side_effect=fake_delete),
    ):
        with TestClient(app) as client:
            r_gen = client.post("/api/visit-kits/generate", json={"conversation_id": conv_id})
            assert r_gen.status_code == 201
            kit_id = r_gen.json()["id"]
            item_id = r_gen.json()["checklist_items"][0]["id"]

            # Toggle checklist persistence
            r_tog = client.patch(f"/api/visit-kits/{kit_id}/checklist/{item_id}", json={"is_completed": True})
            assert r_tog.status_code == 200
            assert r_tog.json()["is_completed"] is True

            # User B isolation
            app.dependency_overrides[get_current_user] = lambda: USER_B
            assert client.get(f"/api/visit-kits/{kit_id}").status_code == 404
            assert client.patch(f"/api/visit-kits/{kit_id}/checklist/{item_id}", json={"is_completed": False}).status_code == 404
            assert client.delete(f"/api/visit-kits/{kit_id}").status_code == 404

    app.dependency_overrides.clear()



def test_stage2_targeted_enrichment_fills_address_and_preserves_missing_hours():
    messages = [
        {"role": "user", "content": "Income certificate in Anantapur, Andhra Pradesh."},
        {
            "role": "assistant",
            "content": "Apply at Tahsildar office or MeeSeva in Anantapur [1].",
            "sources": [{"title": "AP MeeSeva", "url": "https://ap.meeseva.gov.in", "official_domain": True, "score": 0.9}],
            "metadata": {"status": "ok", "service": "income certificate", "state_name": "Andhra Pradesh", "district": "Anantapur"},
        },
    ]

    stage1_json = {
        "title": "Income Certificate — Anantapur",
        "service": {"name": "Income Certificate", "state": "Andhra Pradesh", "district": "Anantapur", "delivery_mode": "in_person"},
        "destination": {"office_name": "Tahsildar Office, Anantapur", "office_type": "Revenue", "department": "Revenue", "address": None, "office_hours": None, "verification_status": "category_only"},
        "documents": [],
        "pre_visit_checklist": [],
        "application_steps": ["Visit Tahsildar office."],
        "uncertainties": [],
    }
    stage2_json = {
        "office_name": "Tahsildar Office, Anantapur Urban",
        "address": "Subhash Road, Anantapur, Andhra Pradesh 515001",
        "contact": None,
        "office_hours": None,
        "verification_status": "verified",
        "remaining_uncertainties": [],
    }
    tavily_results = [
        {
            "title": "Anantapur District Revenue Directory",
            "url": "https://ananthapuramu.ap.gov.in/revenue-offices",
            "content": "Tahsildar Office, Anantapur Urban, Subhash Road, Anantapur, Andhra Pradesh 515001.",
            "snippet": "Subhash Road, Anantapur",
            "score": 0.91,
            "official_domain": True,
        }
    ]

    with (
        patch("app.services.visit_kit_generator.ask_llm_json", side_effect=[stage1_json, stage2_json]),
        patch("app.services.visit_kit_generator.run_tavily_search", return_value=(tavily_results, [])),
    ):
        kit = generate_visit_kit_payload(messages)

    assert kit["destination_data"]["address"] == "Subhash Road, Anantapur, Andhra Pradesh 515001"
    assert kit["destination_data"]["verification_status"] == "verified"
    assert kit["destination_data"]["office_hours"] is None
    assert any("Opening hours could not be confirmed" in u for u in kit["uncertainties"])
    assert any(s["url"] == "https://ananthapuramu.ap.gov.in/revenue-offices" and s.get("retrieved_at") for s in kit["sources"])


def test_location_api_reverse_and_search():
    from app.main import app

    app.dependency_overrides[get_current_user] = lambda: USER_A
    mock_resp = type(
        "Resp",
        (),
        {
            "raise_for_status": lambda self: None,
            "json": lambda self: {
                "address": {"village": "Bukkaraya Samudram", "state_district": "Anantapur District", "state": "Andhra Pradesh", "postcode": "515701"}
            },
        },
    )()
    mock_search_resp = type(
        "Resp",
        (),
        {
            "raise_for_status": lambda self: None,
            "json": lambda self: [
                {"address": {"village": "Bukkaraya Samudram", "state_district": "Anantapur District", "state": "Andhra Pradesh", "postcode": "515701"}}
            ],
        },
    )()

    with patch("app.api.location.requests.get", side_effect=[mock_resp, mock_search_resp]):
        with TestClient(app) as client:
            r1 = client.get("/api/location/reverse?lat=14.69&lon=77.63")
            assert r1.status_code == 200
            assert r1.json()["district"] == "Anantapur"
            assert r1.json()["state"] == "Andhra Pradesh"

            r2 = client.get("/api/location/search?q=Bukkaraya+Samudram")
            assert r2.status_code == 200
            assert len(r2.json()) == 1
            assert r2.json()[0]["locality"] == "Bukkaraya Samudram"

    app.dependency_overrides.clear()
