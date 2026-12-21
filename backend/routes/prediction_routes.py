"""Prediction, algorithm comparison, and history routes for FastAPI."""

from datetime import datetime, timezone
from typing import Optional
from bson import ObjectId
from fastapi import APIRouter, Depends, Query, Request
from pydantic import BaseModel

from database import get_db
from extensions import limiter
from middleware.auth import get_current_user
from repositories.prediction_repository import delete_prediction_by_id
from services.assessment_service import build_assessment
from services.prediction_service import analyze_news_article, compare_only
from utils.responses import build_pagination, error_response, success_response
from utils.serializers import serialize_doc

predictions_router = APIRouter(prefix="/api/v1/predictions", tags=["Predictions"])


class AnalyzeNewsRequest(BaseModel):
    headline: str = ""
    articleText: str = ""
    sourceUrl: Optional[str] = ""
    sourceName: Optional[str] = ""
    publicationDate: Optional[str] = ""
    algorithm: str = "best"
    enableVerification: bool = False
    includeComparison: bool = True


class CompareModelsRequest(BaseModel):
    headline: str = ""
    articleText: str = ""


@predictions_router.post("/analyze", summary="Analyze news article")
@limiter.limit("30/minute")
def analyze(
    request: Request,
    body: AnalyzeNewsRequest,
    current_user: dict = Depends(get_current_user),
):
    """Analyze a news headline/article with NLP + ML and optional real-time verification."""
    registry = request.app.state.model_registry
    ok, result, status = analyze_news_article(
        current_user["_id"], registry, body.model_dump()
    )
    if not ok:
        return error_response(result, status)
    return success_response(result, "News analysis completed.", status)


@predictions_router.post("/compare", summary="Compare all ML algorithms")
@limiter.limit("30/minute")
def compare(
    request: Request,
    body: CompareModelsRequest,
    current_user: dict = Depends(get_current_user),
):
    """Compare predictions across all available trained ML classifiers."""
    registry = request.app.state.model_registry
    ok, result, status = compare_only(registry, body.model_dump())
    if not ok:
        return error_response(result, status)
    return success_response(result, "Model comparison completed.", status)


@predictions_router.get("", summary="List user predictions")
def list_predictions(
    page: int = Query(1, ge=1),
    limit: int = Query(10, ge=1, le=50),
    search: Optional[str] = None,
    prediction: Optional[str] = None,
    verificationStatus: Optional[str] = None,
    algorithm: Optional[str] = None,
    dateFrom: Optional[str] = None,
    dateTo: Optional[str] = None,
    sortBy: str = "createdAt",
    sortOrder: str = "desc",
    current_user: dict = Depends(get_current_user),
):
    """List paginated prediction history for the authenticated user with search & filters."""
    db = get_db()
    query: dict = {"userId": current_user["_id"]}

    if search and search.strip():
        query["headline"] = {"$regex": search.strip(), "$options": "i"}
    if prediction and prediction.strip():
        query["predictedLabel"] = prediction.strip()
    if verificationStatus and verificationStatus.strip():
        query["verificationStatus"] = verificationStatus.strip()
    if algorithm and algorithm.strip():
        query["algorithm"] = algorithm.strip()

    if dateFrom or dateTo:
        date_q = {}
        try:
            if dateFrom and dateFrom.strip():
                date_q["$gte"] = datetime.fromisoformat(dateFrom.strip()).replace(
                    tzinfo=timezone.utc
                )
            if dateTo and dateTo.strip():
                date_q["$lte"] = datetime.fromisoformat(dateTo.strip()).replace(
                    hour=23, minute=59, second=59, tzinfo=timezone.utc
                )
            if date_q:
                query["createdAt"] = date_q
        except ValueError:
            return error_response("Invalid date filter format. Use YYYY-MM-DD.", 400)

    allowed_sorts = {"createdAt", "predictedLabel", "modelProbability", "algorithm"}
    if sortBy not in allowed_sorts:
        sortBy = "createdAt"
    sort_dir = -1 if sortOrder == "desc" else 1

    total = db.predictions.count_documents(query)
    cursor = (
        db.predictions.find(query)
        .sort(sortBy, sort_dir)
        .skip((page - 1) * limit)
        .limit(limit)
    )
    items = [serialize_doc(doc) for doc in cursor]

    pred_ids = [ObjectId(item["id"]) for item in items]
    bookmarked_ids = set()
    if pred_ids:
        bms = db.bookmarks.find(
            {"userId": current_user["_id"], "predictionId": {"$in": pred_ids}}
        )
        bookmarked_ids = {str(b["predictionId"]) for b in bms}
    for item in items:
        item["isBookmarked"] = item["id"] in bookmarked_ids

    return success_response(
        items,
        "Prediction history retrieved.",
        pagination=build_pagination(page, limit, total),
    )


@predictions_router.get("/{prediction_id}", summary="Get prediction details")
def get_prediction(
    prediction_id: str,
    current_user: dict = Depends(get_current_user),
):
    """Retrieve a single prediction owned by the authenticated user (or any if admin)."""
    if not ObjectId.is_valid(prediction_id):
        return error_response("Invalid prediction ID.", 400)

    db = get_db()
    pred = db.predictions.find_one({"_id": ObjectId(prediction_id)})
    if not pred:
        return error_response("Analysis record not found.", 404)

    is_admin = current_user.get("role") == "admin"
    if not is_admin and pred.get("userId") != current_user["_id"]:
        return error_response("You do not have permission to view this analysis.", 403)

    result = serialize_doc(pred)
    verif_serialized = None
    if pred.get("verificationId"):
        verif = db.verifications.find_one({"_id": pred["verificationId"]})
        verif_serialized = serialize_doc(verif) if verif else None
    result["verification"] = verif_serialized

    # Backward compatibility: compute assessment on-the-fly for historical records
    if not result.get("assessment"):
        primary_stub = {
            "algorithm": result.get("algorithm"),
            "predictedLabel": result.get("predictedLabel"),
            "modelProbability": result.get("modelProbability"),
            "decisionMargin": result.get("decisionMargin"),
            "supportsProbability": result.get("supportsProbability", result.get("modelProbability") is not None),
        }
        result["assessment"] = build_assessment(
            primary_result=primary_stub,
            comparison_results=result.get("comparisonResults") or [],
            verification_doc=verif_serialized,
            verification_status=result.get("verificationStatus", "Not Requested"),
            enable_verification=result.get("verificationStatus", "Not Requested") != "Not Requested",
            include_comparison=bool(result.get("comparisonResults")),
            selected_algorithm=result.get("selectedAlgorithm", result.get("algorithm", "best")),
        )

    result["isBookmarked"] = (
        db.bookmarks.find_one(
            {"userId": current_user["_id"], "predictionId": pred["_id"]}
        )
        is not None
    )
    return success_response(result, "Analysis details retrieved.")


@predictions_router.delete("/{prediction_id}", summary="Delete prediction")
def remove_prediction(
    prediction_id: str,
    current_user: dict = Depends(get_current_user),
):
    """Delete a prediction owned by the current user."""
    if not ObjectId.is_valid(prediction_id):
        return error_response("Invalid prediction ID.", 400)

    db = get_db()
    pred = db.predictions.find_one({"_id": ObjectId(prediction_id)})
    if not pred:
        return error_response("Analysis record not found.", 404)

    if pred.get("userId") != current_user["_id"]:
        return error_response("You can only delete your own analysis records.", 403)

    delete_prediction_by_id(pred["_id"])
    return success_response(None, "Analysis record deleted.")
