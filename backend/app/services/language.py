"""
app/services/language.py — Central language configuration and detection.

Supports:
- English (en)
- Telugu (te) — native Telugu script & Romanized Telugu (Tenglish)
- Hindi (hi) — Devanagari script & Romanized Hindi (Hinglish)
- Mixed-language queries (Telugu+English, Hindi+English)
- Explicit language override directives (e.g. "please explain in English")

Designed for clean extensibility to additional Indian languages.
"""

import logging
import re
from dataclasses import dataclass
from typing import Dict, Optional, Tuple

logger = logging.getLogger(__name__)

SUPPORTED_LANGUAGES: Dict[str, str] = {
    "en": "English",
    "te": "Telugu",
    "hi": "Hindi",
}

DEFAULT_LANGUAGE = "en"

LANGUAGE_INSTRUCTION = """
Respond in {language_name} ({language_code}).

STRICT SCRIPT & LANGUAGE RULES:
{script_rule}
- Preserve official organization names, government portal names, URLs,
  document names, and technical terms (e.g., CBSE, DigiLocker, Aadhaar, PAN,
  MeeSeva, Parivahan, Tahsildar) alongside natural {language_name} explanations.
- Never translate URLs or official reference IDs.
- Never switch to English merely because retrieved documents or search results are in English.
- Translate the explanation, not the underlying facts.
- Never sacrifice factual accuracy or omit unverified warnings for translation.
"""

_SCRIPT_RULES: Dict[str, str] = {
    "te": (
        "- Write the ENTIRE response in natural Telugu script (తెలుగు లిపి).\n"
        "- Even if the user wrote in Romanized Telugu (Tenglish) or mixed Telugu+English, "
        "respond in natural Telugu script (not Romanized Telugu)."
    ),
    "hi": (
        "- Write the ENTIRE response in natural Devanagari script (हिन्दी देवनागरी लिपि).\n"
        "- Even if the user wrote in Romanized Hindi (Hinglish) or mixed Hindi+English, "
        "respond in natural Devanagari script (not Romanized Hindi)."
    ),
    "en": "- Write the response in clear, natural English.",
}

_TELUGU_RE = re.compile(r"[\u0C00-\u0C7F]")
_DEVANAGARI_RE = re.compile(r"[\u0900-\u097F]")

# Strong uniquely-Telugu Romanized words (pronouns, verbs, question words, case/postpositions)
_TELUGU_STRONG_WORDS = {
    "nenu", "naaku", "naku", "naa", "maaku", "maku", "memu", "meeru", "meeku",
    "kavali", "kaavali", "kavalante", "kavalsina", "kaavalsina",
    "pogottukunnanu", "pogottukunna", "poyindi", "poyayi", "poindi",
    "ela", "enduku", "ekkada", "eppudu", "epudu", "evaru", "emiti", "enti",
    "cheppandi", "chepandi", "chesukovali", "cheyali", "cheyyali", "cheyadam",
    "pondali", "pondadam", "teesukovali", "tisukovali", "theesukovali",
    "unnadi", "undi", "unna", "unnayi", "ledu", "levu", "kaadu", "kadu",
    "yokka", "kosam", "gurinchi", "gurinch", "taragathi", "taragati",
    "pado", "padava", "markulu", "darakhastu", "aadayam", "kulam", "nivasam",
    "panchayati", "sare", "inka", "ippudu", "mariyu", "dwara", "nundi", "nunchi",
    "rayali", "ivvali", "vellali", "chudandi", "teliyadu", "telusu",
}

# Morphological Telugu verb/noun suffixes commonly seen in Romanized Telugu
_TELUGU_MORPH_RE = re.compile(
    r"^(?:[a-z]+(?:kunnanu|kovali|kuntanu|chesukovali|poyindi|ppandi|andi|yali|dam|nundi|gurinchi))$",
    re.IGNORECASE,
)

# Strong uniquely-Hindi Romanized words
_HINDI_STRONG_WORDS = {
    "mujhe", "muze", "mujhko", "meri", "mera", "mere", "apna", "apni", "apne",
    "humko", "hume", "tumhe", "aapko", "hamara", "hamari",
    "kya", "kaise", "kahan", "kaha", "kab", "kaun", "kyun", "kyon",
    "chahiye", "chaiye", "chahie", "chaahiye",
    "hai", "hain", "hoon", "hu", "tha", "thi", "hoga", "hogi",
    "nahi", "nhi", "nahee",
    "karna", "karne", "karni", "karo", "karein", "karen", "kijiye",
    "bataiye", "batao", "bataye", "batana",
    "kho", "gayi", "gaya", "gaye", "gai",
    "banwana", "banwani", "banwane", "nikalwana", "nikalna", "milega", "milegi",
    "leni", "lena", "dena", "sarkari", "praman", "patra", "jaati", "jati",
    "aay", "niwas", "dastavez", "kagaz", "kaagaz",
    "mein", "liye", "wala", "wali", "wale", "abhi", "yahan", "wahan",
}

