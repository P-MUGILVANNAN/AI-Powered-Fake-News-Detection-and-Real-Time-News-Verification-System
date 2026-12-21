"""
Safe full-article content extraction and passage selection for VerifiAI Verify Claim.
Uses Trafilatura with BeautifulSoup fallback, SSRF protection, timeouts, and size limits.
"""

import logging
import re
from typing import Optional

import requests
import trafilatura
from bs4 import BeautifulSoup
from sklearn.feature_extraction.text import TfidfVectorizer
from sklearn.metrics.pairwise import cosine_similarity

from utils.security import validate_public_https_url

logger = logging.getLogger(__name__)

_MAX_BYTES = 1_500_000
_TIMEOUT_SEC = 5
_SESSION = requests.Session()
_SESSION.headers.update(
    {
        "User-Agent": "Mozilla/5.0 (compatible; VerifiAI-EvidenceBot/1.0; +academic-project)",
        "Accept": "text/html,application/xhtml+xml",
    }
)


def extract_article_content(url: str) -> dict:
    """
    Safely fetch and extract main article text from a public HTTPS URL.
    Returns {ok, text, title, date, reason}.
    Never bypasses paywalls or private/local networks.
    """
    ok, err = validate_public_https_url(url)
    if not ok:
        return {"ok": False, "text": "", "title": "", "date": None, "reason": err or "blocked_url"}

    try:
        resp = _SESSION.get(url, timeout=_TIMEOUT_SEC, allow_redirects=True, stream=True)
        if resp.status_code in (401, 403, 402, 451):
            return {"ok": False, "text": "", "title": "", "date": None, "reason": f"http_{resp.status_code}_restricted"}
        if resp.status_code >= 400:
            return {"ok": False, "text": "", "title": "", "date": None, "reason": f"http_{resp.status_code}"}

        # Validate final redirected URL against SSRF
        final_ok, _ = validate_public_https_url(resp.url)
        if not final_ok:
            return {"ok": False, "text": "", "title": "", "date": None, "reason": "redirect_blocked"}

        chunks = []
        total = 0
        for chunk in resp.iter_content(chunk_size=16384):
            if chunk:
                chunks.append(chunk)
                total += len(chunk)
                if total >= _MAX_BYTES:
                    break
        raw_html = b"".join(chunks).decode(resp.encoding or "utf-8", errors="replace")
    except requests.Timeout:
        return {"ok": False, "text": "", "title": "", "date": None, "reason": "timeout"}
    except requests.RequestException as exc:
        return {"ok": False, "text": "", "title": "", "date": None, "reason": exc.__class__.__name__}

    extracted_text = ""
    title = ""
    pub_date: Optional[str] = None

    try:
        extracted_text = trafilatura.extract(
            raw_html, include_comments=False, include_tables=False, no_fallback=False
        ) or ""
        meta = trafilatura.extract_metadata(raw_html)
        if meta:
            title = (meta.title or "").strip()
            pub_date = meta.date
    except Exception:
        extracted_text = ""

    if not extracted_text:
        try:
            soup = BeautifulSoup(raw_html, "html.parser")
            for tag in soup(["script", "style", "nav", "footer", "header", "aside", "noscript"]):
                tag.decompose()
            if not title and soup.title:
                title = soup.title.get_text(" ", strip=True)
            paragraphs = [p.get_text(" ", strip=True) for p in soup.find_all("p")]
            paragraphs = [p for p in paragraphs if len(p.split()) >= 6]
            extracted_text = "\n".join(paragraphs[:30])
        except Exception:
            extracted_text = ""

    extracted_text = re.sub(r"\s+", " ", extracted_text).strip()
    if len(extracted_text) < 80:
        return {"ok": False, "text": extracted_text, "title": title, "date": pub_date, "reason": "insufficient_text"}

    return {
        "ok": True,
        "text": extracted_text[:8000],
        "title": title,
        "date": pub_date,
        "reason": "ok",
    }


def select_relevant_passages(claim: str, article_text: str, top_k: int = 3) -> list[str]:
    """
    Split extracted article content into sentence/window passages and rank by TF-IDF similarity
    against the claim so NLI evaluates focused, token-bounded passages.
    """
    if not article_text or not claim:
        return []

    sentences = re.split(r"(?<=[.!?])\s+", article_text.strip())
    passages: list[str] = []
    # Build 2-sentence sliding windows for context preservation
    for i in range(len(sentences)):
        chunk = " ".join(sentences[i : i + 2]).strip()
        if len(chunk) >= 30:
            passages.append(chunk[:480])

    if not passages:
        return [article_text[:480]]

    try:
        vec = TfidfVectorizer(ngram_range=(1, 2), min_df=1)
        mat = vec.fit_transform([claim] + passages)
        sims = cosine_similarity(mat[0:1], mat[1:]).flatten()
        ranked_idx = sorted(range(len(passages)), key=lambda idx: sims[idx], reverse=True)
        return [passages[idx] for idx in ranked_idx[:top_k]]
    except Exception:
        return passages[:top_k]
