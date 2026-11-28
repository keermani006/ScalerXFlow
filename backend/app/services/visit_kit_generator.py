"""
app/services/visit_kit_generator.py

Generates a grounded, structured Visit Kit from an existing QueueMitra
conversation and its retrieved sources—without inventing addresses, coordinates,
fees, or unverified document requirements.
"""

import json
import logging
from datetime import datetime, timezone
from typing import Any, Dict, List, Optional

from app.models.visit_kit_schemas import (
    VisitKitDestination,
    VisitKitServiceInfo,
)
from app.services.language import (
    SUPPORTED_LANGUAGES,
    build_language_instruction,
    detect_message_language,
    normalize_language_code,
)
from app.services.llm import ask_llm_json
from app.services.location_validator import (
    is_national_service,
    validate_jurisdiction_for_operation,
)
from app.services.search import fetch_page, run_tavily_search
from app.services.token_budget import estimate_messages_tokens, extract_relevant_evidence

logger = logging.getLogger(__name__)

ENRICH_VISIT_KIT_PROMPT = """
You are enriching a QueueMitra Visit Kit with practical office details from newly retrieved sources.

STRICT RULES:
1. Verify that any office, address, phone number, or hours actually serve the requested SERVICE and JURISDICTION (state, district, locality).
2. NEVER invent an address, phone number, opening hours, coordinates, or fee.
3. If opening hours are NOT explicitly stated in the retrieved sources, keep office_hours as null.
4. If an exact street address is NOT explicitly stated, keep address as null and verification_status as "category_only" or "unknown".
5. Only set verification_status to "verified" if an official or clearly authoritative source confirms the specific office name AND address for that jurisdiction.
6. Preserve conflicting information if sources disagree.

Return ONLY valid JSON:
{
  "office_name": null,
  "department": null,
  "address": null,
  "contact": null,
  "office_hours": null,
  "verification_status": "category_only",
  "confirmation_note": null,
  "verified_fee_note": null,
  "appointment_note": null,
  "portal_url": null,
  "remaining_uncertainties": []
}
"""

VISIT_KIT_PROMPT = """
You are QueueMitra's Visit Kit planner.
Given a citizen's conversation history, resolved service/location metadata, and
retrieved government sources, produce a structured Visit Kit JSON object.

STRICT ANTI-FABRICATION RULES:
1. NEVER invent an office street address, phone number, office hours, latitude,
   longitude, fee amount, copy count, or mandatory document requirement.
2. If an exact office address, coordinates, contact, or office hours are NOT
   explicitly stated in the conversation evidence, set them to null and set
   destination.verification_status to "category_only" (if you know the office
   category such as "Tahsildar Office / e-Sevai Centre" or "RTO") or "unknown".
3. Retain the EXACT state, district, and locality discussed in the conversation.
   Never substitute a different state or district.
4. For every document item:
   - requirement_level must be "mandatory", "conditional", or "needs_confirmation".
   - Do NOT mark a document "mandatory" unless the conversation evidence explicitly states it is required.
   - original_required and photocopy_required must be "yes", "no", or "unknown".
   - copy_count must be null unless explicitly stated in the evidence.
   - source_ref should cite "[1]", "[2]", etc. when supported by a source.
5. List ALL unverified details (missing office address, unverified fee, unconfirmed
   appointment requirement, unclear documents) in "uncertainties".
6. If the service can be completed online, set delivery_mode to "online_only" or
   "online_and_in_person" accordingly.

Return ONLY valid JSON matching this schema:
{
  "title": "Income Certificate — Anantapur Visit Kit",
  "service": {
    "name": "Income Certificate",
    "state": "Andhra Pradesh",
    "district": "Anantapur",
    "locality": "Bukkaraya Samudram",
    "delivery_mode": "online_and_in_person"
  },
  "summary": "Brief 1-2 sentence overview of what this visit covers.",
  "destination": {
    "office_name": "Tahsildar Office / MeeSeva Centre",
    "office_type": "Revenue / Citizen Service Centre",
    "department": "Revenue Department",
    "state": "Andhra Pradesh",
    "district": "Anantapur",
    "locality": "Bukkaraya Samudram",
    "address": null,
    "latitude": null,
    "longitude": null,
    "contact": null,
    "office_hours": null,
    "verification_status": "category_only",
    "confirmation_note": "Confirm the exact local office address before visiting."
  },
  "documents": [
    {
      "item_name": "Aadhaar Card",
      "verification_status": "verified",
      "explanation": "Identity proof",
      "why_needed": "Established in source [1]",
      "requirement_level": "mandatory",
      "original_required": "unknown",
      "photocopy_required": "unknown",
      "copy_count": null,
      "source_ref": "[1]"
    }
  ],
  "pre_visit_checklist": [
    {
      "item_name": "Confirm exact office hours and counter",
      "verification_status": "needs_confirmation",
      "explanation": "Office hours were not confirmed in retrieved sources."
    }
  ],
  "application_steps": [
    "Visit the responsible office or portal...",
    "Submit the application and retain the acknowledgement number."
  ],
  "uncertainties": [
    "Exact street address of the local office was not verified.",
    "Application fee could not be confirmed from retrieved sources."
  ]
}
"""


