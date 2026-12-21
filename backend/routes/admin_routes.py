"""Administrator CRM, model management, sources, audit logs, health, and settings routes for FastAPI."""

import time
from typing import Any, Optional
from bson import ObjectId
from fastapi import APIRouter, Depends, Query, Request, Response
from pydantic import BaseModel
from pymongo.errors import DuplicateKeyError

from config import Config
from database import check_db_health, get_db
from middleware.auth import get_current_admin
from repositories.audit_repository import record_audit_log
from repositories.prediction_repository import delete_prediction_by_id
from repositories.user_repository import count_active_admins
from services.analytics_service import get_admin_dashboard_data
from services.notification_service import create_notification
from services.report_service import generate_predictions_csv
from services.verification_service import _parse_rss_feed
from utils.responses import build_pagination, error_response, success_response
from utils.security import sanitize_text, validate_public_https_url
from utils.serializers import serialize_doc, utc_now

admin_router = APIRouter(prefix="/api/v1")

APP_START_TIME = time.time()
ALLOWED_FEEDBACK_STATUSES = {"Open", "Under Review", "Resolved", "Rejected"}


class UserStatusRequest(BaseModel):
    isActive: bool


class SourceCreateRequest(BaseModel):
    name: str
    sourceType: str = "RSS News"
    feedUrl: str
    websiteUrl: Optional[str] = ""
    description: str = ""
    isActive: bool = True


class SourceUpdateRequest(BaseModel):
    name: Optional[str] = None
    feedUrl: Optional[str] = None
    websiteUrl: Optional[str] = None
    description: Optional[str] = None
    isActive: Optional[bool] = None


class FeedbackStatusRequest(BaseModel):
    status: str
    adminResponse: str = ""


# ---------------------------------------------------------------------------
# Admin Dashboard
# ---------------------------------------------------------------------------
@admin_router.get("/dashboard/admin", tags=["Dashboard"], summary="Get admin dashboard analytics")
def admin_dashboard(request: Request, admin: dict = Depends(get_current_admin)):
    """Retrieve platform-wide analytics and monitoring summary."""
    registry = request.app.state.model_registry
    data = get_admin_dashboard_data(registry)
    return success_response(data, "Admin dashboard retrieved.")


# ---------------------------------------------------------------------------
# Admin Users
# ---------------------------------------------------------------------------
@admin_router.get("/admin/users", tags=["Admin"], summary="Manage platform users")
def admin_list_users(
    page: int = Query(1, ge=1),
    limit: int = Query(10, ge=1, le=100),
    search: Optional[str] = None,
    role: Optional[str] = None,
    status: Optional[str] = None,
    admin: dict = Depends(get_current_admin),
):
    """List users with search, role filter, status filter, and pagination."""
    db = get_db()
    query: dict = {}

    if search and search.strip():
        s = search.strip()
        query["$or"] = [
            {"fullName": {"$regex": s, "$options": "i"}},
            {"email": {"$regex": s, "$options": "i"}},
        ]
    if role in {"user", "admin"}:
        query["role"] = role

    if status and status.strip().lower() == "active":
        query["isActive"] = True
    elif status and status.strip().lower() == "inactive":
        query["isActive"] = False

    total = db.users.count_documents(query)
    items = [
        serialize_doc(u)
        for u in db.users.find(query)
        .sort("createdAt", -1)
        .skip((page - 1) * limit)
        .limit(limit)
    ]
    return success_response(
        items,
        "Users retrieved.",
        pagination=build_pagination(page, limit, total),
    )


@admin_router.get("/admin/users/{user_id}", tags=["Admin"], summary="Get user details")
def admin_get_user(user_id: str, admin: dict = Depends(get_current_admin)):
    """Retrieve single user details."""
    if not ObjectId.is_valid(user_id):
        return error_response("Invalid user ID.", 400)
    user = get_db().users.find_one({"_id": ObjectId(user_id)})
    if not user:
        return error_response("User not found.", 404)
    return success_response(serialize_doc(user), "User details retrieved.")


