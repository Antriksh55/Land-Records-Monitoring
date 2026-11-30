"""
JWT token service — issues and validates access + refresh tokens.
Tokens are signed with HS256 using JWT_SECRET_KEY from settings.
No Django ORM token table; refresh tokens are stored in MongoDB.
"""

import logging
from datetime import datetime, timezone, timedelta
from typing import Optional

import jwt
from bson import ObjectId

from core.db.connection import get_db

logger = logging.getLogger(__name__)

REFRESH_TOKENS = "refresh_tokens"


def _settings():
    from django.conf import settings
    return settings


class TokenService:

    @staticmethod
    def issue_tokens(user: dict) -> dict:
        """Issue an access token and a refresh token for the given user dict."""
        s = _settings()
        now = datetime.now(timezone.utc)

        access_payload = {
            "sub": user["_id"] if isinstance(user["_id"], str) else str(user["_id"]),
            "email": user["email"],
            "role": user["role"],
            "type": "access",
            "iat": now,
            "exp": now + timedelta(minutes=s.JWT_ACCESS_TOKEN_LIFETIME_MINUTES),
        }

        refresh_payload = {
            "sub": user["_id"] if isinstance(user["_id"], str) else str(user["_id"]),
            "type": "refresh",
            "iat": now,
            "exp": now + timedelta(days=s.JWT_REFRESH_TOKEN_LIFETIME_DAYS),
        }

        access_token = jwt.encode(access_payload, s.JWT_SECRET_KEY, algorithm=s.JWT_ALGORITHM)
        refresh_token = jwt.encode(refresh_payload, s.JWT_SECRET_KEY, algorithm=s.JWT_ALGORITHM)

        # Persist refresh token so it can be revoked
        db = get_db()
        db[REFRESH_TOKENS].insert_one(
            {
                "user_id": ObjectId(str(user["_id"])),
                "token": refresh_token,
                "issued_at": now,
                "expires_at": now + timedelta(days=s.JWT_REFRESH_TOKEN_LIFETIME_DAYS),
                "revoked": False,
            }
        )

        return {
            "access_token": access_token,
            "refresh_token": refresh_token,
            "token_type": "Bearer",
            "expires_in": s.JWT_ACCESS_TOKEN_LIFETIME_MINUTES * 60,
        }

    @staticmethod
    def verify_access_token(token: str) -> Optional[dict]:
        """Decode and verify an access token. Returns the payload or None."""
        s = _settings()
        try:
            payload = jwt.decode(token, s.JWT_SECRET_KEY, algorithms=[s.JWT_ALGORITHM])
            if payload.get("type") != "access":
                return None
            return payload
        except jwt.ExpiredSignatureError:
            logger.debug("Access token expired")
            return None
        except jwt.InvalidTokenError as exc:
            logger.debug("Invalid access token: %s", exc)
            return None

    @staticmethod
    def rotate_refresh_token(refresh_token: str) -> Optional[dict]:
        """
        Validate the refresh token, revoke it, and issue a new token pair.
        Returns new tokens or None if the token is invalid/revoked.
        """
        s = _settings()
        try:
            payload = jwt.decode(refresh_token, s.JWT_SECRET_KEY, algorithms=[s.JWT_ALGORITHM])
            if payload.get("type") != "refresh":
                return None
        except jwt.InvalidTokenError:
            return None

        db = get_db()
        record = db[REFRESH_TOKENS].find_one({"token": refresh_token, "revoked": False})
        if not record:
            return None

        # Revoke the old token
        db[REFRESH_TOKENS].update_one({"_id": record["_id"]}, {"$set": {"revoked": True}})

        # Fetch user and issue new pair
        from accounts.services.user_service import UserService
        user = UserService.get_by_id(payload["sub"])
        if not user or not user.get("is_active"):
            return None

        return TokenService.issue_tokens(user)

    @staticmethod
    def revoke_refresh_token(refresh_token: str) -> None:
        db = get_db()
        db[REFRESH_TOKENS].update_one({"token": refresh_token}, {"$set": {"revoked": True}})
