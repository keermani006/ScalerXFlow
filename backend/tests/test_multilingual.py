"""
tests/test_multilingual.py

Tests Scenarios A–F for QueueMitra's voice-first & multilingual architecture
(English, Telugu, Hindi, mixed-language, language switching, and Visit Kit translation).
"""

import uuid
from unittest.mock import patch
from fastapi.testclient import TestClient

from app.core.auth import AuthenticatedUser, get_current_user
from app.graph.workflow import queuemitra_graph
from app.services.language import (
    detect_language_details,
    detect_message_language,
    resolve_languages,
)
from app.services.visit_kit_generator import (
    generate_visit_kit_payload,
    translate_visit_kit_payload,
)

USER_A = AuthenticatedUser(id="11111111-1111-1111-1111-111111111111", email="a@example.com", access_token="tok-a")


def test_language_detection_english_telugu_hindi_mixed_and_short_fallback():
    # English
    lang, conf = detect_message_language("How do I apply for an income certificate?", "en")
    assert lang == "en" and conf in ("medium", "high")
    # Telugu script
    assert detect_message_language("నాకు ఆదాయ ధృవీకరణ పత్రం కావాలి", "en") == ("te", "high")
    # Hindi script
    assert detect_message_language("मुझे आय प्रमाण पत्र बनवाना है", "en") == ("hi", "high")
    # Mixed Hinglish
    lang, conf = detect_message_language("mujhe apna jaati praman patra banwana hai", "en")
    assert lang == "hi" and conf in ("medium", "high")
    # Mixed Tenglish
    lang, conf = detect_message_language("naaku income certificate kavali ekkada apply cheyali", "en")
    assert lang == "te" and conf in ("medium", "high")
    # Short uncertain inputs (PIN code, single city name) -> fall back to preferred_language
    assert detect_message_language("515001", "te") == ("te", "low")
    assert detect_message_language("Anantapur", "hi") == ("hi", "low")


def test_scenario_b_and_c_preserves_original_telugu_and_hindi_input():
    telugu_query = "నాకు ఆదాయ ధృవీకరణ పత్రం కావాలి. ఆంధ్రప్రదేశ్, అనంతపురం."
    hindi_query = "मुझे आय प्रमाण पत्र बनवाना है। उत्तर प्रदेश, लखनऊ।"

    for q, expected_lang, state_name, district_name in [
        (telugu_query, "te", "ఆంధ్రప్రదేశ్", "అనంతపురం"),
        (hindi_query, "hi", "उत्तर प्रदेश", "लखनऊ"),
    ]:
        langs = resolve_languages(q, preferred_language=expected_lang)
        assert langs.detected_language == expected_lang
        assert langs.response_language == expected_lang

        llm_understand = {
            "is_government_related": True,
            "intent": "application",
            "service": "income certificate",
            "state_name": state_name,
            "district": district_name,
            "locality": "",
            "needs_clarification": False,
            "clarification": "",
            "search_queries": ["income certificate application official portal"],
        }
        tavily_hits = [
            {
                "title": "State e-District Portal",
                "url": "https://edistrict.gov.in",
                "content": "Apply for income certificate online or at local citizen service centre with Aadhaar and Ration card.",
                "snippet": "Apply online with Aadhaar",
                "score": 0.92,
                "official_domain": True,
            }
        ]

        with (
            patch("app.graph.nodes.ask_llm_json", return_value=llm_understand),
            patch("app.graph.nodes.run_tavily_search", return_value=(tavily_hits, [])),
            patch("app.graph.nodes.fetch_page", return_value=""),
            patch("app.graph.nodes.ask_llm_text", return_value=f"Verified response in {expected_lang} [1]."),
        ):
            res = queuemitra_graph.invoke({
                "query": q,
                "original_user_query": q,
                "preferred_language": expected_lang,
                "detected_language": langs.detected_language,
                "response_language": langs.response_language,
                "history": [],
            })

        assert res["original_user_query"] == q
        assert res["detected_language"] == expected_lang
        assert res["response_language"] == expected_lang
        assert expected_lang in res["answer"]


def test_scenario_d_language_switching_mid_conversation():
    """Start in Telugu -> switch to English -> switch to Hindi while keeping context."""
    # Turn 1: Telugu
    r1 = resolve_languages("నాకు ఆదాయ ధృవీకరణ పత్రం కావాలి", preferred_language="te")
    assert r1.response_language == "te"

    # Turn 2: User switches to English naturally
    r2 = resolve_languages("Actually, what documents do I need for this?", preferred_language="te")
    assert r2.detected_language == "en"
    assert r2.response_language == "en"

    # Turn 3: User switches to Hindi naturally
    r3 = resolve_languages("क्या मैं इसे ऑनलाइन आवेदन कर सकता हूँ?", preferred_language="te")
    assert r3.detected_language == "hi"
    assert r3.response_language == "hi"


