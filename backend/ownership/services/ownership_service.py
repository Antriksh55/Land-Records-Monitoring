"""
Ownership service.

Rules:
- When ownership changes, the existing current record is marked is_current=False.
- The new record is inserted with is_current=True.
- Previous records are NEVER deleted or overwritten.
- Multi-document updates use MongoDB transactions where the deployment supports them.
"""

import logging
from datetime import datetime, timezone
from typing import Optional

from bson import ObjectId
from pymongo import ReturnDocument

from core.db.connection import get_db, get_client
from core.utils.serializers import mongo_doc_to_dict

logger = logging.getLogger(__name__)


class OwnershipService:

    @staticmethod
    def get_current_owner(parcel_object_id: str) -> Optional[dict]:
        db = get_db()
        doc = db.ownership_records.find_one(
            {"parcel_id": ObjectId(parcel_object_id), "is_current": True}
        )
        return mongo_doc_to_dict(doc) if doc else None

    @staticmethod
    def get_ownership_history(parcel_object_id: str) -> list:
        db = get_db()
        docs = list(
            db.ownership_records.find({"parcel_id": ObjectId(parcel_object_id)})
            .sort("acquired_date", -1)
        )
        return [mongo_doc_to_dict(d) for d in docs]

    @staticmethod
    def transfer_ownership(
        parcel_object_id: str,
        new_owner_id: str,
        transfer_type: str,
        deed_reference: str,
        transfer_date: datetime,
        transferred_by: str,
        remarks: str = "",
    ) -> dict:
        """
        Transfer ownership.  Archives previous record, creates a new current record.
        Uses a client session/transaction if the deployment is a replica set.
        """
        db = get_db()
        client = get_client()
        now = datetime.now(timezone.utc)

        def _do_transfer(session=None):
            # Archive existing current record
            db.ownership_records.update_many(
                {"parcel_id": ObjectId(parcel_object_id), "is_current": True},
                {"$set": {"is_current": False, "superseded_at": now}},
                session=session,
            )

            # Insert new current record
            new_record = {
                "parcel_id": ObjectId(parcel_object_id),
                "owner_id": ObjectId(new_owner_id),
                "is_current": True,
                "transfer_type": transfer_type,
                "deed_reference": deed_reference,
                "acquired_date": transfer_date,
                "created_by": ObjectId(transferred_by),
                "remarks": remarks,
                "created_at": now,
            }
            result = db.ownership_records.insert_one(new_record, session=session)

            # Update parcel's current_owner_id
            db.land_parcels.update_one(
                {"_id": ObjectId(parcel_object_id)},
                {
                    "$set": {
                        "current_owner_id": ObjectId(new_owner_id),
                        "updated_at": now,
                    }
                },
                session=session,
            )
            return result.inserted_id

        try:
            with client.start_session() as session:
                with session.start_transaction():
                    inserted_id = _do_transfer(session=session)
        except Exception as exc:
            # If transactions aren't supported (standalone mongod), run without
            logger.warning(
                "Transaction not available (%s). Running ownership transfer without transaction.", exc
            )
            inserted_id = _do_transfer()

        return mongo_doc_to_dict(db.ownership_records.find_one({"_id": inserted_id}))

    @staticmethod
    def create_initial_ownership(
        parcel_object_id: str,
        owner_id: str,
        deed_reference: str,
        acquired_date: datetime,
        created_by: str,
    ) -> dict:
        """Record the first-ever ownership for a newly created parcel."""
        db = get_db()
        if db.ownership_records.find_one({"parcel_id": ObjectId(parcel_object_id)}):
            raise ValueError("Ownership record already exists for this parcel.")

        now = datetime.now(timezone.utc)
        doc = {
            "parcel_id": ObjectId(parcel_object_id),
            "owner_id": ObjectId(owner_id),
            "is_current": True,
            "transfer_type": "initial",
            "deed_reference": deed_reference,
            "acquired_date": acquired_date,
            "created_by": ObjectId(created_by),
            "remarks": "Initial ownership record",
            "created_at": now,
        }
        result = db.ownership_records.insert_one(doc)
        return mongo_doc_to_dict(db.ownership_records.find_one({"_id": result.inserted_id}))
