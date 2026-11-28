"""
app/graph/nodes.py — All LangGraph node functions (preserved from Colab).

Changes from Colab:
- Uses injected service dependencies and Python logging.
- Enforces token-budget management for Groq's 8,000 TPM limit:
  - Summarizes older conversation history in understand_query.
  - Limits retrieved sources to top 3-5 and extracts query-relevant passages.
  - Checks prompt token budget before generate_answer and falls back to
    batch evidence consolidation when needed, preserving source IDs and URLs.
"""

import json
import logging
import time
from typing import Any, Dict, List

from app.core.config import get_settings
from app.graph.state import QueueMitraState
from app.services.language import (
    SUPPORTED_LANGUAGES,
    build_language_instruction,
    normalize_language_code,
    resolve_languages,
)
from app.services.llm import PayloadTooLargeError, ask_llm_json, ask_llm_text
from app.services.location_validator import (
    validate_jurisdiction_for_operation,
    verify_location_grounding,
)
from app.services.search import fetch_page, run_tavily_search
from app.services.token_budget import (
    estimate_messages_tokens,
    extract_relevant_evidence,
    summarize_history_for_context,
)

logger = logging.getLogger(__name__)
_settings = get_settings()


# ================================================================
# PROMPTS (verbatim from Colab + batch extraction prompt)
# ================================================================

UNDERSTANDING_PROMPT = """
You are QueueMitra's query understanding engine.

QueueMitra is an India-wide government service assistant.

It handles:
- Government certificates
- Identity documents
- Welfare schemes
- Government office locations
- Government department responsibilities
- Application procedures
- Required documents
- Fees and processing times
- Online and offline applications
- Land and revenue services
- Transport services
- Municipal and panchayat services
- Application rejection and appeals
- Government service centres

Your job is to understand the current message together with
the previous conversation.

Do not answer the citizen's question.

Return ONLY a JSON object with this structure:

{
  "is_government_related": true,
  "intent": "documents",
  "service": "income certificate",
  "state_name": "",
  "district": "",
  "locality": "",
  "needs_clarification": true,
  "clarification": "",
  "search_queries": []
}

RULES:

1. Understand short answers using conversation history.

2. If the assistant previously asked for a state and the user says
   "Tamil Nadu", store Tamil Nadu as the state.

3. If the assistant asked for a district and the user says
   "Tiruvallur", store Tiruvallur as the district.

4. Do not mistake a locality or village for a district.

5. Preserve locality names separately from district names.

6. Do not discard an earlier service question when the user
   provides only a location.

7. If the user changes the state, update the state and do not
   retain a conflicting previous district.

8. Never invent a location.

9. Do not assume that a particular district exists.

10. Ask for the state when the state is missing and location
    materially affects the answer.

11. Ask for the district when the district is needed to identify
    the responsible local authority.

12. Do not ask for location for general questions that do not
    depend on the applicant's jurisdiction.

13. Ask only ONE clarification at a time.

14. Generate 2-3 specific search queries for the requested service.

15. Search queries should include the identified location and
    target official Indian government sources.

16. Do not classify unrelated questions as government-related.

17. If the user asks a general government-service question,
    do not unnecessarily demand personal information.

18. NEVER infer, guess, or default state_name, district, or locality if
    not explicitly stated by the user or provided in user_selected_location_hint.
    Leave unknown location fields as empty string "" or null.

19. If the user switches to a NEW, unrelated government service and has not
    explicitly confirmed that the previous conversation's location applies,
    set state_name and district to "" and ask for the location.

20. All output must be valid JSON.
"""

