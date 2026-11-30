"""
Document service — stores land document metadata in MongoDB.
Actual file bytes are stored on disk (MEDIA_ROOT) or cloud storage.
"""

import logging
import os
from datetime import datetime, timezone
from typing import Optional

from bson import ObjectId

from core.db.connection import get_db
from core.utils.serializers import mongo_doc_to_dict

logger = logging.getLogger(__name__)


class DocumentService:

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
    ) -> dict:
        db = get_db()
        now = datetime.now(timezone.utc)
        doc = {
            "parcel_id": ObjectId(parcel_id),
            "uploaded_by": ObjectId(uploaded_by),
            "document_type": document_type,
            "original_filename": original_filename,
            "stored_path": stored_path,
            "mime_type": mime_type,
            "file_size_bytes": file_size_bytes,
            "description": description,
            "is_verified": False,
            "created_at": now,
        }
        result = db.land_documents.insert_one(doc)
        return mongo_doc_to_dict(db.land_documents.find_one({"_id": result.inserted_id}))

    @staticmethod
    def list_documents(
        parcel_id: Optional[str] = None,
        document_type: Optional[str] = None,
        page: int = 1,
        page_size: int = 20,
    ) -> dict:
        db = get_db()
        query = {}
        if parcel_id:
            query["parcel_id"] = ObjectId(parcel_id)
        if document_type:
            query["document_type"] = document_type
        total = db.land_documents.count_documents(query)
        skip = (page - 1) * page_size
        docs = list(
            db.land_documents.find(query)
            .sort("created_at", -1)
            .skip(skip)
            .limit(page_size)
        )
        return {
            "results": [mongo_doc_to_dict(d) for d in docs],
            "total": total,
            "page": page,
            "page_size": page_size,
        }

    @staticmethod
    def get_document(doc_id: str) -> Optional[dict]:
        db = get_db()
        doc = db.land_documents.find_one({"_id": ObjectId(doc_id)})
        return mongo_doc_to_dict(doc) if doc else None

    @staticmethod
    def verify_document(doc_id: str, verified_by: str) -> dict:
        db = get_db()
        db.land_documents.update_one(
            {"_id": ObjectId(doc_id)},
            {
                "$set": {
                    "is_verified": True,
                    "verified_by": ObjectId(verified_by),
                    "verified_at": datetime.now(timezone.utc),
                }
            },
        )
        return mongo_doc_to_dict(db.land_documents.find_one({"_id": ObjectId(doc_id)}))

    @staticmethod
    def delete_document(doc_id: str, deleted_by: str) -> bool:
        """Soft-delete by marking deleted, do not remove the file immediately."""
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
