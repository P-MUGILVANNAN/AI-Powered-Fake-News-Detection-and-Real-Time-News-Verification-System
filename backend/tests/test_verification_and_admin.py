"""Verification engine, SSRF prevention, and Admin governance tests."""

from unittest.mock import patch
from services.evidence_service import (
    deduplicate_evidence,
    determine_verification_status,
    rank_evidence_by_relevance,
)
from utils.security import validate_public_https_url
from tests.conftest import auth_headers


def test_evidence_dedup_ranking_and_status():
    raw = [
        {
            "evidenceType": "fact_check",
            "title": "Senate passes infrastructure budget bill",
            "claimText": "Senate passes infrastructure budget bill",
            "publisher": "FactCheckOrg",
            "rating": "True",
            "url": "https://example.org/fc1",
        },
        {
            "evidenceType": "fact_check",
            "title": "Senate passes infrastructure budget bill",
            "claimText": "Senate passes infrastructure budget bill",
            "publisher": "FactCheckOrg",
            "rating": "True",
            "url": "https://example.org/fc1",
        },
    ]
    deduped = deduplicate_evidence(raw)
    assert len(deduped) == 1

    ranked = rank_evidence_by_relevance("Senate passes infrastructure budget bill", deduped)
    assert len(ranked) == 1
    assert ranked[0]["relevanceScore"] > 0.15

    status = determine_verification_status(ranked, [], any_provider_succeeded=True)
    assert status == "Supporting Fact-Check Evidence Found"


def test_verification_unavailable_status():
    assert determine_verification_status([], [], any_provider_succeeded=False) == (
        "Verification Service Unavailable"
    )


def test_ssrf_blocks_localhost_and_http():
    ok_http, _ = validate_public_https_url("http://example.com/rss")
    assert ok_http is False

    ok_local, _ = validate_public_https_url("https://localhost/rss")
    assert ok_local is False

    ok_priv, _ = validate_public_https_url("https://192.168.1.1/feed")
    assert ok_priv is False

    ok_valid, _ = validate_public_https_url("https://feeds.bbci.co.uk/news/world/rss.xml")
    assert ok_valid is True


@patch("services.verification_service.fetch_rss_evidence")
@patch("services.verification_service.fetch_google_fact_checks")
def test_verification_endpoint_with_mocked_providers(mock_fc, mock_rss, client):
    mock_fc.return_value = ([], {"configured": False, "status": "not_configured"})
    mock_rss.return_value = (
        [
            {
                "evidenceType": "news_rss",
                "title": "Senate approves annual budget bill",
                "summary": "Lawmakers voted to pass the annual budget bill.",
                "publisher": "BBC News",
                "url": "https://www.bbc.com/news/sample-1",
                "publishedAt": "2026-01-01",
                "retrievedAt": "2026-01-01T00:00:00Z",
            }
        ],
        {"status": "ok"},
    )
    headers = auth_headers(client, "user@test.local", "UserPass123")
    res = client.post(
        "/api/v1/verification/check",
        headers=headers,
        json={"headline": "Senate approves annual budget bill"},
    )
    assert res.status_code == 201
    data = res.json()["data"]
    assert data["status"] == "Related News Found"
    assert len(data["relatedArticles"]) == 1


@patch("routes.verification_routes.fetch_live_headlines")
def test_live_feed_endpoint(mock_live, client):
    mock_live.return_value = {
        "available": True,
        "sources": ["BBC News World"],
        "retrievedAt": "2026-12-16T00:00:00Z",
        "headlines": [
            {
                "title": "Global climate summit reaches new agreement",
                "summary": "Delegates agreed on updated emission targets.",
                "publisher": "BBC News World",
                "url": "https://www.bbc.com/news/sample-live",
            }
        ],
    }
    headers = auth_headers(client, "user@test.local", "UserPass123")
    res = client.get("/api/v1/verification/live-feed", headers=headers)
    assert res.status_code == 200
    assert res.json()["data"]["available"] is True
    assert len(res.json()["data"]["headlines"]) == 1


def test_admin_last_admin_protection_and_audit_log(client, app_and_db):
    _, db = app_and_db
    admin_headers = auth_headers(client, "admin@test.local", "AdminPass123")
    admin_doc = db.users.find_one({"email": "admin@test.local"})

    # Cannot deactivate last active admin
    res = client.patch(
        f"/api/v1/admin/users/{admin_doc['_id']}/status",
        headers=admin_headers,
        json={"isActive": False},
    )
    assert res.status_code == 400

    # Can list audit logs (which includes ADMIN_LOGIN)
    logs_res = client.get("/api/v1/admin/audit-logs", headers=admin_headers)
    assert logs_res.status_code == 200
    assert len(logs_res.json()["data"]) >= 1
