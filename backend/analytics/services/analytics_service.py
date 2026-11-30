"""
Analytics service — MongoDB aggregation pipelines for dashboard metrics.
"""

import logging
from datetime import datetime, timezone, timedelta

from core.db.connection import get_db

logger = logging.getLogger(__name__)


class AnalyticsService:

    @staticmethod
    def dashboard_summary() -> dict:
        """High-level counts for the admin dashboard."""
        db = get_db()
        return {
            "total_parcels": db.land_parcels.count_documents({}),
            "active_parcels": db.land_parcels.count_documents({"status": "active"}),
            "disputed_parcels": db.land_parcels.count_documents({"status": "disputed"}),
            "under_mutation": db.land_parcels.count_documents({"status": "under_mutation"}),
            "total_mutations_pending": db.mutation_requests.count_documents({"status": "pending"}),
            "total_disputes_open": db.land_disputes.count_documents({"status": "open"}),
            "total_surveys_pending_review": db.survey_records.count_documents({"review_status": "pending_review"}),
            "total_users": db.users.count_documents({}),
        }

    @staticmethod
    def parcel_status_distribution() -> list:
        """Aggregation: count of parcels grouped by status."""
        db = get_db()
        pipeline = [
            {"$group": {"_id": "$status", "count": {"$sum": 1}}},
            {"$sort": {"count": -1}},
        ]
        return list(db.land_parcels.aggregate(pipeline))

    @staticmethod
    def parcels_by_land_use() -> list:
        """Aggregation: count of parcels grouped by land_use_code."""
        db = get_db()
        pipeline = [
            {"$group": {"_id": "$land_use_code", "count": {"$sum": 1}, "total_area_sqm": {"$sum": "$area_sqm"}}},
            {"$sort": {"count": -1}},
        ]
        return list(db.land_parcels.aggregate(pipeline))

    @staticmethod
    def mutations_over_time(days: int = 30) -> list:
        """Mutation submissions grouped by date over the past N days."""
        db = get_db()
        since = datetime.now(timezone.utc) - timedelta(days=days)
        pipeline = [
            {"$match": {"submitted_at": {"$gte": since}}},
            {
                "$group": {
                    "_id": {
                        "year": {"$year": "$submitted_at"},
                        "month": {"$month": "$submitted_at"},
                        "day": {"$dayOfMonth": "$submitted_at"},
                    },
                    "count": {"$sum": 1},
                }
            },
            {"$sort": {"_id.year": 1, "_id.month": 1, "_id.day": 1}},
        ]
        return list(db.mutation_requests.aggregate(pipeline))

    @staticmethod
    def disputes_by_type() -> list:
        """Count of disputes grouped by dispute_type."""
        db = get_db()
        pipeline = [
            {"$group": {"_id": "$dispute_type", "count": {"$sum": 1}}},
            {"$sort": {"count": -1}},
        ]
        return list(db.land_disputes.aggregate(pipeline))

    @staticmethod
    def area_distribution_by_village() -> list:
        """Total parcel area per village (top 20)."""
        db = get_db()
        pipeline = [
            {"$match": {"status": "active", "area_sqm": {"$gt": 0}}},
            {
                "$group": {
                    "_id": "$village_id",
                    "total_area_sqm": {"$sum": "$area_sqm"},
                    "parcel_count": {"$sum": 1},
                }
            },
            {"$sort": {"total_area_sqm": -1}},
            {"$limit": 20},
        ]
        return list(db.land_parcels.aggregate(pipeline))

    @staticmethod
    def audit_log_summary(days: int = 7) -> list:
        """Recent audit activity grouped by action type."""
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
        """Fetch notifications for a user."""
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
        db.notifications.update_one(
            {"_id": ObjectId(notification_id)},
            {"$set": {"is_read": True}},
        )

    @staticmethod
    def create_notification(user_id: str, title: str, message: str, ref_type: str = "", ref_id: str = "") -> None:
        from bson import ObjectId
        db = get_db()
        db.notifications.insert_one({
            "user_id": ObjectId(user_id),
            "title": title,
            "message": message,
            "ref_type": ref_type,
            "ref_id": ref_id,
            "is_read": False,
            "created_at": datetime.now(timezone.utc),
        })