ANSWER_PROMPT = """
You are QueueMitra, an India-wide government service assistant.

Help citizens understand government services and prepare before
visiting a government office.

You have been provided with retrieved web documents.

STRICT EVIDENCE RULES:

1. Use the retrieved documents as the factual basis for your answer.

2. Never invent:
   - Required documents
   - Eligibility conditions
   - Fees
   - Processing times
   - Office addresses
   - Application links
   - Legal requirements

3. Prioritize government sources.

4. A .gov.in or .nic.in domain is a strong government-domain
   indicator, but it does not automatically prove that every
   page is current or authoritative.

5. Clearly distinguish official-domain sources from other sources.

6. If a source does not support a claim, do not make that claim.

7. Search snippets are weaker evidence than actual page content.

8. If a page could not be opened, say so.

9. If sources disagree, explain the discrepancy instead of
   silently choosing one.

10. Never merge requirements from different states.

11. Never assume that central and state government procedures
    are identical.

12. If a fee is not verified, say that the fee could not be
    confirmed from the retrieved evidence.

13. If no reliable source supports a requirement, mark it
    as unverified.

14. Cite sources using [1], [2], etc. using the supplied source IDs.

15. Never fabricate a source ID or URL.

16. When service jurisdiction is missing or unconfirmed, do not infer, guess,
    or fabricate the user's state, district, locality, or responsible government office.
    Do not generate jurisdiction-specific application instructions, fees,
    eligibility conditions, document requirements, or office recommendations.
    Only provide nationally applicable information when its national applicability
    is supported by evidence. Never present an example location or retrieved
    location as the user's actual location. If a retrieved source applies only to
    a particular state, explicitly name that state and do not present it as
    universal.

ANSWER STYLE:

Use simple language.

Format the answer using clean Markdown headings (##), short readable paragraphs, numbered lists for application steps, and bullet lists for required documents.
Do NOT put the overall guide or multi-sentence explanations into a Markdown table. Use a Markdown table ONLY for short side-by-side comparisons (such as comparing two options with brief cell values).

Where evidence permits, organize the answer into:

## Where to apply
## Which office or department handles it
## Online application availability
## Documents required
## Originals and photocopies
## Fees and processing time
## Application steps
## What to do if rejected
## Things to confirm before visiting
## Sources

Only include sections supported by evidence.

Make the answer practical and concise.

If evidence is insufficient, tell the citizen exactly what
could not be verified and what additional information is needed.
"""

BATCH_EXTRACT_PROMPT = """
You are extracting verified government-service facts for QueueMitra.
From the supplied sources ONLY, extract concise bullet points covering:
- Where to apply / responsible office or portal
- Online/offline availability
- Required documents & originals/photocopies
- Fees & processing time (only if explicitly stated)
- Application steps & rejection/appeal info
Cite every fact with its exact source ID [1], [2], etc. Do not invent any details.
"""


# ================================================================
# NODE: understand_query
# ================================================================

