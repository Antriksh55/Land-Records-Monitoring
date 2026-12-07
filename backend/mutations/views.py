"""Mutation API views — all 9 types, maker-checker, jurisdiction enforcement."""

from datetime import datetime
from rest_framework.views import APIView
from rest_framework.permissions import IsAuthenticated
from rest_framework.parsers import MultiPartParser, JSONParser

from mutations.services.mutation_service import MutationService
from accounts.permissions import IsRevenueOfficer, parcel_in_officer_jurisdiction
from core.utils.responses import success, created, error, not_found, forbidden
from core.db.connection import get_db
from bson import ObjectId

ALL_MUTATION_TYPES = [
    "sale", "inheritance", "gift", "court_order", "partition",
    "will", "family_settlement", "relinquishment", "land_record_correction"
]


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

        # District scoping for officers (DC monitors their district)
        parcel_ids = None
        if role in ("revenue_officer", "district_collector"):
            from accounts.permissions import officer_assigned_district_ids
            _db = get_db()
            districts = officer_assigned_district_ids(request.user)
            if districts:
                block_ids = [b["_id"] for b in _db.blocks.find({"district_id": {"$in": districts}}, {"_id": 1})]
                vill_ids  = [v["_id"] for v in _db.villages.find({"block_id": {"$in": block_ids}}, {"_id": 1})]
                parcel_ids = [p["_id"] for p in _db.land_parcels.find({"village_id": {"$in": vill_ids}}, {"_id": 1})]
            elif role == "district_collector":
                parcel_ids = []  # unconfigured DC sees nothing (no fail-open)

        escalated = None
        if params.get("escalated") in ("true", "1"):
            escalated = True
        elif params.get("escalated") in ("false", "0"):
            escalated = False

        result = MutationService.list_mutations(
            status=params.get("status"),
            parcel_id=params.get("parcel_id"),
            applicant_id=applicant_id,
            mutation_type=params.get("mutation_type"),
            village_id=params.get("village_id"),
            escalated=escalated,
            parcel_ids=parcel_ids,
            submitted_from=params.get("submitted_from"),
            submitted_to=params.get("submitted_to"),
            search=params.get("search"),
            page=int(params.get("page", 1)),
            page_size=int(params.get("page_size", 20)),
        )
        return success(data=result)

    def post(self, request):
        d = request.data

        # mutation_type is mandatory; new_owner_id is optional for some types
        mutation_type = d.get("mutation_type", "")
        if mutation_type not in ALL_MUTATION_TYPES:
            return error(f"Invalid mutation_type. Allowed: {ALL_MUTATION_TYPES}")

        # For land_record_correction, new_owner_id is not required
        new_owner_id = d.get("new_owner_id", "")
        if mutation_type not in ("land_record_correction",) and not new_owner_id:
            return error("new_owner_id is required for this mutation type.")

        # deed_reference and transaction_date required for most types
        deed_reference = d.get("deed_reference", "").strip()
        txn_date_str   = d.get("transaction_date", "")

        try:
            txn_date = datetime.fromisoformat(txn_date_str) if txn_date_str else datetime.now()
        except ValueError:
            return error("transaction_date must be ISO-8601 format.")

        # Validate parcel exists
        parcel_id = d.get("parcel_id", "")
        if not parcel_id:
            return error("parcel_id is required.")

        db = get_db()
        parcel = None
        if len(str(parcel_id)) == 24:
            try:
                parcel = db.land_parcels.find_one({"_id": ObjectId(parcel_id)})
            except Exception:
                pass
        if not parcel:
            parcel = db.land_parcels.find_one({"parcel_id": parcel_id})
        if not parcel:
            return error("Parcel not found.", status_code=404)

        # Block if active dispute exists
        active_dispute = db.land_disputes.find_one({
            "parcel_id": parcel["_id"],
            "status": {"$in": ["open", "under_investigation"]},
        })
        if active_dispute:
            return error(
                f"A mutation cannot be submitted while dispute {active_dispute.get('dispute_id','')} is active on this parcel.",
                status_code=409,
            )

        try:
            mutation = MutationService.submit_mutation(
                parcel_id=str(parcel["_id"]),
                applicant_id=str(request.user.pk),
                mutation_type=mutation_type,
                new_owner_id=new_owner_id or "",
                deed_reference=deed_reference,
                transaction_date=txn_date,
                documents=d.get("document_ids", []),
                remarks=d.get("remarks", ""),
                form_answers=d.get("form_answers", {}),
                type_specific_data=d.get("type_specific_data", {}),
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
        if not request.user.has_role("revenue_officer", "district_collector", "admin"):
            return forbidden()

        d = request.data
        new_status = d.get("status")
        if not new_status:
            return error("'status' is required.")

        mutation = MutationService.get_mutation(mutation_id)
        if not mutation:
            return not_found()

        db = get_db()
        parcel = db.land_parcels.find_one({"_id": ObjectId(mutation["parcel_id"])})
        if parcel and not parcel_in_officer_jurisdiction(parcel, request.user):
            return forbidden("You do not have jurisdiction over this parcel's mutation.")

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
        if request.user.role == "citizen":
            mutation = MutationService.get_mutation(mutation_id)
            if not mutation or mutation.get("applicant_id") != str(request.user.pk):
                return forbidden()
        history = MutationService.get_mutation_history(mutation_id)
        return success(data=history)


class FlagConflictView(APIView):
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


class MutationTypesView(APIView):
    """GET /api/mutations/types/ — list all supported mutation types with display info."""
    permission_classes = [IsAuthenticated]

    def get(self, request):
        types = [
            {"value": "sale",                  "label": "Sale / Purchase",          "icon": "🏠"},
            {"value": "inheritance",           "label": "Inheritance / Succession", "icon": "👨‍👩‍👧"},
            {"value": "gift",                  "label": "Gift Deed",                "icon": "🎁"},
            {"value": "partition",             "label": "Partition",                "icon": "⚖️"},
            {"value": "will",                  "label": "Will / Testament",         "icon": "📜"},
            {"value": "court_order",           "label": "Court Order",              "icon": "🏛️"},
            {"value": "family_settlement",     "label": "Family Settlement",        "icon": "🤝"},
            {"value": "relinquishment",        "label": "Relinquishment",           "icon": "✋"},
            {"value": "land_record_correction","label": "Land Record Correction",   "icon": "✏️"},
        ]
        return success(data=types)


class RequestDocumentView(APIView):
    """
    POST /api/mutations/<id>/request-document/
    Officer requests an additional document from the citizen.
    """
    permission_classes = [IsAuthenticated]

    def post(self, request, mutation_id):
        if not request.user.has_role("revenue_officer", "district_collector", "admin"):
            return forbidden()
        d = request.data
        doc_name = d.get("document_name", "").strip()
        reason   = d.get("reason", "").strip()
        deadline = d.get("deadline_days", 7)
        if not doc_name or not reason:
            return error("document_name and reason are required.")

        db = get_db()
        mutation = db.mutation_requests.find_one({"_id": ObjectId(mutation_id)})
        if not mutation:
            return not_found()

        from datetime import timezone, timedelta
        now = datetime.now(timezone.utc)
        deadline_at = now + timedelta(days=int(deadline))

        request_entry = {
            "document_name": doc_name,
            "reason": reason,
            "requested_by": str(request.user.pk),
            "requested_at": now,
            "deadline_at": deadline_at,
            "status": "pending",
        }

        db.mutation_requests.update_one(
            {"_id": ObjectId(mutation_id)},
            {
                "$set":  {"status": "under_review", "updated_at": now},
                "$push": {"document_requests": request_entry},
            }
        )
        # Notify citizen
        db.notifications.insert_one({
            "user_id":    mutation["applicant_id"],
            "title":      "Document Required for Your Mutation Application",
            "message":    f"Your mutation {mutation.get('application_id','')} needs '{doc_name}'. Reason: {reason}. Deadline: {deadline_at.strftime('%d %b %Y')}.",
            "ref_type":   "mutation",
            "ref_id":     mutation_id,
            "is_read":    False,
            "created_at": now,
        })
        # History
        db.mutation_history.insert_one({
            "mutation_id": ObjectId(mutation_id),
            "status":      "document_requested",
            "changed_by":  ObjectId(str(request.user.pk)),
            "remarks":     f"Requested document: {doc_name}. Reason: {reason}",
            "changed_at":  now,
        })
        return success(message=f"Document request sent to citizen.")


class RespondDocumentView(APIView):
    """
    POST /api/mutations/<id>/respond-document/
    Citizen uploads a document in response to an officer's document request.

    Accepts multipart/form-data with:
      - request_index: index of the document_request in the array
      - file: the uploaded document
      - document_type: type label
    """
    permission_classes = [IsAuthenticated]
    parser_classes = [MultiPartParser, JSONParser]

    def post(self, request, mutation_id):
        from documents.views import _safe_save
        from documents.services.document_service import DocumentService
        from django.conf import settings
        import os

        db = get_db()
        mutation = db.mutation_requests.find_one({"_id": ObjectId(mutation_id)})
        if not mutation:
            return not_found("Mutation not found.")

        # Only the applicant can respond
        if str(mutation.get("applicant_id", "")) != str(request.user.pk):
            return forbidden("Only the applicant can respond to document requests.")

        request_index = request.data.get("request_index")
        try:
            request_index = int(request_index)
        except (TypeError, ValueError):
            return error("request_index is required and must be a number.")

        doc_requests = mutation.get("document_requests", [])
        if request_index < 0 or request_index >= len(doc_requests):
            return error("Invalid request_index.")

        doc_req = doc_requests[request_index]
        if doc_req.get("status") == "fulfilled":
            return error("This document request has already been fulfilled.")

        file = request.FILES.get("file")
        if not file:
            return error("file is required.")

        doc_type = request.data.get("document_type", "other").strip()
        parcel_id = str(mutation.get("parcel_id", ""))

        try:
            stored_path, size = _safe_save(file, parcel_id)
            doc = DocumentService.save_document(
                parcel_id=parcel_id,
                uploaded_by=str(request.user.pk),
                document_type=doc_type,
                original_filename=file.name,
                stored_path=stored_path,
                mime_type=file.content_type,
                file_size_bytes=size,
                title=f"Response to: {doc_req.get('document_name', '')}",
                description=f"Citizen response to document request on mutation {mutation.get('application_id', '')}",
            )
        except ValueError as exc:
            return error(str(exc))

        # Mark this specific request as fulfilled
        from datetime import datetime, timezone
        now = datetime.now(timezone.utc)
        doc_requests[request_index]["status"] = "fulfilled"
        doc_requests[request_index]["fulfilled_at"] = now
        doc_requests[request_index]["uploaded_doc_id"] = doc["_id"]

        db.mutation_requests.update_one(
            {"_id": ObjectId(mutation_id)},
            {
                "$set": {
                    "document_requests": doc_requests,
                    "updated_at": now,
                },
                "$push": {
                    "document_ids": ObjectId(doc["_id"]),
                },
            }
        )

        # Notify the officer
        db.mutation_history.insert_one({
            "mutation_id": ObjectId(mutation_id),
            "status":      "document_submitted",
            "changed_by":  ObjectId(str(request.user.pk)),
            "remarks":     f"Citizen submitted document: {doc_req.get('document_name', '')}",
            "changed_at":  now,
        })

        # Find officer to notify
        reviewed_by = mutation.get("reviewed_by")
        if reviewed_by:
            db.notifications.insert_one({
                "user_id":   reviewed_by,
                "title":     "Citizen Uploaded Requested Document",
                "message":   f"The citizen has uploaded '{doc_req.get('document_name', '')}' for mutation {mutation.get('application_id', '')}. Please review.",
                "ref_type":  "mutation",
                "ref_id":    mutation_id,
                "is_read":   False,
                "created_at": now,
            })

        return created(data=doc, message=f"Document '{doc_req.get('document_name', '')}' submitted successfully.")
