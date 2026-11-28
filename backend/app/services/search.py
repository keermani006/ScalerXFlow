"""
app/services/search.py — Tavily search and HTML/PDF page fetching.

Faithfully ported from the Colab notebook.
"""

import logging
from typing import Any, Dict, List
from urllib.parse import urlparse

import pymupdf
import requests
from bs4 import BeautifulSoup
from tavily import TavilyClient

from app.core.config import get_settings

logger = logging.getLogger(__name__)
_settings = get_settings()

# ---------------------------------------------------------------------------
# Shared HTTP session
# ---------------------------------------------------------------------------

_http_session: requests.Session | None = None


def get_http_session() -> requests.Session:
    global _http_session
    if _http_session is None:
        _http_session = requests.Session()
        _http_session.headers.update(
            {
                "User-Agent": (
                    "Mozilla/5.0 (compatible; QueueMitra/1.0; "
                    "+https://example.org)"
                )
            }
        )
    return _http_session


# ---------------------------------------------------------------------------
# Shared Tavily client
# ---------------------------------------------------------------------------

_tavily_client: TavilyClient | None = None


def get_tavily_client() -> TavilyClient:
    global _tavily_client
    if _tavily_client is None:
        _tavily_client = TavilyClient(api_key=_settings.tavily_api_key)
    return _tavily_client


# ---------------------------------------------------------------------------
# Source classifier
# ---------------------------------------------------------------------------

def classify_source(url: str) -> bool:
    """Return True when the URL looks like an official Indian government domain."""

    try:
        host = (urlparse(url).hostname or "").lower().split(":")[0]

        return (
            host == "gov.in"
            or host.endswith(".gov.in")
            or host == "nic.in"
            or host.endswith(".nic.in")
        )

    except Exception:
        return False


# ---------------------------------------------------------------------------
# Page fetcher — HTML and PDF (from Colab)
# ---------------------------------------------------------------------------

def fetch_page(url: str) -> str:
    """Fetch and extract plain text from an HTML page or PDF."""

    try:
        parsed = urlparse(url)

        if parsed.scheme not in ("http", "https"):
            return ""

        session = get_http_session()

        response = session.get(
            url,
            timeout=(
                _settings.http_connect_timeout,
                _settings.http_read_timeout,
            ),
            allow_redirects=True,
        )

        response.raise_for_status()

        content_type = response.headers.get("Content-Type", "").lower()

        # PDF extraction
        is_pdf = (
            "application/pdf" in content_type
            or response.content[:5] == b"%PDF-"
        )

        if is_pdf:
            try:
                doc = pymupdf.open(stream=response.content, filetype="pdf")
                pages = [page.get_text("text") for page in doc]
                doc.close()
                return "\n".join(pages)[:10000]
            except Exception:
                return ""

        # HTML extraction
        if "html" not in content_type:
            return ""

        soup = BeautifulSoup(response.text, "html.parser")

        for element in soup(
            ["script", "style", "nav", "footer", "header", "noscript", "svg"]
        ):
            element.decompose()

        return soup.get_text(separator="\n", strip=True)[:10000]

    except requests.exceptions.RequestException:
        return ""

    except Exception:
        return ""


# ---------------------------------------------------------------------------
# Tavily search
# ---------------------------------------------------------------------------

def run_tavily_search(queries: List[str]) -> tuple[List[Dict[str, Any]], List[str]]:
    """
    Execute up to 3 Tavily queries, de-duplicate by URL, sort by
    official-domain then score.

    Returns (sources, errors).
    """

    client = get_tavily_client()
    collected: Dict[str, Dict[str, Any]] = {}
    errors: List[str] = []

    for query in queries:

        try:
            logger.info("Tavily search: %r", query)

            response = client.search(
                query=query,
                search_depth=_settings.tavily_search_depth,
                max_results=_settings.tavily_max_results,
                include_raw_content="markdown",
                country="india",
                timeout=_settings.tavily_timeout,
            )

            for item in response.get("results", []):

                url = item.get("url", "").strip()

                if not url:
                    continue

                if url not in collected:
                    collected[url] = {
                        "title": item.get("title", ""),
                        "url": url,
                        "content": item.get("raw_content") or "",
                        "snippet": item.get("content") or "",
                        "score": item.get("score", 0),
                        "official_domain": classify_source(url),
                    }

        except Exception as error:
            msg = f"Search error for {query!r}: {error}"
            logger.warning(msg)
            errors.append(msg)

    results = list(collected.values())

    results.sort(
        key=lambda s: (s["official_domain"], s["score"]),
        reverse=True,
    )

    selected = results[:5]
    logger.info(
        "tavily_summary | total_unique=%d | selected=%d",
        len(results),
        len(selected),
    )

    return selected, errors

