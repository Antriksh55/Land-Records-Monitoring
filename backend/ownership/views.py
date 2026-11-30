"""Ownership API views."""

from datetime import datetime, timezone
from rest_framework.views import APIView
from rest_framework.permissions import IsAuthenticated

from ownership.services.ownership_service import OwnershipService
from accounts.permissions import IsRevenueOfficer
from core.utils.responses import success, created, error, not_found


class OwnershipHistoryView(APIView):
    permission_classes = [IsAuthenticated]

    def get(self, request, parcel_id):
        history = OwnershipService.get_ownership_history(parcel_id)
        return success(data=history)


class CurrentOwnerView(APIView):
    permission_classes = [IsAuthenticated]

    def get(self, request, parcel_id):
        owner = OwnershipService.get_current_owner(parcel_id)
        if not owner:
            return not_found("No current ownership record found.")
        return success(data=owner)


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
            return error("transfer_date must be ISO-8601 format, e.g. 2024-01-15T00:00:00Z")

        try:
            record = OwnershipService.transfer_ownership(
                parcel_object_id=parcel_id,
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
            record = OwnershipService.create_initial_ownership(
                parcel_object_id=parcel_id,
                owner_id=d["owner_id"],
                deed_reference=d["deed_reference"],
                acquired_date=acquired_date,
                created_by=str(request.user.pk),
            )
            return created(data=record, message="Initial ownership record created.")
        except ValueError as exc:
            return error(str(exc))