def understand_query(state: QueueMitraState) -> QueueMitraState:

    history = state.get("history", [])
    raw_history = history[-_settings.max_history_turns :]
    compact_history, history_reduced = summarize_history_for_context(raw_history)

    original_user_query = state.get("original_user_query") or state["query"]
    if state.get("response_language") and state.get("detected_language"):
        pref_lang = normalize_language_code(state.get("preferred_language"))
        det_lang = normalize_language_code(state.get("detected_language"))
        resp_lang = normalize_language_code(state.get("response_language"))
        lang_conf = str(state.get("language_confidence") or "medium")
        in_script = str(state.get("input_script") or "latin")
        is_mixed = bool(state.get("is_mixed_language", False))
    else:
        resolved_langs = resolve_languages(
            original_user_query,
            preferred_language=state.get("preferred_language"),
        )
        pref_lang = resolved_langs.preferred_language
        det_lang = resolved_langs.detected_language
        resp_lang = resolved_langs.response_language
        lang_conf = resolved_langs.confidence
        in_script = resolved_langs.input_script
        is_mixed = resolved_langs.is_mixed_language

    explicit_hints = {
        "state": state.get("hint_state") or state.get("state_name"),
        "district": state.get("hint_district") or state.get("district"),
        "locality": state.get("hint_locality") or state.get("locality"),
    }
    selected_loc = {k: v for k, v in explicit_hints.items() if v}

    context: Dict[str, Any] = {
        "previous_conversation": compact_history,
        "current_message": state["query"],
        "language_context": {
            "preferred_language": SUPPORTED_LANGUAGES.get(pref_lang, "English"),
            "detected_language": SUPPORTED_LANGUAGES.get(det_lang, "English"),
            "response_language": SUPPORTED_LANGUAGES.get(resp_lang, "English"),
            "note": (
                f"Write any clarification question in {SUPPORTED_LANGUAGES.get(resp_lang, 'English')}, "
                "but generate search_queries in English with official Indian government terms."
            ),
        },
    }
    if state.get("pending_clarification"):
        context["pending_clarification_context"] = {
            "waiting_for": "service_jurisdiction",
            "original_query": state.get("original_query"),
            "pending_service": state.get("pending_service"),
            "previously_established_state": state.get("prior_state"),
            "previously_established_district": state.get("prior_district"),
            "instruction": (
                "The assistant previously asked for location clarification. "
                "Extract any state, district, or locality from current_message, combine with "
                "previously_established_state if the user only supplied district, and preserve "
                "pending_service and original_query."
            ),
        }
    if selected_loc:
        context["user_selected_location_hint"] = selected_loc
        context["location_hint_note"] = (
            "Use this hint only if the user has not specified a different service jurisdiction in the conversation."
        )
    context_json = json.dumps(context, ensure_ascii=False, indent=2)
    est_tokens = estimate_messages_tokens(UNDERSTANDING_PROMPT, context_json)

    logger.info(
        "understand_query | query=%r | history_len=%d | context_reduction_applied=%s | estimated_prompt_tokens=%d",
        state["query"][:80],
        len(history),
        history_reduced,
        est_tokens,
    )

    result = ask_llm_json(
        UNDERSTANDING_PROMPT,
        context_json,
        node_name="understand_query",
    )

    government_related = result.get("is_government_related", False)
    if not isinstance(government_related, bool):
        government_related = False

    search_queries = result.get("search_queries", [])
    if not isinstance(search_queries, list):
        search_queries = []

    service = str(result.get("service", "")).strip()
    intent = str(result.get("intent", "other")).strip()

    # Preserve pending service/intent when the user's message is a clarification reply
    if state.get("pending_clarification"):
        if not service and state.get("pending_service"):
            service = str(state["pending_service"])
        if (not intent or intent == "other") and state.get("pending_intent"):
            intent = str(state["pending_intent"])
        if not government_related and state.get("pending_service"):
            government_related = True

    # Central anti-hallucination location verification
    if government_related:
        verified = verify_location_grounding(
            candidate_state=result.get("state_name"),
            candidate_district=result.get("district"),
            candidate_locality=result.get("locality"),
            current_query=state["query"],
            history=raw_history,
            explicit_hints=explicit_hints,
            service=service,
            intent=intent,
            llm_needs_clarification=bool(result.get("needs_clarification", False)),
            llm_clarification=str(result.get("clarification", "")),
            hint_source=state.get("hint_source"),
            prior_state=state.get("prior_state"),
            prior_district=state.get("prior_district"),
            prior_locality=state.get("prior_locality"),
            pending_clarification=bool(state.get("pending_clarification", False)),
            response_language=resp_lang,
        )
        needs_clarification = verified.location_confirmation_required
        clarification_text = verified.clarification_question or ""
        service_state = verified.service_state
        service_district = verified.service_district
        service_locality = verified.service_locality
        location_source = verified.location_source
        location_confirmed = verified.location_confirmed
        national_svc = verified.is_national_service
    else:
        needs_clarification = False
        clarification_text = ""
        service_state = None
        service_district = None
        service_locality = None
        location_source = None
        location_confirmed = False
        national_svc = False

    resumed_query = (
        state.get("original_query")
        if state.get("pending_clarification")
        and state.get("original_query")
        and not needs_clarification
        else state["query"]
    )

    output: QueueMitraState = {
        "query": resumed_query,
        "original_user_query": original_user_query,
        "preferred_language": pref_lang,
        "detected_language": det_lang,
        "response_language": resp_lang,
        "language_confidence": lang_conf,
        "input_script": in_script,
        "is_mixed_language": is_mixed,
        "is_government_related": government_related,
        "is_national_service": national_svc,
        "intent": intent,
        "service": service,
        "service_state": service_state,
        "service_district": service_district,
        "service_locality": service_locality,
        "location_source": location_source,
        "location_confirmed": location_confirmed,
        "location_confirmation_required": needs_clarification,
        # Keep legacy aliases synced (None when unknown)
        "state_name": service_state,
        "district": service_district,
        "locality": service_locality,
        "needs_clarification": needs_clarification,
        "clarification": clarification_text,
        "search_queries": (
            []
            if needs_clarification
            else [
                str(q)
                for q in search_queries[:3]
                if isinstance(q, str) and q.strip()
            ]
        ),
    }

    logger.info(
        "understand_query | govt=%s national=%s service=%r state=%r district=%r source=%r confirmed=%s needs_clarification=%s",
        output["is_government_related"],
        output["is_national_service"],
        output["service"],
        output["service_state"],
        output["service_district"],
        output["location_source"],
        output["location_confirmed"],
        output["needs_clarification"],
    )

    return output


