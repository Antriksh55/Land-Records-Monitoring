"""Role-based DRF permission classes with jurisdiction enforcement."""

from rest_framework.permissions import BasePermission
from core.db.connection import get_db
from bson import ObjectId


def _get_officer_profile(user):
    """Return the user_profile doc for an officer user, or {}."""
    try:
        db = get_db()
        return db.user_profiles.find_one({"user_id": ObjectId(str(user.pk))}) or {}
    except Exception:
        return {}


class IsAdmin(BasePermission):
    def has_permission(self, request, view):
        return bool(request.user and request.user.is_authenticated and request.user.role == "admin")


class IsRevenueOfficer(BasePermission):
    def has_permission(self, request, view):
        return bool(
            request.user
            and request.user.is_authenticated
            and request.user.role in ("revenue_officer", "district_collector", "admin")
        )


class IsDistrictCollector(BasePermission):
    def has_permission(self, request, view):
        return bool(
            request.user
            and request.user.is_authenticated
            and request.user.role in ("district_collector", "admin")
        )


class IsSurveyor(BasePermission):
    def has_permission(self, request, view):
        return bool(
            request.user
            and request.user.is_authenticated
            and request.user.role in ("surveyor", "admin")
        )


class IsCitizen(BasePermission):
    def has_permission(self, request, view):
        return bool(request.user and request.user.is_authenticated)


class IsOfficerOrAdmin(BasePermission):
    def has_permission(self, request, view):
        return bool(
            request.user
            and request.user.is_authenticated
            and request.user.role in (
                "revenue_officer", "district_collector", "surveyor", "admin"
            )
        )


# ── Jurisdiction-aware helpers ────────────────────────────────────────────────

def officer_assigned_district_ids(user) -> list:
    """
    Return list of district ObjectIds the officer is authorized to work in.
    Admin → all districts (empty list = unrestricted).
    Others → their assigned_districts from user_profile.
    """
    if user.role == "admin":
        return []  # unrestricted
    profile = _get_officer_profile(user)
    return profile.get("assigned_districts", [])  # list of ObjectId


def parcel_in_officer_jurisdiction(parcel_doc: dict, user) -> bool:
    """
    Check whether a parcel belongs to the officer's assigned jurisdiction.
    Admin always passes. Citizens are not checked here (use separate logic).
    """
    if not user or not user.is_authenticated:
        return False
    if user.role == "admin":
        return True
    if user.role == "citizen":
        return True  # citizen check is done by ownership, not geography

    assigned = officer_assigned_district_ids(user)
    if not assigned:
        # No restrictions configured — allow (useful during early setup)
        return True

    # Resolve parcel → village → block → district
    db = get_db()
    village = db.villages.find_one({"_id": parcel_doc.get("village_id")})
    if not village:
        return False
    block = db.blocks.find_one({"_id": village.get("block_id")})
    if not block:
        return False
    district_id = block.get("district_id")
    return district_id in assigned
