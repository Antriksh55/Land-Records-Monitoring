"""Accounts API views — with full audit logging for login/logout/failures."""

import logging
from datetime import datetime, timezone, timedelta
from rest_framework.views import APIView
from rest_framework.permissions import AllowAny, IsAuthenticated

from accounts.services.user_service import UserService
from accounts.services.token_service import TokenService
from accounts.permissions import IsAdmin
from core.utils.responses import success, created, error, not_found

logger = logging.getLogger(__name__)

_PRIVILEGED_ROLES = {"admin", "district_collector", "revenue_officer", "surveyor"}

# Brute-force config: max failed logins in a window before alert
_MAX_FAILED = 5
_WINDOW_MINUTES = 15


def _write_audit(action: str, user_id: str, username: str, role: str,
                 ip: str, outcome: str, risk: str = "LOW", detail: dict = None):
    """Write a named audit event (login/logout/failed-login etc.)."""
    try:
        from core.db.connection import get_db
        import uuid
        db = get_db()
        db.audit_logs.insert_one({
            "audit_id":        str(uuid.uuid4()),
            "actor_user_id":   user_id,
            "actor_username":  username,
            "actor_role":      role,
            "action":          action,
            "path":            f"/api/auth/{action.lower().replace('_','-')}/",
            "resource_type":   "auth",
            "resource_id":     user_id,
            "request_body_summary": detail or {},
            "status_code":     200 if outcome == "success" else 401,
            "ip_address":      ip,
            "risk_level":      risk,
            "outcome":         outcome,
            "timestamp":       datetime.now(timezone.utc),
            "_immutable":      True,
        })
    except Exception as exc:
        logger.warning("Auth audit write failed: %s", exc)


def _check_brute_force(email: str, ip: str) -> bool:
    """
    Return True if this IP/email has too many recent failed logins.
    Creates a HIGH-risk security alert if threshold exceeded.
    """
    try:
        from core.db.connection import get_db
        db = get_db()
        since = datetime.now(timezone.utc) - timedelta(minutes=_WINDOW_MINUTES)
        count = db.audit_logs.count_documents({
            "action": "LOGIN_FAILED",
            "ip_address": ip,
            "timestamp": {"$gte": since},
        })
        if count >= _MAX_FAILED:
            # Only create a new alert if one doesn't already exist in the window
            exists = db.security_alerts.find_one({
                "alert_type": "brute_force_attempt",
                "ip_address": ip,
                "created_at": {"$gte": since},
            })
            if not exists:
                db.security_alerts.insert_one({
                    "actor_user_id": None,
                    "actor_role":    "unknown",
                    "alert_type":    "brute_force_attempt",
                    "path":          "/api/auth/login/",
                    "method":        "POST",
                    "risk_level":    "HIGH",
                    "ip_address":    ip,
                    "detail":        f"{count} failed logins for {email} in {_WINDOW_MINUTES} min",
                    "status_code":   401,
                    "created_at":    datetime.now(timezone.utc),
                    "resolved":      False,
                })
            return True
        return False
    except Exception:
        return False


def _get_ip(request) -> str:
    forwarded = request.META.get("HTTP_X_FORWARDED_FOR")
    if forwarded:
        return forwarded.split(",")[0].strip()
    return request.META.get("REMOTE_ADDR", "")


# ── Views ─────────────────────────────────────────────────────────────────────

class RegisterView(APIView):
    permission_classes = [AllowAny]

    def post(self, request):
        d = request.data
        required = ["email", "username", "password"]
        missing = [f for f in required if not d.get(f)]
        if missing:
            return error(f"Missing required fields: {', '.join(missing)}")

        requested_role = d.get("role", "citizen")
        if requested_role in _PRIVILEGED_ROLES:
            return error(
                "Public registration is restricted to Citizen accounts only. "
                "Contact an administrator to request a privileged account.",
                status_code=403,
            )

        try:
            user = UserService.create_user(
                email=d["email"],
                username=d["username"],
                password=d["password"],
                role="citizen",
                full_name=d.get("full_name", ""),
                phone=d.get("phone", ""),
            )
            user.pop("password_hash", None)
            tokens = TokenService.issue_tokens(user)
            # Audit: account creation
            _write_audit("ACCOUNT_CREATED", user.get("_id",""), user.get("username",""),
                         "citizen", _get_ip(request), "success", "LOW")
            return created(data={"user": user, "tokens": tokens},
                           message="Account created successfully.")
        except ValueError as exc:
            return error(str(exc))


class LoginView(APIView):
    permission_classes = [AllowAny]

    def post(self, request):
        email = request.data.get("email", "").strip()
        password = request.data.get("password", "")
        ip = _get_ip(request)

        if not email or not password:
            return error("Email and password are required.")

        user = UserService.verify_password(email, password)

        if not user:
            # Audit: failed login
            _write_audit("LOGIN_FAILED", None, email, "", ip, "failure", "MEDIUM",
                         {"email": email, "reason": "invalid_credentials"})
            # Check brute force
            _check_brute_force(email, ip)
            return error("Invalid email or password. Please try again.", status_code=401)

        tokens = TokenService.issue_tokens(user)
        # Audit: successful login
        _write_audit("LOGIN_SUCCESS", user.get("_id",""), user.get("username",""),
                     user.get("role",""), ip, "success", "LOW")
        user.pop("password_hash", None)
        return success(data={"user": user, "tokens": tokens}, message="Login successful.")


class RefreshTokenView(APIView):
    permission_classes = [AllowAny]

    def post(self, request):
        refresh_token = request.data.get("refresh_token", "")
        if not refresh_token:
            return error("refresh_token is required.")
        tokens = TokenService.rotate_refresh_token(refresh_token)
        if not tokens:
            return error("Session expired. Please log in again.", status_code=401)
        return success(data=tokens)


