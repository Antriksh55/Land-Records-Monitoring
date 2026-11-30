"""
Geography service: States, Districts, Blocks, Villages.
"""

import logging
from datetime import datetime, timezone
from typing import Optional

from bson import ObjectId
from core.db.connection import get_db
from core.utils.serializers import mongo_doc_to_dict

logger = logging.getLogger(__name__)


class GeographyService:

    # ── States ─────────────────────────────────────────────────────────────

    @staticmethod
    def list_states() -> list:
        db = get_db()
        return [mongo_doc_to_dict(d) for d in db.states.find({}).sort("name", 1)]

    @staticmethod
    def create_state(state_code: str, name: str, geometry: dict = None) -> dict:
        db = get_db()
        if db.states.find_one({"state_code": state_code.upper()}):
            raise ValueError(f"State code already exists: {state_code}")
        now = datetime.now(timezone.utc)
        doc = {
            "state_code": state_code.upper(),
            "name": name,
            "geometry": geometry,
            "created_at": now,
        }
        result = db.states.insert_one(doc)
        return mongo_doc_to_dict(db.states.find_one({"_id": result.inserted_id}))

    # ── Districts ──────────────────────────────────────────────────────────

    @staticmethod
    def list_districts(state_id: Optional[str] = None) -> list:
        db = get_db()
        query = {}
        if state_id:
            query["state_id"] = ObjectId(state_id)
        return [mongo_doc_to_dict(d) for d in db.districts.find(query).sort("name", 1)]

    @staticmethod
    def create_district(district_code: str, name: str, state_id: str) -> dict:
        db = get_db()
        now = datetime.now(timezone.utc)
        doc = {
            "district_code": district_code.upper(),
            "name": name,
            "state_id": ObjectId(state_id),
            "created_at": now,
        }
        result = db.districts.insert_one(doc)
        return mongo_doc_to_dict(db.districts.find_one({"_id": result.inserted_id}))

    # ── Blocks ─────────────────────────────────────────────────────────────

    @staticmethod
    def list_blocks(district_id: Optional[str] = None) -> list:
        db = get_db()
        query = {}
        if district_id:
            query["district_id"] = ObjectId(district_id)
        return [mongo_doc_to_dict(d) for d in db.blocks.find(query).sort("name", 1)]

    @staticmethod
    def create_block(block_code: str, name: str, district_id: str) -> dict:
        db = get_db()
        now = datetime.now(timezone.utc)
        doc = {
            "block_code": block_code.upper(),
            "name": name,
            "district_id": ObjectId(district_id),
            "created_at": now,
        }
        result = db.blocks.insert_one(doc)
        return mongo_doc_to_dict(db.blocks.find_one({"_id": result.inserted_id}))

    # ── Villages ───────────────────────────────────────────────────────────

    @staticmethod
    def list_villages(block_id: Optional[str] = None) -> list:
        db = get_db()
        query = {}
        if block_id:
            query["block_id"] = ObjectId(block_id)
        return [mongo_doc_to_dict(d) for d in db.villages.find(query).sort("name", 1)]

    @staticmethod
    def get_village(village_id: str) -> Optional[dict]:
        db = get_db()
        doc = db.villages.find_one({"_id": ObjectId(village_id)})
        return mongo_doc_to_dict(doc) if doc else None

    @staticmethod
    def create_village(village_code: str, name: str, block_id: str, geometry: dict = None) -> dict:
        db = get_db()
        now = datetime.now(timezone.utc)
        doc = {
            "village_code": village_code.upper(),
            "name": name,
            "block_id": ObjectId(block_id),
            "geometry": geometry,  # GeoJSON Polygon boundary
            "created_at": now,
        }
        result = db.villages.insert_one(doc)
        return mongo_doc_to_dict(db.villages.find_one({"_id": result.inserted_id}))
