"""
User management service — all reads/writes go through PyMongo.
No Django ORM. No Djongo.
"""

import logging
from datetime import datetime, timezone
from typing import Optional

import bcrypt
from bson import ObjectId

from core.db.connection import get_db
from core.utils.serializers import mongo_doc_to_dict

logger = logging.getLogger(__name__)

USERS = "users"
PROFILES = "user_profiles"


class UserService:
    # ── Create ────────────────────────────────────────────────────────────

    @staticmethod
    def create_user(
        email: str,
        username: str,
        password: str,
        role: str = "citizen",
        full_name: str = "",
        phone: str = "",
    ) -> dict:
        db = get_db()

        if db[USERS].find_one({"email": email}):
            raise ValueError(f"Email already registered: {email}")
        if db[USERS].find_one({"username": username}):
            raise ValueError(f"Username taken: {username}")

        hashed = bcrypt.hashpw(password.encode(), bcrypt.gensalt()).decode()
        now = datetime.now(timezone.utc)

        user_doc = {
            "email": email.lower().strip(),
            "username": username.strip(),
            "password_hash": hashed,
            "role": role,
            "is_active": True,
            "created_at": now,
            "updated_at": now,
        }
        result = db[USERS].insert_one(user_doc)
        user_id = result.inserted_id

        profile_doc = {
            "user_id": user_id,
            "full_name": full_name,
            "phone": phone,
            "address": "",
            "avatar_url": "",
            "created_at": now,
            "updated_at": now,
        }
        db[PROFILES].insert_one(profile_doc)

        return mongo_doc_to_dict(db[USERS].find_one({"_id": user_id}))

    # ── Read ──────────────────────────────────────────────────────────────

    @staticmethod
    def get_by_id(user_id: str) -> Optional[dict]:
        db = get_db()
        doc = db[USERS].find_one({"_id": ObjectId(user_id)})
        return mongo_doc_to_dict(doc) if doc else None

    @staticmethod
    def get_by_email(email: str) -> Optional[dict]:
        db = get_db()
        doc = db[USERS].find_one({"email": email.lower().strip()})
        return mongo_doc_to_dict(doc) if doc else None

    @staticmethod
    def get_by_username(username: str) -> Optional[dict]:
        db = get_db()
        doc = db[USERS].find_one({"username": username})
        return mongo_doc_to_dict(doc) if doc else None

    @staticmethod
    def list_users(role: Optional[str] = None, page: int = 1, page_size: int = 20) -> dict:
        db = get_db()
        query = {}
        if role:
            query["role"] = role

        total = db[USERS].count_documents(query)
        skip = (page - 1) * page_size
        docs = list(
            db[USERS]
            .find(query, {"password_hash": 0})
            .skip(skip)
            .limit(page_size)
            .sort("created_at", -1)
        )
        return {
            "results": [mongo_doc_to_dict(d) for d in docs],
            "total": total,
            "page": page,
            "page_size": page_size,
        }

    # ── Update ────────────────────────────────────────────────────────────

    @staticmethod
    def update_profile(user_id: str, data: dict) -> dict:
        db = get_db()
        # Fields a user can self-update
        citizen_allowed = {"full_name", "phone", "address", "avatar_url"}
        # Additional fields only admins set (via admin API, not this endpoint)
        officer_allowed = {
            "designation", "department", "employee_id",
            "assigned_districts", "assigned_blocks", "assigned_villages",
        }
        updates = {k: v for k, v in data.items() if k in citizen_allowed}
        updates["updated_at"] = datetime.now(timezone.utc)
        db[PROFILES].update_one({"user_id": ObjectId(user_id)}, {"$set": updates}, upsert=True)
        doc = db[PROFILES].find_one({"user_id": ObjectId(user_id)})
        return mongo_doc_to_dict(doc)

    @staticmethod
    def update_officer_profile(user_id: str, data: dict, updated_by_role: str) -> dict:
        """
        Admin-only: update officer jurisdiction and designation fields.
        """
        if updated_by_role != "admin":
            raise PermissionError("Only admins can update officer jurisdiction fields.")
        db = get_db()
        allowed = {
            "designation", "department", "employee_id",
            "assigned_districts", "assigned_blocks", "assigned_villages",
            "full_name", "phone",
        }
        updates = {k: v for k, v in data.items() if k in allowed}
        updates["updated_at"] = datetime.now(timezone.utc)
        db[PROFILES].update_one({"user_id": ObjectId(user_id)}, {"$set": updates}, upsert=True)
        doc = db[PROFILES].find_one({"user_id": ObjectId(user_id)})
        return mongo_doc_to_dict(doc)

    @staticmethod
    def change_password(user_id: str, old_password: str, new_password: str) -> bool:
        db = get_db()
        user = db[USERS].find_one({"_id": ObjectId(user_id)})
        if not user:
            raise ValueError("User not found")
        if not bcrypt.checkpw(old_password.encode(), user["password_hash"].encode()):
            raise ValueError("Current password is incorrect")
        new_hash = bcrypt.hashpw(new_password.encode(), bcrypt.gensalt()).decode()
        db[USERS].update_one(
            {"_id": ObjectId(user_id)},
            {"$set": {"password_hash": new_hash, "updated_at": datetime.now(timezone.utc)}},
        )
        return True

    @staticmethod
    def set_active(user_id: str, is_active: bool) -> None:
        db = get_db()
        db[USERS].update_one(
            {"_id": ObjectId(user_id)},
            {"$set": {"is_active": is_active, "updated_at": datetime.now(timezone.utc)}},
        )

    # ── Auth ──────────────────────────────────────────────────────────────

    @staticmethod
    def verify_password(email: str, password: str) -> Optional[dict]:
        """Return the user doc if credentials are valid, else None."""
        db = get_db()
        user = db[USERS].find_one({"email": email.lower().strip(), "is_active": True})
        if not user:
            return None
        if bcrypt.checkpw(password.encode(), user["password_hash"].encode()):
            return mongo_doc_to_dict(user)
        return None