_HINDI_PHRASES = (
    "kho gayi", "kho gaya", "kaise milega", "kaise banwaye", "kaise kare",
    "kya karna", "bataiye", "chahiye", "theek hai",
)

# Common English function words used to detect mixed-language vs pure Romanized
_ENGLISH_FUNCTION_WORDS = {
    "what", "should", "how", "where", "when", "which", "who", "why",
    "please", "explain", "tell", "give", "help", "need", "want", "lost",
    "the", "is", "are", "was", "were", "can", "could", "would", "will",
    "for", "with", "from", "this", "that", "have", "has", "about",
}

# Short conversational acknowledgements that should inherit conversation context
_AMBIGUOUS_SHORT_REPLIES = {
    "ok", "okay", "yes", "no", "hmm", "hm", "han", "ha", "ji", "thanks", "thank",
}

# Explicit user language override patterns
_EXPLICIT_EN_RE = re.compile(
    r"\b(?:in\s+english|explain\s+in\s+english|answer\s+in\s+english|english\s+(?:lo|mein|me)|to\s+english)\b",
    re.IGNORECASE,
)
_EXPLICIT_TE_RE = re.compile(
    r"(?:\bin\s+telugu\b|\btelugu\s+(?:lo|mein|me)\b|తెలుగులో)",
    re.IGNORECASE,
)
_EXPLICIT_HI_RE = re.compile(
    r"(?:\bin\s+hindi\b|\bhindi\s+(?:mein|me|lo)\b|हिंदी\s*में|हिन्दी\s*में)",
    re.IGNORECASE,
)


@dataclass(frozen=True)
class LanguageDetectionResult:
    detected_language: str
    language_confidence: str  # "high" | "medium" | "low"
    input_script: str         # "telugu" | "devanagari" | "latin" | "mixed" | "other"
    is_mixed_language: bool
    response_language: str
    explicit_override: Optional[str] = None


@dataclass(frozen=True)
class ResolvedLanguages:
    preferred_language: str
    detected_language: str
    response_language: str
    confidence: str  # "high" | "medium" | "low"
    input_script: str = "latin"
    is_mixed_language: bool = False


def normalize_language_code(code: Optional[str]) -> str:
    if not code or not isinstance(code, str):
        return DEFAULT_LANGUAGE
    cleaned = code.strip().lower().split("-")[0]
    return cleaned if cleaned in SUPPORTED_LANGUAGES else DEFAULT_LANGUAGE


def _extract_explicit_language_override(text: str) -> Optional[str]:
    if _EXPLICIT_EN_RE.search(text):
        return "en"
    if _EXPLICIT_TE_RE.search(text):
        return "te"
    if _EXPLICIT_HI_RE.search(text):
        return "hi"
    return None


