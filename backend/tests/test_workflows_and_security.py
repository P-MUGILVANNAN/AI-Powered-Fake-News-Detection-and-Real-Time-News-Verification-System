"""End-to-end workflow, CSV formula injection, feedback/notification, and model management tests."""

from services.report_service import generate_predictions_csv
from tests.conftest import auth_headers


def test_csv_formula_injection_prevented():
    csv_out = generate_predictions_csv(
        [
            {
                "id": "123",
                "headline": "=HYPERLINK(\"http://evil.local\",\"Click\")",
                "predictedLabel": "+FAKE",
                "modelProbability": 0.9,
                "algorithm": "logistic_regression",
                "modelVersion": "v1",
                "verificationStatus": "Not Requested",
                "processingTimeMs": 12.5,
                "createdAt": "2026-12-15T00:00:00Z",
            }
        ]
    )
    assert "'=HYPERLINK" in csv_out
    assert "'+FAKE" in csv_out


def test_model_metrics_csv_export(client):
    headers = auth_headers(client, "user@test.local", "UserPass123")
    res = client.get("/api/v1/reports/models/csv", headers=headers)
    assert res.status_code == 200
    body = res.text
    assert "Model Version,Algorithm,Display Name,Split" in body
    assert "logistic_regression" in body


def test_feedback_to_notification_workflow(client):
    user_headers = auth_headers(client, "user@test.local", "UserPass123")
    admin_headers = auth_headers(client, "admin@test.local", "AdminPass123")

    # User submits feedback
    fb_res = client.post(
        "/api/v1/feedback",
        headers=user_headers,
        json={
            "category": "Incorrect prediction",
            "message": "The article is satire rather than fabricated political propaganda.",
        },
    )
    assert fb_res.status_code == 201
    fb_id = fb_res.json()["data"]["id"]

    # Admin updates feedback status
    upd_res = client.patch(
        f"/api/v1/admin/feedback/{fb_id}/status",
        headers=admin_headers,
        json={"status": "Resolved", "adminResponse": "Noted for future dataset curation."},
    )
    assert upd_res.status_code == 200
    assert upd_res.json()["data"]["status"] == "Resolved"

    # User receives notification
    notif_res = client.get("/api/v1/notifications", headers=user_headers)
    assert notif_res.status_code == 200
    titles = [n["title"] for n in notif_res.json()["data"]]
    assert "Feedback Status Updated" in titles


def test_admin_model_activation_and_source_crud(client):
    admin_headers = auth_headers(client, "admin@test.local", "AdminPass123")

    # Activate naive_bayes in v1
    act_res = client.post("/api/v1/admin/models/v1:naive_bayes/activate", headers=admin_headers)
    assert act_res.status_code == 200
    assert act_res.json()["data"]["activeAlgorithm"] == "naive_bayes"

    # Rollback to logistic_regression
    rb_res = client.post(
        "/api/v1/admin/models/v1:logistic_regression/rollback", headers=admin_headers
    )
    assert rb_res.status_code == 200
    assert rb_res.json()["data"]["activeAlgorithm"] == "logistic_regression"

    # Add approved HTTPS source, disable, and delete
    src_res = client.post(
        "/api/v1/admin/sources",
        headers=admin_headers,
        json={
            "name": "Test Reputable Feed",
            "feedUrl": "https://feeds.bbci.co.uk/news/rss.xml",
            "description": "Test feed",
        },
    )
    assert src_res.status_code == 201
    src_id = src_res.json()["data"]["id"]

    patch_res = client.patch(
        f"/api/v1/admin/sources/{src_id}", headers=admin_headers, json={"isActive": False}
    )
    assert patch_res.status_code == 200
    assert patch_res.json()["data"]["isActive"] is False

    del_res = client.delete(f"/api/v1/admin/sources/{src_id}", headers=admin_headers)
    assert del_res.status_code == 200


def test_dashboard_and_health_endpoints(client):
    user_headers = auth_headers(client, "user@test.local", "UserPass123")
    admin_headers = auth_headers(client, "admin@test.local", "AdminPass123")

    pub_health = client.get("/api/v1/health")
    assert pub_health.status_code == 200
    assert pub_health.json()["data"]["modelsAvailable"] is True

    user_dash = client.get("/api/v1/dashboard/user", headers=user_headers)
    assert user_dash.status_code == 200
    assert "summary" in user_dash.json()["data"]

    admin_dash = client.get("/api/v1/dashboard/admin", headers=admin_headers)
    assert admin_dash.status_code == 200
    assert "summary" in admin_dash.json()["data"]

    admin_health = client.get("/api/v1/admin/health", headers=admin_headers)
    assert admin_health.status_code == 200
    assert admin_health.json()["data"]["backendStatus"] == "running"
