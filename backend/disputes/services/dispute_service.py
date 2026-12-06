"""Land dispute service."""

import logging
from datetime import datetime, timezone
from typing import Optional

from bson import ObjectId

from core.db.connection import get_db
from core.utils.serializers import mongo_doc_to_dict
from core.utils.id_generator import generate_dispute_id, generate_tracking_id

logger = logging.getLogger(__name__)


class DisputeService:

    @staticmethod
    def file_dispute(
        parcel_id: str,
        complainant_id: str,
        respondent_id: str,
        dispute_type: str,
        description: str,
        document_ids: list = None,
    ) -> dict:
        db = get_db()
        dispute_id = generate_dispute_id()
        tracking_id = generate_tracking_id("dispute")
        now = datetime.now(timezone.utc)
        doc = {
            "dispute_id": dispute_id,
            "tracking_id": tracking_id,
            "parcel_id": ObjectId(parcel_id),
            "complainant_id": ObjectId(complainant_id),
            "respondent_id": ObjectId(respondent_id),
            "dispute_type": dispute_type,
            "description": description,
            "document_ids": [ObjectId(d) for d in (document_ids or [])],
            "status": "open",
            "filed_at": now,
            "updated_at": now,
        }
        result = db.land_disputes.insert_one(doc)
        # Mark parcel as disputed
        db.land_parcels.update_one(
            {"_id": ObjectId(parcel_id)},
            {"$set": {"status": "disputed", "updated_at": now}},
        )
        return mongo_doc_to_dict(db.land_disputes.find_one({"_id": result.inserted_id}))

    @staticmethod
    def list_disputes(
        status: Optional[str] = None,
        parcel_id: Optional[str] = None,
        page: int = 1,
        page_size: int = 20,
    ) -> dict:
        db = get_db()
        query = {}
        if status:
            query["status"] = status
        if parcel_id:
            try:
                query["parcel_id"] = ObjectId(parcel_id)
            except Exception:
                # Try looking up by human-readable parcel_id string
                db2 = get_db()
                parcel = db2.land_parcels.find_one({"parcel_id": parcel_id})
                if parcel:
                    query["parcel_id"] = parcel["_id"]
                else:
                    return {"results": [], "total": 0, "page": page, "page_size": page_size}
        total = db.land_disputes.count_documents(query)
        skip = (page - 1) * page_size
        docs = list(db.land_disputes.find(query).sort("filed_at", -1).skip(skip).limit(page_size))
        return {
            "results": [mongo_doc_to_dict(d) for d in docs],
            "total": total,
            "page": page,
            "page_size": page_size,
        }

    @staticmethod
    def get_dispute(dispute_id: str) -> Optional[dict]:
        db = get_db()
        doc = db.land_disputes.find_one({"_id": ObjectId(dispute_id)})
        return mongo_doc_to_dict(doc) if doc else None

    @staticmethod
    def update_status(dispute_id: str, new_status: str, updated_by: str, remarks: str = "") -> dict:
        allowed = {"open", "under_investigation", "resolved", "closed"}
        if new_status not in allowed:
            raise ValueError(f"Invalid status: {new_status}")
        if new_status in ("resolved", "closed") and not remarks.strip():
            raise ValueError("Remarks are required when resolving or closing a dispute.")
        db = get_db()

        dispute = db.land_disputes.find_one({"_id": ObjectId(dispute_id)})
        if not dispute:
            raise ValueError("Dispute not found.")

        # Self-action prevention: complainant cannot resolve their own dispute
        if str(dispute.get("complainant_id", "")) == str(updated_by):
            raise PermissionError(
                "The complainant cannot update the status of their own dispute."
            )

        now = datetime.now(timezone.utc)
        db.land_disputes.update_one(
            {"_id": ObjectId(dispute_id)},
            {
                "$set": {
                    "status": new_status,
                    "updated_by": ObjectId(updated_by),
                    "remarks": remarks,
                    "updated_at": now,
                }
            },
        )
        # If resolved/closed, restore parcel status
        if new_status in ("resolved", "closed"):
            dispute = db.land_disputes.find_one({"_id": ObjectId(dispute_id)})
            if dispute:
                db.land_parcels.update_one(
                    {"_id": dispute["parcel_id"]},
                    {"$set": {"status": "active", "updated_at": now}},
                )
                # Notify complainant
                db.notifications.insert_one({
                    "user_id": dispute.get("complainant_id"),
                    "title": f"Dispute {new_status.title()}",
                    "message": f"Your dispute {dispute.get('dispute_id','')} has been {new_status}. Remarks: {remarks}",
                    "ref_type": "dispute",
                    "ref_id": dispute_id,
                    "is_read": False,
                    "created_at": now,
                })
        return mongo_doc_to_dict(db.land_disputes.find_one({"_id": ObjectId(dispute_id)}))
