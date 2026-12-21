"""Real-time news claim verification routes for FastAPI."""

from typing import Optional
from bson import ObjectId
from fastapi import APIRouter, Depends, Request
from pydantic import BaseModel

from database import get_db
from extensions import limiter
from middleware.auth import get_current_user
from services.verification_service import fetch_live_headlines, run_verification
from utils.responses import error_response, success_response
from utils.security import sanitize_text
from utils.serializers import serialize_doc

verification_router = APIRouter(prefix="/api/v1/verification", tags=["Verification"])


class VerificationCheckRequest(BaseModel):
    headline: str = ""
    claim: str = ""
    articleText: str = ""
    predictionId: Optional[str] = None


@verification_router.post("/check", summary="Run real-time evidence check")
@limiter.limit("20/minute")
def check_claim(
    request: Request,
    body: VerificationCheckRequest,
    current_user: dict = Depends(get_current_user),
):
    """Run real-time fact-check & RSS evidence retrieval for a claim or headline."""
    headline = sanitize_text(body.headline)
    claim = sanitize_text(body.claim)
    article_text = sanitize_text(body.articleText)
    prediction_id_raw = body.predictionId

    if not any([headline, claim, article_text]):
        return error_response("Provide a headline, claim statement, or article content.", 400)
    if len(f"{headline} {claim} {article_text}".strip()) < 10:
        return error_response("Verification query must be at least 10 characters long.", 400)

    pred_oid = None
    if prediction_id_raw:
        if not ObjectId.is_valid(prediction_id_raw):
            return error_response("Invalid predictionId.", 400)
        pred_oid = ObjectId(prediction_id_raw)

    result = run_verification(
        user_id=current_user["_id"],
        headline=headline,
        claim=claim,
        article_text=article_text,
        prediction_id=pred_oid,
    )

    if pred_oid:
        v_doc = get_db().verifications.find_one({"_id": ObjectId(result["id"])})
        pred = get_db().predictions.find_one({"_id": pred_oid, "userId": current_user["_id"]})
        updates = {
            "verificationStatus": result.get("status"),
            "verificationId": ObjectId(result["id"]),
            "enableVerification": True,
        }
        if pred:
            from services.assessment_service import build_assessment
            primary_stub = {
                "algorithm": pred.get("algorithm"),
                "predictedLabel": pred.get("predictedLabel"),
                "modelProbability": pred.get("modelProbability"),
                "decisionMargin": pred.get("decisionMargin"),
                "supportsProbability": pred.get("supportsProbability", pred.get("modelProbability") is not None),
            }
            updates["assessment"] = build_assessment(
                primary_result=primary_stub,
                comparison_results=pred.get("comparisonResults") or [],
                verification_doc=result,
                verification_status=result.get("status", "Insufficient Evidence"),
                enable_verification=True,
                include_comparison=bool(pred.get("comparisonResults")),
                selected_algorithm=pred.get("selectedAlgorithm", pred.get("algorithm", "best")),
            )
        get_db().predictions.update_one(
            {"_id": pred_oid, "userId": current_user["_id"]},
            {"$set": updates},
        )

    return success_response(result, "Verification completed.", 201)


@verification_router.get("/live-feed", summary="Fetch live RSS news headlines")
def get_live_feed(current_user: dict = Depends(get_current_user)):
    """Fetch current real-time news headlines from approved RSS feeds."""
    result = fetch_live_headlines(limit=6)
    return success_response(result, "Live RSS headlines retrieved.")


@verification_router.get("/{verification_id}", summary="Get verification record")
def get_verification(
    verification_id: str,
    current_user: dict = Depends(get_current_user),
):
    """Retrieve a saved verification record with ownership check."""
    if not ObjectId.is_valid(verification_id):
        return error_response("Invalid verification ID.", 400)

    verif = get_db().verifications.find_one({"_id": ObjectId(verification_id)})
    if not verif:
        return error_response("Verification record not found.", 404)

    if current_user.get("role") != "admin" and verif.get("userId") != current_user["_id"]:
        return error_response("Access denied.", 403)

    return success_response(serialize_doc(verif), "Verification record retrieved.")