def detect_language_details(
    text: str,
    preferred_language: str = DEFAULT_LANGUAGE,
) -> LanguageDetectionResult:
    """
    Detect script, Romanized Telugu/Hindi, English, and mixed-language signals.
    Returns structured LanguageDetectionResult without unnecessary LLM calls.
    """
    pref = normalize_language_code(preferred_language)
    cleaned = (text or "").strip()
    if not cleaned:
        return LanguageDetectionResult(
            detected_language=pref,
            language_confidence="low",
            input_script="other",
            is_mixed_language=False,
            response_language=pref,
        )

    explicit_override = _extract_explicit_language_override(cleaned)

    telugu_chars = len(_TELUGU_RE.findall(cleaned))
    devanagari_chars = len(_DEVANAGARI_RE.findall(cleaned))
    latin_tokens = re.findall(r"[a-zA-Z]+", cleaned.lower())
    latin_count = len(latin_tokens)

    # 1. Native script detection
    if telugu_chars >= 2 and telugu_chars >= devanagari_chars:
        is_mixed = latin_count >= 2
        return LanguageDetectionResult(
            detected_language="te",
            language_confidence="high",
            input_script="mixed" if is_mixed else "telugu",
            is_mixed_language=is_mixed,
            response_language=explicit_override or "te",
            explicit_override=explicit_override,
        )

    if devanagari_chars >= 2 and devanagari_chars > telugu_chars:
        is_mixed = latin_count >= 2
        return LanguageDetectionResult(
            detected_language="hi",
            language_confidence="high",
            input_script="mixed" if is_mixed else "devanagari",
            is_mixed_language=is_mixed,
            response_language=explicit_override or "hi",
            explicit_override=explicit_override,
        )

    # 2. Short / non-lexical inputs (PIN codes, single location names, "ok")
    if latin_count == 0:
        return LanguageDetectionResult(
            detected_language=pref,
            language_confidence="low",
            input_script="other",
            is_mixed_language=False,
            response_language=explicit_override or pref,
            explicit_override=explicit_override,
        )

    token_set = set(latin_tokens)
    if latin_count <= 2 and token_set <= _AMBIGUOUS_SHORT_REPLIES:
        return LanguageDetectionResult(
            detected_language=pref,
            language_confidence="low",
            input_script="latin",
            is_mixed_language=False,
            response_language=explicit_override or pref,
            explicit_override=explicit_override,
        )

    # 3. Romanized Telugu & Hindi contextual scoring
    lowered = cleaned.lower()
    te_hits = len(token_set & _TELUGU_STRONG_WORDS)
    te_morph_hits = sum(
        1 for tok in latin_tokens if len(tok) >= 6 and _TELUGU_MORPH_RE.match(tok)
    )
    te_score = te_hits + (1 if te_morph_hits > 0 and te_hits == 0 else 0)

    hi_hits = len(token_set & _HINDI_STRONG_WORDS)
    hi_phrase_hits = sum(1 for phrase in _HINDI_PHRASES if phrase in lowered)
    hi_score = hi_hits + hi_phrase_hits

    en_func_hits = len(token_set & _ENGLISH_FUNCTION_WORDS)

    if te_score >= 1 and te_score > hi_score:
        # Even 1 strong uniquely-Telugu marker (e.g. "Nenu ... pogottukunnanu" or "Naaku ... kavali")
        # identifies Romanized Telugu / Tenglish-mixed input reliably.
        conf = "high" if te_hits >= 2 or te_morph_hits >= 1 else "medium"
        is_mixed = en_func_hits >= 1 or latin_count > (te_hits + te_morph_hits + 1)
        return LanguageDetectionResult(
            detected_language="te",
            language_confidence=conf,
            input_script="latin",
            is_mixed_language=is_mixed,
            response_language=explicit_override or "te",
            explicit_override=explicit_override,
        )

    if hi_score >= 1 and hi_score > te_score:
        conf = "high" if hi_hits >= 2 or hi_phrase_hits >= 1 else "medium"
        is_mixed = en_func_hits >= 1 or latin_count > (hi_hits + 1)
        return LanguageDetectionResult(
            detected_language="hi",
            language_confidence=conf,
            input_script="latin",
            is_mixed_language=is_mixed,
            response_language=explicit_override or "hi",
            explicit_override=explicit_override,
        )

    # 4. Pure English detection (only when no Romanized Telugu/Hindi markers matched)
    if latin_count >= 3 and (en_func_hits >= 1 or latin_count >= 4):
        return LanguageDetectionResult(
            detected_language="en",
            language_confidence="medium" if en_func_hits == 0 else "high",
            input_script="latin",
            is_mixed_language=False,
            response_language=explicit_override or "en",
            explicit_override=explicit_override,
        )

    return LanguageDetectionResult(
        detected_language=pref,
        language_confidence="low",
        input_script="latin",
        is_mixed_language=False,
        response_language=explicit_override or pref,
        explicit_override=explicit_override,
    )


def detect_message_language(
    text: str,
    preferred_language: str = DEFAULT_LANGUAGE,
) -> Tuple[str, str]:
    """Backward-compatible helper returning (detected_language, confidence)."""
    res = detect_language_details(text, preferred_language)
    return res.detected_language, res.language_confidence


def resolve_languages(
    text: str,
    preferred_language: Optional[str] = None,
    explicit_response_language: Optional[str] = None,
) -> ResolvedLanguages:
    """
    Determine preferred, detected, and response languages for a turn.
    Respects explicit language directives in text (e.g. "explain in English"),
    explicit UI overrides, and falls back to conversation preferred_language on low confidence.
    """
    pref = normalize_language_code(preferred_language)
    details = detect_language_details(text, pref)

    if explicit_response_language and normalize_language_code(explicit_response_language) == explicit_response_language.strip().lower():
        resp_lang = normalize_language_code(explicit_response_language)
    elif details.explicit_override:
        resp_lang = details.explicit_override
    elif details.language_confidence in ("high", "medium"):
        resp_lang = details.response_language
    else:
        resp_lang = pref

    return ResolvedLanguages(
        preferred_language=pref,
        detected_language=details.detected_language,
        response_language=resp_lang,
        confidence=details.language_confidence,
        input_script=details.input_script,
        is_mixed_language=details.is_mixed_language,
    )


def build_language_instruction(response_language: str) -> str:
    code = normalize_language_code(response_language)
    name = SUPPORTED_LANGUAGES.get(code, "English")
    script_rule = _SCRIPT_RULES.get(code, _SCRIPT_RULES["en"])
    return LANGUAGE_INSTRUCTION.format(
        language_name=name,
        language_code=code,
        script_rule=script_rule,
    ).strip()