class InsufficientConversationError(ValueError):
    """Raised when a conversation lacks enough service/location info for a Visit Kit."""


def _extract_conversation_context(messages: List[Dict[str, Any]]) -> Dict[str, Any]:
    """Collect service, location, answers, and sources from persisted messages."""
    service_name: Optional[str] = None
    state_name: Optional[str] = None
    district: Optional[str] = None
    locality: Optional[str] = None

    user_turns: List[str] = []
    assistant_answers: List[str] = []
    all_sources: List[Dict[str, Any]] = []
    seen_urls: set[str] = set()
    has_substantive_answer = False

    conv_response_language: Optional[str] = None
    conv_preferred_language: Optional[str] = None
    conv_detected_language: Optional[str] = None

    for msg in messages:
        role = msg.get("role")
        content = (msg.get("content") or "").strip()
        meta = msg.get("metadata") or {}

        if meta.get("response_language"):
            conv_response_language = normalize_language_code(str(meta["response_language"]))
        if meta.get("preferred_language"):
            conv_preferred_language = normalize_language_code(str(meta["preferred_language"]))
        if meta.get("detected_language"):
            conv_detected_language = normalize_language_code(str(meta["detected_language"]))

        if role == "user" and content:
            user_turns.append(content[:400])
        elif role == "assistant":
            if meta.get("service"):
                service_name = meta["service"]
            if meta.get("state_name"):
                state_name = meta["state_name"]
            if meta.get("district"):
                district = meta["district"]
            if meta.get("locality"):
                locality = meta["locality"]

            if meta.get("status") == "ok" and content:
                has_substantive_answer = True
                # Keep bounded answer excerpt to stay well below 8k TPM
                assistant_answers.append(content[:1800])

            for src in msg.get("sources") or []:
                url = (src.get("url") or "").strip()
                if url and url not in seen_urls:
                    seen_urls.add(url)
                    all_sources.append(src)

    if not service_name or not has_substantive_answer:
        raise InsufficientConversationError(
            "This conversation does not yet have enough confirmed service and location details to build a Visit Kit. Please continue the chat first."
        )

    national = is_national_service(service_name, " ".join(user_turns))
    allowed, reason = validate_jurisdiction_for_operation(
        {
            "service": service_name,
            "query": " ".join(user_turns),
            "service_state": state_name,
            "service_district": district,
            "location_confirmed": bool(state_name),
            "is_national_service": national,
        },
        operation="visit_kit",
    )
    if not allowed:
        raise InsufficientConversationError(
            reason or "Please confirm your state and district in the chat before generating a Visit Kit."
        )

    if not conv_response_language:
        if conv_preferred_language:
            conv_response_language = conv_preferred_language
        elif conv_detected_language:
            conv_response_language = conv_detected_language
        elif user_turns:
            conv_response_language = detect_message_language(user_turns[-1])

    return {
        "service_name": service_name,
        "state_name": state_name,
        "district": district,
        "locality": locality,
        "response_language": conv_response_language,
        "preferred_language": conv_preferred_language,
        "detected_language": conv_detected_language,
        "user_turns": user_turns[-6:],
        "assistant_guidance": "\n\n---\n\n".join(assistant_answers[-2:])[:3000],
        "sources": all_sources[:6],
    }