@admin_router.patch("/admin/users/{user_id}/status", tags=["Admin"], summary="Activate or deactivate user")
def admin_toggle_user_status(
    user_id: str,
    body: UserStatusRequest,
    admin: dict = Depends(get_current_admin),
):
    """Activate or deactivate a user account, protecting the last active Admin."""
    if not ObjectId.is_valid(user_id):
        return error_response("Invalid user ID.", 400)

    new_status = body.isActive
    db = get_db()
    target = db.users.find_one({"_id": ObjectId(user_id)})
    if not target:
        return error_response("User not found.", 404)

    if target.get("role") == "admin" and not new_status and target.get("isActive", True):
        if count_active_admins() <= 1:
            return error_response("Cannot deactivate the last active Administrator account.", 400)

    db.users.update_one(
        {"_id": target["_id"]},
        {"$set": {"isActive": new_status, "updatedAt": utc_now()}},
    )
    record_audit_log(
        actor_id=str(admin["_id"]),
        action="USER_ACTIVATED" if new_status else "USER_DEACTIVATED",
        resource_type="user",
        resource_id=user_id,
        outcome="success",
        metadata={"targetRole": target.get("role")},
    )
    updated = db.users.find_one({"_id": target["_id"]})
    return success_response(
        serialize_doc(updated),
        f"User account {'activated' if new_status else 'deactivated'}.",
    )


# ---------------------------------------------------------------------------
# Admin Predictions & Verifications
# ---------------------------------------------------------------------------
@admin_router.get("/admin/predictions", tags=["Admin"], summary="List all platform predictions")
def admin_list_predictions(
    page: int = Query(1, ge=1),
    limit: int = Query(15, ge=1, le=100),
    search: Optional[str] = None,
    prediction: Optional[str] = None,
    verificationStatus: Optional[str] = None,
    algorithm: Optional[str] = None,
    admin: dict = Depends(get_current_admin),
):
    """List all analysis records across users without unnecessarily exposing full article text."""
    db = get_db()
    query: dict = {}

    if search and search.strip():
        query["headline"] = {"$regex": search.strip(), "$options": "i"}
    if prediction:
        query["predictedLabel"] = prediction
    if verificationStatus:
        query["verificationStatus"] = verificationStatus
    if algorithm:
        query["algorithm"] = algorithm

    total = db.predictions.count_documents(query)
    cursor = (
        db.predictions.find(query, {"articleText": 0})
        .sort("createdAt", -1)
        .skip((page - 1) * limit)
        .limit(limit)
    )
    items = [serialize_doc(doc) for doc in cursor]
    return success_response(
        items,
        "Admin analysis records retrieved.",
        pagination=build_pagination(page, limit, total),
    )


@admin_router.get("/admin/predictions/{prediction_id}", tags=["Admin"], summary="Get prediction details")
def admin_get_prediction(prediction_id: str, admin: dict = Depends(get_current_admin)):
    """Retrieve full details of an analysis record."""
    if not ObjectId.is_valid(prediction_id):
        return error_response("Invalid prediction ID.", 400)
    pred = get_db().predictions.find_one({"_id": ObjectId(prediction_id)})
    if not pred:
        return error_response("Analysis record not found.", 404)
    return success_response(serialize_doc(pred), "Analysis record retrieved.")


@admin_router.delete("/admin/predictions/{prediction_id}", tags=["Admin"], summary="Delete prediction")
def admin_delete_prediction(prediction_id: str, admin: dict = Depends(get_current_admin)):
    """Delete an analysis record and log the administrative action."""
    if not ObjectId.is_valid(prediction_id):
        return error_response("Invalid prediction ID.", 400)
    deleted = delete_prediction_by_id(ObjectId(prediction_id))
    if not deleted:
        return error_response("Analysis record not found.", 404)
    record_audit_log(
        actor_id=str(admin["_id"]),
        action="ADMIN_PREDICTION_DELETED",
        resource_type="prediction",
        resource_id=prediction_id,
    )
    return success_response(None, "Analysis record removed.")


