"""
app/services/token_budget.py — Conservative token estimation, history summarization,
and query-relevant evidence extraction to stay safely under Groq's 8,000 TPM limit.
"""

import math
import re
from typing import Any, Dict, List


# Conservative ~3.2 chars/token + message framing overhead.
# Intentionally overestimates slightly so we never cross Groq's TPM limit.
_CHARS_PER_TOKEN = 3.2

_CIVIC_KEYWORDS = {
    "apply", "application", "certificate", "document", "documents", "required",
    "fee", "fees", "rs", "₹", "rupees", "free", "tahsildar", "tehsildar",
    "taluk", "mandal", "revenue", "edistrict", "e-district", "portal",
    "online", "offline", "csc", "eseva", "meeseva", "eligibility", "eligible",
    "process", "processing", "days", "time", "office", "department",
    "aadhaar", "ration", "voter", "pan", "income", "caste", "residence",
    "domicile", "affidavit", "attestation", "verification", "appeal", "reject",
}

_NOISE_PATTERNS = re.compile(
    r"^(skip to main content|home|about us|contact us|privacy policy|"
    r"terms of use|cookie|copyright|all rights reserved|screen reader|"
    r"font size|a\+|a-|sitemap|feedback|faq|login|sign in|register)$",
    re.IGNORECASE,
)


def estimate_tokens(text: str) -> int:
    """Conservatively estimate token count for a string."""
    if not text:
        return 0
    return math.ceil(len(text) / _CHARS_PER_TOKEN) + 4


def estimate_messages_tokens(system_prompt: str, user_prompt: str) -> int:
    """Conservatively estimate total prompt tokens for a system + user call."""
    return estimate_tokens(system_prompt) + estimate_tokens(user_prompt) + 24


def summarize_history_for_context(
    history: List[Dict[str, str]],
    max_tokens: int = 650,
) -> tuple[List[Dict[str, str]], bool]:
    """
    Keep recent turns intact (within budget) and condense older turns so
    user-provided service/location details are preserved without blowing up TPM.

    Returns (compact_history, was_reduced).
    """
    if not history:
        return [], False

    raw_tokens = sum(estimate_tokens(m.get("content", "")) for m in history)
    if raw_tokens <= max_tokens and len(history) <= 6:
        return history, False

    # Keep the latest 2 messages (truncated if very long) + a compact summary of older ones
    older = history[:-2] if len(history) > 2 else []
    recent = history[-2:]

    compact: List[Dict[str, str]] = []

    if older:
        snippets: List[str] = []
        for msg in older:
            role = msg.get("role", "user")
            content = " ".join(msg.get("content", "").split())
            if role == "user":
                snippets.append(f"User: {content[:160]}")
            else:
                # Keep only the first sentence/question from older assistant replies
                first_part = content.split("\n")[0][:140]
                snippets.append(f"Assistant: {first_part}")
        summary_text = "Earlier turns summary:\n" + "\n".join(snippets[-6:])
        compact.append({"role": "system", "content": summary_text[:900]})

    for msg in recent:
        role = msg.get("role", "user")
        content = msg.get("content", "").strip()
        if role == "assistant" and len(content) > 450:
            content = content[:450] + "…"
        elif role == "user" and len(content) > 400:
            content = content[:400] + "…"
        compact.append({"role": role, "content": content})

    return compact, True


def extract_relevant_evidence(
    text: str,
    query: str,
    service: str = "",
    state_name: str = "",
    district: str = "",
    max_chars: int = 1800,
) -> tuple[str, bool]:
    """
    Extract only query-relevant passages from an HTML/PDF page text,
    stripping navigation boilerplate and keeping top-scoring chunks in order.

    Returns (extracted_text, was_reduced).
    """
    cleaned = text.strip()
    if not cleaned:
        return "", False

    # Build query keyword set
    query_terms = {
        w.lower()
        for w in re.findall(r"[a-zA-Z0-9\u0900-\u097F]{3,}", f"{query} {service} {state_name} {district}")
    }

    # Split into logical lines / blocks
    raw_lines = [ln.strip() for ln in re.split(r"\n+", cleaned) if ln.strip()]

    # Filter obvious nav/boilerplate lines
    lines: List[str] = []
    seen_lines: set[str] = set()
    for ln in raw_lines:
        if len(ln) < 12 and not any(ch.isdigit() for ch in ln):
            continue
        if _NOISE_PATTERNS.match(ln):
            continue
        norm = ln.lower()
        if norm in seen_lines:
            continue
        seen_lines.add(norm)
        lines.append(ln)

    joined_clean = "\n".join(lines)
    if len(joined_clean) <= max_chars:
        return joined_clean, len(joined_clean) < len(cleaned)

    # Group into small chunks (~250-400 chars) and score by relevance
    chunks: List[tuple[int, int, str]] = []
    buf: List[str] = []
    buf_len = 0
    idx = 0

    for ln in lines:
        buf.append(ln)
        buf_len += len(ln) + 1
        if buf_len >= 260:
            chunk_text = "\n".join(buf)
            chunks.append((idx, _score_chunk(chunk_text, query_terms), chunk_text))
            idx += 1
            buf = []
            buf_len = 0

    if buf:
        chunk_text = "\n".join(buf)
        chunks.append((idx, _score_chunk(chunk_text, query_terms), chunk_text))

    # Select highest-scoring chunks up to max_chars, then restore original order
    ranked = sorted(chunks, key=lambda c: c[1], reverse=True)
    selected: List[tuple[int, str]] = []
    total_chars = 0

    for orig_idx, _score, chunk_text in ranked:
        addition = len(chunk_text) + 2
        if total_chars + addition > max_chars:
            if not selected:
                selected.append((orig_idx, chunk_text[:max_chars]))
            break
        selected.append((orig_idx, chunk_text))
        total_chars += addition

    selected.sort(key=lambda c: c[0])
    result = "\n\n".join(c[1] for c in selected)
    return result, True


def _score_chunk(chunk: str, query_terms: set[str]) -> int:
    lower = chunk.lower()
    words = set(re.findall(r"[a-zA-Z0-9\u0900-\u097F]{2,}", lower))
    query_hits = len(words & query_terms)
    civic_hits = len(words & _CIVIC_KEYWORDS)
    has_digits = 1 if any(ch.isdigit() for ch in chunk) else 0
    return query_hits * 4 + civic_hits * 2 + has_digits

