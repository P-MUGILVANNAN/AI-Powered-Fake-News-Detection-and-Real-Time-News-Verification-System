"""
Real-time on-demand news verification service.
Integrates Google Fact Check Tools API (optional key) and RSS feeds (Google News RSS + approved DB sources)
with SSRF protection, timeouts, retries, in-memory TTL caching, and graceful degradation.
"""

import html
import logging
import re
import time
from concurrent.futures import ThreadPoolExecutor, as_completed
from html.parser import HTMLParser
from urllib.parse import parse_qsl, quote_plus, urlencode, urlparse, urlunparse

import feedparser
import requests
from bson import ObjectId
from requests.adapters import HTTPAdapter

from config import Config
from database import get_db
from services.article_extractor import extract_article_content, select_relevant_passages
from services.assessment_service import build_verification_only_assessment
from services.claim_service import generate_search_queries
from services.evidence_service import (
    apply_nli_to_evidence,
    deduplicate_evidence,
    determine_evidence_relationship,
    determine_verification_status,
    rank_evidence_by_relevance,
    split_compound_claim,
)
from utils.security import validate_public_https_url
from utils.serializers import serialize_doc, utc_now

logger = logging.getLogger(__name__)

# Lightweight in-memory TTL cache for external verification queries (5 min)
_CACHE_TTL_SECONDS = 300
_VERIFICATION_CACHE: dict[str, tuple[float, dict]] = {}

_FEED_TIMEOUT_SECONDS = 4
_SESSION = requests.Session()
_ADAPTER = HTTPAdapter(max_retries=0, pool_connections=10, pool_maxsize=10)
_SESSION.mount("https://", _ADAPTER)
_SESSION.headers.update(
    {
        "User-Agent": "VerifiAI-AcademicProject/1.0 (https://example.org/verifiai; mailto:verifiai@example.org) requests/2.34"
    }
)


_TRACKING_PARAMS = {"utm_source", "utm_medium", "utm_campaign", "utm_term", "utm_content", "oc", "fbclid", "gclid"}


class _HTMLStripper(HTMLParser):
    def __init__(self):
        super().__init__()
        self.parts: list[str] = []

    def handle_data(self, data: str) -> None:
        self.parts.append(data)

    def get_text(self) -> str:
        return " ".join(self.parts)


def _clean_html_text(raw: str) -> str:
    """Safely strip HTML tags, unescape entities, and normalize whitespace."""
    if not raw:
        return ""
    unescaped = html.unescape(raw)
    stripper = _HTMLStripper()
    try:
        stripper.feed(unescaped)
        stripper.close()
        text = stripper.get_text()
    except Exception:
        text = re.sub(r"<[^>]+>", " ", unescaped)
    return re.sub(r"\s+", " ", text).strip()


def _clean_url(raw_url: str) -> str:
    """Strip common tracking query parameters from external source URLs."""
    if not raw_url:
        return ""
    try:
        parsed = urlparse(raw_url.strip())
        if not parsed.scheme or not parsed.netloc:
            return raw_url.strip()
        filtered_qs = [
            (k, v) for k, v in parse_qsl(parsed.query, keep_blank_values=False)
            if k.lower() not in _TRACKING_PARAMS
        ]
        return urlunparse(parsed._replace(query=urlencode(filtered_qs)))
    except Exception:
        return raw_url.strip()


def build_search_query(headline: str = "", claim: str = "", article_text: str = "") -> str:
    """Build a concise search query from headline, claim, or leading article words."""
    base = (headline or claim or "").strip()
    if not base and article_text:
        words = article_text.strip().split()[:14]
        base = " ".join(words)
    return base[:160].strip()


