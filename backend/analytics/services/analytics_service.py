"""
Analytics service — MongoDB aggregation pipelines for dashboard metrics.
All metrics come from real database queries. No hardcoded values.
"""

import logging
from datetime import datetime, timezone, timedelta

from core.db.connection import get_db

logger = logging.getLogger(__name__)


class AnalyticsService:

    # ── Admin / General Dashboard ─────────────────────────────────────────────

    @staticmethod
    def dashboard_summary(role: str = "admin", user_id: str = None,
                          district_ids: list = None) -> dict:
        """
        Returns dashboard summary. Scoped by role:
          admin           → all data
          district_collector → their district only
          revenue_officer → their district only
          surveyor        → their assignments only
          citizen         → their own records only
        """
        db = get_db()

        def _parcel_query():
            q = {}
            if district_ids:
                from bson import ObjectId
                block_ids = [b["_id"] for b in db.blocks.find({"district_id": {"$in": district_ids}}, {"_id": 1})]
                vill_ids  = [v["_id"] for v in db.villages.find({"block_id": {"$in": block_ids}}, {"_id": 1})]
                q["village_id"] = {"$in": vill_ids}
            return q

        pq = _parcel_query()

        summary = {
            "total_parcels":               db.land_parcels.count_documents(pq),
            "active_parcels":              db.land_parcels.count_documents({**pq, "status": "active"}),
            "disputed_parcels":            db.land_parcels.count_documents({**pq, "status": "disputed"}),
            "under_mutation":              db.land_parcels.count_documents({**pq, "status": "under_mutation"}),
            "total_mutations_pending":     db.mutation_requests.count_documents({"status": "pending"}),
            "total_disputes_open":         db.land_disputes.count_documents({"status": "open"}),
            "total_surveys_pending_review":db.survey_records.count_documents({"review_status": "pending_review"}),
            "total_users":                 db.users.count_documents({}),
            "total_documents_pending":     db.land_documents.count_documents({"verification_status": "pending", "is_deleted": {"$ne": True}}),
        }

        if role in ("admin", "district_collector"):
            summary["security_alerts_open"] = db.security_alerts.count_documents({"resolved": False})
            summary["total_states"]    = db.states.count_documents({})
            summary["total_districts"] = db.districts.count_documents({})
            summary["total_villages"]  = db.villages.count_documents({})

        if role == "citizen" and user_id:
            from bson import ObjectId
            uid = ObjectId(user_id)
            summary = {
                "my_parcels":           db.land_parcels.count_documents({"current_owner_id": uid}),
                "my_mutations":         db.mutation_requests.count_documents({"applicant_id": uid}),
                "my_pending_mutations": db.mutation_requests.count_documents({"applicant_id": uid, "status": "pending"}),
                "my_disputes":          db.land_disputes.count_documents({"complainant_id": uid}),
                "my_documents":         db.land_documents.count_documents({"uploaded_by": uid, "is_deleted": {"$ne": True}}),
                "unread_notifications": db.notifications.count_documents({"user_id": uid, "is_read": False}),
            }

        if role == "surveyor" and user_id:
            from bson import ObjectId
            uid = ObjectId(user_id)
            summary = {
                "assigned_surveys":    db.survey_assignments.count_documents({"surveyor_id": uid, "status": "assigned"}),
                "submitted_surveys":   db.survey_records.count_documents({"surveyor_id": uid}),
                "pending_review":      db.survey_records.count_documents({"surveyor_id": uid, "review_status": "pending_review"}),
                "approved_surveys":    db.survey_records.count_documents({"surveyor_id": uid, "review_status": "approved"}),
            }

        return summary

    # ── Oversight / Independent Audit Dashboard ───────────────────────────────

    @staticmethod
    def oversight_summary() -> dict:
        db = get_db()
        since_7d  = datetime.now(timezone.utc) - timedelta(days=7)
        since_30d = datetime.now(timezone.utc) - timedelta(days=30)
        since_1h  = datetime.now(timezone.utc) - timedelta(hours=1)

        # Bulk approval anomaly: any single officer who approved/rejected >10 in 1 hour
        bulk_anomaly = 0
        pipeline = [
            {"$match": {"status": {"$in": ["approved","rejected"]}, "reviewed_at": {"$gte": since_1h}}},
            {"$group": {"_id": "$reviewed_by", "count": {"$sum": 1}}},
            {"$match": {"count": {"$gt": 10}}},
        ]
        bulk_anomaly = len(list(db.mutation_requests.aggregate(pipeline)))

        return {
            "total_audit_entries":          db.audit_logs.count_documents({}),
            "high_risk_actions_7d":         db.audit_logs.count_documents({"risk_level": {"$in": ["HIGH","CRITICAL"]}, "timestamp": {"$gte": since_7d}}),
            "critical_actions_7d":          db.audit_logs.count_documents({"risk_level": "CRITICAL", "timestamp": {"$gte": since_7d}}),
            "unauthorized_attempts_7d":     db.audit_logs.count_documents({"status_code": {"$in": [401, 403]}, "timestamp": {"$gte": since_7d}}),
            "failed_logins_7d":             db.audit_logs.count_documents({"action": "LOGIN_FAILED", "timestamp": {"$gte": since_7d}}),
            "open_security_alerts":         db.security_alerts.count_documents({"resolved": False}),
            "critical_alerts":              db.security_alerts.count_documents({"risk_level": "CRITICAL", "resolved": False}),
            "brute_force_alerts_7d":        db.security_alerts.count_documents({"alert_type": "brute_force_attempt", "created_at": {"$gte": since_7d}}),
            "admin_actions_7d":             db.audit_logs.count_documents({"actor_role": "admin", "timestamp": {"$gte": since_7d}}),
            "dc_actions_7d":                db.audit_logs.count_documents({"actor_role": "district_collector", "timestamp": {"$gte": since_7d}}),
            "officer_actions_7d":           db.audit_logs.count_documents({"actor_role": "revenue_officer", "timestamp": {"$gte": since_7d}}),
            "surveyor_actions_7d":          db.audit_logs.count_documents({"actor_role": "surveyor", "timestamp": {"$gte": since_7d}}),
            "mutations_approved_30d":       db.mutation_requests.count_documents({"status": "approved", "updated_at": {"$gte": since_30d}}),
            "mutations_rejected_30d":       db.mutation_requests.count_documents({"status": "rejected", "updated_at": {"$gte": since_30d}}),
            "ownership_changes_30d":        db.ownership_records.count_documents({"created_at": {"$gte": since_30d}}),
            "privilege_changes_7d":         db.audit_logs.count_documents({"action": "ROLE_CHANGE", "timestamp": {"$gte": since_7d}}),
            "account_deactivations_7d":     db.audit_logs.count_documents({"action": "ACCOUNT_DEACTIVATED", "timestamp": {"$gte": since_7d}}),
            "bulk_approval_anomalies":      bulk_anomaly,
            "overdue_mutations":            db.mutation_requests.count_documents({
                "status": {"$in": ["pending", "under_review"]},
                "submitted_at": {"$lte": datetime.now(timezone.utc) - timedelta(days=30)}
            }),
        }

    @staticmethod
    def security_alerts_list(resolved: bool = False, page: int = 1, page_size: int = 20) -> dict:
        db = get_db()
        from core.utils.serializers import mongo_doc_to_dict
        query = {"resolved": resolved}
        total = db.security_alerts.count_documents(query)
        skip  = (page - 1) * page_size
        docs  = list(db.security_alerts.find(query).sort("created_at", -1).skip(skip).limit(page_size))
        return {
            "results":   [mongo_doc_to_dict(d) for d in docs],
            "total":     total,
            "page":      page,
            "page_size": page_size,
        }

    @staticmethod
    def audit_log_full(role_filter: str = None, risk_filter: str = None,
                       action_filter: str = None, user_filter: str = None,
                       days: int = 7, page: int = 1, page_size: int = 50) -> dict:
        """Full audit log for oversight dashboard — searchable."""
        db = get_db()
        from core.utils.serializers import mongo_doc_to_dict
        since = datetime.now(timezone.utc) - timedelta(days=days)
        query = {"timestamp": {"$gte": since}}
        if role_filter:
            query["actor_role"] = role_filter
        if risk_filter:
            query["risk_level"] = risk_filter
        if action_filter:
            query["action"] = {"$regex": action_filter, "$options": "i"}
        if user_filter:
            query["actor_username"] = {"$regex": user_filter, "$options": "i"}
        total = db.audit_logs.count_documents(query)
        skip  = (page - 1) * page_size
        docs  = list(db.audit_logs.find(query).sort("timestamp", -1).skip(skip).limit(page_size))
        return {
            "results":   [mongo_doc_to_dict(d) for d in docs],
            "total":     total,
            "page":      page,
            "page_size": page_size,
        }

    # ── Existing aggregations ─────────────────────────────────────────────────

    @staticmethod
    def parcel_status_distribution() -> list:
        db = get_db()
        pipeline = [{"$group": {"_id": "$status", "count": {"$sum": 1}}}, {"$sort": {"count": -1}}]
        return list(db.land_parcels.aggregate(pipeline))

    @staticmethod
    def parcels_by_land_use() -> list:
        db = get_db()
        pipeline = [{"$group": {"_id": "$land_use_code", "count": {"$sum": 1}, "total_area_sqm": {"$sum": "$area_sqm"}}}, {"$sort": {"count": -1}}]
        return list(db.land_parcels.aggregate(pipeline))

    @staticmethod
    def mutations_over_time(days: int = 30) -> list:
        db = get_db()
        since = datetime.now(timezone.utc) - timedelta(days=days)
        pipeline = [
            {"$match": {"submitted_at": {"$gte": since}}},
            {"$group": {"_id": {"year": {"$year": "$submitted_at"}, "month": {"$month": "$submitted_at"}, "day": {"$dayOfMonth": "$submitted_at"}}, "count": {"$sum": 1}}},
            {"$sort": {"_id.year": 1, "_id.month": 1, "_id.day": 1}},
        ]
        return list(db.mutation_requests.aggregate(pipeline))

    @staticmethod
    def disputes_by_type() -> list:
        db = get_db()
        pipeline = [{"$group": {"_id": "$dispute_type", "count": {"$sum": 1}}}, {"$sort": {"count": -1}}]
        return list(db.land_disputes.aggregate(pipeline))

    @staticmethod
    def area_distribution_by_village() -> list:
        db = get_db()
        pipeline = [
            {"$match": {"status": "active", "area_sqm": {"$gt": 0}}},
            {"$group": {"_id": "$village_id", "total_area_sqm": {"$sum": "$area_sqm"}, "parcel_count": {"$sum": 1}}},
            {"$sort": {"total_area_sqm": -1}},
            {"$limit": 20},
            {"$lookup": {
                "from": "villages",
                "localField": "_id",
                "foreignField": "_id",
                "as": "village",
            }},
            {"$project": {
                "_id": 0,
                "village": {"$ifNull": [{"$arrayElemAt": ["$village.name", 0]}, "Unknown"]},
                "total_area_ha": {"$divide": ["$total_area_sqm", 10000]},
                "total_area_sqm": 1,
                "parcel_count": 1,
            }},
        ]
        return list(db.land_parcels.aggregate(pipeline))

    @staticmethod
    def audit_log_summary(days: int = 7) -> list:
        db = get_db()
        since = datetime.now(timezone.utc) - timedelta(days=days)
        pipeline = [
            {"$match": {"timestamp": {"$gte": since}}},
            {"$group": {"_id": "$action", "count": {"$sum": 1}}},
            {"$sort": {"count": -1}},
        ]
        return list(db.audit_logs.aggregate(pipeline))

    @staticmethod
    def notifications_for_user(user_id: str, unread_only: bool = False) -> list:
        from bson import ObjectId
        from core.utils.serializers import mongo_doc_to_dict
        db = get_db()
        query = {"user_id": ObjectId(user_id)}
        if unread_only:
            query["is_read"] = False
        docs = list(db.notifications.find(query).sort("created_at", -1).limit(50))
        return [mongo_doc_to_dict(d) for d in docs]

    @staticmethod
    def mark_notification_read(notification_id: str) -> None:
        from bson import ObjectId
        db = get_db()
        db.notifications.update_one({"_id": ObjectId(notification_id)}, {"$set": {"is_read": True}})

    @staticmethod
    def create_notification(user_id: str, title: str, message: str, ref_type: str = "", ref_id: str = "") -> None:
        from bson import ObjectId
        db = get_db()
        db.notifications.insert_one({
            "user_id": ObjectId(user_id),
            "title": title, "message": message,
            "ref_type": ref_type, "ref_id": ref_id,
            "is_read": False,
            "created_at": datetime.now(timezone.utc),
        })

    # ── State/district breakdown for multi-state dashboards ───────────────────

    @staticmethod
    def parcels_by_state() -> list:
        db = get_db()
        pipeline = [
            {"$lookup": {"from": "villages", "localField": "village_id", "foreignField": "_id", "as": "v"}},
            {"$unwind": "$v"},
            {"$lookup": {"from": "blocks", "localField": "v.block_id", "foreignField": "_id", "as": "b"}},
            {"$unwind": "$b"},
            {"$lookup": {"from": "districts", "localField": "b.district_id", "foreignField": "_id", "as": "d"}},
            {"$unwind": "$d"},
            {"$lookup": {"from": "states", "localField": "d.state_id", "foreignField": "_id", "as": "s"}},
            {"$unwind": "$s"},
            {"$group": {"_id": "$s.name", "count": {"$sum": 1}, "active": {"$sum": {"$cond": [{"$eq": ["$status","active"]}, 1, 0]}}}},
            {"$sort": {"count": -1}},
        ]
        return list(db.land_parcels.aggregate(pipeline))