def test_scenario_f_visit_kit_multilingual_and_in_place_switch():
    messages = [
        {"role": "user", "content": "నాకు ఆదాయ ధృవీకరణ పత్రం కావాలి, ఆంధ్రప్రదేశ్, అనంతపురం."},
        {
            "role": "assistant",
            "content": "అనంతపురం MeeSeva లేదా Tahsildar కార్యాలయంలో దరఖాస్తు చేయండి [1]. Aadhaar Card తీసుకెళ్ళండి [1].",
            "sources": [{"title": "AP MeeSeva", "url": "https://ap.meeseva.gov.in", "official_domain": True, "score": 0.9}],
            "metadata": {"status": "ok", "service": "income certificate", "state_name": "Andhra Pradesh", "district": "Anantapur"},
        },
    ]

    telugu_kit_json = {
        "title": "ఆదాయ ధృవీకరణ పత్రం — అనంతపురం",
        "service": {"name": "Income Certificate", "state": "Andhra Pradesh", "district": "Anantapur", "delivery_mode": "online_and_in_person"},
        "summary": "అనంతపురంలో ఆదాయ ధృవీకరణ పత్రం కోసం మార్గదర్శి.",
        "destination": {"office_name": "Tahsildar Office / MeeSeva", "office_type": "Revenue", "department": "Revenue Department", "verification_status": "category_only"},
        "documents": [{"item_name": "Aadhaar Card (ఆధార్ కార్డు)", "verification_status": "verified", "explanation": "గుర్తింపు పత్రం", "requirement_level": "mandatory", "source_ref": "[1]"}],
        "pre_visit_checklist": [],
        "application_steps": ["MeeSeva కేంద్రానికి వెళ్ళండి."],
        "uncertainties": ["కార్యాలయ చిరునామా నిర్ధారించబడలేదు."],
    }

    with (
        patch("app.services.visit_kit_generator.ask_llm_json", return_value=telugu_kit_json),
        patch("app.services.visit_kit_generator.run_tavily_search", return_value=([], [])),
    ):
        kit = generate_visit_kit_payload(messages, language="te")

    assert kit["preparation_data"]["language"] == "te"
    assert "ఆదాయ ధృవీకరణ" in kit["title"]

    # Now switch existing kit to Hindi while preserving checklist item ID & completion
    existing_kit = {
        "id": str(uuid.uuid4()),
        "title": kit["title"],
        "summary": kit["preparation_data"]["summary"],
        "destination": kit["destination_data"],
        "application_steps": kit["preparation_data"]["application_steps"],
        "uncertainties": kit["uncertainties"],
        "checklist_items": [
            {
                "id": "chk-1",
                "item_name": "Aadhaar Card (ఆధార్ కార్డు)",
                "is_completed": True,
                "metadata": {"explanation": "గుర్తింపు పత్రం"},
            }
        ],
    }
    hindi_translation = {
        "title": "आय प्रमाण पत्र — अनंतपुर",
        "summary": "अनंतपुर में आय प्रमाण पत्र के लिए मार्गदर्शिका।",
        "office_name": "Tahsildar Office / MeeSeva",
        "department": "Revenue Department",
        "confirmation_note": None,
        "application_steps": ["MeeSeva केंद्र पर जाएं।"],
        "uncertainties": ["कार्यालय का सटीक पता सत्यापित नहीं है।"],
        "checklist_items": [
            {"id": "chk-1", "item_name": "Aadhaar Card (आधार कार्ड)", "explanation": "पहचान प्रमाण", "why_needed": ""}
        ],
    }

    with patch("app.services.visit_kit_generator.ask_llm_json", return_value=hindi_translation):
        translated = translate_visit_kit_payload(existing_kit, "hi")

    assert translated["preparation_data"]["language"] == "hi"
    assert translated["title"] == "आय प्रमाण पत्र — अनंतपुर"
    assert translated["updated_items"][0]["id"] == "chk-1"
    assert "आधार कार्ड" in translated["updated_items"][0]["item_name"]


