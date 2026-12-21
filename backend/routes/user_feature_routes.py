"""User dashboard, bookmarks, models, reports, feedback, and notification routes for FastAPI."""

from typing import Optional
from bson import ObjectId
from fastapi import APIRouter, Depends, Query, Request, Response
from pydantic import BaseModel
from pymongo.errors import DuplicateKeyError

from database import get_db
from middleware.auth import get_current_user
from services.analytics_service import get_user_dashboard_data
from services.notification_service import (
    get_unread_count,
    get_user_notifications,
    mark_all_notifications_read,
    mark_notification_read,
)
from services.report_service import (
    generate_model_metrics_csv,
    generate_prediction_pdf,
    generate_predictions_csv,
)
from utils.responses import build_pagination, error_response, success_response
from utils.security import sanitize_text
from utils.serializers import serialize_doc, utc_now

user_features_router = APIRouter(prefix="/api/v1")

FEEDBACK_CATEGORIES = {
    "Incorrect prediction",
    "Relevant evidence missing",
    "Incorrect evidence match",
    "Technical issue",
    "General suggestion",
}


class BookmarkCreateRequest(BaseModel):
    predictionId: str


class FeedbackCreateRequest(BaseModel):
    category: str
    message: str
    predictionId: Optional[str] = None
    suggestedLabel: Optional[str] = None
    supportingSource: Optional[str] = None


# ---------------------------------------------------------------------------
# User Dashboard
# ---------------------------------------------------------------------------
@user_features_router.get("/dashboard/user", tags=["Dashboard"], summary="Get user dashboard summary")
def user_dashboard(request: Request, current_user: dict = Depends(get_current_user)):
    """Retrieve live dashboard statistics and recent activity for the logged-in user."""
    registry = request.app.state.model_registry
    data = get_user_dashboard_data(current_user["_id"], registry)
    return success_response(data, "User dashboard retrieved.")


# ---------------------------------------------------------------------------
# Bookmarks (Saved Analyses)
# ---------------------------------------------------------------------------
@user_features_router.post("/bookmarks", tags=["Bookmarks"], summary="Bookmark an analysis")
def add_bookmark(body: BookmarkCreateRequest, current_user: dict = Depends(get_current_user)):
    """Bookmark an existing prediction owned by the user."""
    pred_id = body.predictionId
    if not ObjectId.is_valid(pred_id):
        return error_response("Invalid predictionId.", 400)

    db = get_db()
    pred_oid = ObjectId(pred_id)
    pred = db.predictions.find_one({"_id": pred_oid, "userId": current_user["_id"]})
    if not pred:
        return error_response("Analysis record not found.", 404)

    doc = {
        "userId": current_user["_id"],
        "predictionId": pred_oid,
        "createdAt": utc_now(),
    }
    try:
        res = db.bookmarks.insert_one(doc)
        doc["_id"] = res.inserted_id
    except DuplicateKeyError:
        existing = db.bookmarks.find_one({"userId": current_user["_id"], "predictionId": pred_oid})
        return success_response(serialize_doc(existing), "Analysis already bookmarked.")

    return success_response(serialize_doc(doc), "Analysis bookmarked.", 201)


@user_features_router.get("/bookmarks", tags=["Bookmarks"], summary="List bookmarked analyses")
def list_bookmarks(
    page: int = Query(1, ge=1),
    limit: int = Query(10, ge=1, le=50),
    search: Optional[str] = None,
    prediction: Optional[str] = None,
    current_user: dict = Depends(get_current_user),
):
    """List user's saved analyses by joining bookmark references with predictions."""
    db = get_db()
    search_norm = (search or "").strip().lower()
    pred_filter = (prediction or "").strip()

    bookmarks = list(
        db.bookmarks.find({"userId": current_user["_id"]}).sort("createdAt", -1)
    )
    pred_ids = [b["predictionId"] for b in bookmarks]
    if not pred_ids:
        return success_response([], "No saved analyses.", pagination=build_pagination(page, limit, 0))

    preds_map = {
        str(p["_id"]): serialize_doc(p)
        for p in db.predictions.find({"_id": {"$in": pred_ids}, "userId": current_user["_id"]})
    }

    combined = []
    for bm in bookmarks:
        pred = preds_map.get(str(bm["predictionId"]))
        if not pred:
            continue
        if search_norm and search_norm not in (pred.get("headline") or "").lower():
            continue
        if pred_filter and pred.get("predictedLabel") != pred_filter:
            continue
        combined.append(
            {
                "bookmarkId": str(bm["_id"]),
                "bookmarkedAt": serialize_doc(bm["createdAt"]),
                "prediction": pred,
            }
        )

    total = len(combined)
    start = (page - 1) * limit
    sliced = combined[start : start + limit]
    return success_response(
        sliced,
        "Saved analyses retrieved.",
        pagination=build_pagination(page, limit, total),
    )