def _enrich_missing_visit_details(
    service_info: VisitKitServiceInfo,
    destination: VisitKitDestination,
    existing_sources: List[Dict[str, Any]],
    current_location_label: Optional[str] = None,
    language: str = "en",
) -> tuple[VisitKitDestination, List[Dict[str, Any]], List[str], List[Dict[str, Any]]]:
    """
    Targeted Stage 2 Tavily retrieval for missing practical fields
    (address, office hours, contact, fees, appointment).
    """
    missing_fields: List[str] = []
    if not destination.address:
        missing_fields.append("address")
    if not destination.office_hours:
        missing_fields.append("opening hours")
    if not destination.contact:
        missing_fields.append("contact")

    if not missing_fields or service_info.delivery_mode == "online_only":
        return destination, existing_sources, [], []

    jurisdiction = " ".join(
        p for p in [service_info.locality, service_info.district, service_info.state, "India"] if p
    )
    office_target = destination.office_name or service_info.name

    queries = [
        f"{office_target} {jurisdiction} office address contact hours gov.in nic.in",
        f"{service_info.name} {service_info.district or ''} {service_info.state or ''} office address timing fee appointment",
    ]

    logger.info(
        "visit_kit_stage2_search | service=%r | missing=%s | jurisdiction=%r",
        service_info.name,
        missing_fields,
        jurisdiction,
    )

    try:
        found_sources, _errors = run_tavily_search(queries)
    except Exception as exc:
        logger.warning("visit_kit_stage2_search_failed | error=%s", exc)
        return destination, existing_sources, [], []

    if not found_sources:
        return destination, existing_sources, [], []

    retrieved_at = datetime.now(timezone.utc).isoformat()
    snippets: List[Dict[str, Any]] = []
    new_sources: List[Dict[str, Any]] = []
    seen_urls = {s.get("url") for s in existing_sources if s.get("url")}

    for idx, src in enumerate(found_sources[:4], start=1):
        content = (src.get("content") or "").strip()
        if len(content) < 400:
            fetched = fetch_page(src["url"])
            if fetched:
                content = fetched
        if not content:
            content = src.get("snippet") or ""
        extracted, _ = extract_relevant_evidence(
            content,
            query=f"{office_target} address hours contact fee appointment",
            service=service_info.name,
            state_name=service_info.state or "",
            district=service_info.district or "",
            max_chars=1100,
        )
        if len(extracted.strip()) < 60:
            continue

        snippets.append(
            {
                "id": idx,
                "title": src.get("title", ""),
                "url": src["url"],
                "official_domain": bool(src.get("official_domain", False)),
                "content": extracted,
            }
        )
        if src["url"] not in seen_urls:
            seen_urls.add(src["url"])
            new_sources.append(
                {
                    "title": src.get("title", ""),
                    "url": src["url"],
                    "official_domain": bool(src.get("official_domain", False)),
                    "score": float(src.get("score", 0)),
                    "retrieved_at": retrieved_at,
                }
            )

    if not snippets:
        return destination, existing_sources, [], []

    target_lang = normalize_language_code(language)
    enrich_payload = json.dumps(
        {
            "target_language": SUPPORTED_LANGUAGES.get(target_lang, "English"),
            "service": service_info.name,
            "service_jurisdiction": {
                "state": service_info.state,
                "district": service_info.district,
                "locality": service_info.locality,
            },
            "current_location_hint": current_location_label,
            "current_destination": destination.model_dump(),
            "missing_fields": missing_fields,
            "retrieved_sources": snippets,
        },
        ensure_ascii=False,
        indent=2,
    )

    enrich_system_prompt = (
        f"{ENRICH_VISIT_KIT_PROMPT}\n\n{build_language_instruction(target_lang)}"
        if target_lang != "en"
        else ENRICH_VISIT_KIT_PROMPT
    )

    try:
        enriched = ask_llm_json(
            enrich_system_prompt,
            enrich_payload,
            node_name="enrich_visit_kit",
            max_tokens=1100,
        )
    except Exception as exc:
        logger.warning("visit_kit_stage2_enrich_failed | error=%s", exc)
        return destination, existing_sources + new_sources, [], []

    updated_dest = destination.model_copy(
        update={
            "office_name": enriched.get("office_name") or destination.office_name,
            "department": enriched.get("department") or destination.department,
            "address": enriched.get("address") or destination.address,
            "contact": enriched.get("contact") or destination.contact,
            "office_hours": enriched.get("office_hours") or destination.office_hours,
            "verification_status": (
                enriched.get("verification_status")
                if enriched.get("verification_status") in ("verified", "category_only", "unknown")
                else destination.verification_status
            ),
            "confirmation_note": enriched.get("confirmation_note") or destination.confirmation_note,
        }
    )

    _stage2_labels = {
        "te": {
            "fee": "రుసుము గమనిక",
            "appt": "అపాయింట్‌మెంట్",
            "portal": "అధికారిక పోర్టల్",
            "search_expl": "లక్ష్యిత కార్యాలయ శోధన నుండి సేకరించబడింది.",
            "portal_expl": "ఆన్‌లైన్ సమర్పణ లేదా స్థితి ట్రాకింగ్‌ను తనిఖీ చేయండి.",
            "hours_missing": "కార్యాలయ పనివేళలు నిర్ధారించబడలేదు. వెళ్లే ముందు కార్యాలయాన్ని సంప్రదించండి.",
        },
        "hi": {
            "fee": "शुल्क नोट",
            "appt": "अपॉइंटमेंट",
            "portal": "आधिकारिक पोर्टल",
            "search_expl": "लक्षित कार्यालय खोज से प्राप्त जानकारी।",
            "portal_expl": "ऑनलाइन आवेदन या स्थिति ट्रैकिंग की जांच करें।",
            "hours_missing": "कार्यालय का समय पुष्टि नहीं हो सका। जाने से पहले कार्यालय से संपर्क करें।",
        },
    }.get(
        target_lang,
        {
            "fee": "Fee note",
            "appt": "Appointment",
            "portal": "Official portal",
            "search_expl": "Retrieved from targeted office search.",
            "portal_expl": "Check online submission or status tracking.",
            "hours_missing": "Opening hours could not be confirmed. Please contact the office before visiting.",
        },
    )

    extra_items: List[Dict[str, Any]] = []
    if enriched.get("verified_fee_note"):
        extra_items.append(
            {
                "item_type": "pre_visit",
                "item_name": f"{_stage2_labels['fee']}: {enriched['verified_fee_note']}",
                "is_completed": False,
                "verification_status": "verified",
                "metadata": {"explanation": _stage2_labels["search_expl"]},
            }
        )
    if enriched.get("appointment_note"):
        extra_items.append(
            {
                "item_type": "pre_visit",
                "item_name": f"{_stage2_labels['appt']}: {enriched['appointment_note']}",
                "is_completed": False,
                "verification_status": "verified",
                "metadata": {"explanation": _stage2_labels["search_expl"]},
            }
        )
    if enriched.get("portal_url"):
        extra_items.append(
            {
                "item_type": "pre_visit",
                "item_name": f"{_stage2_labels['portal']}: {enriched['portal_url']}",
                "is_completed": False,
                "verification_status": "verified",
                "metadata": {"explanation": _stage2_labels["portal_expl"]},
            }
        )

    extra_uncertainties: List[str] = [
        str(u).strip()
        for u in (enriched.get("remaining_uncertainties") or [])
        if isinstance(u, str) and u.strip()
    ]
    if not updated_dest.office_hours:
        msg = _stage2_labels["hours_missing"]
        if msg not in extra_uncertainties:
            extra_uncertainties.append(msg)

    return updated_dest, existing_sources + new_sources, extra_uncertainties, extra_items


