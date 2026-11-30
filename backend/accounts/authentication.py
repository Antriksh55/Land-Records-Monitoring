"""
Custom DRF authentication class backed by MongoDB JWT tokens.
Replaces Django's session/ORM authentication entirely.
"""

import logging
from rest_framework.authentication import BaseAuthentication
from rest_framework.exceptions import AuthenticationFailed

from accounts.services.token_service import TokenService
from accounts.services.user_service import UserService

logger = logging.getLogger(__name__)


class MongoUser:
    """
    Minimal user object that DRF expects.
    Wraps the raw MongoDB user document.
    """

    def __init__(self, user_doc: dict):
        self._doc = user_doc
        self.pk = user_doc.get("_id")
        self.id = self.pk
        self.is_authenticated = True
        self.is_active = user_doc.get("is_active", False)
        self.email = user_doc.get("email", "")
        self.role = user_doc.get("role", "citizen")

    def __str__(self):
        return self.email

    def has_role(self, *roles) -> bool:
        return self.role in roles


class MongoJWTAuthentication(BaseAuthentication):
    """
    Reads Bearer token from Authorization header, validates it,
    and returns (MongoUser, token_payload).
    """

    def authenticate(self, request):
        auth_header = request.headers.get("Authorization", "")
        if not auth_header.startswith("Bearer "):
            return None  # Not our scheme — let other authenticators try

        token = auth_header.split(" ", 1)[1].strip()
        if not token:
            return None

        payload = TokenService.verify_access_token(token)
        if payload is None:
            raise AuthenticationFailed("Token is invalid or expired.")

        user_id = payload.get("sub")
        user_doc = UserService.get_by_id(user_id)
        if not user_doc:
            raise AuthenticationFailed("User not found.")
        if not user_doc.get("is_active"):
            raise AuthenticationFailed("User account is disabled.")

        mongo_user = MongoUser(user_doc)
        # Attach raw doc to request for audit middleware
        request.mongo_user = user_doc

        return (mongo_user, payload)

    def authenticate_header(self, request):
        return "Bearer"