# ================================================================
# NODE: clarification_node
# ================================================================

def clarification_node(state: QueueMitraState) -> QueueMitraState:

    question = state.get("clarification", "").strip()

    if not question:
        question = "Which state and district are you applying from?"

    logger.info("clarification_node | question=%r", question[:120])

    return {"answer": question}


# ================================================================
# NODE: search_government_sources
# ================================================================

def _build_search_queries(state: QueueMitraState) -> list[str]:
    """Build search queries using ONLY confirmed service jurisdiction (never assumed states)."""

    queries = list(state.get("search_queries", []))

    service = state.get("service", "")
    intent = state.get("intent", "")
    state_name = state.get("service_state") or state.get("state_name") or ""
    district = state.get("service_district") or state.get("district") or ""
    locality = state.get("service_locality") or state.get("locality") or ""

    if state.get("location_confirmed") and state_name:
        location = " ".join(p for p in [locality, district, state_name, "India"] if p)
    else:
        location = "India central government national"

    fallbacks = [
        f"{service} {intent} {location} official government",
        f"{service} application process documents {location} government portal",
        f"{service} responsible department office {location} official",
    ]

    for q in fallbacks:
        if len(queries) >= 3:
            break
        if q.strip() and q not in queries:
            queries.append(q)

    return queries[:3]


def search_government_sources(state: QueueMitraState) -> QueueMitraState:

    allowed, reason = validate_jurisdiction_for_operation(state, operation="search")
    if not allowed:
        logger.warning("search_government_sources | blocked: %s", reason)
        return {"sources": [], "errors": [reason or "Jurisdiction not confirmed."]}

    queries = _build_search_queries(state)

    logger.info("search_government_sources | queries=%s", queries)

    sources, errors = run_tavily_search(queries)

    logger.info(
        "search_government_sources | retrieved_sources=%d | errors=%d",
        len(sources),
        len(errors),
    )

    return {"sources": sources, "errors": errors}


# ================================================================
# NODE: retrieve_evidence
# ================================================================

def retrieve_evidence(state: QueueMitraState) -> QueueMitraState:

    sources = state.get("sources", [])
    retrieved_count = len(sources)
    candidate_limit = min(5, max(3, _settings.max_selected_sources + 1))

    retrieved = []
    any_reduced = False

    for source in sources[:candidate_limit]:

        content = source.get("content", "").strip()

        # Use direct page retrieval when Tavily content is
        # unavailable or too short.
        if len(content) < 500:
            fetched = fetch_page(source["url"])
            if fetched:
                content = fetched

        if not content:
            content = source.get("snippet", "")

        if len(content.strip()) < 100:
            continue

        extracted, was_reduced = extract_relevant_evidence(
            content,
            query=state.get("query", ""),
            service=state.get("service", ""),
            state_name=state.get("state_name", ""),
            district=state.get("district", ""),
            max_chars=_settings.max_source_chars,
        )
        if was_reduced:
            any_reduced = True

        if len(extracted.strip()) < 80:
            continue

        retrieved.append(
            {
                "title": source["title"],
                "url": source["url"],
                "official_domain": source["official_domain"],
                "score": source["score"],
                "content": extracted,
            }
        )

    selected = retrieved[: _settings.max_selected_sources]

    logger.info(
        "retrieve_evidence | retrieved_sources=%d | selected_sources=%d | context_reduction_applied=%s",
        retrieved_count,
        len(selected),
        any_reduced or retrieved_count > len(selected),
    )

    return {"sources": selected}


