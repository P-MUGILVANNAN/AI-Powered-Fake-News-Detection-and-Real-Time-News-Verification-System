"""Evidence normalization, deduplication, multi-signal relevance ranking, and relationship analysis."""

import re
from typing import List
from sklearn.feature_extraction.text import TfidfVectorizer
from sklearn.metrics.pairwise import cosine_similarity

from ml.preprocess import preprocess_text
from services.claim_service import extract_claim_signals
from services.semantic_retrieval_service import compute_semantic_similarities

_SUPPORTING_KEYWORDS = {"true", "accurate", "correct", "verified", "mostly true", "confirmed"}
_CONTRADICTORY_KEYWORDS = {
    "false",
    "fake",
    "fabricated",
    "pants on fire",
    "mostly false",
    "misleading",
    "incorrect",
    "hoax",
    "debunked",
    "altered",
}


_REFERENCE_HOAX_MARKERS = {
    "hoax",
    "conspiracy theory",
    "debunked",
    "scientifically impossible",
    "fabricated",
}

_CONTRADICTION_PASSAGE_MARKERS = {
    "hoax",
    "myth",
    "conspiracy theory",
    "debunked",
    "falsehood",
    "fabricated",
    "scientifically impossible",
    "no evidence",
    "misinformation",
    "fact check",
    "fact-check",
    "clearly fake",
    "viral video",
    "doctored",
    "morphed",
    "not true",
    "misleading",
    "fake news",
}

_FUTURE_PLAN_MARKERS_RE = re.compile(
    r"\b(will\s+land|will\s+launch|plans?\s+to|planning\s+to|awaits?\s+approval|proposed|upcoming|by\s+20\d{2})\b",
    re.IGNORECASE,
)
_VERSIONED_ENTITY_RE = re.compile(r"\b([a-z]{3,})[-\s]?(\d+)\b", re.IGNORECASE)

_NEGATION_WORDS = {"not", "never", "no", "neither", "nor", "without", "cannot", "can't", "didn't", "didnt"}


_CLAIM_STOPWORDS = {
    "the", "a", "an", "is", "are", "was", "were", "be", "been", "being", "in", "on", "at",
    "to", "of", "for", "with", "by", "from", "and", "or", "that", "this", "it", "as", "into",
}


