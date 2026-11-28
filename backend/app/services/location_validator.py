"""
app/services/location_validator.py — Central location validation and anti-hallucination guardrails.

Enforces strict separation between:
1. User's current physical location (optional proximity hint only)
2. Service jurisdiction (state / district / locality where the application belongs)
3. Office location (responsible government office)

Allowed location sources:
- Explicit location in the user's current message ("user_message")
- Location confirmed earlier in the SAME service conversation ("conversation_history")
- Location explicitly selected by the user in the UI selector ("user_selector")
"""

import re
from dataclasses import dataclass
from typing import Any, Dict, List, Optional, Tuple


STATE_ABBREVIATIONS: Dict[str, str] = {
    "ap": "andhra pradesh",
    "ar": "arunachal pradesh",
    "as": "assam",
    "br": "bihar",
    "cg": "chhattisgarh",
    "dl": "delhi",
    "ga": "goa",
    "gj": "gujarat",
    "hp": "himachal pradesh",
    "hr": "haryana",
    "jh": "jharkhand",
    "jk": "jammu and kashmir",
    "ka": "karnataka",
    "kl": "kerala",
    "mh": "maharashtra",
    "ml": "meghalaya",
    "mn": "manipur",
    "mp": "madhya pradesh",
    "mz": "mizoram",
    "nl": "nagaland",
    "od": "odisha",
    "or": "odisha",
    "pb": "punjab",
    "py": "puducherry",
    "rj": "rajasthan",
    "sk": "sikkim",
    "tg": "telangana",
    "tn": "tamil nadu",
    "tr": "tripura",
    "ts": "telangana",
    "uk": "uttarakhand",
    "up": "uttar pradesh",
    "wb": "west bengal",
}

_NATIONAL_SERVICE_KEYWORDS = (
    "passport",
    "pan card",
    "pan ",
    "aadhaar",
    "aadhar",
    "epfo",
    "epf",
    "provident fund",
    "nps",
    "national pension",
    "income tax",
    "itr",
    "railways",
    "irctc",
    "voter id",
    "election commission",
    "digilocker",
)

_LOCAL_OFFICE_INTENT_KEYWORDS = (
    "where",
    "office",
    "address",
    "nearest",
    "near me",
    "tahsildar",
    "tehsildar",
    "mandal",
    "taluk",
    "rto",
    "municipal",
    "panchayat",
    "ward",
    "village",
    "kendra",
    "centre",
    "center",
)

_DISTRICT_REQUIRED_SERVICES = (
    "income certificate",
    "caste certificate",
    "domicile",
    "residence certificate",
    "nativity",
    "birth certificate",
    "death certificate",
    "marriage certificate",
    "ration card",
    "driving licence",
    "driving license",
    "learner licence",
    "vehicle registration",
    "land record",
    "patta",
    "khata",
    "encumbrance",
)


@dataclass(frozen=True)
class VerifiedLocationResult:
    service_state: Optional[str]
    service_district: Optional[str]
    service_locality: Optional[str]
    location_source: Optional[str]
    location_confirmed: bool
    location_confirmation_required: bool
    is_national_service: bool
    clarification_question: Optional[str]


def _clean_loc(value: Optional[str]) -> Optional[str]:
    if not value or not isinstance(value, str):
        return None
    cleaned = value.strip()
    return cleaned if cleaned else None


def is_national_service(service: str, query: str) -> bool:
    """
    Return True only for genuinely national-level central services when
    the user is NOT asking for a specific local/nearest office.
    """
    combined = f"{service} {query}".lower()
    is_national = any(kw in combined for kw in _NATIONAL_SERVICE_KEYWORDS)
    if not is_national:
        return False

    # Even for Passport/Aadhaar, asking for a nearest/local office needs location
    asks_local_office = any(kw in query.lower() for kw in ("nearest", "near me", "where is", "local office", "address of"))
    return not asks_local_office


def requires_district_for_service(service: str, intent: str, query: str) -> bool:
    """Return True when district-level specificity is genuinely required."""
    combined = f"{service} {intent} {query}".lower()
    asks_office = any(kw in combined for kw in _LOCAL_OFFICE_INTENT_KEYWORDS)
    if asks_office:
        return True
    return any(svc in combined for svc in _DISTRICT_REQUIRED_SERVICES) and (
        "where" in combined or "office" in combined or "apply" in combined
    )