def test_visit_kit_infers_telugu_from_conversation_even_with_en_default():
    """Test A: Telugu conversation generates Telugu Visit Kit even if UI passes language='en'."""
    from unittest.mock import patch
    from app.services.visit_kit_generator import generate_visit_kit_payload

    messages = [
        {
            "role": "user",
            "content": "అనంతపురంలో ఆదాయ ధృవీకరణ పత్రం ఎలా పొందాలి?",
            "metadata": {"detected_language": "te", "preferred_language": "te"},
        },
        {
            "role": "assistant",
            "content": "ఆదాయ ధృవీకరణ పత్రం కోసం MeeSeva లేదా తహశీల్దార్ కార్యాలయాన్ని సంప్రదించండి.",
            "metadata": {
                "status": "ok",
                "service": "Income Certificate",
                "state_name": "Andhra Pradesh",
                "district": "Anantapur",
                "response_language": "te",
                "sources": [{"title": "AP MeeSeva", "url": "https://ap.meeseva.gov.in", "official_domain": True}],
            },
        },
    ]

    telugu_llm_kit = {
        "title": "ఆదాయ ధృవీకరణ పత్రం — అనంతపురం విజిట్ కిట్",
        "service": {
            "name": "Income Certificate",
            "state": "Andhra Pradesh",
            "district": "Anantapur",
            "delivery_mode": "online_and_in_person",
        },
        "summary": "అనంతపురంలో ఆదాయ ధృవీకరణ పత్రం కోసం తయారీ ప్రణాళిక.",
        "destination": {
            "office_name": "Tahsildar Office / MeeSeva Centre",
            "office_type": "Revenue Office",
            "department": "Revenue Department",
            "verification_status": "category_only",
        },
        "documents": [
            {
                "item_name": "Aadhaar Card (ఆధార్ కార్డు)",
                "requirement_level": "mandatory",
                "verification_status": "verified",
                "explanation": "గుర్తింపు రుజువు కోసం అవసరం.",
            }
        ],
        "pre_visit_checklist": [],
        "application_steps": ["సమీప MeeSeva కేంద్రానికి వెళ్లండి."],
        "uncertainties": ["ఖచ్చితమైన చిరునామా నిర్ధారించబడలేదు."],
    }

    captured_prompts = []

    def fake_ask_llm_json(system_prompt, user_prompt, **kwargs):
        captured_prompts.append(system_prompt)
        return telugu_llm_kit

    with patch("app.services.visit_kit_generator.ask_llm_json", side_effect=fake_ask_llm_json), \
         patch("app.services.visit_kit_generator.run_tavily_search", return_value=([], False)):
        kit = generate_visit_kit_payload(messages, language="en")

    assert kit["preparation_data"]["language"] == "te"
    assert "ఆదాయ ధృవీకరణ పత్రం" in kit["title"]
    assert any("Telugu" in p or "తెలుగు" in p for p in captured_prompts)


def test_visit_kit_infers_hindi_from_conversation():
    """Test B: Hindi conversation generates Hindi Visit Kit when language is omitted."""
    from unittest.mock import patch
    from app.services.visit_kit_generator import generate_visit_kit_payload

    messages = [
        {
            "role": "user",
            "content": "मुझे लखनऊ में आय प्रमाण पत्र बनवाना है",
            "metadata": {"detected_language": "hi"},
        },
        {
            "role": "assistant",
            "content": "आय प्रमाण पत्र के लिए ई-डिस्ट्रिक्ट पोर्टल या तहसील कार्यालय जाएं।",
            "metadata": {
                "status": "ok",
                "service": "Income Certificate",
                "state_name": "Uttar Pradesh",
                "district": "Lucknow",
                "response_language": "hi",
            },
        },
    ]

    hindi_llm_kit = {
        "title": "आय प्रमाण पत्र — लखनऊ विज़िट किट",
        "service": {"name": "Income Certificate", "state": "Uttar Pradesh", "district": "Lucknow", "delivery_mode": "online_and_in_person"},
        "summary": "लखनऊ में आय प्रमाण पत्र के लिए तैयारी योजना।",
        "destination": {"office_name": "Tehsil Office / e-District", "office_type": "Revenue", "department": "Revenue", "verification_status": "category_only"},
        "documents": [],
        "pre_visit_checklist": [],
        "application_steps": ["तहसील कार्यालय या जनसेवा केंद्र जाएं।"],
        "uncertainties": [],
    }

    with patch("app.services.visit_kit_generator.ask_llm_json", return_value=hindi_llm_kit), \
         patch("app.services.visit_kit_generator.run_tavily_search", return_value=([], False)):
        kit = generate_visit_kit_payload(messages, language=None)

    assert kit["preparation_data"]["language"] == "hi"
    assert "आय प्रमाण पत्र" in kit["title"]


