"""Survey API views."""

from datetime import datetime
from rest_framework.views import APIView
from rest_framework.permissions import IsAuthenticated

from surveys.services.survey_service import SurveyService
from accounts.permissions import IsRevenueOfficer, IsSurveyor
from core.utils.responses import success, created, error, not_found


class AssignmentListView(APIView):
    permission_classes = [IsAuthenticated]

    def get(self, request):
        params = request.query_params
        # Surveyors see only their own assignments
        surveyor_id = None
        if request.user.role == "surveyor":
            surveyor_id = str(request.user.pk)
        else:
            surveyor_id = params.get("surveyor_id")

        # District scoping for DC
        parcel_ids = None
        role = request.user.role
        if role in ("revenue_officer", "district_collector"):
            from accounts.permissions import officer_assigned_district_ids
            from core.db.connection import get_db as _get_db
            _db = _get_db()
            districts = officer_assigned_district_ids(request.user)
            if districts:
                block_ids = [b["_id"] for b in _db.blocks.find({"district_id": {"$in": districts}}, {"_id": 1})]
                vill_ids  = [v["_id"] for v in _db.villages.find({"block_id": {"$in": block_ids}}, {"_id": 1})]
                parcel_ids = [p["_id"] for p in _db.land_parcels.find({"village_id": {"$in": vill_ids}}, {"_id": 1})]
            elif role == "district_collector":
                parcel_ids = []

        is_overdue = None
        if params.get("overdue") in ("true", "1"):
            is_overdue = True

        result = SurveyService.list_assignments(
            surveyor_id=surveyor_id,
            status=params.get("status"),
            parcel_ids=parcel_ids,
            is_overdue=is_overdue,
            page=int(params.get("page", 1)),
            page_size=int(params.get("page_size", 20)),
        )
        return success(data=result)

    def post(self, request):
        if not request.user.has_role("revenue_officer", "district_collector", "admin"):
            from core.utils.responses import forbidden
            return forbidden()
        d = request.data
        required = ["parcel_id", "surveyor_id", "due_date"]
        missing = [f for f in required if not d.get(f)]
        if missing:
            return error(f"Missing fields: {', '.join(missing)}")
        try:
            due_date = datetime.fromisoformat(d["due_date"])
        except ValueError:
            return error("due_date must be ISO-8601 format.")
        try:
            assignment = SurveyService.create_assignment(
                parcel_id=d["parcel_id"],
                surveyor_id=d["surveyor_id"],
                assigned_by=str(request.user.pk),
                due_date=due_date,
                notes=d.get("notes", ""),
            )
            return created(data=assignment, message="Survey assignment created.")
        except ValueError as exc:
            return error(str(exc))


class SurveyRecordListView(APIView):
    permission_classes = [IsAuthenticated]

    def get(self, request):
        params = request.query_params
        result = SurveyService.list_survey_records(
            parcel_id=params.get("parcel_id"),
            surveyor_id=params.get("surveyor_id"),
            review_status=params.get("review_status"),
            page=int(params.get("page", 1)),
            page_size=int(params.get("page_size", 20)),
        )
        return success(data=result)

    def post(self, request):
        if not request.user.has_role("surveyor", "admin"):
            from core.utils.responses import forbidden
            return forbidden()
        d = request.data
        required = ["assignment_id", "parcel_id", "proposed_geometry"]
        missing = [f for f in required if not d.get(f)]
        if missing:
            return error(f"Missing fields: {', '.join(missing)}")
        try:
            record = SurveyService.submit_survey(
                assignment_id=d["assignment_id"],
                parcel_id=d["parcel_id"],
                surveyor_id=str(request.user.pk),
                proposed_geometry=d["proposed_geometry"],
                field_notes=d.get("field_notes", ""),
                equipment_used=d.get("equipment_used", ""),
            )
            return created(data=record, message="Survey submitted. Pending officer review.")
        except ValueError as exc:
            return error(str(exc))


class SurveyRecordDetailView(APIView):
    permission_classes = [IsAuthenticated]

    def get(self, request, survey_id):
        record = SurveyService.get_survey_record(survey_id)
        if not record:
            return not_found("Survey record not found.")
        return success(data=record)


class ApproveSurveyView(APIView):
    permission_classes = [IsAuthenticated, IsRevenueOfficer]

    def post(self, request, survey_id):
        try:
            record = SurveyService.approve_survey(
                survey_object_id=survey_id,
                approved_by=str(request.user.pk),
            )
            return success(data=record, message="Survey approved and parcel geometry updated.")
        except ValueError as exc:
            return error(str(exc))
