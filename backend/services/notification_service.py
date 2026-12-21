"""Database-backed notification service."""

from bson import ObjectId
from database import get_db
from utils.serializers import serialize_doc, utc_now


def create_notification(
    user_id: str | ObjectId,
    notif_type: str,
    title: str,
    message: str,
) -> dict:
    """Create a notification record for a user."""
    uid = ObjectId(user_id) if isinstance(user_id, str) else user_id
    doc = {
        "userId": uid,
        "type": notif_type,
        "title": title,
        "message": message,
        "isRead": False,
        "createdAt": utc_now(),
        "readAt": None,
    }
    res = get_db().notifications.insert_one(doc)
    doc["_id"] = res.inserted_id
    return serialize_doc(doc)


def get_user_notifications(user_id: ObjectId, page: int = 1, limit: int = 20) -> tuple[list, int]:
    """Return paginated notifications for a user."""
    db = get_db()
    query = {"userId": user_id}
    total = db.notifications.count_documents(query)
    cursor = (
        db.notifications.find(query)
        .sort("createdAt", -1)
        .skip((page - 1) * limit)
        .limit(limit)
    )
    return [serialize_doc(item) for item in cursor], total


def get_unread_count(user_id: ObjectId) -> int:
    """Return unread notification count."""
    return get_db().notifications.count_documents({"userId": user_id, "isRead": False})


def mark_notification_read(user_id: ObjectId, notification_id: str) -> bool:
    """Mark a single notification belonging to user as read."""
    if not ObjectId.is_valid(notification_id):
        return False
    res = get_db().notifications.update_one(
        {"_id": ObjectId(notification_id), "userId": user_id},
        {"$set": {"isRead": True, "readAt": utc_now()}},
    )
    return res.matched_count > 0


def mark_all_notifications_read(user_id: ObjectId) -> int:
    """Mark all unread notifications for user as read."""
    res = get_db().notifications.update_many(
        {"userId": user_id, "isRead": False},
        {"$set": {"isRead": True, "readAt": utc_now()}},
    )
    return res.modified_count
