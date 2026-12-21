"""
Lightweight deterministic claim extraction and search query generator.
Extracts named entities, dates, numbers, and negation-preserving key phrases
without requiring paid LLM APIs.
"""

import re
from ml.preprocess import NEGATION_WORDS

_ENTITY_RE = re.compile(r"\b(?:[A-Z]{2,}(?:-[A-Z0-9]+)*|[A-Z][a-z]+(?:\s+[A-Z][a-z]+){0,2}|[A-Za-z]+-\d+)\b")
_DATE_YEAR_RE = re.compile(
    r"\b(?:Jan(?:uary)?|Feb(?:ruary)?|Mar(?:ch)?|Apr(?:il)?|May|Jun(?:e)?|Jul(?:y)?|"
    r"Aug(?:ust)?|Sep(?:tember)?|Oct(?:ober)?|Nov(?:ember)?|Dec(?:ember)?)\s+\d{1,2}(?:,\s*\d{4})?|\b(?:19|20)\d{2}\b",
    re.IGNORECASE,
)
_NUMBER_RE = re.compile(r"\b\d+(?:\.\d+)?%?\b")


def extract_claim_signals(headline: str = "", claim: str = "", article_text: str = "") -> dict:
    """Extract entities, dates, numbers, and central factual statement from input text."""
    source_text = (headline or claim or article_text or "").strip()
    full_text = f"{headline} {claim} {article_text[:500]}".strip()

    entities = []
    seen_ent = set()
    for match in _ENTITY_RE.findall(source_text):
        norm = match.strip()
        if norm.lower() not in seen_ent and len(norm) > 1:
            seen_ent.add(norm.lower())
            entities.append(norm)

    dates = list(dict.fromkeys(_DATE_YEAR_RE.findall(full_text)))
    numbers = list(dict.fromkeys(_NUMBER_RE.findall(source_text)))
    negations = [w for w in source_text.lower().split() if w in NEGATION_WORDS]

    return {
        "centralStatement": source_text[:200],
        "entities": entities[:8],
        "dates": dates[:4],
        "numbers": numbers[:5],
        "negations": negations[:4],
    }


def generate_search_queries(headline: str = "", claim: str = "", article_text: str = "") -> list[str]:
    """Generate up to 3 focused, negation-preserving search queries for Fact-Check & RSS."""
    signals = extract_claim_signals(headline=headline, claim=claim, article_text=article_text)
    queries: list[str] = []

    primary = (headline or claim or "").strip()
    if not primary and article_text:
        primary = " ".join(article_text.strip().split()[:14])
    if primary:
        queries.append(primary[:150])

    # Secondary entity + date + negation query
    focused_parts = list(signals["entities"][:4])
    if signals["negations"]:
        focused_parts.extend(signals["negations"][:1])
    if signals["dates"]:
        focused_parts.append(signals["dates"][0])
    elif signals["numbers"]:
        focused_parts.append(signals["numbers"][0])

    if focused_parts:
        focused_q = " ".join(focused_parts)[:140].strip()
        if focused_q and focused_q.lower() not in {q.lower() for q in queries}:
            queries.append(focused_q)

    # Tertiary short keyword fallback from first sentence
    words = [w for w in re.findall(r"[A-Za-z0-9-]+", primary) if len(w) > 3]
    if len(words) >= 3:
        kw_q = " ".join(words[:6])[:120]
        if kw_q.lower() not in {q.lower() for q in queries}:
            queries.append(kw_q)

    return queries[:3]
