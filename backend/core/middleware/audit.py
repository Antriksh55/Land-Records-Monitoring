"""
Audit middleware: writes an audit_log entry for every mutating API request.
"""

import json
import logging
from datetime import datetime, timezone

logger = logging.getLogger(__name__)

MUTATING_METHODS = {"POST", "PUT", "PATCH", "DELETE"}


class AuditMiddleware:
    def __init__(self, get_response):
        self.get_response = get_response

    def __call__(self, request):
        response = self.get_response(request)

        if request.method in MUTATING_METHODS and request.path.startswith("/api/"):
            self._log(request, response)

        return response

    def _log(self, request, response):
        try:
            from core.db.connection import get_db

            user_id = None
            if hasattr(request, "mongo_user") and request.mongo_user:
                user_id = str(request.mongo_user.get("_id", ""))

            try:
                body = json.loads(request.body)
            except Exception:
                body = {}

            # Remove sensitive keys
            for key in ("password", "password_hash", "token"):
                body.pop(key, None)

            db = get_db()
            db.audit_logs.insert_one(
                {
                    "user_id": user_id,
                    "action": request.method,
                    "path": request.path,
                    "resource_type": _infer_resource(request.path),
                    "resource_id": None,
                    "request_body_summary": body,
                    "status_code": response.status_code,
                    "ip_address": _get_ip(request),
                    "timestamp": datetime.now(timezone.utc),
                }
            )
        except Exception as exc:
            logger.warning("Audit log write failed: %s", exc)


def _infer_resource(path: str) -> str:
    parts = [p for p in path.split("/") if p]
    if len(parts) >= 2:
        return parts[1]
    return "unknown"


def _get_ip(request) -> str:
    forwarded = request.META.get("HTTP_X_FORWARDED_FOR")
    if forwarded:
        return forwarded.split(",")[0].strip()
    return request.META.get("REMOTE_ADDR", "")
