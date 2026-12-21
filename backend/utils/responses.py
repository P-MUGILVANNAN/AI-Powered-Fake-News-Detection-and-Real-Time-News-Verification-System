"""Standardized JSON API response helpers for FastAPI."""

from typing import Any, Optional
from fastapi.responses import JSONResponse


def success_response(
    data: Any = None,
    message: str = "Success",
    status_code: int = 200,
    pagination: Optional[dict] = None,
) -> JSONResponse:
    """Return a consistent success JSON payload."""
    payload = {
        "success": True,
        "message": message,
        "data": data,
    }
    if pagination is not None:
        payload["pagination"] = pagination
    return JSONResponse(content=payload, status_code=status_code)


def error_response(
    message: str = "An error occurred",
    status_code: int = 400,
    errors: Any = None,
) -> JSONResponse:
    """Return a consistent error JSON payload."""
    payload = {
        "success": False,
        "message": message,
        "data": None,
    }
    if errors is not None:
        payload["errors"] = errors
    return JSONResponse(content=payload, status_code=status_code)


def build_pagination(page: int, limit: int, total: int) -> dict:
    """Build standard pagination metadata."""
    total_pages = max(1, (total + limit - 1) // limit) if limit > 0 else 1
    return {
        "page": page,
        "limit": limit,
        "total": total,
        "totalPages": total_pages,
        "hasNext": page < total_pages,
        "hasPrev": page > 1,
    }
