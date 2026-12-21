"""User repository for MongoDB operations."""

from typing import Optional
from bson import ObjectId

from database import get_db
from utils.serializers import utc_now


def find_user_by_email(email: str) -> Optional[dict]:
    """Find user by normalized lowercase email."""
    return get_db().users.find_one({"email": email.strip().lower()})


def find_user_by_id(user_id: str) -> Optional[dict]:
    """Find user by ObjectId string."""
    if not ObjectId.is_valid(user_id):
        return None
    return get_db().users.find_one({"_id": ObjectId(user_id)})


def create_user(full_name: str, email: str, password_hash: str, role: str = "user") -> dict:
    """Insert a new user document and return it."""
    now = utc_now()
    doc = {
        "fullName": full_name.strip(),
        "email": email.strip().lower(),
        "passwordHash": password_hash,
        "role": role,
        "isActive": True,
        "preferences": {
            "defaultModel": "best",
            "emailNotifications": True,
            "inAppNotifications": True,
        },
        "createdAt": now,
        "updatedAt": now,
        "lastLoginAt": None,
    }
    res = get_db().users.insert_one(doc)
    doc["_id"] = res.inserted_id
    return doc


def update_user_last_login(user_id: ObjectId) -> None:
    """Record user's last login timestamp."""
    get_db().users.update_one(
        {"_id": user_id},
        {"$set": {"lastLoginAt": utc_now(), "updatedAt": utc_now()}},
    )


def count_active_admins() -> int:
    """Return number of currently active administrator accounts."""
    return get_db().users.count_documents({"role": "admin", "isActive": True})
