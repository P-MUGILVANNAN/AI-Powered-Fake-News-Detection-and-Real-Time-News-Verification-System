"""MongoDB connection and collection accessors with graceful error handling."""

import logging
from typing import Optional
from pymongo import MongoClient, ASCENDING, DESCENDING
from pymongo.database import Database
from pymongo.errors import PyMongoError

logger = logging.getLogger(__name__)

_client: Optional[MongoClient] = None
_db: Optional[Database] = None


def init_db(mongo_uri: str, db_name: str, client_override: Optional[MongoClient] = None) -> Database:
    """Initialize MongoDB client and database reference."""
    global _client, _db
    if client_override is not None:
        _client = client_override
        _db = _client[db_name]
        return _db

    _client = MongoClient(mongo_uri, serverSelectionTimeoutMS=4000, connectTimeoutMS=4000)
    _db = _client[db_name]
    return _db


def get_db() -> Database:
    """Return active database instance or raise RuntimeError if uninitialized."""
    if _db is None:
        raise RuntimeError("Database is not initialized. Call init_db() first.")
    return _db


def check_db_health() -> dict:
    """Ping MongoDB and return status dictionary without leaking credentials."""
    if _client is None or _db is None:
        return {"connected": False, "status": "uninitialized"}
    try:
        _client.admin.command("ping")
        return {"connected": True, "status": "ok"}
    except PyMongoError as exc:
        logger.warning("MongoDB health check failed: %s", exc.__class__.__name__)
        return {"connected": False, "status": "unavailable"}


def ensure_indexes(db: Optional[Database] = None) -> None:
    """Create all required MongoDB indexes idempotently."""
    target_db = db if db is not None else get_db()

    # users
    target_db.users.create_index([("email", ASCENDING)], unique=True, name="uniq_email")
    target_db.users.create_index([("role", ASCENDING), ("isActive", ASCENDING)], name="role_active")

    # predictions
    target_db.predictions.create_index(
        [("userId", ASCENDING), ("createdAt", DESCENDING)], name="user_created"
    )
    target_db.predictions.create_index([("predictedLabel", ASCENDING)], name="predicted_label")
    target_db.predictions.create_index([("verificationStatus", ASCENDING)], name="verif_status")
    target_db.predictions.create_index([("createdAt", DESCENDING)], name="created_desc")

    # verifications
    target_db.verifications.create_index(
        [("userId", ASCENDING), ("checkedAt", DESCENDING)], name="verif_user_checked"
    )
    target_db.verifications.create_index([("predictionId", ASCENDING)], name="verif_pred_id")

    # bookmarks
    target_db.bookmarks.create_index(
        [("userId", ASCENDING), ("predictionId", ASCENDING)],
        unique=True,
        name="uniq_user_prediction_bookmark",
    )

    # model_registry
    target_db.model_registry.create_index(
        [("version", ASCENDING), ("algorithm", ASCENDING)],
        unique=True,
        name="uniq_model_version_algo",
    )
    target_db.model_registry.create_index([("isActive", ASCENDING)], name="model_active")

    # dataset_metadata
    target_db.dataset_metadata.create_index([("version", ASCENDING)], unique=True, name="uniq_dataset_ver")

    # verification_sources
    target_db.verification_sources.create_index([("name", ASCENDING)], unique=True, name="uniq_source_name")
    target_db.verification_sources.create_index([("isActive", ASCENDING)], name="source_active")

    # feedback
    target_db.feedback.create_index([("userId", ASCENDING), ("createdAt", DESCENDING)], name="fb_user")
    target_db.feedback.create_index([("status", ASCENDING), ("createdAt", DESCENDING)], name="fb_status")

    # notifications
    target_db.notifications.create_index(
        [("userId", ASCENDING), ("isRead", ASCENDING), ("createdAt", DESCENDING)],
        name="notif_user_read",
    )

    # audit_logs
    target_db.audit_logs.create_index([("createdAt", DESCENDING)], name="audit_created_desc")
    target_db.audit_logs.create_index([("action", ASCENDING)], name="audit_action")

    # system_settings
    target_db.system_settings.create_index([("key", ASCENDING)], unique=True, name="uniq_setting_key")

    # revoked_tokens (TTL index expires automatically)
    target_db.revoked_tokens.create_index([("tokenId", ASCENDING)], unique=True, name="uniq_jti")
    target_db.revoked_tokens.create_index(
        [("expiresAt", ASCENDING)], expireAfterSeconds=0, name="ttl_revoked_tokens"
    )

    # password_resets (TTL index expires automatically)
    target_db.password_resets.create_index([("tokenHash", ASCENDING)], unique=True, name="uniq_reset_token")
    target_db.password_resets.create_index(
        [("expiresAt", ASCENDING)], expireAfterSeconds=0, name="ttl_password_resets"
    )
