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
        complainant_id = None
        if role == "citizen":
            complainant_id = str(request.user.pk)

        # District scoping for DC
        parcel_ids = None
        if role in ("revenue_officer", "district_collector"):
            from accounts.permissions import officer_assigned_district_ids
            from core.db.connection import get_db as _get_db
            _db = _get_db()
            districts = officer_assigned_district_ids(request.user)
            if districts:
                block_ids = [b["_id"] for b in _db.blocks.find({"district_id": {"$in": districts}}, {"_id": 1})]
                vill_ids  = [v["_id"] for v in _db.villages.find({"block_id": {"$in": block_ids}}, {"_id": 1})]
                parcel_ids = [p["_id"] for p in _db.land_parcels.find({"village_id": {"$in": vill_ids}}, {"_id": 1})]
            elif role == "district_collector":
                parcel_ids = []

        escalated = None
        if params.get("escalated") in ("true", "1"):
            escalated = True
        elif params.get("escalated") in ("false", "0"):
            escalated = False

        result = DisputeService.list_disputes(
            status=params.get("status"),
            parcel_id=params.get("parcel_id"),
            complainant_id=complainant_id,
            dispute_type=params.get("dispute_type"),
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
        required = ["parcel_id", "dispute_type", "description"]
        missing = [f for f in required if not d.get(f)]
        if missing:
            return error(f"Missing fields: {', '.join(missing)}")
        # respondent_id defaults to applicant if not provided
        respondent_id = d.get("respondent_id", str(request.user.pk))
        try:
            dispute = DisputeService.file_dispute(
                parcel_id=d["parcel_id"],
                complainant_id=str(request.user.pk),
                respondent_id=respondent_id,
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
        is_officer = request.user.role in ("revenue_officer", "district_collector", "admin")
        dispute = DisputeService.get_dispute(dispute_id, include_internal=is_officer)
        if not dispute:
            return not_found()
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


class DisputeTypesView(APIView):
    """GET /api/disputes/types/ — list all 10 dispute types."""
    permission_classes = [IsAuthenticated]

    def get(self, request):
        types = [
            {"value": "ownership",               "label": "Ownership Dispute",            "icon": "building"},
            {"value": "encroachment",             "label": "Illegal Land Encroachment",   "icon": "warning"},
            {"value": "family_property",          "label": "Family Property Dispute",     "icon": "people"},
            {"value": "boundary",                 "label": "Boundary Dispute",            "icon": "ruler"},
            {"value": "fraudulent_mutation",      "label": "Fraudulent Mutation",         "icon": "alert"},
            {"value": "possession",               "label": "Possession Dispute",          "icon": "key"},
            {"value": "government_encroachment",  "label": "Govt Land Encroachment",      "icon": "govt"},
            {"value": "land_record_manipulation", "label": "Land Record Manipulation",    "icon": "doc"},
            {"value": "double_registration",      "label": "Double Registration",         "icon": "copy"},
            {"value": "right_of_way",             "label": "Right of Way Dispute",        "icon": "road"},
        ]
        return success(data=types)


class RequestDocumentDisputeView(APIView):
    """POST /api/disputes/<id>/request-document/ — officer requests a doc from citizen."""
    permission_classes = [IsAuthenticated]

    def post(self, request, dispute_id):
        if not request.user.has_role("revenue_officer", "district_collector", "admin"):
            return forbidden()
        d = request.data
        doc_name = d.get("document_name", "").strip()
        reason   = d.get("reason", "").strip()
        deadline = d.get("deadline_days", 7)
        if not doc_name or not reason:
            return error("document_name and reason are required.")

        from core.db.connection import get_db
        from bson import ObjectId
        from datetime import datetime, timezone, timedelta

        db = get_db()
        dispute = db.land_disputes.find_one({"_id": ObjectId(dispute_id)})
        if not dispute:
            return not_found()

        now = datetime.now(timezone.utc)
        deadline_at = now + timedelta(days=int(deadline))

        request_entry = {
            "document_name": doc_name,
            "reason":        reason,
            "requested_by":  str(request.user.pk),
            "requested_at":  now,
            "deadline_at":   deadline_at,
            "status":        "pending",
        }
        db.land_disputes.update_one(
            {"_id": ObjectId(dispute_id)},
            {
                "$push": {"document_requests": request_entry},
                "$set":  {"updated_at": now},
            }
        )
        db.notifications.insert_one({
            "user_id":    dispute.get("complainant_id"),
            "title":      "Document Required for Your Dispute",
            "message":    f"Your dispute {dispute.get('dispute_id','')} needs '{doc_name}'. Reason: {reason}. Deadline: {deadline_at.strftime('%d %b %Y')}.",
            "ref_type":   "dispute",
            "ref_id":     dispute_id,
            "is_read":    False,
            "created_at": now,
        })
        return success(message="Document request sent to citizen.")


class RespondDocumentDisputeView(APIView):
    """POST /api/disputes/<id>/respond-document/ — citizen uploads requested document."""
    permission_classes = [IsAuthenticated]

    def post(self, request, dispute_id):
        from rest_framework.parsers import MultiPartParser
        from documents.views import _safe_save
        from documents.services.document_service import DocumentService
        from core.db.connection import get_db
        from bson import ObjectId
        from datetime import datetime, timezone

        db = get_db()
        dispute = db.land_disputes.find_one({"_id": ObjectId(dispute_id)})
        if not dispute:
            return not_found()

        if str(dispute.get("complainant_id", "")) != str(request.user.pk):
            return forbidden("Only the complainant can respond to document requests.")

        request_index = request.data.get("request_index")
        try:
            request_index = int(request_index)
        except (TypeError, ValueError):
            return error("request_index is required.")

        doc_requests = dispute.get("document_requests", [])
        if request_index < 0 or request_index >= len(doc_requests):
            return error("Invalid request_index.")

        doc_req = doc_requests[request_index]
        if doc_req.get("status") == "fulfilled":
            return error("This document request is already fulfilled.")

        file = request.FILES.get("file")
        if not file:
            return error("file is required.")

        doc_type  = request.data.get("document_type", "other").strip()
        parcel_id = str(dispute.get("parcel_id", ""))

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
                title=f"Response to: {doc_req.get('document_name','')}",
                description=f"Citizen response to document request on dispute {dispute.get('dispute_id','')}",
            )
        except ValueError as exc:
            return error(str(exc))

        now = datetime.now(timezone.utc)
        doc_requests[request_index]["status"]           = "fulfilled"
        doc_requests[request_index]["fulfilled_at"]     = now
        doc_requests[request_index]["uploaded_doc_id"]  = doc["_id"]

        db.land_disputes.update_one(
            {"_id": ObjectId(dispute_id)},
            {
                "$set":  {"document_requests": doc_requests, "updated_at": now},
                "$push": {"document_ids": ObjectId(doc["_id"])},
            }
        )

        # History entry
        db.dispute_history.insert_one({
            "dispute_id":     ObjectId(dispute_id),
            "previous_status": dispute.get("status", ""),
            "new_status":     dispute.get("status", ""),
            "changed_by":     ObjectId(str(request.user.pk)),
            "public_remarks": f"Citizen submitted '{doc_req.get('document_name','')}' in response to document request.",
            "changed_at":     now,
        })

        # Notify the requesting officer (fall back to last updater)
        notify_target = doc_req.get("requested_by") or dispute.get("updated_by")
        if notify_target:
            db.notifications.insert_one({
                "user_id":   ObjectId(str(notify_target)),
                "title":     "Citizen Uploaded Requested Document",
                "message":   f"The complainant uploaded '{doc_req.get('document_name','')}' for dispute {dispute.get('dispute_id','')}.",
                "ref_type":  "dispute",
                "ref_id":     dispute_id,
                "is_read":    False,
                "created_at": now,
            })

        return created(data=doc, message=f"Document submitted successfully.")
