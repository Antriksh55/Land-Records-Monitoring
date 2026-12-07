"""
MongoDB index definitions and initialisation script.

Run once at startup (or via management command) to ensure all required
indexes exist.  Uses create_index with the background=False default so
the first startup blocks until indexes are built — acceptable for most
deployments.  Pass background=True for large existing datasets.
"""

import logging
from pymongo import ASCENDING, DESCENDING, GEOSPHERE, TEXT

from core.db.connection import get_db

logger = logging.getLogger(__name__)


def create_all_indexes() -> None:
    """Create all application indexes idempotently."""
    db = get_db()

    # ── users ──────────────────────────────────────────────────────────────
    db.users.create_index([("email", ASCENDING)], unique=True, name="idx_users_email")
    db.users.create_index([("username", ASCENDING)], unique=True, name="idx_users_username")
    db.users.create_index([("role", ASCENDING)], name="idx_users_role")
    db.users.create_index([("is_active", ASCENDING)], name="idx_users_active")

    # ── user_profiles ──────────────────────────────────────────────────────
    db.user_profiles.create_index(
        [("user_id", ASCENDING)], unique=True, name="idx_profiles_user_id"
    )

    # ── states ────────────────────────────────────────────────────────────
    db.states.create_index([("state_code", ASCENDING)], unique=True, name="idx_states_code")
    db.states.create_index([("name", ASCENDING)], name="idx_states_name")

    # ── districts ─────────────────────────────────────────────────────────
    db.districts.create_index([("district_code", ASCENDING)], unique=True, name="idx_districts_code")
    db.districts.create_index([("state_id", ASCENDING)], name="idx_districts_state")
    db.districts.create_index([("name", ASCENDING)], name="idx_districts_name")

    # ── blocks ────────────────────────────────────────────────────────────
    db.blocks.create_index([("block_code", ASCENDING)], unique=True, name="idx_blocks_code")
    db.blocks.create_index([("district_id", ASCENDING)], name="idx_blocks_district")
    db.blocks.create_index([("name", ASCENDING)], name="idx_blocks_name")

    # ── villages ──────────────────────────────────────────────────────────
    db.villages.create_index([("village_code", ASCENDING)], unique=True, name="idx_villages_code")
    db.villages.create_index([("block_id", ASCENDING)], name="idx_villages_block")
    db.villages.create_index([("name", ASCENDING)], name="idx_villages_name")
    db.villages.create_index([("geometry", GEOSPHERE)], name="idx_villages_geometry_2dsphere")

    # ── land_parcels ──────────────────────────────────────────────────────
    db.land_parcels.create_index(
        [("parcel_id", ASCENDING)], unique=True, name="idx_parcels_parcel_id"
    )
    db.land_parcels.create_index(
        [("ulpin", ASCENDING)], unique=True, sparse=True, name="idx_parcels_ulpin"
    )
    db.land_parcels.create_index([("village_id", ASCENDING)], name="idx_parcels_village")
    db.land_parcels.create_index([("survey_number", ASCENDING)], name="idx_parcels_survey_no")
    db.land_parcels.create_index([("khata_number", ASCENDING)], name="idx_parcels_khata_no")
    db.land_parcels.create_index([("status", ASCENDING)], name="idx_parcels_status")
    db.land_parcels.create_index(
        [("geometry", GEOSPHERE)], name="idx_parcels_geometry_2dsphere"
    )
    db.land_parcels.create_index(
        [("village_id", ASCENDING), ("survey_number", ASCENDING)],
        name="idx_parcels_village_survey",
    )

    # ── ownership_records ─────────────────────────────────────────────────
    db.ownership_records.create_index([("parcel_id", ASCENDING)], name="idx_ownership_parcel")
    db.ownership_records.create_index([("owner_id", ASCENDING)], name="idx_ownership_owner")
    db.ownership_records.create_index([("is_current", ASCENDING)], name="idx_ownership_current")
    db.ownership_records.create_index([("acquired_date", DESCENDING)], name="idx_ownership_date")

    # ── land_documents ────────────────────────────────────────────────────
    db.land_documents.create_index([("parcel_id", ASCENDING)], name="idx_docs_parcel")
    db.land_documents.create_index([("uploaded_by", ASCENDING)], name="idx_docs_uploader")
    db.land_documents.create_index([("document_type", ASCENDING)], name="idx_docs_type")
    db.land_documents.create_index([("created_at", DESCENDING)], name="idx_docs_created")

    # ── mutation_requests ─────────────────────────────────────────────────
    db.mutation_requests.create_index(
        [("application_id", ASCENDING)], unique=True, name="idx_mutations_app_id"
    )
    db.mutation_requests.create_index([("parcel_id", ASCENDING)], name="idx_mutations_parcel")
    db.mutation_requests.create_index([("applicant_id", ASCENDING)], name="idx_mutations_applicant")
    db.mutation_requests.create_index([("status", ASCENDING)], name="idx_mutations_status")
    db.mutation_requests.create_index([("submitted_at", DESCENDING)], name="idx_mutations_submitted")

    # ── mutation_history ──────────────────────────────────────────────────
    db.mutation_history.create_index([("mutation_id", ASCENDING)], name="idx_mut_hist_mutation")
    db.mutation_history.create_index([("changed_at", DESCENDING)], name="idx_mut_hist_date")
    db.mutation_history.create_index([("changed_by", ASCENDING)], name="idx_mut_hist_officer")

    # ── land_disputes ─────────────────────────────────────────────────────
    db.land_disputes.create_index(
        [("dispute_id", ASCENDING)], unique=True, name="idx_disputes_id"
    )
    db.land_disputes.create_index([("parcel_id", ASCENDING)], name="idx_disputes_parcel")
    db.land_disputes.create_index([("status", ASCENDING)], name="idx_disputes_status")
    db.land_disputes.create_index([("filed_at", DESCENDING)], name="idx_disputes_filed")

    # ── survey_assignments ────────────────────────────────────────────────
    db.survey_assignments.create_index(
        [("assignment_id", ASCENDING)], unique=True, name="idx_assignments_id"
    )
    db.survey_assignments.create_index([("surveyor_id", ASCENDING)], name="idx_assignments_surveyor")
    db.survey_assignments.create_index([("parcel_id", ASCENDING)], name="idx_assignments_parcel")
    db.survey_assignments.create_index([("status", ASCENDING)], name="idx_assignments_status")

    # ── survey_records ────────────────────────────────────────────────────
    db.survey_records.create_index(
        [("survey_id", ASCENDING)], unique=True, name="idx_surveys_id"
    )
    db.survey_records.create_index([("assignment_id", ASCENDING)], name="idx_surveys_assignment")
    db.survey_records.create_index([("parcel_id", ASCENDING)], name="idx_surveys_parcel")
    db.survey_records.create_index([("surveyed_at", DESCENDING)], name="idx_surveys_date")
    db.survey_records.create_index(
        [("proposed_geometry", GEOSPHERE)], name="idx_surveys_geometry_2dsphere"
    )

    # ── applications ──────────────────────────────────────────────────────
    db.applications.create_index(
        [("application_id", ASCENDING)], unique=True, name="idx_apps_app_id"
    )
    db.applications.create_index([("applicant_id", ASCENDING)], name="idx_apps_applicant")
    db.applications.create_index([("application_type", ASCENDING)], name="idx_apps_type")
    db.applications.create_index([("status", ASCENDING)], name="idx_apps_status")
    db.applications.create_index([("submitted_at", DESCENDING)], name="idx_apps_submitted")

    # ── application_history ───────────────────────────────────────────────
    db.application_history.create_index(
        [("application_id", ASCENDING)], name="idx_app_hist_app"
    )
    db.application_history.create_index([("changed_at", DESCENDING)], name="idx_app_hist_date")

    # ── notifications ─────────────────────────────────────────────────────
    db.notifications.create_index([("user_id", ASCENDING)], name="idx_notifs_user")
    db.notifications.create_index([("is_read", ASCENDING)], name="idx_notifs_read")
    db.notifications.create_index([("created_at", DESCENDING)], name="idx_notifs_created")

    # ── audit_logs ────────────────────────────────────────────────────────
    db.audit_logs.create_index([("user_id", ASCENDING)], name="idx_audit_user")
    db.audit_logs.create_index([("action", ASCENDING)], name="idx_audit_action")
    db.audit_logs.create_index([("resource_type", ASCENDING)], name="idx_audit_resource_type")
    db.audit_logs.create_index([("resource_id", ASCENDING)], name="idx_audit_resource_id")
    db.audit_logs.create_index([("timestamp", DESCENDING)], name="idx_audit_timestamp")

    # ── land_use_categories ───────────────────────────────────────────────
    db.land_use_categories.create_index(
        [("code", ASCENDING)], unique=True, name="idx_land_use_code"
    )

    # ── parcel_geometry_history ───────────────────────────────────────────
    db.parcel_geometry_history.create_index(
        [("parcel_id", ASCENDING)], name="idx_geom_hist_parcel"
    )
    db.parcel_geometry_history.create_index(
        [("recorded_at", DESCENDING)], name="idx_geom_hist_date"
    )

    logger.info("All MongoDB indexes created / verified.")

    # ── tracking IDs (added for BHU-SETU public tracking) ────────────────────
    db.mutation_requests.create_index(
        [("tracking_id", ASCENDING)], unique=True, sparse=True, name="idx_mutations_tracking_id"
    )
    db.land_disputes.create_index(
        [("tracking_id", ASCENDING)], unique=True, sparse=True, name="idx_disputes_tracking_id"
    )

    # ── Escalation engine collections ─────────────────────────────────────────
    db.escalation_history.create_index([("application_id", ASCENDING)], name="idx_esc_app_id")
    db.escalation_history.create_index([("application_type", ASCENDING)], name="idx_esc_type")
    db.escalation_history.create_index([("event_timestamp", DESCENDING)], name="idx_esc_ts")
    db.escalation_history.create_index([("new_escalation_level", ASCENDING)], name="idx_esc_level")
    db.escalation_history.create_index(
        [("application_id", ASCENDING), ("application_type", ASCENDING), ("new_escalation_level", ASCENDING)],
        unique=True, sparse=True, name="idx_esc_unique_level"
    )

    db.deadline_policies.create_index([("policy_key", ASCENDING)], unique=True, name="idx_policy_key")
    db.deadline_policies.create_index([("is_active", ASCENDING)], name="idx_policy_active")

    db.scheduler_runs.create_index([("started_at", DESCENDING)], name="idx_sched_started")
    db.scheduler_runs.create_index([("status", ASCENDING)], name="idx_sched_status")

    # Overdue / escalation fields on existing collections
    db.mutation_requests.create_index([("is_overdue", ASCENDING), ("status", ASCENDING)], name="idx_mut_overdue")
    db.mutation_requests.create_index([("deadline_at", ASCENDING)], sparse=True, name="idx_mut_deadline")
    db.land_disputes.create_index([("is_overdue", ASCENDING), ("status", ASCENDING)], name="idx_disp_overdue")
    db.land_disputes.create_index([("deadline_at", ASCENDING)], sparse=True, name="idx_disp_deadline")
    db.survey_assignments.create_index([("is_overdue", ASCENDING), ("status", ASCENDING)], name="idx_surv_overdue")

    # ── District Collector escalation records ───────────────────────────────
    db.escalations.create_index([("escalation_id", ASCENDING)], unique=True, name="idx_escr_escalation_id")
    db.escalations.create_index([("app_type", ASCENDING), ("app_id", ASCENDING)], name="idx_escr_app")
    db.escalations.create_index([("status", ASCENDING), ("priority", ASCENDING)], name="idx_escr_status_priority")
    db.escalations.create_index([("district_id", ASCENDING), ("escalated_at", DESCENDING)], name="idx_escr_district_date")
    db.escalations.create_index([("collector_id", ASCENDING), ("status", ASCENDING)], name="idx_escr_collector")
    db.escalations.create_index([("deadline_at", ASCENDING)], sparse=True, name="idx_escr_deadline")
    db.escalations.create_index([("category", ASCENDING)], name="idx_escr_category")

    # ── Case management collections ───────────────────────────────────────────
    db.case_messages.create_index([("app_type", ASCENDING), ("app_id", ASCENDING)], name="idx_msg_app")
    db.case_messages.create_index([("sent_at", DESCENDING)], name="idx_msg_sent")
    db.case_messages.create_index([("sender_role", ASCENDING)], name="idx_msg_role")
    db.case_messages.create_index([("is_read", ASCENDING)], name="idx_msg_read")

    db.case_remarks.create_index([("app_type", ASCENDING), ("app_id", ASCENDING)], name="idx_rem_app")
    db.case_remarks.create_index([("created_at", DESCENDING)], name="idx_rem_created")
    db.case_remarks.create_index([("officer_id", ASCENDING)], name="idx_rem_officer")
    db.case_remarks.create_index([("is_public", ASCENDING)], name="idx_rem_public")
