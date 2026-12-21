"""Prediction repository for storing and querying news analyses."""

from typing import Optional
from bson import ObjectId

from database import get_db


def find_prediction_by_id(prediction_id: str) -> Optional[dict]:
    """Retrieve a single prediction record by ID."""
    if not ObjectId.is_valid(prediction_id):
        return None
    return get_db().predictions.find_one({"_id": ObjectId(prediction_id)})


def delete_prediction_by_id(prediction_id: ObjectId) -> bool:
    """Delete prediction and associated bookmarks."""
    db = get_db()
    res = db.predictions.delete_one({"_id": prediction_id})
    if res.deleted_count > 0:
        db.bookmarks.delete_many({"predictionId": prediction_id})
        return True
    return False
