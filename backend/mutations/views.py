"""Mutation API views — with maker-checker and jurisdiction enforcement."""

from datetime import datetime
from rest_framework.views import APIView
from rest_framework.permissions import IsAuthenticated

from mutations.services.mutation_service import MutationService
from accounts.permissions import IsRevenueOfficer, parcel_in_officer_jurisdiction
from core.utils.responses import success, created, error, not_found, forbidden
from core.db.connection import get_db
from bson import ObjectId


class MutationListView(APIView):
    permission_classes = [IsAuthenticated]

    def get(self, request):
        params = request.query_params
        role = request.user.role

        # Citizens see only their own mutations
        applicant_id = None
        if role == "citizen":
            applicant_id = str(request.user.pk)
        elif params.get("applicant_id") and role != "admin":
            applicant_id = params.get("applicant_id")

        result = MutationService.list_mutations(
            status=params.get("status"),
            parcel_id=params.get("parcel_id"),
            applicant_id=applicant_id,
            page=int(params.get("page", 1)),
            page_size=int(params.get("page_size", 20)),
        )
        return success(data=result)

    def post(self, request):
        d = request.data
        required = ["parcel_id", "mutation_type", "new_owner_id", "deed_reference", "transaction_date"]
        missing = [f for f in required if not d.get(f)]
        if missing:
            return error(f"Missing fields: {', '.join(missing)}")
        try:
            txn_date = datetime.fromisoformat(d["transaction_date"])
        except ValueError:
            return error("transaction_date must be ISO-8601 format.")

        # Validate parcel exists
        db = get_db()
        parcel = None
        try:
            parcel = db.land_parcels.find_one({"_id": ObjectId(d["parcel_id"])})
        except Exception:
            pass
        if not parcel:
            parcel = db.land_parcels.find_one({"parcel_id": d["parcel_id"]})
        if not parcel:
            return error("Parcel not found.", status_code=404)

        # Block submission if an active dispute exists on the parcel
        active_dispute = db.land_disputes.find_one({
            "parcel_id": parcel["_id"],
            "status": {"$in": ["open", "under_investigation"]}
        })
        if active_dispute:
            return error(
                "A mutation cannot be submitted while an active dispute exists on this parcel. "
                f"Dispute ID: {active_dispute.get('dispute_id', '')}",
                status_code=409
            )

        try:
            mutation = MutationService.submit_mutation(
                parcel_id=str(parcel["_id"]),
                applicant_id=str(request.user.pk),
                mutation_type=d["mutation_type"],
                new_owner_id=d["new_owner_id"],
                deed_reference=d["deed_reference"],
                transaction_date=txn_date,
                documents=d.get("document_ids", []),
                remarks=d.get("remarks", ""),
            )
            return created(data=mutation, message="Mutation request submitted.")
        except ValueError as exc:
            return error(str(exc))


class MutationDetailView(APIView):
    permission_classes = [IsAuthenticated]

    def get(self, request, mutation_id):
        mutation = MutationService.get_mutation(mutation_id)
        if not mutation:
            return not_found("Mutation request not found.")

        # Citizens can only see their own
        if request.user.role == "citizen":
            if mutation.get("applicant_id") != str(request.user.pk):
                return forbidden("You can only view your own mutation requests.")
        return success(data=mutation)

    def patch(self, request, mutation_id):
        # Must be an officer or admin
        if not request.user.has_role("revenue_officer", "district_collector", "admin"):
            return forbidden()

        d = request.data
        new_status = d.get("status")
        if not new_status:
            return error("'status' is required.")

        # Jurisdiction check: verify the mutation's parcel is in this officer's jurisdiction
        mutation = MutationService.get_mutation(mutation_id)
        if not mutation:
            return not_found()

        db = get_db()
        parcel = db.land_parcels.find_one({"_id": ObjectId(mutation["parcel_id"])})
        if parcel and not parcel_in_officer_jurisdiction(parcel, request.user):
            return forbidden(
                "You do not have jurisdiction over the parcel associated with this mutation."
            )

        try:
            updated = MutationService.review_mutation(
                mutation_object_id=mutation_id,
                new_status=new_status,
                reviewed_by=str(request.user.pk),
                remarks=d.get("remarks", ""),
            )
            return success(data=updated, message=f"Mutation status updated to '{new_status}'.")
        except PermissionError as exc:
            return forbidden(str(exc))
        except ValueError as exc:
            return error(str(exc))


class MutationHistoryView(APIView):
    permission_classes = [IsAuthenticated]

    def get(self, request, mutation_id):
        # Citizens can only view history of their own mutations
        if request.user.role == "citizen":
            mutation = MutationService.get_mutation(mutation_id)
            if not mutation or mutation.get("applicant_id") != str(request.user.pk):
                return forbidden()
        history = MutationService.get_mutation_history(mutation_id)
        return success(data=history)


class FlagConflictView(APIView):
    """
    POST /api/mutations/<id>/flag-conflict/
    Officers can flag a conflict of interest, forcing reassignment.
    """
    permission_classes = [IsAuthenticated]

    def post(self, request, mutation_id):
        if not request.user.has_role("revenue_officer", "district_collector", "admin"):
            return forbidden()
        reason = request.data.get("reason", "").strip()
        if not reason:
            return error("A conflict reason is required.")

        db = get_db()
        db.mutation_requests.update_one(
            {"_id": ObjectId(mutation_id)},
            {"$set": {
                "conflict_of_interest_flag": True,
                "conflict_reason": reason,
                "conflict_flagged_by": str(request.user.pk),
            }}
        )
        return success(message="Conflict of interest flagged. Mutation requires reassignment.")