@admin_router.get("/admin/verifications", tags=["Admin"], summary="Monitor verification requests")
def admin_list_verifications(
    page: int = Query(1, ge=1),
    limit: int = Query(15, ge=1, le=100),
    status: Optional[str] = None,
    admin: dict = Depends(get_current_admin),
):
    """Monitor verification requests and external provider statuses."""
    db = get_db()
    query: dict = {}
    if status:
        query["status"] = status

    total = db.verifications.count_documents(query)
    items = [
        serialize_doc(v)
        for v in db.verifications.find(query)
        .sort("checkedAt", -1)
        .skip((page - 1) * limit)
        .limit(limit)
    ]
    return success_response(
        items,
        "Verification requests retrieved.",
        pagination=build_pagination(page, limit, total),
    )


# ---------------------------------------------------------------------------
# Admin Model Version Management
# ---------------------------------------------------------------------------
@admin_router.get("/admin/models", tags=["Admin"], summary="Manage trained ML versions")
def admin_list_models(request: Request, admin: dict = Depends(get_current_admin)):
    """List all trained model versions and CLI training command."""
    registry = request.app.state.model_registry
    return success_response(
        {
            "models": registry.list_versions(),
            "active": registry.get_active_info(),
            "trainCommand": "python -m ml.train_model",
        },
        "Model versions retrieved.",
    )


@admin_router.post("/admin/models/{model_id}/activate", tags=["Admin"], summary="Activate model version")
def admin_activate_model(model_id: str, request: Request, admin: dict = Depends(get_current_admin)):
    """Activate a validated model version (id format: 'v1:logistic_regression' or 'v1')."""
    registry = request.app.state.model_registry
    if ":" in model_id:
        version, algo = model_id.split(":", 1)
    else:
        version, algo = model_id, None

    ok, msg = registry.activate_version(version, algo)
    if not ok:
        return error_response(msg, 400)

    record_audit_log(
        actor_id=str(admin["_id"]),
        action="MODEL_ACTIVATED",
        resource_type="model",
        resource_id=model_id,
        metadata={"version": version, "algorithm": algo},
    )
    return success_response(registry.get_active_info(), msg)


@admin_router.post("/admin/models/{model_id}/rollback", tags=["Admin"], summary="Rollback model version")
def admin_rollback_model(model_id: str, request: Request, admin: dict = Depends(get_current_admin)):
    """Rollback to a previous validated model version."""
    registry = request.app.state.model_registry
    if ":" in model_id:
        version, algo = model_id.split(":", 1)
    else:
        version, algo = model_id, None

    ok, msg = registry.activate_version(version, algo)
    if not ok:
        return error_response(msg, 400)

    record_audit_log(
        actor_id=str(admin["_id"]),
        action="MODEL_ROLLBACK",
        resource_type="model",
        resource_id=model_id,
        metadata={"version": version, "algorithm": algo},
    )
    return success_response(registry.get_active_info(), f"Rolled back: {msg}")


# ---------------------------------------------------------------------------
# Admin Datasets
# ---------------------------------------------------------------------------
@admin_router.get("/admin/datasets", tags=["Admin"], summary="List dataset metadata")
def admin_list_datasets(admin: dict = Depends(get_current_admin)):
    """List documented dataset metadata records."""
    items = [serialize_doc(d) for d in get_db().dataset_metadata.find({}).sort("createdAt", -1)]
    return success_response(items, "Dataset metadata retrieved.")


@admin_router.get("/admin/datasets/{dataset_id}", tags=["Admin"], summary="Get dataset metadata details")
def admin_get_dataset(dataset_id: str, admin: dict = Depends(get_current_admin)):
    """Get single dataset metadata record."""
    if not ObjectId.is_valid(dataset_id):
        return error_response("Invalid dataset ID.", 400)
    doc = get_db().dataset_metadata.find_one({"_id": ObjectId(dataset_id)})
    if not doc:
        return error_response("Dataset record not found.", 404)
    return success_response(serialize_doc(doc), "Dataset metadata retrieved.")


# ---------------------------------------------------------------------------
# Admin Verification Sources (SSRF protected)
# ---------------------------------------------------------------------------
@admin_router.get("/admin/sources", tags=["Admin"], summary="List approved RSS sources")
def admin_list_sources(admin: dict = Depends(get_current_admin)):
    """List approved RSS verification sources."""
    items = [serialize_doc(s) for s in get_db().verification_sources.find({}).sort("name", 1)]
    return success_response(items, "Verification sources retrieved.")