def _text_mentions_location(text: str, location_value: str) -> bool:
    """Check whether `text` explicitly mentions `location_value` or its known abbreviation."""
    if not text or not location_value:
        return False
    norm_text = " ".join(text.lower().split())
    norm_loc = location_value.strip().lower()
    if norm_loc in norm_text:
        return True

    # Check token-level abbreviations like "AP" -> "andhra pradesh"
    tokens = re.findall(r"[a-z]+", norm_text)
    for tok in tokens:
        if STATE_ABBREVIATIONS.get(tok) == norm_loc:
            return True
    return False


def verify_location_grounding(
    candidate_state: Optional[str],
    candidate_district: Optional[str],
    candidate_locality: Optional[str],
    current_query: str,
    history: List[Dict[str, str]],
    explicit_hints: Optional[Dict[str, Optional[str]]] = None,
    service: str = "",
    intent: str = "",
    llm_needs_clarification: bool = False,
    llm_clarification: str = "",
    hint_source: Optional[str] = None,
    prior_state: Optional[str] = None,
    prior_district: Optional[str] = None,
    prior_locality: Optional[str] = None,
    pending_clarification: bool = False,
    response_language: str = "en",
) -> VerifiedLocationResult:
    """
    Verify that any candidate state/district/locality came from an allowed
    source (current message, active conversation history, or explicit UI selector).
    Rejects LLM-hallucinated locations and determines whether clarification is needed.
    """
    hints = explicit_hints or {}
    hint_state = _clean_loc(hints.get("state"))
    hint_district = _clean_loc(hints.get("district"))
    hint_locality = _clean_loc(hints.get("locality"))
    selector_source = hint_source or "manual_location_selector"

    cand_state = _clean_loc(candidate_state)
    cand_district = _clean_loc(candidate_district)
    cand_locality = _clean_loc(candidate_locality)

    history_text = " ".join(
        m.get("content", "") for m in history if m.get("role") in ("user", "assistant")
    )

    verified_state: Optional[str] = None
    verified_district: Optional[str] = None
    verified_locality: Optional[str] = None
    location_source: Optional[str] = None

    # 1. Check candidate state against allowed sources
    if cand_state:
        if _text_mentions_location(current_query, cand_state):
            verified_state = cand_state
            location_source = "natural_language_reply" if pending_clarification else "user_message"
        elif hint_state and cand_state.lower() == hint_state.lower():
            verified_state = hint_state
            location_source = selector_source
        elif _text_mentions_location(history_text, cand_state) or (
            prior_state and cand_state.lower() == prior_state.lower()
        ):
            verified_state = cand_state
            location_source = "conversation_history"
        # Else: LLM hallucinated a state not in query, history, or selector -> discard!
    elif hint_state:
        verified_state = hint_state
        location_source = selector_source
    elif pending_clarification and prior_state:
        # User answered a district clarification (e.g. "Anantapur") after state was already set
        verified_state = _clean_loc(prior_state)
        location_source = "conversation_history"

    # 2. Check candidate district against allowed sources
    if cand_district:
        if _text_mentions_location(current_query, cand_district):
            verified_district = cand_district
            if location_source is None:
                location_source = "natural_language_reply" if pending_clarification else "user_message"
        elif hint_district and cand_district.lower() == hint_district.lower():
            verified_district = hint_district
            location_source = location_source or selector_source
        elif _text_mentions_location(history_text, cand_district) or (
            prior_district and cand_district.lower() == prior_district.lower()
        ):
            verified_district = cand_district
            location_source = location_source or "conversation_history"
    elif hint_district and (not verified_state or not hint_state or verified_state.lower() == hint_state.lower()):
        verified_district = hint_district
        location_source = location_source or selector_source
    elif pending_clarification and prior_district and verified_state and prior_state and verified_state.lower() == prior_state.lower():
        verified_district = _clean_loc(prior_district)

    # 3. Check candidate locality against allowed sources
    if cand_locality:
        if (
            _text_mentions_location(current_query, cand_locality)
            or (hint_locality and cand_locality.lower() == hint_locality.lower())
            or _text_mentions_location(history_text, cand_locality)
            or (prior_locality and cand_locality.lower() == prior_locality.lower())
        ):
            verified_locality = cand_locality
    elif hint_locality and (not verified_state or not hint_state or verified_state.lower() == hint_state.lower()):
        verified_locality = hint_locality
    elif pending_clarification and prior_locality and verified_state and prior_state and verified_state.lower() == prior_state.lower():
        verified_locality = _clean_loc(prior_locality)

    national = is_national_service(service, current_query)
    location_confirmed = bool(verified_state)

    # Determine if clarification is strictly required
    needs_district = requires_district_for_service(service, intent, current_query)
    clarification_q: Optional[str] = None
    confirmation_required = False

    if not national:
        if not verified_state:
            confirmation_required = True
            svc_label = service.strip() or (
                "ఈ ప్రభుత్వ సేవ" if response_language == "te"
                else "इस सरकारी सेवा" if response_language == "hi"
                else "this government service"
            )
            if llm_needs_clarification and llm_clarification.strip():
                clarification_q = llm_clarification.strip()
            elif response_language == "te":
                clarification_q = (
                    f"{svc_label} కోసం మీరు ఏ రాష్ట్రం మరియు జిల్లాలో దరఖాస్తు చేస్తున్నారు? "
                    "దరఖాస్తు విధానం మరియు సంబంధిత కార్యాలయాలు ప్రాంతాన్ని బట్టి మారుతాయి."
                )
            elif response_language == "hi":
                clarification_q = (
                    f"आप {svc_label} के लिए किस राज्य और जिले में आवेदन कर रहे हैं? "
                    "आवेदन प्रक्रिया और संबंधित कार्यालय स्थान के अनुसार बदलते हैं।"
                )
            else:
                clarification_q = (
                    f"Which state and district do you need {svc_label} for? "
                    "The application process and responsible authorities differ by location."
                )
        elif needs_district and not verified_district:
            confirmation_required = True
            svc_label = service.strip() or (
                "ఈ సేవ" if response_language == "te"
                else "इस सेवा" if response_language == "hi"
                else "this service"
            )
            if llm_needs_clarification and llm_clarification.strip() and "district" in llm_clarification.lower():
                clarification_q = llm_clarification.strip()
            elif response_language == "te":
                clarification_q = f"{verified_state} లోని ఏ జిల్లాలో మీరు {svc_label} కోసం దరఖాస్తు చేస్తున్నారు?"
            elif response_language == "hi":
                clarification_q = f"आप {verified_state} के किस जिले में {svc_label} के लिए आवेदन कर रहे हैं?"
            else:
                clarification_q = f"Which district in {verified_state} are you applying in for {svc_label}?"

    return VerifiedLocationResult(
        service_state=verified_state,
        service_district=verified_district,
        service_locality=verified_locality,
        location_source=location_source,
        location_confirmed=location_confirmed,
        location_confirmation_required=confirmation_required,
        is_national_service=national,
        clarification_question=clarification_q,
    )


def validate_jurisdiction_for_operation(
    state: Dict[str, Any],
    operation: str = "search",
) -> Tuple[bool, Optional[str]]:
    """
    Central guardrail before state-specific retrieval, answer generation,
    or Visit Kit generation.

    Returns (allowed, reason_or_clarification).
    """
    if state.get("is_national_service"):
        return True, None

    service_state = _clean_loc(state.get("service_state") or state.get("state_name"))
    service_district = _clean_loc(state.get("service_district") or state.get("district"))
    location_confirmed = bool(state.get("location_confirmed"))

    if not service_state or not location_confirmed:
        svc = state.get("service") or "this government service"
        return (
            False,
            f"Which state and district do you need {svc} for? The application process and responsible authorities differ by location.",
        )

    if operation == "office_discovery":
        service = str(state.get("service") or "")
        query = str(state.get("query") or "")
        if requires_district_for_service(service, str(state.get("intent") or ""), query) and not service_district:
            return (
                False,
                f"Which district in {service_state} do you need {service or 'this service'} for? District details are needed to identify the responsible office.",
            )

    return True, None
