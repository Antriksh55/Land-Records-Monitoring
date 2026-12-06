"""
Enhanced audit middleware.

Writes an audit_log entry for every mutating API request with:
  - actor_user_id, actor_username, actor_role
  - action type, path, resource_type
  - request body summary (sensitive keys stripped)
  - status_code, ip_address, timestamp
  - risk_level (LOW / MEDIUM / HIGH / CRITICAL)

Audit records are APPEND-ONLY. This middleware never modifies or deletes them.
"""

import json
import logging
from datetime import datetime, timezone

logger = logging.getLogger(__name__)

MUTATING_METHODS = {"POST", "PUT", "PATCH", "DELETE"}

# Actions that are HIGH or CRITICAL risk
HIGH_RISK_PATHS = {
    "/api/auth/users/",         # account management
    "/api/ownership/",          # ownership transfer
    "/api/mutations/",          # mutation review
    "/api/documents/",          # document verify
    "/api/surveys/records/",    # survey approval
}
CRITICAL_RISK_PATHS = {
    "/api/auth/users/",         # privilege changes
}
CRITICAL_RISK_ACTIONS = {
    "role", "is_active", "password",   # fields that if present in body = elevated risk
}


def _risk_level(path: str, method: str, body: dict, status_code: int) -> str:
    if status_code in (401, 403):
        return "HIGH"
    path_base = "/" + "/".join(path.strip("/").split("/")[:3]) + "/"
    if path_base in CRITICAL_RISK_PATHS and any(k in body for k in CRITICAL_RISK_ACTIONS):
        return "CRITICAL"
    if path_base in HIGH_RISK_PATHS and method in ("PATCH", "DELETE"):
        return "HIGH"
    if method == "DELETE":
        return "MEDIUM"
    if method in ("PATCH", "PUT"):
        return "MEDIUM"
    return "LOW"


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

            user_id   = None
            username  = ""
            role      = ""
            if hasattr(request, "mongo_user") and request.mongo_user:
                user_id  = str(request.mongo_user.get("_id", ""))
                username = request.mongo_user.get("username", "")
                role     = request.mongo_user.get("role", "")

            try:
                body = json.loads(request.body)
                if not isinstance(body, dict):
                    body = {}
            except Exception:
                body = {}

            # Strip sensitive keys before storing
            for key in ("password", "password_hash", "token", "refresh_token"):
                body.pop(key, None)

            risk = _risk_level(request.path, request.method, body, response.status_code)

            db = get_db()
            db.audit_logs.insert_one({
                "actor_user_id":   user_id,
                "actor_username":  username,
                "actor_role":      role,
                "action":          request.method,
                "path":            request.path,
                "resource_type":   _infer_resource(request.path),
                "resource_id":     None,
                "request_body_summary": body,
                "status_code":     response.status_code,
                "ip_address":      _get_ip(request),
                "risk_level":      risk,
                "timestamp":       datetime.now(timezone.utc),
                # Audit records are NEVER updated or deleted by the application
                "_immutable":      True,
            })

            # Generate security alert for HIGH/CRITICAL events
            if risk in ("HIGH", "CRITICAL") and response.status_code in (401, 403):
                db.security_alerts.insert_one({
                    "actor_user_id": user_id,
                    "actor_role":    role,
                    "alert_type":    "unauthorized_access_attempt",
                    "path":          request.path,
                    "method":        request.method,
                    "risk_level":    risk,
                    "ip_address":    _get_ip(request),
                    "status_code":   response.status_code,
                    "created_at":    datetime.now(timezone.utc),
                    "resolved":      False,
                })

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
