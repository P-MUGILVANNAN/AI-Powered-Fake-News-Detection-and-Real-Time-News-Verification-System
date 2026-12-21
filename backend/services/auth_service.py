"""Authentication, token management, and user profile service for FastAPI."""

from datetime import datetime, timedelta, timezone
import hashlib
import secrets
from typing import Tuple
from bson import ObjectId
from fastapi import Response
from werkzeug.security import check_password_hash, generate_password_hash

from config import Config
from database import get_db
from middleware.auth import create_jwt_token
from repositories.audit_repository import record_audit_log
from repositories.user_repository import (
    create_user,
    find_user_by_email,
    update_user_last_login,
)
from utils.serializers import serialize_doc, utc_now
from validators.common import validate_email, validate_password_strength


def register_user(full_name: str, email: str, password: str) -> Tuple[bool, dict | str, int]:
    """Register a standard 'user' account (never 'admin' via public endpoint)."""
    if not full_name or len(full_name.strip()) < 2 or len(full_name.strip()) > 100:
        return False, "Full name must be between 2 and 100 characters.", 400

    valid_email, normalized_email = validate_email(email)
    if not valid_email:
        return False, normalized_email, 400

    valid_pw, pw_msg = validate_password_strength(password)
    if not valid_pw:
        return False, pw_msg, 400

    if find_user_by_email(normalized_email):
        return False, "An account with this email already exists.", 409

    pw_hash = generate_password_hash(password, method="pbkdf2:sha256")
    user = create_user(full_name=full_name, email=normalized_email, password_hash=pw_hash, role="user")
    return True, serialize_doc(user), 201


def authenticate_user(email: str, password: str) -> Tuple[bool, dict | str, int]:
    """Verify credentials and active status, returning user doc on success."""
    valid_email, normalized_email = validate_email(email)
    if not valid_email or not password:
        return False, "Invalid email or password.", 401

    user = find_user_by_email(normalized_email)
    if not user or not check_password_hash(user.get("passwordHash", ""), password):
        return False, "Invalid email or password.", 401

    if not user.get("isActive", False):
        return False, "This account has been deactivated. Please contact an administrator.", 403

    update_user_last_login(user["_id"])

    if user.get("role") == "admin":
        record_audit_log(
            actor_id=str(user["_id"]),
            action="ADMIN_LOGIN",
            resource_type="user",
            resource_id=str(user["_id"]),
            outcome="success",
            metadata={"role": "admin"},
        )

    return True, user, 200


def set_auth_cookies(response: Response, access_token: str, access_csrf: str, refresh_token: str | None = None, refresh_csrf: str | None = None) -> None:
    """Set HttpOnly JWT cookies and readable CSRF cookies on FastAPI Response."""
    response.set_cookie(
        key=Config.JWT_ACCESS_COOKIE_NAME,
        value=access_token,
        httponly=True,
        secure=Config.JWT_COOKIE_SECURE,
        samesite="lax",
        max_age=int(Config.JWT_ACCESS_TOKEN_EXPIRES.total_seconds()),
        path="/",
    )
    response.set_cookie(
        key=Config.JWT_ACCESS_CSRF_COOKIE_NAME,
        value=access_csrf,
        httponly=False,
        secure=Config.JWT_COOKIE_SECURE,
        samesite="lax",
        max_age=int(Config.JWT_ACCESS_TOKEN_EXPIRES.total_seconds()),
        path="/",
    )
    if refresh_token and refresh_csrf:
        response.set_cookie(
            key=Config.JWT_REFRESH_COOKIE_NAME,
            value=refresh_token,
            httponly=True,
            secure=Config.JWT_COOKIE_SECURE,
            samesite="lax",
            max_age=int(Config.JWT_REFRESH_TOKEN_EXPIRES.total_seconds()),
            path="/",
        )
        response.set_cookie(
            key=Config.JWT_REFRESH_CSRF_COOKIE_NAME,
            value=refresh_csrf,
            httponly=False,
            secure=Config.JWT_COOKIE_SECURE,
            samesite="lax",
            max_age=int(Config.JWT_REFRESH_TOKEN_EXPIRES.total_seconds()),
            path="/",
        )


def issue_auth_tokens(response: Response, user: dict) -> dict:
    """Create access + refresh JWTs, set HttpOnly cookies, and return token metadata."""
    user_id = str(user["_id"])
    role = user.get("role", "user")
    access_token, access_csrf = create_jwt_token(user_id, role, token_type="access")
    refresh_token, refresh_csrf = create_jwt_token(user_id, role, token_type="refresh")
    set_auth_cookies(response, access_token, access_csrf, refresh_token, refresh_csrf)
    return {
        "user": serialize_doc(user),
        "accessToken": access_token,
        "refreshToken": refresh_token,
    }


def revoke_token_jti(jti: str, exp_timestamp: int | None) -> None:
    """Persist revoked token ID until its expiration."""
    if not jti:
        return
    expires_at = (
        datetime.fromtimestamp(exp_timestamp, tz=timezone.utc)
        if exp_timestamp
        else utc_now()
    )
    get_db().revoked_tokens.update_one(
        {"tokenId": jti},
        {"$setOnInsert": {"tokenId": jti, "expiresAt": expires_at, "createdAt": utc_now()}},
        upsert=True,
    )


