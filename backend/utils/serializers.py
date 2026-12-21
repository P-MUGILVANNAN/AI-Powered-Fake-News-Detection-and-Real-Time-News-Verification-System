"""Consistent MongoDB ObjectId and UTC datetime serialization."""

from datetime import datetime, timezone
from typing import Any
from bson import ObjectId


def utc_now() -> datetime:
    """Return current timezone-aware UTC datetime."""
    return datetime.now(timezone.utc)


def serialize_doc(doc: Any) -> Any:
    """Recursively convert ObjectId and datetime values for JSON responses."""
    if doc is None:
        return None
    if isinstance(doc, list):
        return [serialize_doc(item) for item in doc]
    if isinstance(doc, dict):
        result = {}
        for key, value in doc.items():
            if key == "_id":
                result["id"] = str(value)
            elif key == "passwordHash":
                continue
            else:
                result[key] = serialize_doc(value)
        return result
    if isinstance(doc, ObjectId):
        return str(doc)
    if isinstance(doc, datetime):
        if doc.tzinfo is None:
            doc = doc.replace(tzinfo=timezone.utc)
        return doc.isoformat()
    return doc


def parse_object_id(raw_id: str) -> ObjectId:
    """Parse string to ObjectId or raise ValueError."""
    if not raw_id or not ObjectId.is_valid(raw_id):
        raise ValueError("Invalid resource identifier.")
    return ObjectId(raw_id)
