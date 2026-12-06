"""Disputes API views — with internal/public remarks separation and history."""

from rest_framework.views import APIView
from rest_framework.permissions import IsAuthenticated

from disputes.services.dispute_service import DisputeService
from accounts.permissions import IsRevenueOfficer
from core.utils.responses import success, created, error, not_found, forbidden


class DisputeListView(APIView):
    permission_classes = [IsAuthenticated]

    def get(self, request):
        params = request.query_params
        role = request.user.role

        # Citizens see only their own disputes
        complainant_id = None
        if role == "citizen":
            complainant_id = str(request.user.pk)

        result = DisputeService.list_disputes(
            status=params.get("status"),
            parcel_id=params.get("parcel_id"),
            complainant_id=complainant_id,
            page=int(params.get("page", 1)),
            page_size=int(params.get("page_size", 20)),
        )
        return success(data=result)

    def post(self, request):
        d = request.data
        required = ["parcel_id", "respondent_id", "dispute_type", "description"]
        missing = [f for f in required if not d.get(f)]
        if missing:
            return error(f"Missing fields: {', '.join(missing)}")
        try:
            dispute = DisputeService.file_dispute(
                parcel_id=d["parcel_id"],
                complainant_id=str(request.user.pk),
                respondent_id=d["respondent_id"],
                dispute_type=d["dispute_type"],
                description=d["description"],
                document_ids=d.get("document_ids", []),
            )
            return created(data=dispute, message="Dispute filed successfully.")
        except ValueError as exc:
            return error(str(exc))


class DisputeDetailView(APIView):
    permission_classes = [IsAuthenticated]

    def get(self, request, dispute_id):
        # Officers see internal remarks; citizens do not
        is_officer = request.user.role in ("revenue_officer", "district_collector", "admin")
        dispute = DisputeService.get_dispute(dispute_id, include_internal=is_officer)
        if not dispute:
            return not_found()
        # Citizen can only view their own dispute
        if request.user.role == "citizen":
            if dispute.get("complainant_id") != str(request.user.pk):
                return forbidden("You can only view your own disputes.")
        return success(data=dispute)

    def patch(self, request, dispute_id):
        if not request.user.has_role("revenue_officer", "district_collector", "admin"):
            return forbidden()

        d = request.data
        if not d.get("status"):
            return error("'status' is required.")

        try:
            dispute = DisputeService.update_status(
                dispute_id=dispute_id,
                new_status=d["status"],
                updated_by=str(request.user.pk),
                public_remarks=d.get("public_remarks", d.get("remarks", "")),
                internal_remarks=d.get("internal_remarks", ""),
            )
            # Strip internal from response (officer gets both via GET)
            return success(data=dispute, message="Dispute updated.")
        except PermissionError as exc:
            return forbidden(str(exc))
        except ValueError as exc:
            return error(str(exc))


class DisputeHistoryView(APIView):
    """GET /api/disputes/<id>/history/ — full status change history."""
    permission_classes = [IsAuthenticated]

    def get(self, request, dispute_id):
        is_officer = request.user.role in ("revenue_officer", "district_collector", "admin")
        history = DisputeService.get_history(dispute_id, include_internal=is_officer)
        return success(data=history)
