"""
Helpers for serialising MongoDB documents to JSON-safe dicts.

MongoDB returns ObjectId and datetime objects that are not natively
JSON-serialisable. These utilities convert them consistently.
"""

from bson import ObjectId
from datetime import datetime, timezone


def mongo_doc_to_dict(doc: dict) -> dict:
    """
    Recursively convert a MongoDB document to a JSON-serialisable dict.
    - ObjectId  → str
    - datetime  → ISO-8601 string
    """
    if doc is None:
        return {}
    return _convert(doc)


def _convert(value):
    if isinstance(value, dict):
        return {k: _convert(v) for k, v in value.items()}
    if isinstance(value, list):
        return [_convert(item) for item in value]
    if isinstance(value, ObjectId):
        return str(value)
    if isinstance(value, datetime):
        if value.tzinfo is None:
            value = value.replace(tzinfo=timezone.utc)
        return value.isoformat()
    return value


def str_to_object_id(id_str: str) -> ObjectId:
    """Convert a string to ObjectId, raising ValueError on bad format."""
    try:
        return ObjectId(id_str)
    except Exception:
        raise ValueError(f"Invalid ObjectId string: {id_str!r}")