def fetch_google_fact_checks(query: str, api_key: str) -> tuple[list[dict], dict]:
    """Query Google Fact Check Tools API if an API key is configured."""
    if not api_key:
        return [], {"configured": False, "status": "api_disabled"}

    url = "https://factchecktools.googleapis.com/v1alpha1/claims:search"
    params = {"query": query, "languageCode": "en", "pageSize": 6, "key": api_key}
    retrieved_at = utc_now().isoformat()

    try:
        resp = _SESSION.get(url, params=params, timeout=_FEED_TIMEOUT_SECONDS)
        if resp.status_code in (400, 401, 403):
            return [], {"configured": True, "status": "invalid_key"}
        if resp.status_code == 429:
            return [], {"configured": True, "status": "rate_limited"}
        resp.raise_for_status()
        payload = resp.json()
    except requests.RequestException as exc:
        logger.warning("Google Fact Check API request failed: %s", exc.__class__.__name__)
        return [], {"configured": True, "status": "network_error"}

    results = []
    for claim_obj in payload.get("claims", []):
        claim_text = claim_obj.get("text", "")
        for review in claim_obj.get("claimReview", []):
            publisher = review.get("publisher", {}) or {}
            results.append(
                {
                    "evidenceType": "fact_check",
                    "title": review.get("title") or claim_text,
                    "claimText": claim_text,
                    "publisher": publisher.get("name") or publisher.get("site") or "Unknown Fact-Checker",
                    "rating": review.get("textualRating") or "Rating Not Specified",
                    "publishedAt": review.get("reviewDate"),
                    "url": review.get("url"),
                    "retrievedAt": retrieved_at,
                }
            )
    return results, {
        "configured": True,
        "status": "ok_matches" if results else "ok_no_matches",
    }


def _parse_rss_feed(feed_url: str, source_name: str, query_terms: set[str] | None = None) -> tuple[list[dict], bool]:
    """Fetch and parse an RSS feed safely with SSRF validation."""
    ok, _ = validate_public_https_url(feed_url)
    if not ok:
        return [], False

    retrieved_at = utc_now().isoformat()
    try:
        resp = _SESSION.get(feed_url, timeout=_FEED_TIMEOUT_SECONDS)
        resp.raise_for_status()
        parsed = feedparser.parse(resp.content)
    except requests.RequestException as exc:
        logger.warning("RSS fetch failed for %s: %s", source_name, exc.__class__.__name__)
        return [], False

    articles = []
    for entry in (parsed.entries or [])[:20]:
        title = _clean_html_text(entry.get("title") or "")
        summary = _clean_html_text(entry.get("summary") or entry.get("description") or "")
        link = _clean_url(entry.get("link") or "")
        if not title or not link:
            continue

        # Remove redundant trailing ' - Publisher' from Google News RSS titles if present
        if summary and summary.startswith(title):
            summary = summary[len(title):].strip(" -–—|")

        if query_terms:
            haystack = f"{title} {summary}".lower()
            if not any(term in haystack for term in query_terms):
                continue

        publisher = source_name
        if isinstance(entry.get("source"), dict) and entry["source"].get("title"):
            publisher = _clean_html_text(entry["source"]["title"])

        articles.append(
            {
                "evidenceType": "news_rss",
                "title": title,
                "summary": summary[:400],
                "publisher": publisher,
                "publishedAt": entry.get("published") or entry.get("updated"),
                "url": link,
                "retrievedAt": retrieved_at,
            }
        )
    return articles, True


def fetch_rss_evidence(query: str) -> tuple[list[dict], dict]:
    """Retrieve related news concurrently from Google News RSS and approved MongoDB RSS sources."""
    all_articles: list[dict] = []
    any_ok = False
    g_ok = False

    google_rss_url = (
        f"https://news.google.com/rss/search?q={quote_plus(query)}&hl=en-US&gl=US&ceid=US:en"
    )
    query_terms = {w.lower() for w in query.split() if len(w) > 3}

    active_sources = []
    try:
        active_sources = list(get_db().verification_sources.find({"isActive": True}).limit(6))
    except Exception as exc:
        logger.warning("Approved RSS source lookup skipped: %s", exc.__class__.__name__)

    tasks: list[tuple[str, str, str, set[str] | None, ObjectId | None]] = [
        ("google", google_rss_url, "Google News RSS", None, None)
    ]
    for src in active_sources:
        tasks.append(
            (
                "approved",
                src.get("feedUrl", ""),
                src.get("name", "Approved Source"),
                query_terms or None,
                src.get("_id"),
            )
        )

    status_updates: list[tuple[ObjectId, str]] = []
    with ThreadPoolExecutor(max_workers=min(6, len(tasks))) as executor:
        future_map = {
            executor.submit(_parse_rss_feed, feed_url, src_name, q_terms): (kind, src_id)
            for kind, feed_url, src_name, q_terms, src_id in tasks
        }
        for future in as_completed(future_map):
            kind, src_id = future_map[future]
            try:
                items, ok = future.result()
            except Exception:
                items, ok = [], False
            if kind == "google":
                g_ok = ok
            elif src_id is not None:
                status_updates.append((src_id, "ok" if ok else "failed"))
            if ok:
                any_ok = True
                all_articles.extend(items)

    if status_updates:
        try:
            db = get_db()
            now = utc_now()
            for src_id, st in status_updates:
                db.verification_sources.update_one(
                    {"_id": src_id},
                    {"$set": {"lastCheckedAt": now, "lastStatus": st}},
                )
        except Exception:
            pass

    return all_articles, {
        "status": "ok" if any_ok else "unavailable",
        "googleNewsRss": "ok" if g_ok else "unavailable",
        "approvedSourcesChecked": len(active_sources),
    }