@user_features_router.delete("/bookmarks/{bookmark_or_pred_id}", tags=["Bookmarks"], summary="Remove bookmark")
def remove_bookmark(bookmark_or_pred_id: str, current_user: dict = Depends(get_current_user)):
    """Remove bookmark by bookmark ID or prediction ID."""
    if not ObjectId.is_valid(bookmark_or_pred_id):
        return error_response("Invalid identifier.", 400)
    oid = ObjectId(bookmark_or_pred_id)
    res = get_db().bookmarks.delete_one(
        {
            "userId": current_user["_id"],
            "$or": [{"_id": oid}, {"predictionId": oid}],
        }
    )
    if res.deleted_count == 0:
        return error_response("Bookmark not found.", 404)
    return success_response(None, "Bookmark removed.")


# ---------------------------------------------------------------------------
# Models (Authenticated inspection)
# ---------------------------------------------------------------------------
@user_features_router.get("/models", tags=["Models"], summary="List trained models")
def list_models(request: Request, current_user: dict = Depends(get_current_user)):
    """List trained model versions."""
    return success_response(request.app.state.model_registry.list_versions(), "Models retrieved.")


@user_features_router.get("/models/metrics", tags=["Models"], summary="Get active model evaluation metrics")
def model_metrics(request: Request, current_user: dict = Depends(get_current_user)):
    """Get evaluation metrics for active model version."""
    summary = request.app.state.model_registry.get_metrics_summary()
    if not summary:
        return success_response({"available": False}, "No trained models available.")
    return success_response({"available": True, **summary}, "Model metrics retrieved.")


@user_features_router.get("/models/active", tags=["Models"], summary="Get active model info")
def active_model(request: Request, current_user: dict = Depends(get_current_user)):
    """Get active model version info."""
    return success_response(
        request.app.state.model_registry.get_active_info(), "Active model info retrieved."
    )


@user_features_router.get("/models/{model_id}", tags=["Models"], summary="Get specific model version details")
def get_model_detail(model_id: str, request: Request, current_user: dict = Depends(get_current_user)):
    """Get single model details by 'version:algorithm' id."""
    for item in request.app.state.model_registry.list_versions():
        if item["id"] == model_id:
            return success_response(item, "Model details retrieved.")
    return error_response("Model not found.", 404)


# ---------------------------------------------------------------------------
# Reports (PDF & CSV)
# ---------------------------------------------------------------------------
@user_features_router.get("/reports/predictions/{prediction_id}/pdf", tags=["Reports"], summary="Download PDF report")
def download_prediction_pdf(prediction_id: str, current_user: dict = Depends(get_current_user)):
    """Download a ReportLab PDF report for an analysis record."""
    if not ObjectId.is_valid(prediction_id):
        return error_response("Invalid prediction ID.", 400)

    db = get_db()
    pred = db.predictions.find_one({"_id": ObjectId(prediction_id)})
    if not pred:
        return error_response("Analysis record not found.", 404)

    if current_user.get("role") != "admin" and pred.get("userId") != current_user["_id"]:
        return error_response("Access denied.", 403)

    verif = None
    if pred.get("verificationId"):
        verif_doc = db.verifications.find_one({"_id": pred["verificationId"]})
        verif = serialize_doc(verif_doc) if verif_doc else None

    try:
        pdf_bytes = generate_prediction_pdf(serialize_doc(pred), verif)
    except Exception:
        return error_response("Failed to generate PDF report.", 500)

    return Response(
        content=pdf_bytes,
        media_type="application/pdf",
        headers={
            "Content-Disposition": f'attachment; filename="verifiai-report-{prediction_id}.pdf"'
        },
    )


@user_features_router.get("/reports/history/csv", tags=["Reports"], summary="Export personal CSV history")
def export_history_csv(current_user: dict = Depends(get_current_user)):
    """Export the authenticated user's prediction history as CSV."""
    records = [
        serialize_doc(doc)
        for doc in get_db()
        .predictions.find({"userId": current_user["_id"]})
        .sort("createdAt", -1)
        .limit(2000)
    ]
    csv_data = generate_predictions_csv(records)
    return Response(
        content=csv_data,
        media_type="text/csv",
        headers={"Content-Disposition": 'attachment; filename="verifiai-my-history.csv"'},
    )