def test_visit_kit_stage2_enrichment_uses_target_language():
    """Stage 2 enrichment passes target language instruction and localizes pre-visit items."""
    from unittest.mock import patch
    from app.models.visit_kit_schemas import VisitKitDestination, VisitKitServiceInfo
    from app.services.visit_kit_generator import _enrich_missing_visit_details

    service_info = VisitKitServiceInfo(
        name="Income Certificate",
        state="Andhra Pradesh",
        district="Anantapur",
        delivery_mode="online_and_in_person",
    )
    destination = VisitKitDestination(
        office_name="Tahsildar Office",
        verification_status="category_only",
    )

    search_results = [
        {
            "title": "Anantapur Revenue Office",
            "url": "https://ananthapuramu.ap.gov.in/revenue",
            "snippet": "Anantapur Tahsildar office fee Rs 45 at MeeSeva counter in Anantapur Andhra Pradesh.",
            "official_domain": True,
            "score": 0.9,
        }
    ]
    enriched_response = {
        "office_name": "Tahsildar Office, Anantapur",
        "verified_fee_note": "MeeSeva రుసుము రూ. 45",
        "remaining_uncertainties": [],
    }

    captured_system = []

    def fake_ask_llm(system_prompt, user_prompt, **kwargs):
        captured_system.append(system_prompt)
        return enriched_response

    with patch("app.services.visit_kit_generator.run_tavily_search", return_value=(search_results, False)), \
         patch("app.services.visit_kit_generator.fetch_page", return_value="Anantapur Tahsildar office fee Rs 45 at MeeSeva counter in Anantapur Andhra Pradesh."), \
         patch("app.services.visit_kit_generator.ask_llm_json", side_effect=fake_ask_llm):
        _, _, _, extra_items = _enrich_missing_visit_details(
            service_info=service_info,
            destination=destination,
            existing_sources=[],
            language="te",
        )

    assert any("Telugu" in p or "తెలుగు" in p for p in captured_system)
    assert any(item["item_name"].startswith("రుసుము గమనిక:") for item in extra_items)


def test_all_eight_multilingual_and_romanized_examples():
    """Verify all 8 required examples for detected_language, response_language, script, and mixed flag."""
    cases = [
        ("నా పదో తరగతి మార్కుల మెమో పోయింది", "te", "te", "telugu", False),
        ("Nenu 10th marks sheet pogottukunnanu", "te", "te", "latin", True),
        ("Naaku duplicate marks memo kavali", "te", "te", "latin", True),
        ("Mujhe apni 10th marksheet kho gayi hai", "hi", "hi", "latin", True),
        ("मेरी 10वीं की मार्कशीट खो गई है", "hi", "hi", "devanagari", False),
        ("I lost my 10th marksheet", "en", "en", "latin", False),
        ("Nenu CBSE marksheet pogottukunnanu, what should I do?", "te", "te", "latin", True),
        ("Naaku duplicate certificate kavali, please explain in English", "te", "en", "latin", True),
    ]

    for text, exp_detected, exp_response, exp_script, exp_mixed in cases:
        details = detect_language_details(text, preferred_language="en")
        resolved = resolve_languages(text, preferred_language="en")
        assert details.detected_language == exp_detected, f"Failed detected_language for: {text}"
        assert details.response_language == exp_response, f"Failed response_language for: {text}"
        assert details.input_script == exp_script, f"Failed input_script for: {text}"
        assert details.is_mixed_language is exp_mixed, f"Failed is_mixed_language for: {text}"
        assert resolved.detected_language == exp_detected
        assert resolved.response_language == exp_response


