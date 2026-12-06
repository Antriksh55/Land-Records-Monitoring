"""
Land Parcel service — CRUD and search operations on land_parcels collection.
All geometry stored as GeoJSON with EPSG:4326 (lon, lat) coordinates.
"""

import logging
from datetime import datetime, timezone
from typing import Optional

from bson import ObjectId
from core.db.connection import get_db
from core.utils.serializers import mongo_doc_to_dict
from core.utils.id_generator import generate_parcel_id

logger = logging.getLogger(__name__)


class ParcelService:

    # ── Create ────────────────────────────────────────────────────────────

    @staticmethod
    def create_parcel(
        village_id: str,
        survey_number: str,
        geometry: dict,
        area_sqm: float,
        land_use_code: str,
        owner_id: str,
        state_code: str = "XX",
        khata_number: str = "",
        notes: str = "",
    ) -> dict:
        db = get_db()

        # Prevent duplicate survey number within the same village
        if db.land_parcels.find_one(
            {"village_id": ObjectId(village_id), "survey_number": survey_number}
        ):
            raise ValueError(
                f"Survey number '{survey_number}' already exists in this village."
            )

        parcel_id = generate_parcel_id(state_code)
        now = datetime.now(timezone.utc)

        doc = {
            "parcel_id": parcel_id,
            "village_id": ObjectId(village_id),
            "survey_number": survey_number,
            "khata_number": khata_number,
            "geometry": geometry,          # GeoJSON Polygon / MultiPolygon
            "area_sqm": area_sqm,
            "land_use_code": land_use_code,
            "status": "active",
            "current_owner_id": ObjectId(owner_id),
            "notes": notes,
            "created_at": now,
            "updated_at": now,
        }
        result = db.land_parcels.insert_one(doc)
        return mongo_doc_to_dict(db.land_parcels.find_one({"_id": result.inserted_id}))

    # ── Read ──────────────────────────────────────────────────────────────

    @staticmethod
    def get_by_id(parcel_id: str) -> Optional[dict]:
        db = get_db()
        doc = db.land_parcels.find_one({"_id": ObjectId(parcel_id)})
        return mongo_doc_to_dict(doc) if doc else None

    @staticmethod
    def get_by_parcel_id(parcel_id: str) -> Optional[dict]:
        """Lookup by human-readable parcel_id string (e.g. PARCEL-MH-2024-000001)."""
        db = get_db()
        doc = db.land_parcels.find_one({"parcel_id": parcel_id})
        return mongo_doc_to_dict(doc) if doc else None

    @staticmethod
    def search_parcels(
        village_id: Optional[str] = None,
        survey_number: Optional[str] = None,
        status: Optional[str] = None,
        owner_id: Optional[str] = None,
        page: int = 1,
        page_size: int = 20,
    ) -> dict:
        db = get_db()
        query = {}
        if village_id:
            query["village_id"] = ObjectId(village_id)
        if survey_number:
            query["survey_number"] = {"$regex": survey_number, "$options": "i"}
        if status:
            query["status"] = status
        if owner_id:
            query["current_owner_id"] = ObjectId(owner_id)

        total = db.land_parcels.count_documents(query)
        skip = (page - 1) * page_size
        docs = list(
            db.land_parcels.find(query)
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

    # ── Update ────────────────────────────────────────────────────────────

    @staticmethod
    def update_parcel_status(parcel_object_id: str, status: str, updated_by: str) -> dict:
        allowed = {"active", "disputed", "under_mutation", "cancelled", "superseded", "archived", "under_correction"}
        if status not in allowed:
            raise ValueError(f"Invalid status '{status}'. Allowed: {allowed}")
        db = get_db()
        parcel = db.land_parcels.find_one({"_id": ObjectId(parcel_object_id)})
        if not parcel:
            raise ValueError("Parcel not found.")

        # Archive previous field values before changing
        now = datetime.now(timezone.utc)
        db.parcel_field_history.insert_one({
            "parcel_id":   ObjectId(parcel_object_id),
            "field_name":  "status",
            "old_value":   parcel.get("status"),
            "new_value":   status,
            "changed_by":  ObjectId(updated_by),
            "changed_at":  now,
        })

        db.land_parcels.update_one(
            {"_id": ObjectId(parcel_object_id)},
            {
                "$set": {
                    "status":            status,
                    "updated_at":        now,
                    "last_updated_by":   ObjectId(updated_by),
                }
            },
        )
        return mongo_doc_to_dict(db.land_parcels.find_one({"_id": ObjectId(parcel_object_id)}))

    @staticmethod
    def update_geometry(
        parcel_object_id: str, new_geometry: dict, area_sqm: float, updated_by: str
    ) -> dict:
        """
        Replace parcel geometry and archive the old geometry to parcel_geometry_history.
        """
        db = get_db()
        parcel = db.land_parcels.find_one({"_id": ObjectId(parcel_object_id)})
        if not parcel:
            raise ValueError("Parcel not found.")

        now = datetime.now(timezone.utc)

        # Archive old geometry
        db.parcel_geometry_history.insert_one(
            {
                "parcel_id": ObjectId(parcel_object_id),
                "geometry": parcel.get("geometry"),
                "area_sqm": parcel.get("area_sqm"),
                "replaced_by": ObjectId(updated_by),
                "recorded_at": now,
            }
        )

        db.land_parcels.update_one(
            {"_id": ObjectId(parcel_object_id)},
            {
                "$set": {
                    "geometry": new_geometry,
                    "area_sqm": area_sqm,
                    "updated_at": now,
                    "last_updated_by": ObjectId(updated_by),
                }
            },
        )
        return mongo_doc_to_dict(db.land_parcels.find_one({"_id": ObjectId(parcel_object_id)}))

    # ── Land-use categories ────────────────────────────────────────────────

    @staticmethod
    def list_land_use_categories() -> list:
        db = get_db()
        return [mongo_doc_to_dict(d) for d in db.land_use_categories.find({}).sort("code", 1)]

    @staticmethod
    def create_land_use_category(code: str, name: str, description: str = "") -> dict:
        db = get_db()
        if db.land_use_categories.find_one({"code": code.upper()}):
            raise ValueError(f"Land-use code already exists: {code}")
        doc = {
            "code": code.upper(),
            "name": name,
            "description": description,
            "created_at": datetime.now(timezone.utc),
        }
        result = db.land_use_categories.insert_one(doc)
        return mongo_doc_to_dict(db.land_use_categories.find_one({"_id": result.inserted_id}))
