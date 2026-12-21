"""Authentication and profile routes for FastAPI."""

from typing import Optional
from bson import ObjectId
from fastapi import APIRouter, Depends, HTTPException, Request, Response
from fastapi.responses import JSONResponse
from fastapi.security import HTTPAuthorizationCredentials
from pydantic import BaseModel

from config import Config
from database import get_db
from extensions import limiter
from middleware.auth import (
    bearer_scheme,
    create_jwt_token,
    decode_jwt_token,
    get_current_user,
)
from services.auth_service import (
    authenticate_user,
    change_user_password,
    clear_auth_cookies,
    create_password_reset_token,
    issue_auth_tokens,
    register_user,
    reset_password_with_token,
    revoke_token_jti,
    set_auth_cookies,
    update_user_profile,
)
from utils.responses import error_response, success_response
from utils.serializers import serialize_doc

auth_router = APIRouter(prefix="/api/v1/auth", tags=["Auth"])


class RegisterRequest(BaseModel):
    fullName: str
    email: str
    password: str


class LoginRequest(BaseModel):
    email: str
    password: str


class ProfileUpdateRequest(BaseModel):
    fullName: Optional[str] = None
    preferences: Optional[dict] = None


class ChangePasswordRequest(BaseModel):
    currentPassword: str
    newPassword: str


class ForgotPasswordRequest(BaseModel):
    email: str


class ResetPasswordRequest(BaseModel):
    token: str
    newPassword: str


@auth_router.post("/register", summary="Register user account")
@limiter.limit("10/minute")
def register(request: Request, body: RegisterRequest):
    """Register a new standard user account."""
    ok, result, status = register_user(
        full_name=body.fullName,
        email=body.email,
        password=body.password,
    )
    if not ok:
        return error_response(result, status)
    return success_response(result, "Account created successfully.", 201)


@auth_router.post("/login", summary="Login and issue JWT")
@limiter.limit("15/minute")
def login(request: Request, body: LoginRequest):
    """Authenticate user and issue HttpOnly JWT cookies + user summary."""
    ok, result, status = authenticate_user(email=body.email, password=body.password)
    if not ok:
        return error_response(result, status)

    resp = JSONResponse(
        content={"success": True, "message": "Login successful.", "data": None},
        status_code=200,
    )
    payload = issue_auth_tokens(resp, result)
    resp = JSONResponse(
        content={"success": True, "message": "Login successful.", "data": payload},
        status_code=200,
    )
    # Re-apply cookies onto final JSONResponse
    issue_auth_tokens(resp, result)
    return resp


@auth_router.post("/refresh", summary="Refresh JWT access token")
def refresh(
    request: Request,
    credentials: Optional[HTTPAuthorizationCredentials] = Depends(bearer_scheme),
):
    """Refresh access token using valid refresh token (cookie or Bearer)."""
    token = None
    if credentials and credentials.credentials:
        token = credentials.credentials
    else:
        token = request.cookies.get(Config.JWT_REFRESH_COOKIE_NAME)

    if not token:
        raise HTTPException(status_code=401, detail="Refresh token required.")

    claims = decode_jwt_token(token)
    if claims.get("type") != "refresh":
        raise HTTPException(status_code=401, detail="Invalid refresh token.")

    user_id = claims.get("sub")
    if not user_id or not ObjectId.is_valid(user_id):
        raise HTTPException(status_code=401, detail="Invalid refresh token.")

    user = get_db().users.find_one({"_id": ObjectId(user_id)})
    if not user or not user.get("isActive", False):
        return error_response("Account unavailable or deactivated.", 403)

    access_token, access_csrf = create_jwt_token(
        user_id, user.get("role", "user"), token_type="access"
    )
    resp = JSONResponse(
        content={
            "success": True,
            "message": "Token refreshed.",
            "data": {"accessToken": access_token, "user": serialize_doc(user)},
        },
        status_code=200,
    )
    set_auth_cookies(resp, access_token, access_csrf)
    return resp


@auth_router.post("/logout", summary="Logout and revoke token")
def logout(
    request: Request,
    credentials: Optional[HTTPAuthorizationCredentials] = Depends(bearer_scheme),
):
    """Revoke current access token (if present) and clear JWT cookies."""
    token = (
        credentials.credentials
        if (credentials and credentials.credentials)
        else request.cookies.get(Config.JWT_ACCESS_COOKIE_NAME)
    )
    if token:
        try:
            claims = decode_jwt_token(token)
            revoke_token_jti(claims.get("jti"), claims.get("exp"))
        except HTTPException:
            pass

    resp = JSONResponse(
        content={"success": True, "message": "Logged out successfully.", "data": None},
        status_code=200,
    )
    clear_auth_cookies(resp)
    return resp


@auth_router.get("/me", summary="Get current user profile")
def me(current_user: dict = Depends(get_current_user)):
    """Return currently authenticated user profile."""
    return success_response(serialize_doc(current_user), "Profile retrieved.")


@auth_router.patch("/profile", summary="Update user profile and preferences")
def update_profile(
    body: ProfileUpdateRequest,
    current_user: dict = Depends(get_current_user),
):
    """Update current user's profile and preferences."""
    ok, result, status = update_user_profile(
        current_user, body.model_dump(exclude_unset=True)
    )
    if not ok:
        return error_response(result, status)
    return success_response(result, "Profile updated successfully.")


@auth_router.post("/change-password", summary="Change user password")
def change_password(
    body: ChangePasswordRequest,
    current_user: dict = Depends(get_current_user),
):
    """Change current user's password."""
    ok, msg, status = change_user_password(
        user=current_user,
        current_password=body.currentPassword,
        new_password=body.newPassword,
    )
    if not ok:
        return error_response(msg, status)
    return success_response(None, msg)


@auth_router.post("/forgot-password", summary="Request password reset token")
@limiter.limit("5/minute")
def forgot_password(request: Request, body: ForgotPasswordRequest):
    """Request a password reset token for an active user email."""
    ok, data, status = create_password_reset_token(body.email)
    if not ok:
        return error_response(data, status)
    return success_response(
        data,
        "If an active account exists for that email, reset instructions have been generated.",
    )


@auth_router.post("/reset-password", summary="Reset password using token")
@limiter.limit("10/minute")
def reset_password(request: Request, body: ResetPasswordRequest):
    """Reset user password using a valid reset token."""
    ok, msg, status = reset_password_with_token(body.token, body.newPassword)
    if not ok:
        return error_response(msg, status)
    return success_response(None, msg)
