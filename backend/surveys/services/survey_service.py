"""
Survey assignment and submission service.

When a surveyor submits a polygon the overlap detection pipeline runs
automatically and the results are stored with the survey record for
officer review.  No parcel geometry is updated automatically.
"""

import logging
from datetime import datetime, timezone
from typing import Optional

from bson import ObjectId

from core.db.connection import get_db
from core.utils.serializers import mongo_doc_to_dict
from core.utils.id_generator import generate_survey_id, generate_assignment_id
from gis_engine.services.geometry_service import calculate_area_sqm, validate_geometry
from gis_engine.services.overlap_service import OverlapService

logger = logging.getLogger(__name__)


class SurveyService:

    # ── Assignments ────────────────────────────────────────────────────────

    @staticmethod
    def create_assignment(
        parcel_id: str,
        surveyor_id: str,
        assigned_by: str,
        due_date: datetime,
        notes: str = "",
    ) -> dict:
        db = get_db()
        assignment_id = generate_assignment_id()
        now = datetime.now(timezone.utc)
        doc = {
            "assignment_id": assignment_id,
            "parcel_id": ObjectId(parcel_id),
            "surveyor_id": ObjectId(surveyor_id),
            "assigned_by": ObjectId(assigned_by),
            "due_date": due_date,
            "notes": notes,
            "status": "assigned",
            "created_at": now,
        }
        result = db.survey_assignments.insert_one(doc)
        return mongo_doc_to_dict(db.survey_assignments.find_one({"_id": result.inserted_id}))

    @staticmethod
    def list_assignments(
        surveyor_id: Optional[str] = None,
        status: Optional[str] = None,
        parcel_ids: Optional[list] = None,
        is_overdue: Optional[bool] = None,
        page: int = 1,
        page_size: int = 20,
    ) -> dict:
        db = get_db()
        query = {}
        if surveyor_id:
            query["surveyor_id"] = ObjectId(surveyor_id)
        if status:
            query["status"] = status
        if parcel_ids is not None:
            query["parcel_id"] = {"$in": parcel_ids} if parcel_ids else "___none___"
        if is_overdue is True:
            query["is_overdue"] = True
        total = db.survey_assignments.count_documents(query)
        skip = (page - 1) * page_size
        docs = list(db.survey_assignments.find(query).sort("created_at", -1).skip(skip).limit(page_size))
        return {
            "results": [mongo_doc_to_dict(d) for d in docs],
            "total": total,
            "page": page,
            "page_size": page_size,
        }

    # ── Survey Records ─────────────────────────────────────────────────────

    @staticmethod
    def submit_survey(
        assignment_id: str,
        parcel_id: str,
        surveyor_id: str,
        proposed_geometry: dict,
        field_notes: str = "",
        equipment_used: str = "",
    ) -> dict:
        """
        Submit a survey result.
        1. Validates geometry.
        2. Calculates area using PyProj.
        3. Runs overlap detection.
        4. Stores results for officer review.
        """
        db = get_db()

        # Step 1 — validate
        validation = validate_geometry(proposed_geometry)
        if not validation["valid"]:
            raise ValueError(f"Invalid geometry: {validation['reason']}")

        # Step 2 — area
        area_sqm = calculate_area_sqm(proposed_geometry)

        # Step 3 — overlap check
        overlap_result = OverlapService.check_overlaps(
            new_geometry=proposed_geometry,
            exclude_parcel_id=parcel_id,
        )

        survey_id = generate_survey_id()
        now = datetime.now(timezone.utc)

        doc = {
            "survey_id": survey_id,
            "assignment_id": ObjectId(assignment_id),
            "parcel_id": ObjectId(parcel_id),
            "surveyor_id": ObjectId(surveyor_id),
            "proposed_geometry": proposed_geometry,
            "proposed_area_sqm": round(area_sqm, 4),
            "field_notes": field_notes,
            "equipment_used": equipment_used,
            "overlap_flags": overlap_result["overlaps"],
            "has_conflicts": overlap_result["has_conflicts"],
            "review_status": "pending_review",
            "surveyed_at": now,
        }
        result = db.survey_records.insert_one(doc)

        # Update assignment status
        db.survey_assignments.update_one(
            {"_id": ObjectId(assignment_id)},
            {"$set": {"status": "submitted", "submitted_at": now}},
        )

        return mongo_doc_to_dict(db.survey_records.find_one({"_id": result.inserted_id}))

    @staticmethod
    def list_survey_records(
        parcel_id: Optional[str] = None,
        surveyor_id: Optional[str] = None,
        review_status: Optional[str] = None,
        page: int = 1,
        page_size: int = 20,
    ) -> dict:
        db = get_db()
        query = {}
        if parcel_id:
            query["parcel_id"] = ObjectId(parcel_id)
        if surveyor_id:
            query["surveyor_id"] = ObjectId(surveyor_id)
        if review_status:
            query["review_status"] = review_status
        total = db.survey_records.count_documents(query)
        skip = (page - 1) * page_size
        docs = list(db.survey_records.find(query).sort("surveyed_at", -1).skip(skip).limit(page_size))
        return {
            "results": [mongo_doc_to_dict(d) for d in docs],
            "total": total,
            "page": page,
            "page_size": page_size,
        }

    @staticmethod
    def get_survey_record(survey_object_id: str) -> Optional[dict]:
        db = get_db()
        doc = db.survey_records.find_one({"_id": ObjectId(survey_object_id)})
        return mongo_doc_to_dict(doc) if doc else None

    @staticmethod
    def approve_survey(survey_object_id: str, approved_by: str) -> dict:
        """
        Officer approves a survey — updates the parcel geometry.
        Uses ParcelService.update_geometry which archives the old geometry.
        Self-approval is blocked: the surveyor who submitted cannot approve.
        """
        db = get_db()
        survey = db.survey_records.find_one({"_id": ObjectId(survey_object_id)})
        if not survey:
            raise ValueError("Survey record not found.")
        if survey.get("review_status") != "pending_review":
            raise ValueError("Survey is not in pending_review state.")

        # ── Maker-checker: surveyor cannot approve their own submission ──────
        if str(survey.get("surveyor_id", "")) == str(approved_by):
            raise PermissionError(
                "The surveyor who submitted this survey cannot approve it. "
                "A different authorized officer must review it."
            )

        from land_records.services.parcel_service import ParcelService
        ParcelService.update_geometry(
            parcel_object_id=str(survey["parcel_id"]),
            new_geometry=survey["proposed_geometry"],
            area_sqm=survey["proposed_area_sqm"],
            updated_by=approved_by,
        )

        now = datetime.now(timezone.utc)
        db.survey_records.update_one(
            {"_id": ObjectId(survey_object_id)},
            {
                "$set": {
                    "review_status": "approved",
                    "approved_by": ObjectId(approved_by),
                    "approved_at": now,
                }
            },
        )
        db.survey_assignments.update_one(
            {"_id": survey["assignment_id"]},
            {"$set": {"status": "completed", "completed_at": now}},
        )
        # Notify surveyor
        db.notifications.insert_one({
            "user_id": survey["surveyor_id"],
            "title": "Survey Approved",
            "message": f"Your survey {survey.get('survey_id','')} has been approved.",
            "ref_type": "survey",
            "ref_id": survey_object_id,
            "is_read": False,
            "created_at": now,
        })
        return mongo_doc_to_dict(db.survey_records.find_one({"_id": ObjectId(survey_object_id)}))