@user_features_router.get("/reports/models/csv", tags=["Reports"], summary="Export model metrics CSV")
def export_model_metrics_csv(request: Request, current_user: dict = Depends(get_current_user)):
    """Export active trained model evaluation metrics as CSV."""
    summary = request.app.state.model_registry.get_metrics_summary()
    if not summary:
        return error_response("No trained model metrics available to export.", 404)
    csv_data = generate_model_metrics_csv(summary)
    return Response(
        content=csv_data,
        media_type="text/csv",
        headers={"Content-Disposition": 'attachment; filename="verifiai-model-metrics.csv"'},
    )


# ---------------------------------------------------------------------------
# Feedback
# ---------------------------------------------------------------------------
@user_features_router.post("/feedback", tags=["Feedback"], summary="Submit feedback")
def submit_feedback(body: FeedbackCreateRequest, current_user: dict = Depends(get_current_user)):
    """Submit user feedback on an analysis or general platform behavior."""
    category = body.category.strip()
    message = sanitize_text(body.message)
    prediction_id = body.predictionId

    if category not in FEEDBACK_CATEGORIES:
        return error_response("Invalid feedback category.", 400)
    if len(message) < 10 or len(message) > 2000:
        return error_response("Feedback message must be between 10 and 2000 characters.", 400)

    pred_oid = None
    if prediction_id:
        if not ObjectId.is_valid(prediction_id):
            return error_response("Invalid predictionId.", 400)
        pred_oid = ObjectId(prediction_id)

    now = utc_now()
    doc = {
        "userId": current_user["_id"],
        "predictionId": pred_oid,
        "category": category,
        "message": message,
        "suggestedLabel": sanitize_text(body.suggestedLabel or "") or None,
        "supportingSource": sanitize_text(body.supportingSource or "") or None,
        "eligibleForRetraining": False,
        "status": "Open",
        "adminResponse": None,
        "createdAt": now,
        "updatedAt": now,
    }
    res = get_db().feedback.insert_one(doc)
    doc["_id"] = res.inserted_id
    return success_response(serialize_doc(doc), "Feedback submitted. Thank you.", 201)


@user_features_router.get("/feedback/my", tags=["Feedback"], summary="List user feedback")
def my_feedback(
    page: int = Query(1, ge=1),
    limit: int = Query(10, ge=1, le=50),
    current_user: dict = Depends(get_current_user),
):
    """List feedback submitted by the authenticated user."""
    db = get_db()
    query = {"userId": current_user["_id"]}
    total = db.feedback.count_documents(query)
    items = [
        serialize_doc(doc)
        for doc in db.feedback.find(query)
        .sort("createdAt", -1)
        .skip((page - 1) * limit)
        .limit(limit)
    ]
    return success_response(
        items,
        "Feedback history retrieved.",
        pagination=build_pagination(page, limit, total),
    )


# ---------------------------------------------------------------------------
# Notifications
# ---------------------------------------------------------------------------
@user_features_router.get("/notifications", tags=["Notifications"], summary="List notifications")
def list_notifications(
    page: int = Query(1, ge=1),
    limit: int = Query(20, ge=1, le=50),
    current_user: dict = Depends(get_current_user),
):
    """List user notifications."""
    items, total = get_user_notifications(current_user["_id"], page=page, limit=limit)
    return success_response(
        items,
        "Notifications retrieved.",
        pagination=build_pagination(page, limit, total),
    )


@user_features_router.get("/notifications/unread-count", tags=["Notifications"], summary="Get unread notification count")
def unread_notifications_count(current_user: dict = Depends(get_current_user)):
    """Return unread notification count."""
    count = get_unread_count(current_user["_id"])
    return success_response({"unreadCount": count}, "Unread count retrieved.")


@user_features_router.patch("/notifications/{notification_id}/read", tags=["Notifications"], summary="Mark notification as read")
def read_notification(notification_id: str, current_user: dict = Depends(get_current_user)):
    """Mark a single notification as read."""
    ok = mark_notification_read(current_user["_id"], notification_id)
    if not ok:
        return error_response("Notification not found.", 404)
    return success_response(None, "Notification marked as read.")


@user_features_router.patch("/notifications/read-all", tags=["Notifications"], summary="Mark all notifications as read")
def read_all_notifications(current_user: dict = Depends(get_current_user)):
    """Mark all notifications as read."""
    modified = mark_all_notifications_read(current_user["_id"])
    return success_response({"markedCount": modified}, "All notifications marked as read.")
