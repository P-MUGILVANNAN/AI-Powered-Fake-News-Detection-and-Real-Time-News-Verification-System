"""NLP preprocessing, ML training/loading, prediction, comparison, and report tests."""

from ml.preprocess import preprocess_text
from tests.conftest import auth_headers


def test_nlp_preserves_negation_and_cleans_html():
    raw = "<p>The committee did <b>NOT</b> approve https://example.com/bill in 2025!</p>"
    processed = preprocess_text(raw)
    assert "not" in processed.split()
    assert "http" not in processed
    assert "2025" in processed
    assert "<b>" not in processed


def test_analyze_compare_bookmark_pdf_csv_flow(client):
    headers = auth_headers(client, "user@test.local", "UserPass123")

    # 1. Analyze offline (enableVerification=False)
    res = client.post(
        "/api/v1/predictions/analyze",
        headers=headers,
        json={
            "headline": "Senate committee approves annual budget bill",
            "articleText": "Lawmakers voted in Washington on Tuesday to pass the infrastructure measure.",
            "algorithm": "logistic_regression",
            "enableVerification": False,
            "includeComparison": True,
        },
    )
    assert res.status_code == 201
    pred = res.json()["data"]
    assert pred["predictedLabel"] in {"Likely Real", "Potentially Fake", "Uncertain"}
    assert pred["modelProbability"] is not None
    assert len(pred["comparisonResults"]) == 3

    # Passive Aggressive must not fabricate probability
    pa = [c for c in pred["comparisonResults"] if c["algorithm"] == "passive_aggressive"][0]
    assert pa["supportsProbability"] is False
    assert pa["modelProbability"] is None

    pred_id = pred["id"]

    # 2. Bookmark
    bm_res = client.post("/api/v1/bookmarks", headers=headers, json={"predictionId": pred_id})
    assert bm_res.status_code == 201

    bm_list = client.get("/api/v1/bookmarks", headers=headers)
    assert bm_list.status_code == 200
    assert len(bm_list.json()["data"]) == 1

    # 3. PDF Report
    pdf_res = client.get(f"/api/v1/reports/predictions/{pred_id}/pdf", headers=headers)
    assert pdf_res.status_code == 200
    assert "application/pdf" in pdf_res.headers["content-type"]
    assert pdf_res.content[:4] == b"%PDF"

    # 4. CSV Export
    csv_res = client.get("/api/v1/reports/history/csv", headers=headers)
    assert csv_res.status_code == 200
    assert "Analysis ID,Headline" in csv_res.text

    # 5. Resource ownership: admin/other user cannot delete user's prediction via user endpoint
    admin_headers = auth_headers(client, "admin@test.local", "AdminPass123")
    del_other = client.delete(f"/api/v1/predictions/{pred_id}", headers=admin_headers)
    assert del_other.status_code == 403


def test_non_english_input_rejected(client):
    headers = auth_headers(client, "user@test.local", "UserPass123")
    res = client.post(
        "/api/v1/predictions/analyze",
        headers=headers,
        json={
            "headline": "新闻测试标题",
            "articleText": "这是一篇用于测试语言验证的中文新闻文章内容示例。",
        },
    )
    assert res.status_code == 400
    assert "English" in res.json()["message"]


def test_missing_models_returns_503(client, app_and_db):
    app, _ = app_and_db
    headers = auth_headers(client, "user@test.local", "UserPass123")
    # Temporarily clear loaded models
    app.state.model_registry.registry = {"activeVersion": None, "activeAlgorithm": None, "versions": {}}
    app.state.model_registry.loaded_models = {}

    res = client.post(
        "/api/v1/predictions/analyze",
        headers=headers,
        json={
            "headline": "Test headline for missing model",
            "articleText": "This is a valid English article body for testing missing models.",
        },
    )
    assert res.status_code == 503