def fetch_reference_evidence(query: str, limit: int = 3) -> tuple[list[dict], dict]:
    """
    Query Wikipedia MediaWiki Search & REST Summary APIs for historical/encyclopedic reference records.
    Only returns genuine retrieved passages and canonical Wikipedia URLs.
    """
    if not query or not query.strip():
        return [], {"status": "skipped"}

    search_url = "https://en.wikipedia.org/w/api.php"
    params = {
        "action": "query",
        "list": "search",
        "srsearch": query[:140],
        "srlimit": limit,
        "format": "json",
        "utf8": 1,
    }
    retrieved_at = utc_now().isoformat()
    try:
        resp = _SESSION.get(search_url, params=params, timeout=_FEED_TIMEOUT_SECONDS)
        resp.raise_for_status()
        data = resp.json()
    except requests.RequestException as exc:
        logger.warning("Wikipedia reference search failed: %s", exc.__class__.__name__)
        return [], {"status": "unavailable"}

    hits = (data.get("query") or {}).get("search") or []
    records: list[dict] = []
    for hit in hits[:limit]:
        title = (hit.get("title") or "").strip()
        if not title:
            continue
        summary_url = f"https://en.wikipedia.org/api/rest_v1/page/summary/{quote_plus(title.replace(' ', '_'))}"
        try:
            s_resp = _SESSION.get(summary_url, timeout=_FEED_TIMEOUT_SECONDS)
            if s_resp.status_code != 200:
                continue
            s_data = s_resp.json()
            extract = (s_data.get("extract") or "").strip()
            # Try MediaWiki full intro extract for richer factual passages (dates, entities, outcomes)
            try:
                ext_resp = _SESSION.get(
                    search_url,
                    params={
                        "action": "query",
                        "prop": "extracts",
                        "exintro": 1,
                        "explaintext": 1,
                        "titles": s_data.get("title") or title,
                        "format": "json",
                        "utf8": 1,
                    },
                    timeout=_FEED_TIMEOUT_SECONDS,
                )
                if ext_resp.status_code == 200:
                    pages = ((ext_resp.json().get("query") or {}).get("pages") or {}).values()
                    for pg in pages:
                        full_intro = (pg.get("extract") or "").strip()
                        if len(full_intro) > len(extract):
                            extract = full_intro
                            break
            except requests.RequestException:
                pass
            page_url = (
                ((s_data.get("content_urls") or {}).get("desktop") or {}).get("page")
                or f"https://en.wikipedia.org/wiki/{quote_plus(title.replace(' ', '_'))}"
            )
            if not extract:
                continue
            records.append(
                {
                    "evidenceType": "reference_record",
                    "title": s_data.get("title") or title,
                    "summary": extract[:1200],
                    "extractedPassage": extract[:3000],
                    "publisher": "Wikipedia Reference",
                    "publishedAt": s_data.get("timestamp"),
                    "url": page_url,
                    "retrievedAt": retrieved_at,
                }
            )
        except requests.RequestException:
            continue

    return records, {"status": "ok_matches" if records else "ok_no_matches"}


def fetch_wikidata_evidence(query: str, limit: int = 3) -> tuple[list[dict], dict]:
    """Query Wikidata wbsearchentities API for structured entity & factual descriptions."""
    if not query or not query.strip():
        return [], {"status": "skipped"}

    url = "https://www.wikidata.org/w/api.php"
    params = {
        "action": "wbsearchentities",
        "search": query[:100],
        "language": "en",
        "limit": limit,
        "format": "json",
    }
    retrieved_at = utc_now().isoformat()
    try:
        resp = _SESSION.get(url, params=params, timeout=_FEED_TIMEOUT_SECONDS)
        resp.raise_for_status()
        payload = resp.json()
    except requests.RequestException as exc:
        logger.warning("Wikidata search failed: %s", exc.__class__.__name__)
        return [], {"status": "unavailable"}

    records: list[dict] = []
    for item in (payload.get("search") or [])[:limit]:
        label = (item.get("label") or "").strip()
        desc = (item.get("description") or "").strip()
        concept_uri = item.get("concepturi") or (
            f"https://www.wikidata.org/wiki/{item.get('id')}" if item.get("id") else ""
        )
        if not label or not desc or not concept_uri:
            continue
        records.append(
            {
                "evidenceType": "reference_record",
                "title": label,
                "summary": f"{label}: {desc}",
                "extractedPassage": f"{label} is {desc}.",
                "publisher": "Wikidata Reference",
                "publishedAt": None,
                "url": concept_uri,
                "retrievedAt": retrieved_at,
            }
        )
    return records, {"status": "ok_matches" if records else "ok_no_matches"}


