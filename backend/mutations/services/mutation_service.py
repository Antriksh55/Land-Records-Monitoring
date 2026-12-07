"""
Mutation request service.

A mutation is a change of ownership recorded in the official register.
Workflow: pending → under_review → approved / rejected

On approval:
  - Calls OwnershipService.transfer_ownership (archives old, creates new)
  - Updates parcel status back to 'active'
  - Appends a mutation_history record
  - Previous ownership is NEVER overwritten
"""

import logging
from datetime import datetime, timezone
from typing import Optional

from bson import ObjectId

from core.db.connection import get_db, get_client
from core.utils.serializers import mongo_doc_to_dict
from core.utils.id_generator import generate_application_id, generate_tracking_id

logger = logging.getLogger(__name__)


def _notify(db, user_id: str, title: str, message: str, ref_type: str, ref_id: str):
    """Insert a notification for the given user."""
    from datetime import datetime, timezone
    try:
        db.notifications.insert_one({
            "user_id": ObjectId(user_id),
            "title": title,
            "message": message,
            "ref_type": ref_type,
            "ref_id": ref_id,
            "is_read": False,
            "created_at": datetime.now(timezone.utc),
        })
    except Exception:
        pass


class MutationService:

    @staticmethod
    def submit_mutation(
        parcel_id: str,
        applicant_id: str,
        mutation_type: str,
        new_owner_id: str,
        deed_reference: str,
        transaction_date: datetime,
        documents: list = None,
        remarks: str = "",
        form_answers: dict = None,
        type_specific_data: dict = None,
    ) -> dict:
        ALLOWED_TYPES = {
            "sale", "inheritance", "gift", "court_order", "partition",
            "will", "family_settlement", "relinquishment", "land_record_correction"
        }
        if mutation_type not in ALLOWED_TYPES:
            raise ValueError(f"Invalid mutation_type '{mutation_type}'. Allowed: {ALLOWED_TYPES}")

        db = get_db()
        application_id = generate_application_id("MUT")
        tracking_id = generate_tracking_id("mutation")
        now = datetime.now(timezone.utc)

        doc = {
            "application_id": application_id,
            "tracking_id": tracking_id,
            "parcel_id": ObjectId(parcel_id),
            "applicant_id": ObjectId(applicant_id),
            "mutation_type": mutation_type,
            "new_owner_id": ObjectId(new_owner_id) if new_owner_id else None,
            "deed_reference": deed_reference,
            "transaction_date": transaction_date,
            "document_ids": [ObjectId(d) for d in (documents or [])],
            "status": "pending",
            "remarks": remarks,
            "form_answers": form_answers or {},          # conditional Q&A
            "type_specific_data": type_specific_data or {},  # buyer/seller etc
            "submitted_at": now,
            "updated_at": now,
        }
        result = db.mutation_requests.insert_one(doc)

        # Update parcel status
        db.land_parcels.update_one(
            {"_id": ObjectId(parcel_id)},
            {"$set": {"status": "under_mutation", "updated_at": now}},
        )

        # Initial history entry
        db.mutation_history.insert_one({
            "mutation_id": result.inserted_id,
            "status": "pending",
            "changed_by": ObjectId(applicant_id),
            "remarks": "Mutation submitted",
            "changed_at": now,
        })

        return mongo_doc_to_dict(db.mutation_requests.find_one({"_id": result.inserted_id}))

    @staticmethod
    def list_mutations(
        status: Optional[str] = None,
        parcel_id: Optional[str] = None,
        applicant_id: Optional[str] = None,
        mutation_type: Optional[str] = None,
        village_id: Optional[str] = None,
        escalated: Optional[bool] = None,
        parcel_ids: Optional[list] = None,   # jurisdiction scope
        submitted_from: Optional[str] = None,
        submitted_to: Optional[str] = None,
        search: Optional[str] = None,
        page: int = 1,
        page_size: int = 20,
    ) -> dict:
        db = get_db()
        query = {}
        if status:
            query["status"] = status
        if mutation_type:
            query["mutation_type"] = mutation_type
        if parcel_id:
            query["parcel_id"] = ObjectId(parcel_id)
        elif village_id:
            vil = db.villages.find_one({"_id": ObjectId(village_id)})
            if vil:
                pids = [p["_id"] for p in db.land_parcels.find({"village_id": vil["_id"]}, {"_id": 1})]
                query["parcel_id"] = {"$in": pids} if pids else "___none___"
            else:
                return {"results": [], "total": 0, "page": page, "page_size": page_size}
        elif parcel_ids is not None:
            query["parcel_id"] = {"$in": parcel_ids} if parcel_ids else "___none___"
        if applicant_id:
            query["applicant_id"] = ObjectId(applicant_id)
        if escalated is True:
            query["escalation_level"] = {"$gte": 1}
        elif escalated is False:
            query["$or"] = [{"escalation_level": {"$exists": False}},
                            {"escalation_level": {"$lte": 0}}]
        try:
            if submitted_from:
                query.setdefault("submitted_at", {})["$gte"] = datetime.fromisoformat(submitted_from)
            if submitted_to:
                query.setdefault("submitted_at", {})["$lte"] = datetime.fromisoformat(submitted_to)
        except ValueError:
            pass
        if search:
            query["application_id"] = {"$regex": search, "$options": "i"}

        total = db.mutation_requests.count_documents(query)
        skip = (page - 1) * page_size
        docs = list(db.mutation_requests.find(query).sort("submitted_at", -1).skip(skip).limit(page_size))
        return {
            "results": [mongo_doc_to_dict(d) for d in docs],
            "total": total,
            "page": page,
            "page_size": page_size,
        }

    @staticmethod
    def get_mutation(mutation_object_id: str) -> Optional[dict]:
        db = get_db()
        doc = db.mutation_requests.find_one({"_id": ObjectId(mutation_object_id)})
        return mongo_doc_to_dict(doc) if doc else None

    @staticmethod
    def review_mutation(
        mutation_object_id: str,
        new_status: str,
        reviewed_by: str,
        remarks: str = "",
    ) -> dict:
        allowed = {"under_review", "approved", "rejected", "withdrawn"}
        if new_status not in allowed:
            raise ValueError(f"Invalid status '{new_status}'.")

        # Reject requires a reason
        if new_status == "rejected" and not remarks.strip():
            raise ValueError("A rejection reason is required when rejecting a mutation.")

        db = get_db()
        mutation = db.mutation_requests.find_one({"_id": ObjectId(mutation_object_id)})
        if not mutation:
            raise ValueError("Mutation request not found.")
        if mutation["status"] in ("approved", "rejected"):
            raise ValueError(f"Mutation is already {mutation['status']}.")

        # ── MAKER-CHECKER: Prevent self-approval ──────────────────────────────
        applicant_id = str(mutation.get("applicant_id", ""))
        if applicant_id == str(reviewed_by):
            raise PermissionError(
                "Self-approval is not permitted. The person who submitted this "
                "mutation cannot approve or reject it."
            )

        # ── Conflict of interest flag ─────────────────────────────────────────
        if mutation.get("conflict_of_interest_flag") and new_status == "approved":
            raise PermissionError(
                "A conflict of interest has been flagged on this mutation. "
                "It must be reassigned before approval."
            )

        now = datetime.now(timezone.utc)

        db.mutation_requests.update_one(
            {"_id": ObjectId(mutation_object_id)},
            {
                "$set": {
                    "status": new_status,
                    "reviewed_by": ObjectId(reviewed_by),
                    "reviewed_at": now,
                    "updated_at": now,
                    "decision_remarks": remarks,
                }
            },
        )

        db.mutation_history.insert_one({
            "mutation_id": ObjectId(mutation_object_id),
            "status": new_status,
            "changed_by": ObjectId(reviewed_by),
            "remarks": remarks,
            "changed_at": now,
        })

        if new_status == "approved":
            # Transfer ownership (archives old record)
            from ownership.services.ownership_service import OwnershipService
            OwnershipService.transfer_ownership(
                parcel_object_id=str(mutation["parcel_id"]),
                new_owner_id=str(mutation["new_owner_id"]),
                transfer_type=mutation["mutation_type"],
                deed_reference=mutation["deed_reference"],
                transfer_date=mutation.get("transaction_date", now),
                transferred_by=reviewed_by,
                remarks=f"Mutation {mutation['application_id']} approved.",
            )
            # Restore parcel to active
            db.land_parcels.update_one(
                {"_id": mutation["parcel_id"]},
                {"$set": {"status": "active", "updated_at": now}},
            )
            # Notify applicant
            _notify(db, str(mutation["applicant_id"]),
                    "Mutation Approved",
                    f"Your mutation request {mutation.get('application_id','')} has been approved.",
                    "mutation", mutation_object_id)

        elif new_status == "rejected":
            db.land_parcels.update_one(
                {"_id": mutation["parcel_id"]},
                {"$set": {"status": "active", "updated_at": now}},
            )
            _notify(db, str(mutation["applicant_id"]),
                    "Mutation Rejected",
                    f"Your mutation request {mutation.get('application_id','')} was rejected. Reason: {remarks}",
                    "mutation", mutation_object_id)

        return mongo_doc_to_dict(db.mutation_requests.find_one({"_id": ObjectId(mutation_object_id)}))

    @staticmethod
    def get_mutation_history(mutation_object_id: str) -> list:
        db = get_db()
        docs = list(
            db.mutation_history.find({"mutation_id": ObjectId(mutation_object_id)})
            .sort("changed_at", 1)
        )
        return [mongo_doc_to_dict(d) for d in docs]