class LogoutView(APIView):
    permission_classes = [AllowAny]

    def post(self, request):
        refresh_token = request.data.get("refresh_token", "")
        if refresh_token:
            TokenService.revoke_refresh_token(refresh_token)
        # Audit: logout
        if hasattr(request, "mongo_user") and request.mongo_user:
            u = request.mongo_user
            _write_audit("LOGOUT", str(u.get("_id","")), u.get("username",""),
                         u.get("role",""), _get_ip(request), "success", "LOW")
        return success(message="Logged out successfully.")


class MeView(APIView):
    permission_classes = [IsAuthenticated]

    def get(self, request):
        user_id = str(request.user.pk)
        user = UserService.get_by_id(user_id)
        if not user:
            return not_found("User not found.")
        user.pop("password_hash", None)
        return success(data=user)

    def patch(self, request):
        user_id = str(request.user.pk)
        profile = UserService.update_profile(user_id, request.data)
        return success(data=profile, message="Profile updated.")


class ChangePasswordView(APIView):
    permission_classes = [IsAuthenticated]

    def post(self, request):
        old_pw = request.data.get("old_password", "")
        new_pw = request.data.get("new_password", "")
        if not old_pw or not new_pw:
            return error("old_password and new_password are required.")
        if len(new_pw) < 6:
            return error("New password must be at least 6 characters.")
        try:
            UserService.change_password(str(request.user.pk), old_pw, new_pw)
            _write_audit("PASSWORD_CHANGED", str(request.user.pk),
                         request.user.email, request.user.role,
                         _get_ip(request), "success", "MEDIUM")
            return success(message="Password changed successfully.")
        except ValueError as exc:
            return error(str(exc))


class UserListView(APIView):
    permission_classes = [IsAuthenticated, IsAdmin]

    def get(self, request):
        role = request.query_params.get("role")
        page = int(request.query_params.get("page", 1))
        page_size = int(request.query_params.get("page_size", 20))
        result = UserService.list_users(role=role, page=page, page_size=page_size)
        return success(data=result)

    def post(self, request):
        """Admin-only: create an officer account (surveyor / revenue_officer / district_collector)."""
        d = request.data
        ALLOWED_OFFICER_ROLES = {"surveyor", "revenue_officer", "district_collector"}

        # Validate required fields
        required = ["email", "username", "password", "role", "full_name"]
        missing = [f for f in required if not str(d.get(f, "")).strip()]
        if missing:
            return error(f"Missing required fields: {', '.join(missing)}")

        role_requested = d.get("role", "").strip()
        if role_requested not in ALLOWED_OFFICER_ROLES:
            return error(
                f"Admin can only create accounts for: {', '.join(sorted(ALLOWED_OFFICER_ROLES))}. "
                "Citizens register themselves; admin accounts cannot be created here.",
                status_code=400,
            )

        password = d.get("password", "")
        if len(password) < 8:
            return error("Password must be at least 8 characters.")

        try:
            user = UserService.create_user(
                email=d["email"].strip(),
                username=d["username"].strip(),
                password=password,
                role=role_requested,
                full_name=d.get("full_name", "").strip(),
                phone=d.get("phone", "").strip(),
            )
            user.pop("password_hash", None)

            # Optional: set designation / department right away
            designation = d.get("designation", "").strip()
            department  = d.get("department", "").strip()
            employee_id = d.get("employee_id", "").strip()
            if designation or department or employee_id:
                UserService.update_officer_profile(
                    str(user["_id"]),
                    {"designation": designation, "department": department, "employee_id": employee_id},
                    "admin",
                )

            _write_audit(
                "OFFICER_ACCOUNT_CREATED",
                str(user.get("_id", "")), user.get("username", ""), role_requested,
                _get_ip(request), "success", "HIGH",
                {"created_by": str(request.user.pk), "role": role_requested},
            )
            return created(data=user, message=f"{role_requested.replace('_', ' ').title()} account created successfully.")
        except ValueError as exc:
            return error(str(exc))


class UserDetailView(APIView):
    permission_classes = [IsAuthenticated, IsAdmin]

    def get(self, request, user_id):
        user = UserService.get_by_id(user_id)
        if not user:
            return not_found()
        user.pop("password_hash", None)
        return success(data=user)

    def patch(self, request, user_id):
        d = request.data

        # Role change — CRITICAL risk, audit separately
        if "role" in d:
            old_user = UserService.get_by_id(user_id)
            old_role = old_user.get("role", "") if old_user else ""
            _write_audit("ROLE_CHANGE", user_id, "", old_role,
                         _get_ip(request), "success", "CRITICAL",
                         {"old_role": old_role, "new_role": d["role"],
                          "changed_by": str(request.user.pk)})

        if "is_active" in d:
            UserService.set_active(user_id, bool(d["is_active"]))
            action = "ACCOUNT_ACTIVATED" if d["is_active"] else "ACCOUNT_DEACTIVATED"
            _write_audit(action, user_id, "", "",
                         _get_ip(request), "success", "HIGH",
                         {"changed_by": str(request.user.pk)})

        if any(k in d for k in ("designation", "department", "employee_id",
                                "assigned_districts", "assigned_blocks", "assigned_villages")):
            try:
                UserService.update_officer_profile(user_id, d, request.user.role)
                _write_audit("JURISDICTION_CHANGED", user_id, "", "",
                             _get_ip(request), "success", "HIGH",
                             {"changed_by": str(request.user.pk), "fields": list(d.keys())})
            except PermissionError as exc:
                return error(str(exc), status_code=403)

        return success(message="User updated.")