def clear_auth_cookies(response: Response) -> None:
    """Remove JWT and CSRF cookies on logout."""
    for name in (
        Config.JWT_ACCESS_COOKIE_NAME,
        Config.JWT_REFRESH_COOKIE_NAME,
        Config.JWT_ACCESS_CSRF_COOKIE_NAME,
        Config.JWT_REFRESH_CSRF_COOKIE_NAME,
    ):
        response.delete_cookie(key=name, path="/")


def update_user_profile(user: dict, payload: dict) -> Tuple[bool, dict | str, int]:
    """Update allowed profile fields and preferences."""
    updates = {"updatedAt": utc_now()}

    if "fullName" in payload:
        name = (payload.get("fullName") or "").strip()
        if len(name) < 2 or len(name.strip()) > 100:
            return False, "Full name must be between 2 and 100 characters.", 400
        updates["fullName"] = name

    if "preferences" in payload and isinstance(payload["preferences"], dict):
        prefs = dict(user.get("preferences") or {})
        incoming = payload["preferences"]
        if "defaultModel" in incoming:
            allowed = {
                "best",
                "ensemble",
                "logistic_regression",
                "naive_bayes",
                "passive_aggressive",
            }
            if incoming["defaultModel"] not in allowed:
                return False, "Invalid default model selection.", 400
            prefs["defaultModel"] = incoming["defaultModel"]
        if "emailNotifications" in incoming:
            prefs["emailNotifications"] = bool(incoming["emailNotifications"])
        if "inAppNotifications" in incoming:
            prefs["inAppNotifications"] = bool(incoming["inAppNotifications"])
        if "interfaceLanguage" in incoming and incoming["interfaceLanguage"] in {"en", "ta"}:
            prefs["interfaceLanguage"] = incoming["interfaceLanguage"]
        if "defaultAnalysisMode" in incoming and incoming["defaultAnalysisMode"] in {"simple", "advanced"}:
            prefs["defaultAnalysisMode"] = incoming["defaultAnalysisMode"]
        updates["preferences"] = prefs

    db = get_db()
    db.users.update_one({"_id": ObjectId(user["_id"])}, {"$set": updates})
    updated = db.users.find_one({"_id": ObjectId(user["_id"])})
    return True, serialize_doc(updated), 200


def change_user_password(
    user: dict, current_password: str, new_password: str
) -> Tuple[bool, str, int]:
    """Validate current password and update to a new hashed password."""
    if not current_password or not check_password_hash(user.get("passwordHash", ""), current_password):
        return False, "Current password is incorrect.", 400

    valid_pw, pw_msg = validate_password_strength(new_password)
    if not valid_pw:
        return False, pw_msg, 400

    if current_password == new_password:
        return False, "New password must be different from your current password.", 400

    new_hash = generate_password_hash(new_password, method="pbkdf2:sha256")
    get_db().users.update_one(
        {"_id": ObjectId(user["_id"])},
        {"$set": {"passwordHash": new_hash, "updatedAt": utc_now()}},
    )
    return True, "Password updated successfully.", 200


def create_password_reset_token(email: str) -> Tuple[bool, dict | str, int]:
    """Generate a time-limited password reset token (15 min) stored hashed in MongoDB."""
    valid_email, normalized_email = validate_email(email)
    if not valid_email:
        return False, normalized_email, 400

    user = find_user_by_email(normalized_email)
    if not user or not user.get("isActive", False):
        # Return generic success to avoid email enumeration
        return True, {"resetToken": None}, 200

    raw_token = secrets.token_urlsafe(32)
    token_hash = hashlib.sha256(raw_token.encode("utf-8")).hexdigest()
    now = utc_now()
    get_db().password_resets.insert_one(
        {
            "userId": user["_id"],
            "tokenHash": token_hash,
            "used": False,
            "createdAt": now,
            "expiresAt": now + timedelta(minutes=15),
        }
    )
    # Only include raw_token in development/testing when no SMTP server is configured
    payload = {"resetToken": raw_token if Config.FLASK_ENV != "production" else None}
    return True, payload, 200


def reset_password_with_token(token: str, new_password: str) -> Tuple[bool, str, int]:
    """Verify reset token and update user's password."""
    if not token or len(token.strip()) < 16:
        return False, "Invalid or expired reset token.", 400

    valid_pw, pw_msg = validate_password_strength(new_password)
    if not valid_pw:
        return False, pw_msg, 400

    token_hash = hashlib.sha256(token.strip().encode("utf-8")).hexdigest()
    db = get_db()
    record = db.password_resets.find_one({"tokenHash": token_hash, "used": False})
    if not record:
        return False, "Invalid or expired reset token.", 400

    expires_at = record.get("expiresAt")
    if expires_at:
        if expires_at.tzinfo is None:
            expires_at = expires_at.replace(tzinfo=timezone.utc)
        if expires_at < utc_now():
            return False, "Reset token has expired. Please request a new one.", 400

    new_hash = generate_password_hash(new_password, method="pbkdf2:sha256")
    db.users.update_one(
        {"_id": record["userId"]},
        {"$set": {"passwordHash": new_hash, "updatedAt": utc_now()}},
    )
    db.password_resets.update_one({"_id": record["_id"]}, {"$set": {"used": True}})
    return True, "Password has been reset successfully. You can now sign in.", 200