@admin_router.post("/admin/sources", tags=["Admin"], summary="Create approved RSS source")
def admin_create_source(body: SourceCreateRequest, admin: dict = Depends(get_current_admin)):
    """Add a new approved HTTPS RSS verification source."""
    name = sanitize_text(body.name)
    source_type = sanitize_text(body.sourceType)
    feed_url = body.feedUrl.strip()
    website_url = (body.websiteUrl or "").strip()
    description = sanitize_text(body.description)

    if len(name) < 2 or len(name) > 80:
        return error_response("Source name must be between 2 and 80 characters.", 400)

    ok_feed, err_feed = validate_public_https_url(feed_url)
    if not ok_feed:
        return error_response(f"Invalid RSS URL: {err_feed}", 400)

    if website_url:
        ok_web, err_web = validate_public_https_url(website_url)
        if not ok_web:
            return error_response(f"Invalid Website URL: {err_web}", 400)

    now = utc_now()
    doc = {
        "name": name,
        "sourceType": source_type or "RSS News",
        "websiteUrl": website_url or None,
        "feedUrl": feed_url,
        "description": description,
        "isActive": body.isActive,
        "lastCheckedAt": None,
        "lastStatus": "untested",
        "createdAt": now,
        "updatedAt": now,
    }
    try:
        res = get_db().verification_sources.insert_one(doc)
        doc["_id"] = res.inserted_id
    except DuplicateKeyError:
        return error_response("A verification source with this name already exists.", 409)

    record_audit_log(
        actor_id=str(admin["_id"]),
        action="SOURCE_CREATED",
        resource_type="verification_source",
        resource_id=str(doc["_id"]),
        metadata={"name": name},
    )
    return success_response(serialize_doc(doc), "Verification source added.", 201)


@admin_router.patch("/admin/sources/{source_id}", tags=["Admin"], summary="Update RSS source")
def admin_update_source(
    source_id: str,
    body: SourceUpdateRequest,
    admin: dict = Depends(get_current_admin),
):
    """Update or enable/disable an approved verification source."""
    if not ObjectId.is_valid(source_id):
        return error_response("Invalid source ID.", 400)

    data = body.model_dump(exclude_unset=True)
    updates: dict = {"updatedAt": utc_now()}

    if "name" in data and data["name"] is not None:
        name = sanitize_text(data["name"])
        if len(name) < 2:
            return error_response("Source name is too short.", 400)
        updates["name"] = name
    if "feedUrl" in data and data["feedUrl"] is not None:
        ok, err = validate_public_https_url(data["feedUrl"])
        if not ok:
            return error_response(f"Invalid RSS URL: {err}", 400)
        updates["feedUrl"] = data["feedUrl"].strip()
    if "websiteUrl" in data and data["websiteUrl"]:
        ok, err = validate_public_https_url(data["websiteUrl"])
        if not ok:
            return error_response(f"Invalid Website URL: {err}", 400)
        updates["websiteUrl"] = data["websiteUrl"].strip()
    if "description" in data and data["description"] is not None:
        updates["description"] = sanitize_text(data["description"])
    if "isActive" in data and data["isActive"] is not None:
        updates["isActive"] = bool(data["isActive"])

    db = get_db()
    res = db.verification_sources.update_one({"_id": ObjectId(source_id)}, {"$set": updates})
    if res.matched_count == 0:
        return error_response("Verification source not found.", 404)

    record_audit_log(
        actor_id=str(admin["_id"]),
        action="SOURCE_UPDATED",
        resource_type="verification_source",
        resource_id=source_id,
    )
    updated = db.verification_sources.find_one({"_id": ObjectId(source_id)})
    return success_response(serialize_doc(updated), "Verification source updated.")


@admin_router.delete("/admin/sources/{source_id}", tags=["Admin"], summary="Delete RSS source")
def admin_delete_source(source_id: str, admin: dict = Depends(get_current_admin)):
    """Delete an approved verification source."""
    if not ObjectId.is_valid(source_id):
        return error_response("Invalid source ID.", 400)
    res = get_db().verification_sources.delete_one({"_id": ObjectId(source_id)})
    if res.deleted_count == 0:
        return error_response("Verification source not found.", 404)

    record_audit_log(
        actor_id=str(admin["_id"]),
        action="SOURCE_DELETED",
        resource_type="verification_source",
        resource_id=source_id,
    )
    return success_response(None, "Verification source removed.")


