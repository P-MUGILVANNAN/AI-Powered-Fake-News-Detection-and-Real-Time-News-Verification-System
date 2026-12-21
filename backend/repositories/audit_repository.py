"""Audit log repository for recording administrative and security events."""

from typing import Any, Optional
from bson import ObjectId

from database import get_db
from utils.serializers import utc_now


def record_audit_log(
    actor_id: Optional[str],
    action: str,
    resource_type: str,
    resource_id: Optional[str] = None,
    outcome: str = "success",
    metadata: Optional[dict[str, Any]] = None,
) -> None:
    """Insert a structured audit log entry without storing secrets or article text."""
    db = get_db()
    doc = {
        "actorId": ObjectId(actor_id) if actor_id and ObjectId.is_valid(actor_id) else actor_id,
        "action": action,
        "resourceType": resource_type,
        "resourceId": str(resource_id) if resource_id is not None else None,
        "outcome": outcome,
        "metadata": metadata or {},
        "createdAt": utc_now(),
    }
    db.audit_logs.insert_one(doc)