# ================================================================
# NODE: generate_answer (with token-budget & batch consolidation)
# ================================================================

def _build_evidence_payload(
    state: QueueMitraState,
    evidence: List[Dict[str, Any]],
) -> str:
    resp_lang = normalize_language_code(state.get("response_language"))
    payload = {
        "citizen_question": state.get("original_user_query") or state["query"],
        "intent": state.get("intent"),
        "service": state.get("service"),
        "response_language": SUPPORTED_LANGUAGES.get(resp_lang, "English"),
        "location_availability": {
            "location_confirmed": bool(state.get("location_confirmed")),
            "location_source": state.get("location_source"),
            "is_national_service": bool(state.get("is_national_service")),
            "state": state.get("service_state") or state.get("state_name"),
            "district": state.get("service_district") or state.get("district"),
            "locality": state.get("service_locality") or state.get("locality"),
        },
        "retrieved_sources": evidence,
    }
    return json.dumps(payload, ensure_ascii=False, indent=2)


def _consolidate_evidence_in_batches(
    state: QueueMitraState,
    evidence: List[Dict[str, Any]],
) -> str:
    """
    When combined evidence exceeds the single-call token budget,
    process sources in small batches and consolidate into a grounded answer.
    Preserves source IDs and URLs.
    """
    logger.info(
        "generate_answer | batch_consolidation_started | total_sources=%d",
        len(evidence),
    )

    batch_notes: List[str] = []
    batch_size = 2

    for start in range(0, len(evidence), batch_size):
        batch = evidence[start : start + batch_size]
        # Ensure each batch fits comfortably under groq_prompt_budget_batch
        trimmed_batch = [
            {
                "id": item["id"],
                "title": item["title"],
                "url": item["url"],
                "official_domain": item["official_domain"],
                "content": item["content"][:1400],
            }
            for item in batch
        ]
        batch_prompt = _build_evidence_payload(state, trimmed_batch)
        est = estimate_messages_tokens(BATCH_EXTRACT_PROMPT, batch_prompt)
        logger.info(
            "generate_answer_batch | batch=%d | source_ids=%s | estimated_prompt_tokens=%d | context_reduction_applied=True",
            (start // batch_size) + 1,
            [item["id"] for item in trimmed_batch],
            est,
        )

        # Small pause between batch calls to avoid bursting TPM
        if start > 0:
            time.sleep(1.5)

        note = ask_llm_text(
            BATCH_EXTRACT_PROMPT,
            batch_prompt,
            max_tokens=700,
            node_name="generate_answer_batch",
        )
        batch_notes.append(note)

    source_directory = [
        {
            "id": item["id"],
            "title": item["title"],
            "url": item["url"],
            "official_domain": item["official_domain"],
        }
        for item in evidence
    ]

    consolidated_payload = json.dumps(
        {
            "citizen_question": state["query"],
            "intent": state.get("intent"),
            "service": state.get("service"),
            "location": {
                "state": state.get("state_name"),
                "district": state.get("district"),
                "locality": state.get("locality"),
            },
            "source_directory": source_directory,
            "extracted_batch_evidence": "\n\n".join(batch_notes),
        },
        ensure_ascii=False,
        indent=2,
    )

    resp_lang = normalize_language_code(state.get("response_language"))
    answer_system_prompt = f"{ANSWER_PROMPT}\n\n{build_language_instruction(resp_lang)}"

    est_final = estimate_messages_tokens(answer_system_prompt, consolidated_payload)
    logger.info(
        "generate_answer_consolidate | selected_sources=%d | estimated_prompt_tokens=%d | response_language=%s | context_reduction_applied=True",
        len(evidence),
        est_final,
        resp_lang,
    )

    return ask_llm_text(
        answer_system_prompt,
        consolidated_payload,
        max_tokens=_settings.llm_max_tokens_answer,
        node_name="generate_answer_consolidate",
    )


def generate_answer(state: QueueMitraState) -> QueueMitraState:

    resp_lang = normalize_language_code(state.get("response_language"))
    allowed, reason = validate_jurisdiction_for_operation(state, operation="answer")
    if not allowed:
        logger.warning("generate_answer | blocked due to unconfirmed jurisdiction")
        fallback_q = {
            "te": "మీరు ఏ రాష్ట్రం మరియు జిల్లాలో దరఖాస్తు చేస్తున్నారు?",
            "hi": "आप किस राज्य और जिले में आवेदन कर रहे हैं?",
        }.get(resp_lang, reason or "Which state and district are you applying in?")
        return {
            "needs_clarification": True,
            "clarification": fallback_q,
            "answer": fallback_q,
        }

    sources = state.get("sources", [])

    if not sources:
        logger.warning("generate_answer | no sources available")
        no_src_msg = {
            "te": "దీనికి నమ్మదగిన సమాధానం ఇవ్వడానికి ప్రభుత్వ వనరుల నుండి తగినంత సమాచారం లభించలేదు. దయచేసి సేవ పేరు మరియు ప్రాంతంతో మళ్లీ ప్రయత్నించండి.",
            "hi": "इसका विश्वसनीय उत्तर देने के लिए सरकारी स्रोतों से पर्याप्त जानकारी नहीं मिल सकी। कृपया सेवा के नाम और स्थान के साथ पुनः प्रयास करें।",
        }.get(
            resp_lang,
            (
                "I couldn't retrieve enough information from "
                "government sources to answer this reliably. "
                "I don't want to guess about official procedures. "
                "Please try again with the service name and location."
            ),
        )
        return {"answer": no_src_msg}

    selected_sources = sources[: _settings.max_selected_sources]
    evidence: List[Dict[str, Any]] = []

    for index, source in enumerate(selected_sources, start=1):
        evidence.append(
            {
                "id": index,
                "title": source["title"],
                "url": source["url"],
                "official_domain": source["official_domain"],
                "content": source["content"][: _settings.max_source_chars],
            }
        )

    resp_lang = normalize_language_code(state.get("response_language"))
    answer_system_prompt = f"{ANSWER_PROMPT}\n\n{build_language_instruction(resp_lang)}"

    prompt_json = _build_evidence_payload(state, evidence)
    estimated_tokens = estimate_messages_tokens(answer_system_prompt, prompt_json)
    context_reduced = len(sources) > len(selected_sources)

    logger.info(
        "generate_answer | node=generate_answer | retrieved_sources=%d | selected_sources=%d | estimated_prompt_tokens=%d | budget=%d | response_language=%s | context_reduction_applied=%s",
        len(sources),
        len(evidence),
        estimated_tokens,
        _settings.groq_prompt_budget_answer,
        resp_lang,
        context_reduced,
    )

    try:
        if estimated_tokens > _settings.groq_prompt_budget_answer:
            answer = _consolidate_evidence_in_batches(state, evidence)
        else:
            try:
                answer = ask_llm_text(
                    answer_system_prompt,
                    prompt_json,
                    max_tokens=_settings.llm_max_tokens_answer,
                    node_name="generate_answer",
                )
            except PayloadTooLargeError:
                logger.warning(
                    "generate_answer | 413 received despite estimate=%d — falling back to batch consolidation",
                    estimated_tokens,
                )
                answer = _consolidate_evidence_in_batches(state, evidence)

        logger.info("generate_answer | answer_len=%d", len(answer))

        return {"answer": answer}

    except Exception as error:
        logger.error("generate_answer | error: %s", error)

        return {
            "answer": (
                "I retrieved some information, but encountered "
                "an error while preparing the answer. "
                "Please try again.\n\n"
                f"Technical detail: {error}"
            )
        }


# ================================================================
# NODE: out_of_scope_node
# ================================================================

def out_of_scope_node(state: QueueMitraState) -> QueueMitraState:

    logger.info("out_of_scope_node | query=%r", state.get("query", "")[:80])

    return {
        "answer": (
            "I'm QueueMitra, your India-wide government service "
            "assistant.\n\n"
            "I can help with government offices, certificates, "
            "schemes, application procedures, required documents, "
            "fees, eligibility and related services.\n\n"
            "Please ask me a government-service-related question."
        )
    }
