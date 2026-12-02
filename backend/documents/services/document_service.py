"""
Document service — full lifecycle with approve/reject workflow.

Status lifecycle:
  pending  →  approved  (admin approves)
  pending  →  rejected  (admin rejects with mandatory remarks)

All operations use PyMongo directly — no Django ORM.
"""

import logging
import os
from datetime import datetime, timezone
from typing import Optional

from bson import ObjectId

from core.db.connection import get_db
from core.utils.serializers import mongo_doc_to_dict

logger = logging.getLogger(__name__)

ALLOWED_STATUSES = {"pending", "approved", "rejected"}


class DocumentService:

    # ── Create ────────────────────────────────────────────────────────────

    @staticmethod
    def save_document(
        parcel_id: str,
        uploaded_by: str,
        document_type: str,
        original_filename: str,
        stored_path: str,
        mime_type: str,
        file_size_bytes: int,
        description: str = "",
        title: str = "",
    ) -> dict:
        db = get_db()
        now = datetime.now(timezone.utc)
        doc = {
            "parcel_id":        ObjectId(parcel_id),
            "uploaded_by":      ObjectId(uploaded_by),
            "document_type":    document_type,
            "title":            title or original_filename,
            "original_filename": original_filename,
            "stored_path":      stored_path,
            "mime_type":        mime_type,
            "file_size_bytes":  file_size_bytes,
            "description":      description,
            # Verification fields
            "verification_status": "pending",
            "is_verified":      False,          # kept for backwards compat
            "is_deleted":       False,
            "created_at":       now,
        }
        result = db.land_documents.insert_one(doc)
        return mongo_doc_to_dict(db.land_documents.find_one({"_id": result.inserted_id}))

    # ── Read ──────────────────────────────────────────────────────────────

    @staticmethod
    def list_documents(
        parcel_id: Optional[str] = None,
        document_type: Optional[str] = None,
        uploaded_by: Optional[str] = None,
        verification_status: Optional[str] = None,
        search: Optional[str] = None,
        page: int = 1,
        page_size: int = 20,
    ) -> dict:
        db = get_db()
        query: dict = {"is_deleted": {"$ne": True}}

        if parcel_id:
            # Accept ObjectId or human-readable parcel_id
            try:
                query["parcel_id"] = ObjectId(parcel_id)
            except Exception:
                parcel = db.land_parcels.find_one({"parcel_id": parcel_id})
                if parcel:
                    query["parcel_id"] = parcel["_id"]

        if document_type:
            query["document_type"] = document_type
        if uploaded_by:
            query["uploaded_by"] = ObjectId(uploaded_by)
        if verification_status:
            query["verification_status"] = verification_status
        if search:
            query["$or"] = [
                {"original_filename": {"$regex": search, "$options": "i"}},
                {"title":             {"$regex": search, "$options": "i"}},
                {"description":       {"$regex": search, "$options": "i"}},
            ]

        total = db.land_documents.count_documents(query)
        skip  = (page - 1) * page_size
        docs  = list(
            db.land_documents.find(query)
            .sort("created_at", -1)
            .skip(skip)
            .limit(page_size)
        )

        # Enrich each document with uploader name + parcel info
        enriched = []
        for d in docs:
            item = mongo_doc_to_dict(d)
            item["uploader_name"]   = ""
            item["uploader_email"]  = ""
            item["parcel_id_human"] = ""
            item["survey_number"]   = ""
            item["village_name"]    = ""

            # Uploader
            uid = d.get("uploaded_by")
            if uid:
                profile = db.user_profiles.find_one({"user_id": uid})
                user    = db.users.find_one({"_id": uid})
                if profile:
                    item["uploader_name"]  = profile.get("full_name", "")
                if user:
                    item["uploader_email"] = user.get("email", "")

            # Parcel
            pid = d.get("parcel_id")
            if pid:
                parcel = db.land_parcels.find_one({"_id": pid})
                if parcel:
                    item["parcel_id_human"] = parcel.get("parcel_id", "")
                    item["survey_number"]   = parcel.get("survey_number", "")
                    # Village
                    vid = parcel.get("village_id")
                    if vid:
                        village = db.villages.find_one({"_id": vid})
                        if village:
                            item["village_name"] = village.get("name", "")

            # Verifier name
            if d.get("verified_by"):
                v_profile = db.user_profiles.find_one({"user_id": d["verified_by"]})
                item["verifier_name"] = v_profile.get("full_name", "") if v_profile else ""

            enriched.append(item)

        return {
            "results":   enriched,
            "total":     total,
            "page":      page,
            "page_size": page_size,
        }

    @staticmethod
    def get_document(doc_id: str) -> Optional[dict]:
        db = get_db()
        doc = db.land_documents.find_one({"_id": ObjectId(doc_id)})
        return mongo_doc_to_dict(doc) if doc else None

    # ── Approve ───────────────────────────────────────────────────────────

    @staticmethod
    def approve_document(doc_id: str, verified_by: str) -> dict:
        db = get_db()
        doc = db.land_documents.find_one({"_id": ObjectId(doc_id)})
        if not doc:
            raise ValueError("Document not found.")
        if doc.get("verification_status") == "approved":
            raise ValueError("Document is already approved.")

        now = datetime.now(timezone.utc)
        db.land_documents.update_one(
            {"_id": ObjectId(doc_id)},
            {
                "$set": {
                    "verification_status": "approved",
                    "is_verified":         True,
                    "verified_by":         ObjectId(verified_by),
                    "verified_at":         now,
                    "rejection_reason":    None,
                }
            },
        )

        # Audit log
        db.audit_logs.insert_one({
            "user_id":       verified_by,
            "action":        "PATCH",
            "path":          f"/api/documents/{doc_id}/approve/",
            "resource_type": "documents",
            "resource_id":   doc_id,
            "request_body_summary": {"action": "approve"},
            "status_code":   200,
            "ip_address":    "",
            "timestamp":     now,
        })

        # Notification to uploader
        uploader_id = doc.get("uploaded_by")
        if uploader_id:
            db.notifications.insert_one({
                "user_id":    uploader_id,
                "title":      "Document Approved",
                "message":    f"Your document '{doc.get('original_filename', '')}' has been approved by the administrator.",
                "ref_type":   "document",
                "ref_id":     doc_id,
                "is_read":    False,
                "created_at": now,
            })

        return mongo_doc_to_dict(db.land_documents.find_one({"_id": ObjectId(doc_id)}))

    # ── Reject ────────────────────────────────────────────────────────────

    @staticmethod
    def reject_document(doc_id: str, rejected_by: str, rejection_reason: str) -> dict:
        if not rejection_reason or not rejection_reason.strip():
            raise ValueError("Rejection reason is required.")
        db = get_db()
        doc = db.land_documents.find_one({"_id": ObjectId(doc_id)})
        if not doc:
            raise ValueError("Document not found.")

        now = datetime.now(timezone.utc)
        db.land_documents.update_one(
            {"_id": ObjectId(doc_id)},
            {
                "$set": {
                    "verification_status": "rejected",
                    "is_verified":         False,
                    "verified_by":         ObjectId(rejected_by),
                    "verified_at":         now,
                    "rejection_reason":    rejection_reason.strip(),
                }
            },
        )

        # Audit log
        db.audit_logs.insert_one({
            "user_id":       rejected_by,
            "action":        "PATCH",
            "path":          f"/api/documents/{doc_id}/reject/",
            "resource_type": "documents",
            "resource_id":   doc_id,
            "request_body_summary": {"action": "reject", "reason": rejection_reason[:100]},
            "status_code":   200,
            "ip_address":    "",
            "timestamp":     now,
        })

        # Notification to uploader
        uploader_id = doc.get("uploaded_by")
        if uploader_id:
            db.notifications.insert_one({
                "user_id":    uploader_id,
                "title":      "Document Rejected",
                "message":    f"Your document '{doc.get('original_filename', '')}' was rejected. Reason: {rejection_reason}",
                "ref_type":   "document",
                "ref_id":     doc_id,
                "is_read":    False,
                "created_at": now,
            })

        return mongo_doc_to_dict(db.land_documents.find_one({"_id": ObjectId(doc_id)}))

    # ── Soft delete ───────────────────────────────────────────────────────

    @staticmethod
    def delete_document(doc_id: str, deleted_by: str) -> bool:
        db = get_db()
        result = db.land_documents.update_one(
            {"_id": ObjectId(doc_id)},
            {
                "$set": {
                    "is_deleted": True,
                    "deleted_by": ObjectId(deleted_by),
                    "deleted_at": datetime.now(timezone.utc),
                }
            },
        )
        return result.modified_count > 0

    # ── Stats ─────────────────────────────────────────────────────────────

    @staticmethod
    def get_stats(uploader_id: Optional[str] = None) -> dict:
        db = get_db()
        base: dict = {"is_deleted": {"$ne": True}}
        if uploader_id:
            base["uploaded_by"] = ObjectId(uploader_id)
        return {
            "total":    db.land_documents.count_documents(base),
            "pending":  db.land_documents.count_documents({**base, "verification_status": "pending"}),
            "approved": db.land_documents.count_documents({**base, "verification_status": "approved"}),
            "rejected": db.land_documents.count_documents({**base, "verification_status": "rejected"}),
        }

    # ── Backwards compat stub ─────────────────────────────────────────────

    @staticmethod
    def verify_document(doc_id: str, verified_by: str) -> dict:
        """Legacy alias — approves a document."""
        return DocumentService.approve_document(doc_id, verified_by)
