"""Real-time database aggregation service for User and Admin dashboards."""

from datetime import timedelta
from bson import ObjectId

from database import get_db
from ml.model_registry import ModelRegistryManager
from utils.serializers import serialize_doc, utc_now


def _count_by_field(collection, match_filter: dict, field: str) -> list[dict]:
    pipeline = [
        {"$match": match_filter},
        {"$group": {"_id": f"${field}", "count": {"$sum": 1}}},
        {"$sort": {"count": -1}},
    ]
    return [
        {"name": doc["_id"] or "Unknown", "count": doc["count"]}
        for doc in collection.aggregate(pipeline)
    ]


def _daily_trend(collection, match_filter: dict, date_field: str, days: int = 14) -> list[dict]:
    since = utc_now() - timedelta(days=days)
    pipeline = [
        {"$match": {**match_filter, date_field: {"$gte": since}}},
        {
            "$group": {
                "_id": {"$dateToString": {"format": "%Y-%m-%d", "date": f"${date_field}"}},
                "count": {"$sum": 1},
            }
        },
        {"$sort": {"_id": 1}},
    ]
    return [{"date": doc["_id"], "count": doc["count"]} for doc in collection.aggregate(pipeline)]


def _monthly_trend(collection, match_filter: dict, date_field: str) -> list[dict]:
    since = utc_now() - timedelta(days=180)
    pipeline = [
        {"$match": {**match_filter, date_field: {"$gte": since}}},
        {
            "$group": {
                "_id": {"$dateToString": {"format": "%Y-%m", "date": f"${date_field}"}},
                "count": {"$sum": 1},
            }
        },
        {"$sort": {"_id": 1}},
    ]
    return [{"month": doc["_id"], "count": doc["count"]} for doc in collection.aggregate(pipeline)]


def get_user_dashboard_data(user_id: ObjectId, registry: ModelRegistryManager) -> dict:
    """Compute genuine personal dashboard metrics from MongoDB."""
    db = get_db()
    user_filter = {"userId": user_id}

    total_analyses = db.predictions.count_documents(user_filter)
    likely_real = db.predictions.count_documents({**user_filter, "predictedLabel": "Likely Real"})
    potentially_fake = db.predictions.count_documents(
        {**user_filter, "predictedLabel": "Potentially Fake"}
    )
    uncertain = db.predictions.count_documents({**user_filter, "predictedLabel": "Uncertain"})
    verification_requests = db.verifications.count_documents(user_filter)
    saved_analyses = db.bookmarks.count_documents(user_filter)

    recent_predictions = [
        serialize_doc(doc)
        for doc in db.predictions.find(user_filter).sort("createdAt", -1).limit(5)
    ]
    recent_notifications = [
        serialize_doc(doc)
        for doc in db.notifications.find(user_filter).sort("createdAt", -1).limit(5)
    ]

    last_analysis_date = recent_predictions[0]["createdAt"] if recent_predictions else None

    return {
        "summary": {
            "totalAnalyses": total_analyses,
            "likelyReal": likely_real,
            "potentiallyFake": potentially_fake,
            "uncertain": uncertain,
            "verificationRequests": verification_requests,
            "savedAnalyses": saved_analyses,
        },
        "charts": {
            "predictionDistribution": _count_by_field(db.predictions, user_filter, "predictedLabel"),
            "verificationDistribution": _count_by_field(
                db.predictions, user_filter, "verificationStatus"
            ),
            "dailyActivity": _daily_trend(db.predictions, user_filter, "createdAt", days=14),
            "monthlyTrend": _monthly_trend(db.predictions, user_filter, "createdAt"),
        },
        "recentActivity": recent_predictions,
        "recentNotifications": recent_notifications,
        "modelInfo": registry.get_active_info(),
        "lastAnalysisDate": last_analysis_date,
    }


def get_admin_dashboard_data(registry: ModelRegistryManager) -> dict:
    """Compute genuine platform-wide Admin dashboard analytics from MongoDB."""
    db = get_db()
    today_start = utc_now().replace(hour=0, minute=0, second=0, microsecond=0)

    total_users = db.users.count_documents({})
    active_users = db.users.count_documents({"isActive": True})
    total_analyses = db.predictions.count_documents({})
    todays_analyses = db.predictions.count_documents({"createdAt": {"$gte": today_start}})
    likely_real = db.predictions.count_documents({"predictedLabel": "Likely Real"})
    potentially_fake = db.predictions.count_documents({"predictedLabel": "Potentially Fake"})
    uncertain = db.predictions.count_documents({"predictedLabel": "Uncertain"})
    verification_requests = db.verifications.count_documents({})
    open_feedback = db.feedback.count_documents({"status": {"$in": ["Open", "Under Review"]}})
    available_models = len(registry.list_versions())

    recent_audit = [
        serialize_doc(doc)
        for doc in db.audit_logs.find({}).sort("createdAt", -1).limit(5)
    ]

    return {
        "summary": {
            "totalUsers": total_users,
            "activeUsers": active_users,
            "totalAnalyses": total_analyses,
            "todaysAnalyses": todays_analyses,
            "likelyReal": likely_real,
            "potentiallyFake": potentially_fake,
            "uncertain": uncertain,
            "verificationRequests": verification_requests,
            "openFeedback": open_feedback,
            "availableModelVersions": available_models,
        },
        "charts": {
            "userRegistrationTrend": _daily_trend(db.users, {}, "createdAt", days=30),
            "dailyAnalysisTrend": _daily_trend(db.predictions, {}, "createdAt", days=14),
            "monthlyAnalysisTrend": _monthly_trend(db.predictions, {}, "createdAt"),
            "predictionDistribution": _count_by_field(db.predictions, {}, "predictedLabel"),
            "algorithmUsage": _count_by_field(db.predictions, {}, "algorithm"),
            "verificationDistribution": _count_by_field(db.predictions, {}, "verificationStatus"),
            "feedbackStatusDistribution": _count_by_field(db.feedback, {}, "status"),
        },
        "recentActivities": recent_audit,
        "modelInfo": registry.get_active_info(),
    }
