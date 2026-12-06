"""
MongoDB JSON schema validators for each collection.

Apply via create_collection or collMod.  These are run once at startup
through the management command `init_mongodb`.
"""

from core.db.connection import get_db
import logging

logger = logging.getLogger(__name__)


VALIDATORS = {
    "users": {
        "$jsonSchema": {
            "bsonType": "object",
            "required": ["email", "username", "password_hash", "role", "is_active", "created_at"],
            "properties": {
                "email": {"bsonType": "string"},
                "username": {"bsonType": "string"},
                "password_hash": {"bsonType": "string"},
                "role": {
                    "bsonType": "string",
                    "enum": [
                        "citizen", "surveyor", "revenue_officer",
                        "district_collector", "admin", "viewer"
                    ],
                },
                "is_active": {"bsonType": "bool"},
                "created_at": {"bsonType": "date"},
            },
        }
    },
    "land_parcels": {
        "$jsonSchema": {
            "bsonType": "object",
            "required": ["parcel_id", "village_id", "survey_number", "status", "created_at"],
            "properties": {
                "parcel_id": {"bsonType": "string"},
                "village_id": {"bsonType": "objectId"},
                "survey_number": {"bsonType": "string"},
                "status": {
                    "bsonType": "string",
                    "enum": ["active", "disputed", "under_mutation", "cancelled"],
                },
                "geometry": {
                    "bsonType": "object",
                    "required": ["type", "coordinates"],
                    "properties": {
                        "type": {
                            "bsonType": "string",
                            "enum": ["Point", "Polygon", "MultiPolygon", "LineString"],
                        },
                    },
                },
                "area_sqm": {"bsonType": ["double", "null"]},
                "created_at": {"bsonType": "date"},
            },
        }
    },
    "mutation_requests": {
        "$jsonSchema": {
            "bsonType": "object",
            "required": ["application_id", "parcel_id", "applicant_id", "mutation_type", "status", "submitted_at"],
            "properties": {
                "application_id": {"bsonType": "string"},
                "parcel_id": {"bsonType": "objectId"},
                "applicant_id": {"bsonType": "objectId"},
                "mutation_type": {
                    "bsonType": "string",
                    "enum": [
                        "sale", "inheritance", "gift", "court_order", "partition",
                        "will", "family_settlement", "relinquishment", "land_record_correction"
                    ],
                },
                "status": {
                    "bsonType": "string",
                    "enum": [
                        "pending", "under_review", "approved",
                        "rejected", "withdrawn"
                    ],
                },
                "submitted_at": {"bsonType": "date"},
            },
        }
    },
    "land_disputes": {
        "$jsonSchema": {
            "bsonType": "object",
            "required": ["dispute_id", "parcel_id", "complainant_id", "status", "filed_at"],
            "properties": {
                "dispute_id": {"bsonType": "string"},
                "parcel_id": {"bsonType": "objectId"},
                "complainant_id": {"bsonType": "objectId"},
                "status": {
                    "bsonType": "string",
                    "enum": ["open", "under_investigation", "resolved", "closed"],
                },
                "filed_at": {"bsonType": "date"},
            },
        }
    },
    "survey_records": {
        "$jsonSchema": {
            "bsonType": "object",
            "required": ["survey_id", "assignment_id", "parcel_id", "surveyor_id", "surveyed_at"],
            "properties": {
                "survey_id": {"bsonType": "string"},
                "assignment_id": {"bsonType": "objectId"},
                "parcel_id": {"bsonType": "objectId"},
                "surveyor_id": {"bsonType": "objectId"},
                "surveyed_at": {"bsonType": "date"},
                "proposed_geometry": {
                    "bsonType": "object",
                    "properties": {
                        "type": {"bsonType": "string"},
                        "coordinates": {"bsonType": "array"},
                    },
                },
                "overlap_flags": {"bsonType": ["array", "null"]},
            },
        }
    },
}


def apply_schema_validation() -> None:
    """Apply or update schema validators on all defined collections."""
    db = get_db()
    existing = db.list_collection_names()

    for collection_name, validator in VALIDATORS.items():
        if collection_name not in existing:
            db.create_collection(collection_name, validator=validator)
            logger.info("Created collection with validator: %s", collection_name)
        else:
            db.command(
                "collMod",
                collection_name,
                validator=validator,
                validationLevel="moderate",  # allow existing docs that pre-date schema
                validationAction="warn",      # log but don't reject on mismatch
            )
            logger.info("Updated validator on collection: %s", collection_name)
