"""
Land dispute service — full lifecycle with history tracking.

Status lifecycle:
  open → under_investigation → resolved → closed

History: every status change appended to dispute_history collection.
Remarks: internal_remarks (officer-only) separated from public_remarks.
"""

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
        dispute_id  = generate_dispute_id()
        tracking_id = generate_tracking_id("dispute")
        now = datetime.now(timezone.utc)

        doc = {
            "dispute_id":    dispute_id,
            "tracking_id":   tracking_id,
            "parcel_id":     ObjectId(parcel_id),
            "complainant_id":ObjectId(complainant_id),
            "respondent_id": ObjectId(respondent_id),
            "dispute_type":  dispute_type,
            "description":   description,
            "document_ids":  [ObjectId(d) for d in (document_ids or [])],
            "status":        "open",
            # Separate public and internal remarks
            "public_remarks":    "",
            "internal_remarks":  "",
            "filed_at":      now,
            "updated_at":    now,
        }
        result = db.land_disputes.insert_one(doc)

        # Initial history entry
        db.dispute_history.insert_one({
            "dispute_id":     result.inserted_id,
            "previous_status": None,
            "new_status":     "open",
            "changed_by":     ObjectId(complainant_id),
            "public_remarks": "Dispute filed.",
            "internal_remarks": "",
            "changed_at":     now,
        })

        # Mark parcel as disputed
        db.land_parcels.update_one(
            {"_id": ObjectId(parcel_id)},
            {"$set": {"status": "disputed", "updated_at": now}},
        )

        # Notify respondent
        db.notifications.insert_one({
            "user_id":    ObjectId(respondent_id),
            "title":      "Land Dispute Filed",
            "message":    f"A dispute has been filed concerning parcel. Dispute ID: {dispute_id}",
            "ref_type":   "dispute",
            "ref_id":     str(result.inserted_id),
            "is_read":    False,
            "created_at": now,
        })

        return mongo_doc_to_dict(db.land_disputes.find_one({"_id": result.inserted_id}))

    @staticmethod
    def list_disputes(
        status: Optional[str] = None,
        parcel_id: Optional[str] = None,
        complainant_id: Optional[str] = None,
        dispute_type: Optional[str] = None,
        village_id: Optional[str] = None,
        escalated: Optional[bool] = None,
        parcel_ids: Optional[list] = None,
        submitted_from: Optional[str] = None,
        submitted_to: Optional[str] = None,
        search: Optional[str] = None,
        page: int = 1,
        page_size: int = 20,
    ) -> dict:
        from datetime import datetime
        db = get_db()
        query = {}
        if status:
            query["status"] = status
        if dispute_type:
            query["dispute_type"] = dispute_type
        if parcel_id:
            try:
                query["parcel_id"] = ObjectId(parcel_id)
            except Exception:
                parcel = db.land_parcels.find_one({"parcel_id": parcel_id})
                if parcel:
                    query["parcel_id"] = parcel["_id"]
                else:
                    return {"results": [], "total": 0, "page": page, "page_size": page_size}
        elif village_id:
            try:
                vil = db.villages.find_one({"_id": ObjectId(village_id)})
                if vil:
                    pids = [p["_id"] for p in db.land_parcels.find({"village_id": vil["_id"]}, {"_id": 1})]
                    query["parcel_id"] = {"$in": pids} if pids else "___none___"
            except Exception:
                pass
        elif parcel_ids is not None:
            query["parcel_id"] = {"$in": parcel_ids} if parcel_ids else "___none___"
        if complainant_id:
            query["complainant_id"] = ObjectId(complainant_id)
        if escalated is True:
            query["escalation_level"] = {"$gte": 1}
        elif escalated is False:
            query["$or"] = [{"escalation_level": {"$exists": False}},
                            {"escalation_level": {"$lte": 0}}]
        try:
            if submitted_from:
                query.setdefault("filed_at", {})["$gte"] = datetime.fromisoformat(submitted_from)
            if submitted_to:
                query.setdefault("filed_at", {})["$lte"] = datetime.fromisoformat(submitted_to)
        except ValueError:
            pass
        if search:
            query["dispute_id"] = {"$regex": search, "$options": "i"}

        total = db.land_disputes.count_documents(query)
        skip  = (page - 1) * page_size
        docs  = list(db.land_disputes.find(query).sort("filed_at", -1).skip(skip).limit(page_size))
        return {
            "results":   [mongo_doc_to_dict(d) for d in docs],
            "total":     total,
            "page":      page,
            "page_size": page_size,
        }

    @staticmethod
    def get_dispute(dispute_id: str, include_internal: bool = False) -> Optional[dict]:
        db = get_db()
        doc = db.land_disputes.find_one({"_id": ObjectId(dispute_id)})
        if not doc:
            return None
        result = mongo_doc_to_dict(doc)
        # Strip internal_remarks for public/citizen view
        if not include_internal:
            result.pop("internal_remarks", None)
        return result

    @staticmethod
    def update_status(
        dispute_id: str,
        new_status: str,
        updated_by: str,
        public_remarks: str = "",
        internal_remarks: str = "",
    ) -> dict:
        allowed = {"open", "under_investigation", "resolved", "closed"}
        if new_status not in allowed:
            raise ValueError(f"Invalid status: {new_status}")
        if new_status in ("resolved", "closed") and not public_remarks.strip():
            raise ValueError("Public remarks are required when resolving or closing a dispute.")

        db = get_db()
        dispute = db.land_disputes.find_one({"_id": ObjectId(dispute_id)})
        if not dispute:
            raise ValueError("Dispute not found.")

        # Self-action prevention
        if str(dispute.get("complainant_id", "")) == str(updated_by):
            raise PermissionError(
                "The complainant cannot update the status of their own dispute."
            )

        previous_status = dispute.get("status")
        now = datetime.now(timezone.utc)

        db.land_disputes.update_one(
            {"_id": ObjectId(dispute_id)},
            {
                "$set": {
                    "status":           new_status,
                    "updated_by":       ObjectId(updated_by),
                    "public_remarks":   public_remarks,
                    "internal_remarks": internal_remarks,
                    "updated_at":       now,
                }
            },
        )

        # Append to dispute_history
        db.dispute_history.insert_one({
            "dispute_id":      ObjectId(dispute_id),
            "previous_status": previous_status,
            "new_status":      new_status,
            "changed_by":      ObjectId(updated_by),
            "public_remarks":  public_remarks,
            "internal_remarks": internal_remarks,
            "changed_at":      now,
        })

        if new_status in ("resolved", "closed"):
            db.land_parcels.update_one(
                {"_id": dispute["parcel_id"]},
                {"$set": {"status": "active", "updated_at": now}},
            )
            # Notify complainant (only public remarks, never internal)
            db.notifications.insert_one({
                "user_id":    dispute.get("complainant_id"),
                "title":      f"Dispute {new_status.title()}",
                "message":    f"Your dispute {dispute.get('dispute_id','')} has been {new_status}. {public_remarks}",
                "ref_type":   "dispute",
                "ref_id":     dispute_id,
                "is_read":    False,
                "created_at": now,
            })

        return mongo_doc_to_dict(db.land_disputes.find_one({"_id": ObjectId(dispute_id)}))

    @staticmethod
    def get_history(dispute_id: str, include_internal: bool = False) -> list:
        """Return status change history. Strips internal_remarks unless authorized."""
        db = get_db()
        docs = list(
            db.dispute_history.find({"dispute_id": ObjectId(dispute_id)})
            .sort("changed_at", 1)
        )
        results = [mongo_doc_to_dict(d) for d in docs]
        if not include_internal:
            for r in results:
                r.pop("internal_remarks", None)
        return results