def generate_visit_kit_payload(
    messages: List[Dict[str, Any]],
    current_location_label: Optional[str] = None,
    language: Optional[str] = None,
) -> Dict[str, Any]:
    """Extract evidence from conversation messages and build validated Visit Kit data."""
    ctx = _extract_conversation_context(messages)
    ctx_lang = (
        ctx.get("response_language")
        or ctx.get("preferred_language")
        or ctx.get("detected_language")
    )
    req_lang = normalize_language_code(language) if language else None
    if ctx_lang and ctx_lang != "en" and (req_lang is None or req_lang == "en"):
        target_lang = ctx_lang
    else:
        target_lang = req_lang or ctx_lang or "en"

    source_directory = [
        {
            "id": idx,
            "title": s.get("title", ""),
            "url": s.get("url", ""),
            "official_domain": bool(s.get("official_domain", False)),
        }
        for idx, s in enumerate(ctx["sources"], start=1)
    ]

    user_prompt = json.dumps(
        {
            "target_language": SUPPORTED_LANGUAGES.get(target_lang, "English"),
            "resolved_service": ctx["service_name"],
            "resolved_location": {
                "state": ctx["state_name"],
                "district": ctx["district"],
                "locality": ctx["locality"],
            },
            "user_messages": ctx["user_turns"],
            "verified_guidance": ctx["assistant_guidance"],
            "sources": source_directory,
        },
        ensure_ascii=False,
        indent=2,
    )

    system_prompt = (
        f"{VISIT_KIT_PROMPT}\n\n{build_language_instruction(target_lang)}"
        if target_lang != "en"
        else VISIT_KIT_PROMPT
    )

    est_tokens = estimate_messages_tokens(system_prompt, user_prompt)
    logger.info(
        "generate_visit_kit | service=%r | state=%r | district=%r | language=%s | estimated_prompt_tokens=%d",
        ctx["service_name"],
        ctx["state_name"],
        ctx["district"],
        target_lang,
        est_tokens,
    )

    try:
        raw = ask_llm_json(
            system_prompt,
            user_prompt,
            node_name="generate_visit_kit",
            max_tokens=2400,
        )
    except Exception as exc:
        logger.warning("generate_visit_kit | LLM JSON failed (%s) — using deterministic fallback", exc)
        raw = {
            "title": f"{ctx['service_name'].title()} — {ctx['district'] or ctx['state_name'] or 'Visit Kit'}",
            "service": {
                "name": ctx["service_name"],
                "state": ctx["state_name"],
                "district": ctx["district"],
                "locality": ctx["locality"],
                "delivery_mode": "unknown",
            },
            "summary": f"Preparation plan for {ctx['service_name']} based on your QueueMitra conversation.",
            "destination": {
                "office_name": "Responsible local government office / citizen service centre",
                "office_type": "Government Office",
                "department": "Relevant State / District Department",
                "state": ctx["state_name"],
                "district": ctx["district"],
                "locality": ctx["locality"],
                "address": None,
                "latitude": None,
                "longitude": None,
                "contact": None,
                "office_hours": None,
                "verification_status": "category_only",
                "confirmation_note": "Confirm the exact local office address and counter on the cited government portal before visiting.",
            },
            "documents": [],
            "pre_visit_checklist": [
                {
                    "item_name": "Confirm exact office address, timings, and fee on the official portal",
                    "verification_status": "needs_confirmation",
                    "explanation": "Verify local details before travelling.",
                }
            ],
            "application_steps": [
                "Review the cited official portal or visit the responsible local office.",
                "Confirm required original documents and photocopies at the counter.",
                "Submit your application and keep the acknowledgement or reference number.",
            ],
            "uncertainties": [
                "Exact office address, timings, and fee should be confirmed from the official sources linked below."
            ],
        }

    # Validate & normalize with Pydantic so no malformed fields reach Supabase
    raw_service = raw.get("service") or {}
    service_info = VisitKitServiceInfo(
        name=str(raw_service.get("name") or ctx["service_name"]).strip(),
        state=raw_service.get("state") or ctx["state_name"],
        district=raw_service.get("district") or ctx["district"],
        locality=raw_service.get("locality") or ctx["locality"],
        delivery_mode=raw_service.get("delivery_mode")
        if raw_service.get("delivery_mode")
        in ("in_person", "online_and_in_person", "online_only", "unknown")
        else "unknown",
    )

    raw_dest = raw.get("destination") or {}
    lat = raw_dest.get("latitude")
    lng = raw_dest.get("longitude")
    destination = VisitKitDestination(
        office_name=str(raw_dest.get("office_name") or "").strip(),
        office_type=str(raw_dest.get("office_type") or "").strip(),
        department=str(raw_dest.get("department") or "").strip(),
        state=raw_dest.get("state") or service_info.state,
        district=raw_dest.get("district") or service_info.district,
        locality=raw_dest.get("locality") or service_info.locality,
        address=raw_dest.get("address") or None,
        latitude=float(lat) if isinstance(lat, (int, float)) else None,
        longitude=float(lng) if isinstance(lng, (int, float)) else None,
        contact=raw_dest.get("contact") or None,
        office_hours=raw_dest.get("office_hours") or None,
        verification_status=raw_dest.get("verification_status")
        if raw_dest.get("verification_status") in ("verified", "category_only", "unknown")
        else "unknown",
        confirmation_note=raw_dest.get("confirmation_note") or None,
    )

    checklist_items: List[Dict[str, Any]] = []
    for doc in raw.get("documents") or []:
        if not isinstance(doc, dict) or not doc.get("item_name"):
            continue
        v_stat = doc.get("verification_status", "needs_confirmation")
        if v_stat not in ("verified", "conditional", "needs_confirmation"):
            v_stat = "needs_confirmation"
        checklist_items.append(
            {
                "item_type": "document",
                "item_name": str(doc["item_name"]).strip(),
                "is_completed": False,
                "verification_status": v_stat,
                "metadata": {
                    "explanation": doc.get("explanation") or "",
                    "why_needed": doc.get("why_needed") or "",
                    "requirement_level": doc.get("requirement_level") or "needs_confirmation",
                    "original_required": doc.get("original_required") or "unknown",
                    "photocopy_required": doc.get("photocopy_required") or "unknown",
                    "copy_count": doc.get("copy_count"),
                    "source_ref": doc.get("source_ref") or None,
                },
            }
        )

    for pre in raw.get("pre_visit_checklist") or []:
        if not isinstance(pre, dict) or not pre.get("item_name"):
            continue
        v_stat = pre.get("verification_status", "needs_confirmation")
        if v_stat not in ("verified", "conditional", "needs_confirmation"):
            v_stat = "needs_confirmation"
        checklist_items.append(
            {
                "item_type": "pre_visit",
                "item_name": str(pre["item_name"]).strip(),
                "is_completed": False,
                "verification_status": v_stat,
                "metadata": {
                    "explanation": pre.get("explanation") or "",
                },
            }
        )

    steps = [
        str(s).strip()
        for s in (raw.get("application_steps") or [])
        if isinstance(s, str) and s.strip()
    ]
    uncertainties = [
        str(u).strip()
        for u in (raw.get("uncertainties") or [])
        if isinstance(u, str) and u.strip()
    ]

    # Stage 2: Targeted Tavily retrieval for missing practical fields
    destination, merged_sources, stage2_uncertainties, stage2_items = _enrich_missing_visit_details(
        service_info=service_info,
        destination=destination,
        existing_sources=ctx["sources"],
        current_location_label=current_location_label,
        language=target_lang,
    )
    checklist_items.extend(stage2_items)
    for u in stage2_uncertainties:
        if u not in uncertainties:
            uncertainties.append(u)

    title_parts = [service_info.name.title()]
    if service_info.district or service_info.state:
        title_parts.append(service_info.district or service_info.state or "")
    default_title = " — ".join(p for p in title_parts if p)

    return {
        "title": str(raw.get("title") or default_title).strip()[:120],
        "service_name": service_info.name,
        "service_data": service_info.model_dump(),
        "destination_data": destination.model_dump(),
        "preparation_data": {
            "summary": raw.get("summary") or "",
            "language": target_lang,
            "application_steps": steps,
        },
        "uncertainties": uncertainties,
        "sources": merged_sources,
        "checklist_items": checklist_items,
    }