@admin_router.post("/admin/sources/{source_id}/test", tags=["Admin"], summary="Test RSS source connectivity")
def admin_test_source(source_id: str, admin: dict = Depends(get_current_admin)):
    """Test connectivity to an approved HTTPS RSS verification source."""
    if not ObjectId.is_valid(source_id):
        return error_response("Invalid source ID.", 400)
    db = get_db()
    src = db.verification_sources.find_one({"_id": ObjectId(source_id)})
    if not src:
        return error_response("Verification source not found.", 404)

    items, ok = _parse_rss_feed(src["feedUrl"], src["name"])
    status_label = "ok" if ok else "failed"
    db.verification_sources.update_one(
        {"_id": src["_id"]},
        {"$set": {"lastCheckedAt": utc_now(), "lastStatus": status_label}},
    )
    return success_response(
        {"connected": ok, "sampleArticleCount": len(items), "status": status_label},
        "Connection test succeeded." if ok else "Connection test failed.",
    )


# ---------------------------------------------------------------------------
# Admin Feedback
# ---------------------------------------------------------------------------
@admin_router.get("/admin/feedback", tags=["Admin"], summary="List user feedback")
def admin_list_feedback(
    page: int = Query(1, ge=1),
    limit: int = Query(15, ge=1, le=100),
    status: Optional[str] = None,
    admin: dict = Depends(get_current_admin),
):
    """List all user feedback submissions."""
    db = get_db()
    query: dict = {}
    if status:
        query["status"] = status

    total = db.feedback.count_documents(query)
    items = [
        serialize_doc(f)
        for f in db.feedback.find(query)
        .sort("createdAt", -1)
        .skip((page - 1) * limit)
        .limit(limit)
    ]
    return success_response(
        items,
        "Feedback records retrieved.",
        pagination=build_pagination(page, limit, total),
    )


@admin_router.patch("/admin/feedback/{feedback_id}/status", tags=["Admin"], summary="Update feedback status")
def admin_update_feedback_status(
    feedback_id: str,
    body: FeedbackStatusRequest,
    admin: dict = Depends(get_current_admin),
):
    """Update feedback review status and notify the submitting user."""
    if not ObjectId.is_valid(feedback_id):
        return error_response("Invalid feedback ID.", 400)

    new_status = body.status.strip()
    admin_response = sanitize_text(body.adminResponse)
    if new_status not in ALLOWED_FEEDBACK_STATUSES:
        return error_response("Invalid feedback status.", 400)

    db = get_db()
    fb = db.feedback.find_one({"_id": ObjectId(feedback_id)})
    if not fb:
        return error_response("Feedback record not found.", 404)

    db.feedback.update_one(
        {"_id": fb["_id"]},
        {
            "$set": {
                "status": new_status,
                "adminResponse": admin_response or fb.get("adminResponse"),
                "updatedAt": utc_now(),
            }
        },
    )

    create_notification(
        fb["userId"],
        "feedback_updated",
        "Feedback Status Updated",
        f"Your feedback ({fb.get('category')}) was marked as '{new_status}'.",
    )
    record_audit_log(
        actor_id=str(admin["_id"]),
        action="FEEDBACK_STATUS_UPDATED",
        resource_type="feedback",
        resource_id=feedback_id,
        metadata={"status": new_status},
    )
    updated = db.feedback.find_one({"_id": fb["_id"]})
    return success_response(serialize_doc(updated), "Feedback status updated.")


