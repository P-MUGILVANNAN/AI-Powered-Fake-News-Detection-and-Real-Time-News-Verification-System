"""FastAPI JWT authentication, RBAC dependencies, CSRF check, and security headers."""

import secrets
import uuid
from datetime import datetime, timezone
from typing import Optional

import jwt
from bson import ObjectId
from fastapi import Depends, HTTPException, Request, Response
from fastapi.security import HTTPAuthorizationCredentials, HTTPBearer

from config import Config
from database import get_db

bearer_scheme = HTTPBearer(auto_error=False)


def create_jwt_token(user_id: str, role: str, token_type: str = "access") -> tuple[str, str]:
    """Create a signed JWT (access or refresh) with unique jti and csrf claim."""
    now = datetime.now(timezone.utc)
    delta = (
        Config.JWT_ACCESS_TOKEN_EXPIRES
        if token_type == "access"
        else Config.JWT_REFRESH_TOKEN_EXPIRES
    )
    jti = str(uuid.uuid4())
    csrf_token = secrets.token_hex(16)
    payload = {
        "sub": user_id,
        "role": role,
        "type": token_type,
        "jti": jti,
        "csrf": csrf_token,
        "iat": int(now.timestamp()),
        "exp": int((now + delta).timestamp()),
    }
    encoded = jwt.encode(payload, Config.JWT_SECRET_KEY, algorithm="HS256")
    return encoded, csrf_token


def decode_jwt_token(token: str) -> dict:
    """Decode and validate JWT signature, expiration, and revocation list."""
    try:
        payload = jwt.decode(token, Config.JWT_SECRET_KEY, algorithms=["HS256"])
    except jwt.ExpiredSignatureError:
        raise HTTPException(
            status_code=401,
            detail="Session expired. Please refresh or log in again.",
        )
    except jwt.InvalidTokenError:
        raise HTTPException(status_code=401, detail="Invalid authentication token.")

    jti = payload.get("jti")
    if not jti or get_db().revoked_tokens.find_one({"tokenId": jti}) is not None:
        raise HTTPException(
            status_code=401,
            detail="Session has been revoked. Please log in again.",
        )
    return payload


def _extract_token_from_request(
    request: Request,
    credentials: Optional[HTTPAuthorizationCredentials],
    cookie_name: str,
    csrf_cookie_name: str,
    check_csrf: bool = True,
) -> tuple[str, dict]:
    """Extract JWT from Authorization Bearer header or HttpOnly cookie (with CSRF check)."""
    if credentials and credentials.credentials:
        token = credentials.credentials
        payload = decode_jwt_token(token)
        return token, payload

    cookie_token = request.cookies.get(cookie_name)
    if not cookie_token:
        raise HTTPException(status_code=401, detail="Authentication required.")

    payload = decode_jwt_token(cookie_token)

    if check_csrf and Config.JWT_COOKIE_CSRF_PROTECT and request.method in {
        "POST",
        "PUT",
        "PATCH",
        "DELETE",
    }:
        csrf_header = request.headers.get("X-CSRF-TOKEN")
        if not csrf_header or csrf_header != payload.get("csrf"):
            raise HTTPException(status_code=401, detail="CSRF token missing or invalid.")

    return cookie_token, payload


def get_current_user(
    request: Request,
    credentials: Optional[HTTPAuthorizationCredentials] = Depends(bearer_scheme),
) -> dict:
    """FastAPI dependency that validates access JWT and ensures user is active."""
    _, payload = _extract_token_from_request(
        request,
        credentials,
        cookie_name=Config.JWT_ACCESS_COOKIE_NAME,
        csrf_cookie_name=Config.JWT_ACCESS_CSRF_COOKIE_NAME,
        check_csrf=getattr(request.app.state, "csrf_protect", Config.JWT_COOKIE_CSRF_PROTECT),
    )
    if payload.get("type") != "access":
        raise HTTPException(status_code=401, detail="Invalid access token.")

    user_id = payload.get("sub")
    if not user_id or not ObjectId.is_valid(user_id):
        raise HTTPException(status_code=401, detail="Invalid user identity.")

    user = get_db().users.find_one({"_id": ObjectId(user_id)})
    if not user:
        raise HTTPException(status_code=401, detail="User account not found.")
    if not user.get("isActive", False):
        raise HTTPException(
            status_code=403,
            detail="Your account is deactivated. Please contact an administrator.",
        )

    request.state.jwt_claims = payload
    return user


def get_current_admin(user: dict = Depends(get_current_user)) -> dict:
    """FastAPI dependency enforcing administrator role."""
    if user.get("role") != "admin":
        raise HTTPException(status_code=403, detail="Administrator access required.")
    return user


def apply_security_headers(response: Response) -> Response:
    """Attach secure HTTP headers to every response."""
    response.headers.setdefault("X-Content-Type-Options", "nosniff")
    response.headers.setdefault("X-Frame-Options", "DENY")
    response.headers.setdefault("Referrer-Policy", "strict-origin-when-cross-origin")
    response.headers.setdefault("Permissions-Policy", "geolocation=(), microphone=(), camera=()")
    return response