TRANSLATE_KIT_PROMPT = """
Translate the provided Visit Kit JSON fields into the requested target language.
RULES:
1. Keep every item_id unchanged.
2. Keep official English document names, portal names, and department names recognizable
   alongside the translated explanation (e.g. "Aadhaar Card (ఆధార్ కార్డు)").
3. NEVER translate URLs, street addresses, phone numbers, or source IDs like [1].
4. Do not add or remove any facts or checklist items.
Return ONLY valid JSON with keys:
{
  "title": "...",
  "summary": "...",
  "office_name": "...",
  "department": "...",
  "confirmation_note": null,
  "application_steps": ["..."],
  "uncertainties": ["..."],
  "checklist_items": [
    {"id": "...", "item_name": "...", "explanation": "...", "why_needed": "..."}
  ]
}
"""


def translate_visit_kit_payload(existing_kit: Dict[str, Any], target_language: str) -> Dict[str, Any]:
    """Translate an existing Visit Kit into target_language while preserving checklist completion."""
    lang_code = normalize_language_code(target_language)
    lang_name = SUPPORTED_LANGUAGES.get(lang_code, "English")

    items_in = existing_kit.get("checklist_items") or []
    compact_input = {
        "target_language": lang_name,
        "title": existing_kit.get("title", ""),
        "summary": existing_kit.get("summary", ""),
        "office_name": (existing_kit.get("destination") or {}).get("office_name", ""),
        "department": (existing_kit.get("destination") or {}).get("department", ""),
        "confirmation_note": (existing_kit.get("destination") or {}).get("confirmation_note"),
        "application_steps": existing_kit.get("application_steps") or [],
        "uncertainties": existing_kit.get("uncertainties") or [],
        "checklist_items": [
            {
                "id": it["id"],
                "item_name": it["item_name"],
                "explanation": (it.get("metadata") or {}).get("explanation", ""),
                "why_needed": (it.get("metadata") or {}).get("why_needed", ""),
            }
            for it in items_in
        ],
    }

    system_prompt = f"{TRANSLATE_KIT_PROMPT}\n\n{build_language_instruction(lang_code)}"
    raw = ask_llm_json(
        system_prompt,
        json.dumps(compact_input, ensure_ascii=False, indent=2),
        node_name="translate_visit_kit",
        max_tokens=2200,
    )

    translated_map = {
        str(it["id"]): it
        for it in (raw.get("checklist_items") or [])
        if isinstance(it, dict) and it.get("id")
    }

    updated_items = []
    for orig in items_in:
        tr = translated_map.get(str(orig["id"]), {})
        new_meta = dict(orig.get("metadata") or {})
        if tr.get("explanation"):
            new_meta["explanation"] = tr["explanation"]
        if tr.get("why_needed"):
            new_meta["why_needed"] = tr["why_needed"]
        updated_items.append(
            {
                "id": orig["id"],
                "item_name": str(tr.get("item_name") or orig["item_name"]),
                "metadata": new_meta,
            }
        )

    dest = dict(existing_kit.get("destination") or {})
    if raw.get("office_name"):
        dest["office_name"] = raw["office_name"]
    if raw.get("department"):
        dest["department"] = raw["department"]
    if raw.get("confirmation_note") is not None:
        dest["confirmation_note"] = raw["confirmation_note"]

    return {
        "title": str(raw.get("title") or existing_kit.get("title", "")),
        "destination_data": dest,
        "preparation_data": {
            "summary": str(raw.get("summary") or existing_kit.get("summary") or ""),
            "language": lang_code,
            "application_steps": [
                str(s) for s in (raw.get("application_steps") or existing_kit.get("application_steps") or [])
            ],
        },
        "uncertainties": [
            str(u) for u in (raw.get("uncertainties") or existing_kit.get("uncertainties") or [])
        ],
        "updated_items": updated_items,
    }

