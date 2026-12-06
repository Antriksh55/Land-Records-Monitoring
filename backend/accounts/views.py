"""Accounts API views."""

import logging
from rest_framework.views import APIView
from rest_framework.permissions import AllowAny, IsAuthenticated

from accounts.services.user_service import UserService
from accounts.services.token_service import TokenService
from accounts.permissions import IsAdmin
from core.utils.responses import success, created, error, not_found

logger = logging.getLogger(__name__)

# Roles that cannot be self-registered through the public endpoint
_PRIVILEGED_ROLES = {"admin", "district_collector", "revenue_officer", "surveyor"}


class RegisterView(APIView):
    """
    Public registration — creates Citizen accounts only.
    Privileged roles (admin, officer, surveyor) must be created via
    the seed command or by an Admin through the user management API.
    """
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
            return created(
                data={"user": user, "tokens": tokens},
                message="Account created successfully.",
            )
        except ValueError as exc:
            return error(str(exc))


class LoginView(APIView):
    permission_classes = [AllowAny]

    def post(self, request):
        email = request.data.get("email", "").strip()
        password = request.data.get("password", "")
        if not email or not password:
            return error("Email and password are required.")
        user = UserService.verify_password(email, password)
        if not user:
            return error("Invalid email or password. Please try again.", status_code=401)
        tokens = TokenService.issue_tokens(user)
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
        # Account status change
        if "is_active" in d:
            UserService.set_active(user_id, bool(d["is_active"]))
        # Officer jurisdiction / profile update (admin only)
        if any(k in d for k in ("designation", "department", "employee_id",
                                "assigned_districts", "assigned_blocks", "assigned_villages")):
            try:
                UserService.update_officer_profile(user_id, d, request.user.role)
            except PermissionError as exc:
                return error(str(exc), status_code=403)
        return success(message="User updated.")