def fetch_gdelt_evidence(query: str, limit: int = 5) -> tuple[list[dict], dict]:
    """Query GDELT Doc 2.0 API for English news articles (supports historical & recent events)."""
    if not query or not query.strip():
        return [], {"status": "skipped"}

    url = "https://api.gdeltproject.org/api/v2/doc/doc"
    params = {
        "query": f"{query[:120]} sourcelang:english",
        "mode": "ArtList",
        "maxrecords": limit,
        "format": "json",
    }
    retrieved_at = utc_now().isoformat()
    try:
        resp = _SESSION.get(url, params=params, timeout=_FEED_TIMEOUT_SECONDS)
        if resp.status_code == 429:
            return [], {"status": "rate_limited"}
        resp.raise_for_status()
        payload = resp.json()
    except requests.Timeout:
        return [], {"status": "timeout"}
    except Exception as exc:
        logger.warning("GDELT search failed: %s", exc.__class__.__name__)
        return [], {"status": "unavailable"}

    articles: list[dict] = []
    for art in (payload.get("articles") or [])[:limit]:
        title = _clean_html_text(art.get("title") or "")
        link = _clean_url(art.get("url") or "")
        if not title or not link:
            continue
        articles.append(
            {
                "evidenceType": "news_gdelt",
                "title": title,
                "summary": "",
                "publisher": art.get("domain") or "GDELT News Source",
                "publishedAt": art.get("seendate"),
                "url": link,
                "retrievedAt": retrieved_at,
            }
        )
    return articles, {"status": "ok_matches" if articles else "ok_no_matches"}


def _enrich_with_extracted_passages(
    claim_text: str,
    items: list[dict],
    max_extract: int = 4,
) -> tuple[list[dict], int, int]:
    """
    Concurrently fetch and extract full-article passages for top RSS/GDELT articles
    that lack rich summaries. Returns (enriched_items, extracted_ok, extracted_failed).
    """
    updated = [dict(it) for it in items]
    # Narrow long reference_record extracts to the most claim-relevant passages before NLI
    for it in updated:
        if it.get("evidenceType") == "reference_record" and len(it.get("extractedPassage") or "") > 900:
            passages = select_relevant_passages(claim_text, it["extractedPassage"], top_k=4)
            if passages:
                it["extractedPassage"] = " ".join(passages)[:900]
                it["summary"] = passages[0][:400]

    candidates = [
        (idx, it)
        for idx, it in enumerate(updated)
        if it.get("evidenceType") in {"news_rss", "news_gdelt"} and it.get("url")
    ][:max_extract]

    if not candidates:
        return updated, 0, 0

    ok_count = 0
    fail_count = 0

    with ThreadPoolExecutor(max_workers=min(4, len(candidates))) as executor:
        future_map = {
            executor.submit(extract_article_content, it["url"]): idx
            for idx, it in candidates
        }
        for future in as_completed(future_map):
            idx = future_map[future]
            try:
                res = future.result()
            except Exception:
                res = {"ok": False, "reason": "exception"}

            if res.get("ok") and res.get("text"):
                ok_count += 1
                passages = select_relevant_passages(claim_text, res["text"], top_k=2)
                if passages:
                    updated[idx]["extractedPassage"] = passages[0]
                    if not updated[idx].get("summary"):
                        updated[idx]["summary"] = passages[0][:400]
                updated[idx]["extractionStatus"] = "extracted"
                if res.get("date") and not updated[idx].get("publishedAt"):
                    updated[idx]["publishedAt"] = res["date"]
            else:
                fail_count += 1
                updated[idx]["extractionStatus"] = f"limited ({res.get('reason', 'unavailable')})"

    return updated, ok_count, fail_count


