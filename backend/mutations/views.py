"""Mutation API views."""

from datetime import datetime
from rest_framework.views import APIView
from rest_framework.permissions import IsAuthenticated

from mutations.services.mutation_service import MutationService
from accounts.permissions import IsRevenueOfficer
from core.utils.responses import success, created, error, not_found


class MutationListView(APIView):
    permission_classes = [IsAuthenticated]

    def get(self, request):
        params = request.query_params
        result = MutationService.list_mutations(
            status=params.get("status"),
            parcel_id=params.get("parcel_id"),
            applicant_id=params.get("applicant_id"),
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
        try:
            mutation = MutationService.submit_mutation(
                parcel_id=d["parcel_id"],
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
        return success(data=mutation)

    def patch(self, request, mutation_id):
        if not request.user.has_role("revenue_officer", "district_collector", "admin"):
            from core.utils.responses import forbidden
            return forbidden()
        d = request.data
        new_status = d.get("status")
        if not new_status:
            return error("'status' is required.")
        try:
            mutation = MutationService.review_mutation(
                mutation_object_id=mutation_id,
                new_status=new_status,
                reviewed_by=str(request.user.pk),
                remarks=d.get("remarks", ""),
            )
            return success(data=mutation, message=f"Mutation status updated to '{new_status}'.")
        except ValueError as exc:
            return error(str(exc))


class MutationHistoryView(APIView):
    permission_classes = [IsAuthenticated]

    def get(self, request, mutation_id):
        history = MutationService.get_mutation_history(mutation_id)
        return success(data=history)