def test_romanized_telugu_survives_langgraph_and_short_followup_persistence():
    """Romanized Telugu preserves response_language=te through LangGraph, clarification, and Visit Kit."""
    query = "Nenu 10th marks sheet pogottukunnanu. Duplicate ela pondali?"
    langs = resolve_languages(query, preferred_language="en")
    assert langs.detected_language == "te"
    assert langs.response_language == "te"

    # Short follow-ups should keep Telugu conversation context
    followup_ok = resolve_languages("okay", preferred_language=langs.response_language)
    assert followup_ok.response_language == "te"
    followup_sare = resolve_languages("sare inka cheppandi", preferred_language=langs.response_language)
    assert followup_sare.response_language == "te"

    llm_understand = {
        "is_government_related": True,
        "intent": "procedure_and_documents",
        "service": "Duplicate 10th Marks Memo",
        "state_name": "Andhra Pradesh",
        "district": "Anantapur",
        "locality": "",
        "needs_clarification": False,
        "clarification": "",
        "search_queries": ["CBSE duplicate 10th marksheet DigiLocker process"],
    }
    tavily_hits = [
        {
            "title": "CBSE Duplicate Academic Document System",
            "url": "https://cbseit.in/cbse/web/dads/home.aspx",
            "content": (
                "Apply for duplicate 10th marks memo or marksheet online via CBSE DADS portal or DigiLocker. "
                "Students in Anantapur, Andhra Pradesh can download their duplicate 10th marks memo from DigiLocker or apply through CBSE."
            ),
            "snippet": "Apply via CBSE DADS or DigiLocker",
            "score": 0.94,
            "official_domain": True,
        }
    ]
    captured_answer_prompts = []

    def fake_ask_llm_text(system_prompt, user_prompt, **kwargs):
        captured_answer_prompts.append(system_prompt)
        return "మీరు CBSE మరియు DigiLocker ద్వారా డూప్లికేట్ మార్కుల మెమో కోసం దరఖాస్తు చేసుకోవచ్చు [1]."

    with (
        patch("app.graph.nodes.ask_llm_json", return_value=llm_understand),
        patch("app.graph.nodes.run_tavily_search", return_value=(tavily_hits, [])),
        patch("app.graph.nodes.fetch_page", return_value=""),
        patch("app.graph.nodes.ask_llm_text", side_effect=fake_ask_llm_text),
    ):
        # Turn 1 without location -> Telugu clarification question
        clar_res = queuemitra_graph.invoke({
            "query": query,
            "original_user_query": query,
            "preferred_language": langs.preferred_language,
            "detected_language": langs.detected_language,
            "response_language": langs.response_language,
            "language_confidence": langs.confidence,
            "input_script": langs.input_script,
            "is_mixed_language": langs.is_mixed_language,
            "history": [],
        })
        assert clar_res["needs_clarification"] is True
        assert clar_res["response_language"] == "te"
        assert "రాష్ట్రం" in clar_res["answer"]

        # Turn 2 with location hint -> Telugu final answer preserving CBSE & DigiLocker
        res = queuemitra_graph.invoke({
            "query": query,
            "original_user_query": query,
            "preferred_language": langs.preferred_language,
            "detected_language": langs.detected_language,
            "response_language": langs.response_language,
            "language_confidence": langs.confidence,
            "input_script": langs.input_script,
            "is_mixed_language": langs.is_mixed_language,
            "hint_state": "Andhra Pradesh",
            "hint_district": "Anantapur",
            "hint_source": "manual_location_selector",
            "history": [],
        })

    assert res["response_language"] == "te"
    assert any("తెలుగు లిపి" in p for p in captured_answer_prompts)
    assert "CBSE" in res["answer"] and "DigiLocker" in res["answer"]

    # Visit Kit generated from this conversation also uses Telugu
    messages = [
        {"role": "user", "content": query, "metadata": {"detected_language": "te", "response_language": "te"}},
        {
            "role": "assistant",
            "content": res["answer"],
            "metadata": {
                "status": "ok",
                "service": "Duplicate 10th Marks Memo",
                "state_name": "Andhra Pradesh",
                "district": "Anantapur",
                "response_language": "te",
                "sources": tavily_hits,
            },
        },
    ]
    telugu_kit = {
        "title": "డూప్లికేట్ 10వ తరగతి మార్కుల మెమో — విజిట్ కిట్",
        "service": {"name": "Duplicate 10th Marks Memo", "state": "Andhra Pradesh", "district": "Anantapur", "delivery_mode": "online_only"},
        "summary": "CBSE మరియు DigiLocker ద్వారా డూప్లికేట్ మెమో పొందే విధానం.",
        "destination": {"office_name": "CBSE Regional Office / DigiLocker", "office_type": "Education Board", "department": "CBSE", "verification_status": "category_only"},
        "documents": [],
        "pre_visit_checklist": [],
        "application_steps": ["DigiLocker లేదా CBSE DADS పోర్టల్‌లో దరఖాస్తు చేయండి."],
        "uncertainties": [],
    }
    with patch("app.services.visit_kit_generator.ask_llm_json", return_value=telugu_kit), \
         patch("app.services.visit_kit_generator.run_tavily_search", return_value=([], False)):
        kit = generate_visit_kit_payload(messages, language="en")

    assert kit["preparation_data"]["language"] == "te"
    assert "డూప్లికేట్" in kit["title"]