def run_verification(
    user_id: ObjectId,
    headline: str = "",
    claim: str = "",
    article_text: str = "",
    prediction_id: ObjectId | None = None,
    bypass_cache: bool = False,
) -> dict:
    """Execute real-time verification, rank evidence, and store result in MongoDB."""
    t_start = time.perf_counter()
    query = build_search_query(headline=headline, claim=claim, article_text=article_text)
    cache_key = query.lower()

    cached_payload = None
    now_ts = time.time()
    if not bypass_cache and cache_key in _VERIFICATION_CACHE:
        ts, data = _VERIFICATION_CACHE[cache_key]
        if now_ts - ts < _CACHE_TTL_SECONDS:
            cached_payload = data

    if cached_payload is None:
        claim_text = (claim or headline or query).strip()
        queries = generate_search_queries(headline=headline, claim=claim, article_text=article_text)
        primary_q = queries[0] if queries else query
        secondary_q = queries[1] if len(queries) > 1 else ""

        with ThreadPoolExecutor(max_workers=5) as executor:
            f_fc = executor.submit(fetch_google_fact_checks, primary_q, Config.GOOGLE_FACT_CHECK_API_KEY)
            f_rss = executor.submit(fetch_rss_evidence, primary_q)
            f_gdelt = executor.submit(fetch_gdelt_evidence, primary_q, 4)
            f_ref = executor.submit(fetch_reference_evidence, primary_q, 3)
            f_wd = executor.submit(fetch_wikidata_evidence, secondary_q or primary_q, 2)

            fc_raw, fc_status = f_fc.result()
            rss_raw, rss_status = f_rss.result()
            gdelt_raw, gdelt_status = f_gdelt.result()
            ref_raw, ref_status = f_ref.result()
            wd_raw, wd_status = f_wd.result()

        if not fc_raw and fc_status.get("status") == "ok_no_matches" and secondary_q:
            fc_raw_2, fc_status = fetch_google_fact_checks(secondary_q, Config.GOOGLE_FACT_CHECK_API_KEY)
            fc_raw.extend(fc_raw_2)
        if not ref_raw and ref_status.get("status") == "ok_no_matches" and secondary_q:
            ref_raw, ref_status = fetch_reference_evidence(secondary_q, limit=3)

        fc_unique = deduplicate_evidence(fc_raw)
        rss_unique = deduplicate_evidence(ref_raw + wd_raw + rss_raw + gdelt_raw)

        fc_ranked = rank_evidence_by_relevance(
            primary_q, fc_unique, min_score=0.01, limit=Config.MAX_EVIDENCE_RESULTS
        )
        rss_ranked = rank_evidence_by_relevance(
            primary_q, rss_unique, min_score=0.04, limit=Config.MAX_EVIDENCE_RESULTS
        )

        # Full article extraction for top RSS/GDELT URLs
        rss_ranked, extracted_ok, extracted_failed = _enrich_with_extracted_passages(
            claim_text, rss_ranked, max_extract=4
        )

        # Batched NLI inference (premise=passage, hypothesis=claim)
        rss_ranked, nli_status = apply_nli_to_evidence(
            claim_text, rss_ranked, allow_download=True
        )

        # Compound claim evaluation (e.g. "A landed on the Moon and discovered living plants")
        subclaims = split_compound_claim(claim_text)
        subclaim_assessments: list[dict] = []
        if len(subclaims) > 1:
            for sub in subclaims:
                sub_items, _ = apply_nli_to_evidence(sub, rss_ranked, allow_download=True)
                sub_sup = any(i.get("evidenceRelationship") == "Supports This News" for i in sub_items)
                sub_con = any(i.get("evidenceRelationship") == "Contradicts This News" for i in sub_items)
                sub_verdict = (
                    "Contradicted" if sub_con else ("Supported" if sub_sup else "Unverified")
                )
                subclaim_assessments.append({"subclaim": sub, "verdict": sub_verdict})

        fc_ok = fc_status.get("status") in {"ok_matches", "ok_no_matches"}
        ref_ok = ref_status.get("status") in {"ok_matches", "ok_no_matches"}
        wd_ok = wd_status.get("status") in {"ok_matches", "ok_no_matches"}
        gdelt_ok = gdelt_status.get("status") in {"ok_matches", "ok_no_matches"}
        any_provider_ok = fc_ok or ref_ok or wd_ok or gdelt_ok or (rss_status.get("status") == "ok")

        status = determine_verification_status(fc_ranked, rss_ranked, any_provider_ok)
        if subclaim_assessments:
            verdicts = {s["verdict"] for s in subclaim_assessments}
            if "Supported" in verdicts and ("Contradicted" in verdicts or "Unverified" in verdicts):
                status = "Conflicting Fact-Check Evidence"

        relationship = determine_evidence_relationship(status)
        if subclaim_assessments and status == "Conflicting Fact-Check Evidence":
            relationship = "Mixed Evidence"

        diagnostics = {
            "originalClaim": claim_text,
            "generatedQueries": queries,
            "retrievedRawCount": len(fc_raw) + len(rss_raw) + len(gdelt_raw) + len(ref_raw),
            "rankedCount": len(fc_ranked) + len(rss_ranked),
            "extractedArticles": extracted_ok,
            "failedExtractions": extracted_failed,
            "nliStatus": nli_status,
            "verdictReason": status,
        }

        cached_payload = {
            "query": primary_q,
            "searchQueries": queries,
            "status": status,
            "evidenceRelationship": relationship,
            "factCheckResults": fc_ranked,
            "relatedArticles": rss_ranked,
            "subclaimAssessments": subclaim_assessments,
            "diagnostics": diagnostics,
            "providerStatus": {
                "factCheckApi": fc_status,
                "rssFeeds": rss_status,
                "gdelt": gdelt_status,
                "referenceRecords": ref_status,
                "wikidata": wd_status,
            },
        }
        _VERIFICATION_CACHE[cache_key] = (now_ts, cached_payload)

    doc = {
        "userId": user_id,
        "predictionId": prediction_id,
        "claim": (claim or headline or query)[:500],
        "query": cached_payload["query"],
        "searchQueries": cached_payload.get("searchQueries", [cached_payload["query"]]),
        "status": cached_payload["status"],
        "evidenceRelationship": cached_payload.get("evidenceRelationship", "Insufficient Evidence"),
        "factCheckResults": cached_payload["factCheckResults"],
        "relatedArticles": cached_payload["relatedArticles"],
        "subclaimAssessments": cached_payload.get("subclaimAssessments", []),
        "diagnostics": cached_payload.get("diagnostics", {}),
        "providerStatus": cached_payload["providerStatus"],
        "processingTimeMs": round((time.perf_counter() - t_start) * 1000.0, 2),
        "checkedAt": utc_now(),
    }
    res = get_db().verifications.insert_one(doc)
    doc["_id"] = res.inserted_id
    serialized = serialize_doc(doc)
    all_ev = (serialized.get("factCheckResults") or []) + (serialized.get("relatedArticles") or [])
    serialized["supportingEvidence"] = [e for e in all_ev if e.get("evidenceRelationship") == "Supports This News"]
    serialized["contradictingEvidence"] = [e for e in all_ev if e.get("evidenceRelationship") == "Contradicts This News"]
    serialized["relatedInformation"] = [
        e for e in all_ev
        if e.get("evidenceRelationship") not in {"Supports This News", "Contradicts This News"}
    ]
    serialized["formalFactChecks"] = serialized.get("factCheckResults") or []
    serialized["assessment"] = build_verification_only_assessment(serialized)
    return serialized