# ---------------------------------------------------------------------------
# Admin Audit Logs, Health, Settings, Reports
# ---------------------------------------------------------------------------
@admin_router.get("/admin/audit-logs", tags=["Admin"], summary="View system audit logs")
def admin_audit_logs(
    page: int = Query(1, ge=1),
    limit: int = Query(20, ge=1, le=100),
    action: Optional[str] = None,
    admin: dict = Depends(get_current_admin),
):
    """Retrieve paginated system audit logs."""
    db = get_db()
    query: dict = {}
    if action:
        query["action"] = action

    total = db.audit_logs.count_documents(query)
    items = [
        serialize_doc(a)
        for a in db.audit_logs.find(query)
        .sort("createdAt", -1)
        .skip((page - 1) * limit)
        .limit(limit)
    ]
    return success_response(
        items,
        "Audit logs retrieved.",
        pagination=build_pagination(page, limit, total),
    )


@admin_router.get("/admin/health", tags=["Admin"], summary="Detailed admin health diagnostics")
def admin_health(request: Request, admin: dict = Depends(get_current_admin)):
    """Detailed system health diagnostics for Admins (no secrets exposed)."""
    db_health = check_db_health()
    registry = request.app.state.model_registry
    active_info = registry.get_active_info()
    uptime_sec = round(time.time() - APP_START_TIME, 1)

    recent_failures = list(
        get_db()
        .verifications.find({"status": "Verification Service Unavailable"})
        .sort("checkedAt", -1)
        .limit(5)
    )

    return success_response(
        {
            "backendStatus": "running",
            "framework": "FastAPI",
            "appVersion": Config.APP_VERSION,
            "uptimeSeconds": uptime_sec,
            "database": db_health,
            "modelsAvailable": registry.is_available(),
            "activeModel": active_info,
            "factCheckApiConfigured": bool(Config.GOOGLE_FACT_CHECK_API_KEY),
            "recentVerificationFailures": [
                {
                    "id": str(r["_id"]),
                    "status": r.get("status"),
                    "checkedAt": serialize_doc(r.get("checkedAt")),
                }
                for r in recent_failures
            ],
        },
        "Detailed system health retrieved.",
    )


@admin_router.get("/admin/settings", tags=["Admin"], summary="Get application settings")
def admin_get_settings(admin: dict = Depends(get_current_admin)):
    """Retrieve configurable application settings."""
    items = [serialize_doc(s) for s in get_db().system_settings.find({})]
    settings_map = {item["key"]: item["value"] for item in items}
    defaults = {
        "appName": Config.APP_NAME,
        "enableRealTimeVerification": True,
        "maxEvidenceResults": Config.MAX_EVIDENCE_RESULTS,
        "uncertaintyBandLow": 0.40,
        "uncertaintyBandHigh": 0.60,
    }
    return success_response({**defaults, **settings_map}, "Settings retrieved.")


@admin_router.patch("/admin/settings", tags=["Admin"], summary="Update application settings")
def admin_update_settings(
    body: dict[str, Any],
    admin: dict = Depends(get_current_admin),
):
    """Update configurable application settings and record audit log."""
    allowed_keys = {
        "appName",
        "enableRealTimeVerification",
        "maxEvidenceResults",
        "uncertaintyBandLow",
        "uncertaintyBandHigh",
    }
    db = get_db()
    updated_keys = []
    for key, value in body.items():
        if key not in allowed_keys:
            continue
        db.system_settings.update_one(
            {"key": key},
            {
                "$set": {
                    "key": key,
                    "value": value,
                    "updatedBy": admin["_id"],
                    "updatedAt": utc_now(),
                }
            },
            upsert=True,
        )
        updated_keys.append(key)

    record_audit_log(
        actor_id=str(admin["_id"]),
        action="SETTINGS_UPDATED",
        resource_type="system_settings",
        metadata={"updatedKeys": updated_keys},
    )
    return success_response({"updatedKeys": updated_keys}, "Settings updated.")


@admin_router.get("/admin/reports/csv", tags=["Admin"], summary="Export admin analysis CSV")
def admin_export_csv(admin: dict = Depends(get_current_admin)):
    """Export platform-wide analysis summary CSV for Admins."""
    records = [
        serialize_doc(doc)
        for doc in get_db()
        .predictions.find({}, {"articleText": 0})
        .sort("createdAt", -1)
        .limit(5000)
    ]
    csv_data = generate_predictions_csv(records)
    return Response(
        content=csv_data,
        media_type="text/csv",
        headers={"Content-Disposition": 'attachment; filename="verifiai-admin-analyses.csv"'},
    )