def _assess_reference_consistency(
    query_text: str,
    passage_text: str,
    entities: set[str],
    dates_nums: set[str],
    score_val: float,
) -> tuple[str, str]:
    """
    Deterministic claim-vs-passage consistency check for reference/official records.
    Checks entity overlap, date/year/number consistency, content-token coverage, and negation/refutation markers.
    """
    if score_val < 0.18 or not passage_text.strip():
        return (
            "Related Information",
            "Reference article is topically related, but passage overlap is insufficient to confirm.",
        )

    q_lower = query_text.lower()
    p_lower = passage_text.lower()

    q_tokens = set(re.findall(r"\b[a-z0-9'-]+\b", q_lower))
    q_has_neg = bool(q_tokens & _NEGATION_WORDS)
    p_has_refutation = any(marker in p_lower for marker in _REFERENCE_HOAX_MARKERS)

    if p_has_refutation and not q_has_neg:
        return (
            "Contradicts This News",
            "Reference passage identifies this topic as a hoax, myth, or debunked claim.",
        )

    # Check specific "X is the capital of Y" pattern
    cap_match = re.search(r"\b([a-z]+)\s+is\s+the\s+capital\s+of\s+([a-z]+)\b", q_lower)
    if cap_match:
        city, country = cap_match.group(1), cap_match.group(2)
        if f"capital of {country}" not in p_lower and f"{city} is the capital" not in p_lower:
            return (
                "Related Information",
                f"Reference passage discusses {city.title()} / {country.title()} but does not confirm {city.title()} is the capital of {country.title()}.",
            )

    matched_entities = sum(1 for e in entities if e in p_lower) if entities else 0
    entity_ok = (not entities) or (matched_entities >= max(1, len(entities) // 2))

    # Require key non-stopword content tokens (predicates/objects) to appear in passage
    p_tokens = set(re.findall(r"\b[a-z0-9'-]+\b", p_lower))
    key_content = {t for t in q_tokens if len(t) >= 4 and t not in _CLAIM_STOPWORDS and t not in _NEGATION_WORDS}
    content_overlap = (len(key_content & p_tokens) / len(key_content)) if key_content else 0.0
    content_ok = content_overlap >= 0.60

    # If the claim mentions specific years or numbers, require at least one key date/number to match
    matched_nums = sum(1 for n in dates_nums if n in p_lower) if dates_nums else 0
    nums_ok = (not dates_nums) or (matched_nums >= 1)

    if entity_ok and nums_ok and content_ok and score_val >= 0.22:
        return (
            "Supports This News",
            "Reference record aligns with key entities, dates, and factual details in this claim.",
        )

    return (
        "Related Information",
        "Reference record mentions related entities, but does not confirm all specific claims or details.",
    )
def _normalize_headline(text: str) -> str:
    return re.sub(r"[^a-z0-9]+", " ", (text or "").lower()).strip()


def deduplicate_evidence(items: List[dict]) -> List[dict]:
    """Remove duplicate evidence items by normalized URL or normalized headline."""
    seen_urls = set()
    seen_titles = set()
    unique = []
    for item in items:
        url = (item.get("url") or "").strip().lower()
        title_norm = _normalize_headline(item.get("title") or item.get("claimText") or "")
        if url and url in seen_urls:
            continue
        if title_norm and title_norm in seen_titles:
            continue
        if url:
            seen_urls.add(url)
        if title_norm:
            seen_titles.add(title_norm)
        unique.append(item)
    return unique


def _relevance_tier(score: float) -> str:
    if score >= 0.40:
        return "High"
    if score >= 0.15:
        return "Moderate"
    return "Low"


def rank_evidence_by_relevance(
    query_text: str, items: List[dict], min_score: float = 0.03, limit: int = 8
) -> List[dict]:
    """
    Rank evidence items using TF-IDF cosine similarity combined with
    named-entity, date, and numeric claim overlap.
    """
    if not items:
        return []

    query_proc = preprocess_text(query_text) or query_text.lower()
    signals = extract_claim_signals(headline=query_text)
    entities = {e.lower() for e in signals.get("entities", [])}
    dates_nums = {d.lower() for d in signals.get("dates", []) + signals.get("numbers", [])}

    docs = [query_proc]
    for item in items:
        combined = f"{item.get('title', '')} {item.get('claimText', '')} {item.get('summary', '')}"
        proc = preprocess_text(combined)
        docs.append(proc if proc else combined.lower())

    try:
        vectorizer = TfidfVectorizer(ngram_range=(1, 2), min_df=1)
        matrix = vectorizer.fit_transform(docs)
        similarities = cosine_similarity(matrix[0:1], matrix[1:]).flatten()
    except Exception:
        similarities = [0.0] * len(items)

    # Optional dense semantic similarity (all-MiniLM-L6-v2) when locally cached/available
    raw_passages = [
        f"{it.get('title', '')} {it.get('claimText', '')} {it.get('extractedPassage', '') or it.get('summary', '')}".strip()
        for it in items
    ]
    semantic_sims = compute_semantic_similarities(query_text, raw_passages, allow_download=False)

    ranked = []
    for idx_item, (item, cos_score) in enumerate(zip(items, similarities)):
        haystack = f"{item.get('title', '')} {item.get('claimText', '')} {item.get('summary', '')}".lower()
        entity_bonus = 0.0
        if entities:
            matched_ent = sum(1 for e in entities if e in haystack)
            entity_bonus = 0.15 * (matched_ent / len(entities))
        num_bonus = 0.0
        if dates_nums:
            matched_num = sum(1 for n in dates_nums if n in haystack)
            num_bonus = 0.10 * (matched_num / len(dates_nums))

        sem_score = float(semantic_sims[idx_item]) if semantic_sims and idx_item < len(semantic_sims) else None
        base_sim = (0.55 * float(cos_score) + 0.45 * sem_score) if sem_score is not None else float(cos_score)
        score_val = round(min(1.0, base_sim + entity_bonus + num_bonus), 4)
        threshold = 0.01 if item.get("evidenceType") == "fact_check" else min_score
        if score_val >= threshold:
            enriched = dict(item)
            enriched["relevanceScore"] = score_val
            if sem_score is not None:
                enriched["semanticSimilarity"] = round(sem_score, 4)
            enriched["relevanceTier"] = _relevance_tier(score_val)

            # Annotate per-item relationship & explanation
            if item.get("evidenceType") == "fact_check":
                verdict = _classify_rating(item.get("rating", ""))
                # Validate that the fact-checked claim actually matches the user's claim
                # (exclude unrelated claims or opposite-polarity claims from direct rating transfer)
                fc_claim = (item.get("claimText") or item.get("title") or "").strip()
                fc_tokens = set(re.findall(r"\b[a-z0-9'-]+\b", fc_claim.lower()))
                q_tokens_fc = set(re.findall(r"\b[a-z0-9'-]+\b", query_text.lower()))
                fc_has_neg = bool(fc_tokens & _NEGATION_WORDS)
                q_has_neg = bool(q_tokens_fc & _NEGATION_WORDS)
                polarity_opposite = fc_has_neg != q_has_neg

                if score_val < 0.20:
                    enriched["evidenceRelationship"] = "Related Information"
                    enriched["relationshipExplanation"] = (
                        "Fact-check record has low relevance to this specific claim and was excluded from verdict aggregation."
                    )
                elif polarity_opposite and verdict == "contradictory":
                    enriched["evidenceRelationship"] = "Related Information"
                    enriched["relationshipExplanation"] = (
                        f"Fact-check rated an opposite-polarity claim ('{item.get('rating')}'); review original fact-check context."
                    )
                elif verdict == "supporting":
                    enriched["evidenceRelationship"] = "Supports This News"
                    enriched["relationshipExplanation"] = (
                        f"Fact-check rating ('{item.get('rating')}') supports this claim."
                    )
                elif verdict == "contradictory":
                    enriched["evidenceRelationship"] = "Contradicts This News"
                    enriched["relationshipExplanation"] = (
                        f"Fact-check rating ('{item.get('rating')}') contradicts this claim."
                    )
                else:
                    enriched["evidenceRelationship"] = "Related Information"
                    enriched["relationshipExplanation"] = (
                        "Fact-check record is related to the topic but does not conclusively verify this exact claim."
                    )
            elif item.get("evidenceType") == "reference_record":
                passage = f"{item.get('title', '')} {item.get('summary', '')}"
                rel, exp = _assess_reference_consistency(
                    query_text, passage, entities, dates_nums, score_val
                )
                enriched["evidenceRelationship"] = rel
                enriched["relationshipExplanation"] = exp
            else:
                enriched["evidenceRelationship"] = "Related Information"
                enriched["relationshipExplanation"] = (
                    "News article discusses related entities or events; similarity alone does not verify factual truth."
                )

            ranked.append(enriched)

    ranked.sort(key=lambda x: x.get("relevanceScore", 0.0), reverse=True)
    return ranked[:limit]


def split_compound_claim(claim: str) -> List[str]:
    """
    Split compound claims joined by '; ' or ' and ' into distinct subclaims when both sides
    look like meaningful clauses (>= 3 words each).
    """
    text = (claim or "").strip()
    if not text:
        return []
    parts = [p.strip(" .") for p in re.split(r"\s*;\s*|\s+\band\b\s+", text) if len(p.strip().split()) >= 3]
    if len(parts) <= 1:
        return [text]
    # Inherit subject from first clause if second clause starts with a verb (e.g. "discovered living plants")
    first_words = parts[0].split()
    subject_prefix = first_words[0] if first_words else ""
    normalized: list[str] = [parts[0]]
    for sub in parts[1:]:
        first_tok = sub.split()[0].lower() if sub.split() else ""
        if first_tok in {"discovered", "found", "won", "lost", "ended", "launched", "landed", "claimed", "announced"} and subject_prefix:
            normalized.append(f"{subject_prefix} {sub}")
        else:
            normalized.append(sub)
    return normalized[:3]


def apply_nli_to_evidence(
    claim: str,
    items: List[dict],
    allow_download: bool = False,
) -> tuple[List[dict], dict]:
    """
    Run batched NLI inference (premise=evidence passage, hypothesis=claim) on eligible evidence items.
    Only upgrades/reclassifies items when NLI is available and meets validated confidence thresholds.
    Preserves existing rule-based classifications if NLI is unavailable.
    """
    from services.nli_service import evaluate_nli_batch, get_nli_status

    if not items or not claim.strip():
        return items, get_nli_status()

    eligible_indices: list[int] = []
    pairs: list[tuple[str, str]] = []
    for idx, item in enumerate(items):
        if item.get("evidenceType") == "fact_check":
            continue
        passage = (item.get("extractedPassage") or item.get("summary") or item.get("title") or "").strip()
        if len(passage) >= 25:
            eligible_indices.append(idx)
            pairs.append((passage, claim.strip()))

    if not pairs:
        return items, get_nli_status()

    nli_outputs = evaluate_nli_batch(pairs, allow_download=allow_download)
    updated = [dict(it) for it in items]

    for idx, nli_res in zip(eligible_indices, nli_outputs):
        if not nli_res.get("available"):
            updated[idx]["nliStatus"] = "unavailable"
            continue

        updated[idx]["nliStatus"] = "evaluated"
        updated[idx]["nliLabel"] = nli_res.get("label")
        updated[idx]["nliScores"] = nli_res.get("scores", {})

        label = nli_res.get("label")
        meets = nli_res.get("meetsThreshold", False)
        rel_score = updated[idx].get("relevanceScore", 0.0)
        ev_type = updated[idx].get("evidenceType", "")

        # For NLI contradiction, require all key claim entities to appear in the actual
        # 600-char premise passed to NLI so missing-entity truncation never triggers false contradiction.
        claim_entities = {e.lower() for e in extract_claim_signals(headline=claim).get("entities", [])}
        raw_passage = (
            updated[idx].get("extractedPassage") or updated[idx].get("summary") or updated[idx].get("title") or ""
        )
        nli_premise_lower = raw_passage[:900].lower()
        passage_lower = f"{updated[idx].get('title', '')} {raw_passage}".lower()
        entities_aligned = (
            not claim_entities
            or all(e in nli_premise_lower for e in claim_entities)
        )
        contradiction_min_rel = 0.28 if ev_type == "reference_record" else 0.38
        passage_word_count = len(
            (updated[idx].get("extractedPassage") or updated[idx].get("summary") or "").split()
        )
        # Short entity definitions (< 12 words, e.g. Wikidata blurbs) lack event/date details
        # and must not be treated as NLI contradictions merely for omitting a date/fact.
        sufficient_passage_for_contradiction = passage_word_count >= 12

        # Guard 1: Do not treat debunking/fact-check headlines or future-plan articles as entailment
        claim_lower = claim.lower()
        has_debunk_marker = any(m in passage_lower for m in _CONTRADICTION_PASSAGE_MARKERS) and not any(
            m in claim_lower for m in _CONTRADICTION_PASSAGE_MARKERS
        )
        is_future_plan = bool(_FUTURE_PLAN_MARKERS_RE.search(passage_lower)) and not bool(
            _FUTURE_PLAN_MARKERS_RE.search(claim_lower)
        )
        # Guard 2: Do not conflate versioned entities (e.g. Mangalyaan-2 vs Mangalyaan, Chandrayaan-2 vs Chandrayaan-3)
        claim_ver_ents = {(m.group(1).lower(), m.group(2)) for m in _VERSIONED_ENTITY_RE.finditer(claim_lower)}
        passage_ver_ents = {(m.group(1).lower(), m.group(2)) for m in _VERSIONED_ENTITY_RE.finditer(passage_lower)}
        version_mismatch = False
        for base_name, p_num in passage_ver_ents:
            if base_name in claim_lower and (base_name, p_num) not in claim_ver_ents:
                # Passage refers to e.g. mangalyaan-2 when claim only says mangalyaan (or a different number)
                if not any(b == base_name for b, _ in claim_ver_ents) or any(
                    b == base_name and n != p_num for b, n in claim_ver_ents
                ):
                    version_mismatch = True
                    break

        if (
            label == "entailment"
            and meets
            and rel_score >= 0.15
            and not has_debunk_marker
            and not is_future_plan
            and not version_mismatch
        ):
            updated[idx]["evidenceRelationship"] = "Supports This News"
            updated[idx]["relationshipExplanation"] = (
                f"NLI entailment ({round(nli_res['scores'].get('entailment', 0) * 100, 1)}%) "
                "indicates the retrieved passage supports this claim."
            )
        elif (
            label == "contradiction"
            and meets
            and sufficient_passage_for_contradiction
            and rel_score >= contradiction_min_rel
            and entities_aligned
        ):
            updated[idx]["evidenceRelationship"] = "Contradicts This News"
            updated[idx]["relationshipExplanation"] = (
                f"NLI contradiction ({round(nli_res['scores'].get('contradiction', 0) * 100, 1)}%) "
                "indicates the retrieved passage contradicts this claim."
            )
        elif (
            nli_res.get("scores", {}).get("contradiction", 0.0) < 0.20
            and ev_type == "reference_record"
            and updated[idx].get("evidenceRelationship") == "Contradicts This News"
        ):
            updated[idx]["evidenceRelationship"] = "Related Information"
            updated[idx]["relationshipExplanation"] = (
                "Passage is topically related, and NLI found very low contradiction probability."
            )
        elif (
            nli_res.get("scores", {}).get("entailment", 0.0) < 0.20
            and ev_type == "reference_record"
            and updated[idx].get("evidenceRelationship") == "Supports This News"
        ):
            updated[idx]["evidenceRelationship"] = "Related Information"
            updated[idx]["relationshipExplanation"] = (
                "Passage is topically related, and NLI did not find entailment for this specific claim."
            )
        elif updated[idx].get("evidenceRelationship") not in {"Supports This News", "Contradicts This News"}:
            updated[idx]["evidenceRelationship"] = "Related Information"
            updated[idx]["relationshipExplanation"] = (
                "Passage is topically related, but NLI did not find high-confidence entailment or contradiction."
            )

    return updated, get_nli_status()


def _classify_rating(rating: str) -> str | None:
    """Interpret publisher fact-check rating conservatively without altering original text."""
    r = (rating or "").strip().lower()
    if not r:
        return None
    for kw in _CONTRADICTORY_KEYWORDS:
        if kw in r:
            return "contradictory"
    for kw in _SUPPORTING_KEYWORDS:
        if kw in r:
            return "supporting"
    return None


def determine_verification_status(
    fact_checks: List[dict],
    related_articles: List[dict],
    any_provider_succeeded: bool,
) -> str:
    """
    Determine transparent verification status.
    Never treats article count or missing coverage as proof of truth or falsehood.
    """
    if not any_provider_succeeded and not fact_checks and not related_articles:
        return "Verification Service Unavailable"

    supporting = 0
    contradictory = 0
    for fc in fact_checks:
        rel = fc.get("evidenceRelationship")
        if rel == "Supports This News":
            supporting += 1
            continue
        if rel == "Contradicts This News":
            contradictory += 1
            continue
        if rel == "Related Information":
            continue
        if fc.get("relevanceScore", 0.0) < 0.20:
            continue
        verdict = _classify_rating(fc.get("rating", ""))
        if verdict == "supporting":
            supporting += 1
        elif verdict == "contradictory":
            contradictory += 1

    ref_supporting = 0
    ref_contradictory = 0
    for art in related_articles:
        rel = art.get("evidenceRelationship")
        if rel == "Supports This News":
            ref_supporting += 1
        elif rel == "Contradicts This News":
            ref_contradictory += 1

    if supporting > 0 and contradictory > 0:
        return "Conflicting Fact-Check Evidence"
    if contradictory > 0:
        return "Contradictory Fact-Check Evidence Found"
    if supporting > 0:
        return "Supporting Fact-Check Evidence Found"
    if ref_supporting > 0 and ref_contradictory > 0:
        if ref_supporting >= 2 and ref_supporting >= 2 * ref_contradictory:
            return "Supporting Reference Evidence Found"
        if ref_contradictory >= 2 and ref_contradictory >= 2 * ref_supporting:
            return "Contradictory Reference Evidence Found"
        return "Conflicting Fact-Check Evidence"
    if ref_contradictory > 0:
        return "Contradictory Reference Evidence Found"
    if ref_supporting > 0:
        return "Supporting Reference Evidence Found"
    if related_articles:
        return "Related News Found"
    return "Insufficient Evidence"


def determine_evidence_relationship(status: str) -> str:
    """Map verification status to explicit evidence relationship label."""
    mapping = {
        "Supporting Fact-Check Evidence Found": "Supports Claim",
        "Supporting Reference Evidence Found": "Supports Claim",
        "Contradictory Fact-Check Evidence Found": "Contradicts Claim",
        "Contradictory Reference Evidence Found": "Contradicts Claim",
        "Conflicting Fact-Check Evidence": "Mixed Evidence",
        "Related News Found": "Related Information Only",
        "Insufficient Evidence": "Insufficient Evidence",
        "Verification Service Unavailable": "Insufficient Evidence",
    }
    return mapping.get(status, "Insufficient Evidence")
