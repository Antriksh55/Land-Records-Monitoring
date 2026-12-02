"""Ownership API views."""

from datetime import datetime, timezone
from bson import ObjectId
from rest_framework.views import APIView
from rest_framework.permissions import IsAuthenticated

from ownership.services.ownership_service import OwnershipService
from accounts.permissions import IsRevenueOfficer
from core.utils.responses import success, created, error, not_found
from core.db.connection import get_db


def _resolve_parcel_object_id(parcel_id: str) -> str:
    """
    Accept either a MongoDB ObjectId string (24-hex) or a human-readable
    parcel_id string (e.g. PARCEL-PB-2026-DEMO-0001).
    Returns the ObjectId string in both cases.
    """
    # Already a valid ObjectId
    if len(parcel_id) == 24:
        try:
            ObjectId(parcel_id)
            return parcel_id
        except Exception:
            pass

    # Look up by human-readable parcel_id
    db = get_db()
    doc = db.land_parcels.find_one({"parcel_id": parcel_id})
    if doc:
        return str(doc["_id"])

    # Return as-is and let the service raise a proper error
    return parcel_id


class OwnershipHistoryView(APIView):
    permission_classes = [IsAuthenticated]

    def get(self, request, parcel_id):
        try:
            oid = _resolve_parcel_object_id(parcel_id)
            history = OwnershipService.get_ownership_history(oid)
            return success(data=history)
        except Exception as exc:
            return error(str(exc), status_code=400)


class CurrentOwnerView(APIView):
    permission_classes = [IsAuthenticated]

    def get(self, request, parcel_id):
        try:
            oid = _resolve_parcel_object_id(parcel_id)
            owner = OwnershipService.get_current_owner(oid)
            if not owner:
                return not_found("No current ownership record found.")
            return success(data=owner)
        except Exception as exc:
            return error(str(exc), status_code=400)


class TransferOwnershipView(APIView):
    permission_classes = [IsAuthenticated, IsRevenueOfficer]

    def post(self, request, parcel_id):
        d = request.data
        required = ["new_owner_id", "transfer_type", "deed_reference", "transfer_date"]
        missing = [f for f in required if not d.get(f)]
        if missing:
            return error(f"Missing fields: {', '.join(missing)}")
        try:
            transfer_date = datetime.fromisoformat(d["transfer_date"])
        except ValueError:
            return error("transfer_date must be ISO-8601 format.")
        try:
            oid = _resolve_parcel_object_id(parcel_id)
            record = OwnershipService.transfer_ownership(
                parcel_object_id=oid,
                new_owner_id=d["new_owner_id"],
                transfer_type=d["transfer_type"],
                deed_reference=d["deed_reference"],
                transfer_date=transfer_date,
                transferred_by=str(request.user.pk),
                remarks=d.get("remarks", ""),
            )
            return created(data=record, message="Ownership transferred successfully.")
        except ValueError as exc:
            return error(str(exc))


class InitialOwnershipView(APIView):
    permission_classes = [IsAuthenticated, IsRevenueOfficer]

    def post(self, request, parcel_id):
        d = request.data
        required = ["owner_id", "deed_reference", "acquired_date"]
        missing = [f for f in required if not d.get(f)]
        if missing:
            return error(f"Missing fields: {', '.join(missing)}")
        try:
            acquired_date = datetime.fromisoformat(d["acquired_date"])
        except ValueError:
            return error("acquired_date must be ISO-8601 format.")
        try:
            oid = _resolve_parcel_object_id(parcel_id)
            record = OwnershipService.create_initial_ownership(
                parcel_object_id=oid,
                owner_id=d["owner_id"],
                deed_reference=d["deed_reference"],
                acquired_date=acquired_date,
                created_by=str(request.user.pk),
            )
            return created(data=record, message="Initial ownership record created.")
        except ValueError as exc:
            return error(str(exc))
