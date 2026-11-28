"""
app/services/llm.py — Groq LLM helpers with token-budget logging and 413/429 handling.

Faithfully ported from the Colab notebook and hardened for Groq's 8,000 TPM limit.
"""

import json
import logging
import re
import time
from typing import Any, Dict

from groq import APIStatusError, Groq

from app.core.config import get_settings
from app.services.token_budget import estimate_messages_tokens

logger = logging.getLogger(__name__)
_settings = get_settings()

# Single shared Groq client (thread-safe; connections are reused internally)
_groq_client: Groq | None = None


class PayloadTooLargeError(RuntimeError):
    """Raised when Groq rejects a request with HTTP 413 (request/TPM too large)."""


def get_groq_client() -> Groq:
    global _groq_client
    if _groq_client is None:
        _groq_client = Groq(api_key=_settings.groq_api_key)
    return _groq_client


def _status_code_of(exc: Exception) -> int | None:
    if isinstance(exc, APIStatusError):
        return exc.status_code
    return getattr(exc, "status_code", None)


def _is_413_error(exc: Exception) -> bool:
    code = _status_code_of(exc)
    if code == 413:
        return True
    msg = str(exc).lower()
    return "413" in msg or "request too large" in msg or "payload too large" in msg


def _is_429_error(exc: Exception) -> bool:
    code = _status_code_of(exc)
    if code == 429:
        return True
    msg = str(exc).lower()
    return "429" in msg or "rate_limit" in msg or "rate limit" in msg


# ---------------------------------------------------------------------------
# Core text helper
# ---------------------------------------------------------------------------

def ask_llm_text(
    system_prompt: str,
    user_prompt: str,
    max_tokens: int | None = None,
    node_name: str = "unknown",
) -> str:
    """
    Call Groq and return raw text content, with pre-call token-budget logging
    and bounded retry/backoff for 429 rate-limit responses.
    Raises PayloadTooLargeError on HTTP 413 so callers can reduce/batch context.
    """

    if max_tokens is None:
        max_tokens = _settings.llm_max_tokens_text

    estimated_prompt_tokens = estimate_messages_tokens(system_prompt, user_prompt)
    logger.info(
        "groq_call | node=%s | model=%s | estimated_prompt_tokens=%d | max_completion_tokens=%d",
        node_name,
        _settings.groq_model,
        estimated_prompt_tokens,
        max_tokens,
    )

    client = get_groq_client()
    max_retries = _settings.llm_rate_limit_retries

    for attempt in range(max_retries + 1):
        try:
            response = client.chat.completions.create(
                model=_settings.groq_model,
                messages=[
                    {"role": "system", "content": system_prompt},
                    {"role": "user", "content": user_prompt},
                ],
                max_tokens=max_tokens,
            )

            content = response.choices[0].message.content

            if not content:
                raise ValueError("The model returned an empty response.")

            return content.strip()

        except Exception as exc:
            if _is_413_error(exc):
                logger.warning(
                    "groq_413 | node=%s | estimated_prompt_tokens=%d | error=%s",
                    node_name,
                    estimated_prompt_tokens,
                    exc,
                )
                raise PayloadTooLargeError(str(exc)) from exc

            if _is_429_error(exc) and attempt < max_retries:
                backoff = min(2 ** (attempt + 1) + 1, 12)
                logger.warning(
                    "groq_429 | node=%s | attempt=%d/%d | sleeping=%ds | error=%s",
                    node_name,
                    attempt + 1,
                    max_retries + 1,
                    backoff,
                    exc,
                )
                time.sleep(backoff)
                continue

            raise


# ---------------------------------------------------------------------------
# JSON recovery helper (from Colab)
# ---------------------------------------------------------------------------

def extract_json(text: str) -> Dict[str, Any]:
    """
    Recover a JSON object from ordinary model text.

    Handles:
    - Markdown code fences
    - Text surrounding JSON
    - Braces inside quoted strings
    """

    cleaned = text.strip()

    cleaned = re.sub(r"^```(?:json)?\s*", "", cleaned, flags=re.IGNORECASE)
    cleaned = re.sub(r"\s*```$", "", cleaned)

    try:
        result = json.loads(cleaned)
        if isinstance(result, dict):
            return result
    except json.JSONDecodeError:
        pass

    start = cleaned.find("{")

    if start == -1:
        raise ValueError("No JSON object found in model response.")

    depth = 0
    inside_string = False
    escaped = False

    for index in range(start, len(cleaned)):

        char = cleaned[index]

        if inside_string:
            if escaped:
                escaped = False
            elif char == "\\":
                escaped = True
            elif char == '"':
                inside_string = False
            continue

        if char == '"':
            inside_string = True
        elif char == "{":
            depth += 1
        elif char == "}":
            depth -= 1

            if depth == 0:
                candidate = cleaned[start : index + 1]
                result = json.loads(candidate)
                if isinstance(result, dict):
                    return result
                break

    raise ValueError("Could not extract a valid JSON object.")


# ---------------------------------------------------------------------------
# JSON-requesting helper (with retry)
# ---------------------------------------------------------------------------

def ask_llm_json(
    system_prompt: str,
    user_prompt: str,
    retries: int | None = None,
    node_name: str = "understand_query",
    max_tokens: int | None = None,
) -> Dict[str, Any]:
    """
    JSON is requested as normal text.
    Python validates it and retries when necessary.
    """

    if retries is None:
        retries = _settings.llm_json_retries
    if max_tokens is None:
        max_tokens = _settings.llm_max_tokens_json

    last_error: Exception | None = None

    for attempt in range(retries + 1):

        prompt = user_prompt

        if attempt > 0:
            prompt += (
                "\n\nYour previous response could not be parsed. "
                "Return ONLY one valid JSON object. "
                "Do not use markdown or explanatory text."
            )

        try:
            raw = ask_llm_text(
                system_prompt,
                prompt,
                max_tokens=max_tokens,
                node_name=node_name,
            )

            result = extract_json(raw)

            logger.debug("ask_llm_json — parsed OK on attempt %d", attempt + 1)

            return result

        except PayloadTooLargeError:
            raise

        except Exception as error:
            last_error = error
            logger.warning(
                "ask_llm_json — attempt %d failed: %s", attempt + 1, error
            )

            if attempt < retries:
                time.sleep(1)

    raise RuntimeError(
        f"Model JSON generation failed after {retries + 1} attempts: {last_error}"
    )