def fetch_live_headlines(limit: int = 6) -> dict:
    """Fetch genuine current headlines from approved RSS feeds or Google News Top Stories RSS."""
    articles: list[dict] = []
    sources_used: list[str] = []

    try:
        active_sources = list(get_db().verification_sources.find({"isActive": True}).limit(4))
    except Exception:
        active_sources = []

    if active_sources:
        with ThreadPoolExecutor(max_workers=len(active_sources)) as executor:
            future_map = {
                executor.submit(
                    _parse_rss_feed, src.get("feedUrl", ""), src.get("name", "RSS Source")
                ): src.get("name", "RSS Source")
                for src in active_sources
            }
            for future in as_completed(future_map):
                name = future_map[future]
                try:
                    items, ok = future.result()
                except Exception:
                    items, ok = [], False
                if ok and items:
                    sources_used.append(name)
                    articles.extend(items[:3])
    else:
        items, ok = _parse_rss_feed(
            "https://news.google.com/rss?hl=en-US&gl=US&ceid=US:en",
            "Google News Top Stories",
        )
        if ok and items:
            sources_used.append("Google News Top Stories")
            articles.extend(items[:limit])

    unique = deduplicate_evidence(articles)[:limit]
    return {
        "available": len(unique) > 0,
        "sources": sources_used,
        "retrievedAt": utc_now().isoformat(),
        "headlines": unique,
    }
