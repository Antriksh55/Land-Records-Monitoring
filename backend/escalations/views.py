"""
Escalation API views.
All endpoints reuse existing JWT auth and role-based permissions.
"""

from datetime import datetime, timezone, timedelta
from rest_framework.views import APIView
from rest_framework.permissions import IsAuthenticated

from core.services.escalation_service import get_escalation_summary, get_policies, now_utc
from core.utils.responses import success, error, forbidden, not_found
from core.utils.serializers import mongo_doc_to_dict
from accounts.permissions import IsAdmin, IsRevenueOfficer, IsOfficerOrAdmin, officer_assigned_district_ids
from core.db.connection import get_db
from bson import ObjectId


class EscalationSummaryView(APIView):
    """GET /api/escalations/summary/ — dashboard widget for all officer roles."""
    permission_classes = [IsAuthenticated, IsOfficerOrAdmin]

    def get(self, request):
        days = int(request.query_params.get("days", 30))
        data = get_escalation_summary(
            user_id=str(request.user.pk),
            role=request.user.role,
            days=days,
        )
        # Serialise ObjectIds / datetimes in recent_escalations
        data["recent_escalations"] = [mongo_doc_to_dict(r) for r in data.get("recent_escalations", [])]
        return success(data=data)


class EscalationListView(APIView):
    """GET /api/escalations/ — list escalation history entries."""
    permission_classes = [IsAuthenticated, IsOfficerOrAdmin]

    def get(self, request):
        db = get_db()
        params = request.query_params
        since = now_utc() - timedelta(days=int(params.get("days", 30)))
        query = {"event_timestamp": {"$gte": since}}

        if params.get("app_type"):
            query["application_type"] = params["app_type"]
        if params.get("app_id"):
            query["application_id"] = params["app_id"]

        total = db.escalation_history.count_documents(query)
        page  = int(params.get("page", 1))
        size  = int(params.get("page_size", 20))
        docs  = list(db.escalation_history.find(query)
                     .sort("event_timestamp", -1)
                     .skip((page-1)*size).limit(size))
        return success(data={
            "results":   [mongo_doc_to_dict(d) for d in docs],
            "total":     total,
            "page":      page,
            "page_size": size,
        })


class EscalationHistoryForAppView(APIView):
    """GET /api/escalations/history/<app_id>/ — escalation history for one application."""
    permission_classes = [IsAuthenticated]

    def get(self, request, app_id):
        db = get_db()
        docs = list(db.escalation_history.find({"application_id": app_id})
                    .sort("event_timestamp", 1))
        return success(data=[mongo_doc_to_dict(d) for d in docs])


class OverdueListView(APIView):
    """GET /api/escalations/overdue/ — overdue applications across all types."""
    permission_classes = [IsAuthenticated, IsOfficerOrAdmin]

    def get(self, request):
        db = get_db()
        role = request.user.role

        # Jurisdiction filter
        district_ids = officer_assigned_district_ids(request.user) if role != "admin" else []

        def _parcel_ids_in_jurisdiction():
            if not district_ids:
                return None
            block_ids = [b["_id"] for b in db.blocks.find({"district_id": {"$in": district_ids}}, {"_id": 1})]
            vill_ids  = [v["_id"] for v in db.villages.find({"block_id": {"$in": block_ids}}, {"_id": 1})]
            return [p["_id"] for p in db.land_parcels.find({"village_id": {"$in": vill_ids}}, {"_id": 1})]

        parcel_ids = _parcel_ids_in_jurisdiction()
        parcel_q   = {"parcel_id": {"$in": parcel_ids}} if parcel_ids else {}

        muts  = list(db.mutation_requests.find({**parcel_q, "is_overdue": True, "status": {"$in": ["pending","under_review"]}}).sort("submitted_at", 1).limit(50))
        disps = list(db.land_disputes.find({**parcel_q, "is_overdue": True, "status": {"$in": ["open","under_investigation"]}}).sort("filed_at", 1).limit(50))
        survs = list(db.survey_assignments.find({**parcel_q, "is_overdue": True, "status": "assigned"}).sort("due_date", 1).limit(50))

        return success(data={
            "mutations":  [mongo_doc_to_dict(m) for m in muts],
            "disputes":   [mongo_doc_to_dict(d) for d in disps],
            "surveys":    [mongo_doc_to_dict(s) for s in survs],
            "counts": {
                "mutations": len(muts),
                "disputes":  len(disps),
                "surveys":   len(survs),
                "total":     len(muts) + len(disps) + len(survs),
            },
        })


class PolicyListView(APIView):
    """GET/PATCH /api/escalations/policies/ — view and update deadline policies (admin only)."""
    permission_classes = [IsAuthenticated]

    def get(self, request):
        db = get_db()
        from core.services.escalation_service import _DEFAULT_POLICIES
        active = {d["policy_key"]: d for d in db.deadline_policies.find({"is_active": True})}
        result = []
        for key, default_val in _DEFAULT_POLICIES.items():
            override = active.get(key)
            result.append({
                "policy_key":    key,
                "default_days":  default_val,
                "active_days":   override["value_days"] if override else default_val,
                "is_overridden": key in active,
            })
        return success(data=result)

    def post(self, request):
        if request.user.role != "admin":
            return forbidden("Only admins can update deadline policies.")
        db = get_db()
        key  = request.data.get("policy_key", "").strip()
        days = request.data.get("value_days")
        if not key:
            return error("policy_key is required.")
        try:
            days = int(days)
            if days <= 0:
                raise ValueError
        except (TypeError, ValueError):
            return error("value_days must be a positive integer.")

        db.deadline_policies.update_one(
            {"policy_key": key},
            {"$set": {"policy_key": key, "value_days": days, "is_active": True,
                      "updated_by": str(request.user.pk),
                      "updated_at": now_utc()}},
            upsert=True,
        )
        return success(message=f"Policy '{key}' updated to {days} days.")


class SchedulerHealthView(APIView):
    """GET /api/escalations/scheduler-health/ — last N scheduler runs (admin/officer)."""
    permission_classes = [IsAuthenticated, IsOfficerOrAdmin]

    def get(self, request):
        db = get_db()
        runs = list(db.scheduler_runs.find({}).sort("started_at", -1).limit(10))
        return success(data=[mongo_doc_to_dict(r) for r in runs])
