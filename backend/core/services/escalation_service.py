"""
BHU-SETU Deadline-Based Escalation Service
==========================================
Implements configurable deadline policies, overdue detection, reminders
and authority escalation for mutations, disputes and survey assignments.

Design rules:
  - Uses get_db() exclusively — no second MongoClient
  - Never auto-approves or auto-rejects any application
  - Idempotent: safe to run multiple times; uses conditional updates
  - Jurisdiction-aware: escalates within correct district hierarchy
  - All actions recorded in escalation_history and audit_logs
  - In-app notifications only (no fake SMS/email)
  - System-generated events use actor_user_id = "SYSTEM"
"""

import logging
import uuid
from datetime import datetime, timezone, timedelta
from typing import Optional

import pytz
from bson import ObjectId

from core.db.connection import get_db

logger = logging.getLogger("escalation_engine")

IST = pytz.timezone("Asia/Kolkata")


# ── Default policy values (overridden by deadline_policies collection) ─────────
_DEFAULT_POLICIES = {
    "mutation_initial_review_days":    7,
    "dispute_preliminary_review_days": 5,
    "survey_assignment_days":          5,
    "survey_report_submission_days":   7,
    "document_verification_days":      3,
    "reminder_before_deadline_days":   2,   # send reminder this many days before DL
    "escalation_threshold_days":       3,   # escalate this many days AFTER deadline
}


# ═══════════════════════════════════════════════════════════════════════════════
# POLICY HELPERS
# ═══════════════════════════════════════════════════════════════════════════════

def get_policies() -> dict:
    """
    Return the active deadline policy dict.
    Merges defaults with any admin-configured overrides stored in deadline_policies.
    """
    db = get_db()
    policies = dict(_DEFAULT_POLICIES)
    for doc in db.deadline_policies.find({"is_active": True}):
        key = doc.get("policy_key")
        val = doc.get("value_days")
        if key and isinstance(val, (int, float)) and val > 0:
            policies[key] = int(val)
    return policies


def get_deadline(submitted_at: datetime, days: int) -> datetime:
    """Return timezone-aware deadline datetime."""
    if submitted_at.tzinfo is None:
        submitted_at = submitted_at.replace(tzinfo=timezone.utc)
    return submitted_at + timedelta(days=days)


def now_utc() -> datetime:
    return datetime.now(timezone.utc)


# ═══════════════════════════════════════════════════════════════════════════════
# ESCALATION TARGET RESOLUTION
# ═══════════════════════════════════════════════════════════════════════════════

def get_escalation_target(app_type: str, current_assigned_to: Optional[str],
                           parcel_id: Optional[str]) -> Optional[dict]:
    """
    Resolve the correct higher authority for escalation.
    Returns {"user_id": ObjectId, "role": str} or None.
    Jurisdiction-aware: matches by assigned_districts on the parcel's district.
    Never assigns outside correct district.
    """
    db = get_db()

    # Determine parcel's district
    district_id = None
    if parcel_id:
        try:
            parcel = db.land_parcels.find_one({"_id": ObjectId(str(parcel_id))})
            if parcel:
                village = db.villages.find_one({"_id": parcel.get("village_id")})
                if village:
                    block = db.blocks.find_one({"_id": village.get("block_id")})
                    if block:
                        district_id = block.get("district_id")
        except Exception as exc:
            logger.warning("Could not resolve district for parcel %s: %s", parcel_id, exc)

    # Escalation hierarchy: RO → DC → Admin
    target_roles = {
        "mutation":  ["district_collector", "admin"],
        "dispute":   ["district_collector", "admin"],
        "survey":    ["revenue_officer", "district_collector", "admin"],
    }
    roles_to_try = target_roles.get(app_type, ["district_collector", "admin"])

    for role in roles_to_try:
        # Find an officer of this role in the same district (if district known)
        users = list(db.users.find({"role": role, "is_active": True}))
        for user in users:
            if str(user["_id"]) == str(current_assigned_to or ""):
                continue  # skip the same person
            if district_id:
                profile = db.user_profiles.find_one({"user_id": user["_id"]})
                assigned = profile.get("assigned_districts", []) if profile else []
                if assigned and district_id not in assigned:
                    continue  # wrong district
            # This user is eligible
            return {"user_id": user["_id"], "role": role,
                    "username": user.get("username", ""), "email": user.get("email", "")}

    logger.warning("No escalation target found for app_type=%s district=%s", app_type, district_id)
    return None


# ═══════════════════════════════════════════════════════════════════════════════
# ESCALATION HISTORY
# ═══════════════════════════════════════════════════════════════════════════════

def record_escalation_history(db, app_type: str, app_id: str,
                               prev_assigned: Optional[str], new_assigned: Optional[str],
                               prev_level: int, new_level: int,
                               reason: str, missed_deadline: Optional[datetime],
                               result: str = "escalated",
                               notification_id: Optional[str] = None) -> str:
    event_id = str(uuid.uuid4())
    db.escalation_history.insert_one({
        "event_id":          event_id,
        "application_id":    app_id,
        "application_type":  app_type,
        "prev_assigned_to":  prev_assigned,
        "new_assigned_to":   new_assigned,
        "prev_escalation_level": prev_level,
        "new_escalation_level":  new_level,
        "reason":            reason,
        "missed_deadline":   missed_deadline,
        "event_timestamp":   now_utc(),
        "result":            result,
        "notification_id":   notification_id,
        "actor":             "SYSTEM",
    })
    return event_id


# ═══════════════════════════════════════════════════════════════════════════════
# AUDIT LOGGING (extends existing audit_logs)
# ═══════════════════════════════════════════════════════════════════════════════

def _audit(db, action: str, app_id: str, app_type: str,
           prev_val: dict = None, new_val: dict = None,
           reason: str = "", risk: str = "LOW"):
    db.audit_logs.insert_one({
        "audit_id":          str(uuid.uuid4()),
        "actor_user_id":     "SYSTEM",
        "actor_username":    "ESCALATION_ENGINE",
        "actor_role":        "system",
        "action":            action,
        "path":              "/system/escalation-engine/",
        "resource_type":     app_type,
        "resource_id":       app_id,
        "previous_values":   prev_val or {},
        "new_values":        new_val or {},
        "action_reason":     reason,
        "risk_level":        risk,
        "status_code":       200,
        "ip_address":        "127.0.0.1",
        "timestamp":         now_utc(),
        "_immutable":        True,
        "_system_generated": True,
    })


# ═══════════════════════════════════════════════════════════════════════════════
# NOTIFICATION HELPER
# ═══════════════════════════════════════════════════════════════════════════════

def _notify(db, user_id, title: str, message: str, ref_type: str, ref_id: str) -> str:
    if not user_id:
        return ""
    nid = ObjectId()
    db.notifications.insert_one({
        "_id":       nid,
        "user_id":   ObjectId(str(user_id)),
        "title":     title,
        "message":   message,
        "ref_type":  ref_type,
        "ref_id":    str(ref_id),
        "is_read":   False,
        "created_at":now_utc(),
        "_system":   True,
    })
    return str(nid)


# ═══════════════════════════════════════════════════════════════════════════════
# PHASE A — MUTATIONS
# ═══════════════════════════════════════════════════════════════════════════════

def process_mutations(policies: dict, dry_run: bool = False) -> dict:
    """
    Check all pending/under_review mutations for deadline, reminders, escalation.
    Returns summary dict.
    """
    db = get_db()
    now = now_utc()
    deadline_days      = policies["mutation_initial_review_days"]
    reminder_days      = policies["reminder_before_deadline_days"]
    escalation_days    = policies["escalation_threshold_days"]

    summary = {"scanned": 0, "reminders": 0, "overdue": 0, "escalated": 0, "skipped": 0, "errors": 0}

    eligible = list(db.mutation_requests.find({
        "status": {"$in": ["pending", "under_review"]},
        "submitted_at": {"$exists": True},
    }))

    for mut in eligible:
        summary["scanned"] += 1
        try:
            app_id  = str(mut["_id"])
            app_hid = mut.get("application_id", app_id)
            submitted_at = mut["submitted_at"]
            if submitted_at.tzinfo is None:
                submitted_at = submitted_at.replace(tzinfo=timezone.utc)

            deadline  = get_deadline(submitted_at, deadline_days)
            escalation_threshold = deadline + timedelta(days=escalation_days)
            is_overdue    = now > deadline
            needs_escalation = now > escalation_threshold
            current_level = mut.get("escalation_level", 0)
            last_reminder = mut.get("last_reminder_at")

            # ── Reminder before deadline ──────────────────────────────────
            reminder_window_start = deadline - timedelta(days=reminder_days)
            should_remind = (
                reminder_window_start <= now <= deadline and
                not is_overdue and
                (last_reminder is None or
                 (now - (last_reminder.replace(tzinfo=timezone.utc) if last_reminder.tzinfo is None else last_reminder)).total_seconds() > 86400)
            )

            if should_remind:
                # Find assigned officer (reviewed_by or any RO)
                officer_id = mut.get("reviewed_by")
                if not officer_id:
                    ro = db.users.find_one({"role": "revenue_officer", "is_active": True})
                    if ro:
                        officer_id = ro["_id"]
                if not dry_run and officer_id:
                    nid = _notify(db, officer_id,
                        f"Mutation Deadline Approaching",
                        f"Mutation {app_hid} deadline is on {deadline.strftime('%d %b %Y %H:%M UTC')}. Please review.",
                        "mutation", app_id)
                    db.mutation_requests.update_one(
                        {"_id": mut["_id"]},
                        {"$set": {"last_reminder_at": now, "deadline_at": deadline,
                                  "next_reminder_at": deadline}}
                    )
                    _audit(db, "REMINDER_SENT", app_id, "mutation",
                           reason=f"Deadline approaching: {deadline.date()}")
                summary["reminders"] += 1
                logger.info("REMINDER mutation=%s deadline=%s", app_hid, deadline.date())

            # ── Mark overdue ──────────────────────────────────────────────
            if is_overdue and not mut.get("is_overdue"):
                if not dry_run:
                    db.mutation_requests.update_one(
                        {"_id": mut["_id"], "is_overdue": {"$ne": True}},
                        {"$set": {"is_overdue": True, "overdue_at": now,
                                  "deadline_at": deadline}}
                    )
                    _audit(db, "MARKED_OVERDUE", app_id, "mutation",
                           prev_val={"is_overdue": False},
                           new_val={"is_overdue": True, "deadline": str(deadline.date())},
                           reason=f"Deadline {deadline.date()} passed", risk="MEDIUM")
                summary["overdue"] += 1
                logger.info("OVERDUE mutation=%s", app_hid)

            # ── Escalate ──────────────────────────────────────────────────
            if needs_escalation and current_level < 3:
                # Idempotency: check if already escalated at this level
                already = db.escalation_history.find_one({
                    "application_id": app_id, "application_type": "mutation",
                    "new_escalation_level": current_level + 1,
                })
                if already:
                    summary["skipped"] += 1
                    continue

                prev_assigned = str(mut.get("reviewed_by", "")) or None
                target = get_escalation_target("mutation", prev_assigned,
                                               str(mut.get("parcel_id", "")))
                if not target:
                    logger.warning("No escalation target for mutation %s", app_hid)
                    if not dry_run:
                        # Notify admin of configuration gap
                        admin = db.users.find_one({"role": "admin", "is_active": True})
                        if admin:
                            _notify(db, admin["_id"],
                                f"Escalation Target Missing",
                                f"Mutation {app_hid} needs escalation but no target found.",
                                "mutation", app_id)
                    summary["errors"] += 1
                    continue

                new_level = current_level + 1
                if not dry_run:
                    # Atomic conditional update — prevents duplicate escalation
                    result = db.mutation_requests.update_one(
                        {"_id": mut["_id"], "escalation_level": current_level},
                        {"$set": {
                            "escalation_level": new_level,
                            "escalated_to":     target["user_id"],
                            "escalated_at":     now,
                            "is_overdue":       True,
                        }}
                    )
                    if result.modified_count == 0:
                        summary["skipped"] += 1
                        continue

                    # Notify escalation target
                    nid = _notify(db, target["user_id"],
                        f"Escalated Mutation Requires Review",
                        f"Mutation {app_hid} escalated to you (Level {new_level}). Deadline was {deadline.date()}.",
                        "mutation", app_id)
                    # Notify applicant
                    _notify(db, mut.get("applicant_id"),
                        "Your Mutation Has Been Escalated",
                        f"Your application {app_hid} has been escalated for supervisory review.",
                        "mutation", app_id)
                    record_escalation_history(db, "mutation", app_id,
                        prev_assigned, str(target["user_id"]),
                        current_level, new_level,
                        f"Deadline missed by {(now - deadline).days} days",
                        deadline, "escalated", nid)
                    _audit(db, "ESCALATED", app_id, "mutation",
                           prev_val={"level": current_level, "assigned": prev_assigned},
                           new_val={"level": new_level, "assigned": str(target["user_id"])},
                           reason=f"Deadline missed", risk="HIGH")

                summary["escalated"] += 1
                logger.info("ESCALATED mutation=%s level=%d target=%s",
                            app_hid, new_level, target.get("username"))

        except Exception as exc:
            logger.error("Error processing mutation %s: %s", mut.get("application_id"), exc)
            summary["errors"] += 1

    return summary


# ═══════════════════════════════════════════════════════════════════════════════
# PHASE B — DISPUTES
# ═══════════════════════════════════════════════════════════════════════════════

def process_disputes(policies: dict, dry_run: bool = False) -> dict:
    db = get_db()
    now = now_utc()
    deadline_days   = policies["dispute_preliminary_review_days"]
    reminder_days   = policies["reminder_before_deadline_days"]
    escalation_days = policies["escalation_threshold_days"]

    summary = {"scanned": 0, "reminders": 0, "overdue": 0, "escalated": 0, "skipped": 0, "errors": 0}

    eligible = list(db.land_disputes.find({
        "status": {"$in": ["open", "under_investigation"]},
        "filed_at": {"$exists": True},
    }))

    for disp in eligible:
        summary["scanned"] += 1
        try:
            app_id  = str(disp["_id"])
            app_hid = disp.get("dispute_id", app_id)
            filed_at = disp["filed_at"]
            if filed_at.tzinfo is None:
                filed_at = filed_at.replace(tzinfo=timezone.utc)

            deadline  = get_deadline(filed_at, deadline_days)
            escalation_threshold = deadline + timedelta(days=escalation_days)
            is_overdue = now > deadline
            needs_escalation = now > escalation_threshold
            current_level = disp.get("escalation_level", 0)
            last_reminder = disp.get("last_reminder_at")

            # Reminder
            remind_start = deadline - timedelta(days=reminder_days)
            should_remind = (
                remind_start <= now <= deadline and not is_overdue and
                (last_reminder is None or
                 (now - (last_reminder.replace(tzinfo=timezone.utc) if last_reminder.tzinfo is None else last_reminder)).total_seconds() > 86400)
            )
            if should_remind:
                officer_id = disp.get("updated_by")
                if not officer_id:
                    ro = db.users.find_one({"role": "revenue_officer", "is_active": True})
                    if ro: officer_id = ro["_id"]
                if not dry_run and officer_id:
                    _notify(db, officer_id,
                        "Dispute Deadline Approaching",
                        f"Dispute {app_hid} review deadline: {deadline.strftime('%d %b %Y')}.",
                        "dispute", app_id)
                    db.land_disputes.update_one(
                        {"_id": disp["_id"]},
                        {"$set": {"last_reminder_at": now, "deadline_at": deadline}}
                    )
                    _audit(db, "REMINDER_SENT", app_id, "dispute",
                           reason=f"Deadline approaching: {deadline.date()}")
                summary["reminders"] += 1

            # Mark overdue
            if is_overdue and not disp.get("is_overdue"):
                if not dry_run:
                    db.land_disputes.update_one(
                        {"_id": disp["_id"], "is_overdue": {"$ne": True}},
                        {"$set": {"is_overdue": True, "overdue_at": now, "deadline_at": deadline}}
                    )
                    _audit(db, "MARKED_OVERDUE", app_id, "dispute",
                           prev_val={"is_overdue": False},
                           new_val={"is_overdue": True},
                           reason=f"Deadline {deadline.date()} passed", risk="MEDIUM")
                summary["overdue"] += 1

            # Escalate
            if needs_escalation and current_level < 3:
                already = db.escalation_history.find_one({
                    "application_id": app_id, "application_type": "dispute",
                    "new_escalation_level": current_level + 1,
                })
                if already:
                    summary["skipped"] += 1
                    continue

                prev_assigned = str(disp.get("updated_by", "")) or None
                target = get_escalation_target("dispute", prev_assigned,
                                               str(disp.get("parcel_id", "")))
                if not target:
                    summary["errors"] += 1
                    continue

                new_level = current_level + 1
                if not dry_run:
                    res = db.land_disputes.update_one(
                        {"_id": disp["_id"], "escalation_level": current_level},
                        {"$set": {"escalation_level": new_level,
                                  "escalated_to": target["user_id"],
                                  "escalated_at": now, "is_overdue": True}}
                    )
                    if res.modified_count == 0:
                        summary["skipped"] += 1
                        continue
                    nid = _notify(db, target["user_id"],
                        "Escalated Dispute Requires Review",
                        f"Dispute {app_hid} escalated to you (Level {new_level}).",
                        "dispute", app_id)
                    _notify(db, disp.get("complainant_id"),
                        "Your Dispute Has Been Escalated",
                        f"Dispute {app_hid} has been escalated for supervisory review.",
                        "dispute", app_id)
                    record_escalation_history(db, "dispute", app_id,
                        prev_assigned, str(target["user_id"]),
                        current_level, new_level,
                        f"Deadline missed by {(now-deadline).days} days",
                        deadline, "escalated", nid)
                    _audit(db, "ESCALATED", app_id, "dispute",
                           prev_val={"level": current_level},
                           new_val={"level": new_level, "assigned": str(target["user_id"])},
                           reason="Deadline missed", risk="HIGH")
                summary["escalated"] += 1
                logger.info("ESCALATED dispute=%s level=%d", app_hid, new_level)

        except Exception as exc:
            logger.error("Error processing dispute %s: %s", disp.get("dispute_id"), exc)
            summary["errors"] += 1

    return summary


# ═══════════════════════════════════════════════════════════════════════════════
# PHASE C — SURVEY ASSIGNMENTS
# ═══════════════════════════════════════════════════════════════════════════════

def process_surveys(policies: dict, dry_run: bool = False) -> dict:
    db = get_db()
    now = now_utc()
    reminder_days   = policies["reminder_before_deadline_days"]
    escalation_days = policies["escalation_threshold_days"]

    summary = {"scanned": 0, "reminders": 0, "overdue": 0, "escalated": 0, "skipped": 0, "errors": 0}

    eligible = list(db.survey_assignments.find({
        "status": "assigned",
        "due_date": {"$exists": True},
    }))

    for sa in eligible:
        summary["scanned"] += 1
        try:
            app_id   = str(sa["_id"])
            app_hid  = sa.get("assignment_id", app_id)
            due_date = sa["due_date"]
            if due_date.tzinfo is None:
                due_date = due_date.replace(tzinfo=timezone.utc)

            is_overdue    = now > due_date
            escalation_threshold = due_date + timedelta(days=escalation_days)
            needs_escalation = now > escalation_threshold
            current_level = sa.get("escalation_level", 0)
            last_reminder = sa.get("last_reminder_at")

            # Reminder
            remind_start = due_date - timedelta(days=reminder_days)
            should_remind = (
                remind_start <= now <= due_date and not is_overdue and
                (last_reminder is None or
                 (now - (last_reminder.replace(tzinfo=timezone.utc) if last_reminder.tzinfo is None else last_reminder)).total_seconds() > 86400)
            )
            if should_remind:
                surveyor_id = sa.get("surveyor_id")
                if not dry_run and surveyor_id:
                    _notify(db, surveyor_id,
                        "Survey Due Date Approaching",
                        f"Survey assignment {app_hid} is due on {due_date.strftime('%d %b %Y')}. Please submit your report.",
                        "survey", app_id)
                    db.survey_assignments.update_one(
                        {"_id": sa["_id"]},
                        {"$set": {"last_reminder_at": now}}
                    )
                    _audit(db, "REMINDER_SENT", app_id, "survey",
                           reason=f"Due date approaching: {due_date.date()}")
                summary["reminders"] += 1

            # Mark overdue
            if is_overdue and not sa.get("is_overdue"):
                if not dry_run:
                    db.survey_assignments.update_one(
                        {"_id": sa["_id"], "is_overdue": {"$ne": True}},
                        {"$set": {"is_overdue": True, "overdue_at": now}}
                    )
                    # Notify assigning officer
                    _notify(db, sa.get("assigned_by"),
                        "Survey Assignment Overdue",
                        f"Survey {app_hid} assigned to surveyor is overdue (due: {due_date.date()}).",
                        "survey", app_id)
                    _audit(db, "MARKED_OVERDUE", app_id, "survey",
                           prev_val={"is_overdue": False},
                           new_val={"is_overdue": True},
                           reason=f"Due date {due_date.date()} passed", risk="MEDIUM")
                summary["overdue"] += 1

            # Escalate
            if needs_escalation and current_level < 2:
                already = db.escalation_history.find_one({
                    "application_id": app_id, "application_type": "survey",
                    "new_escalation_level": current_level + 1,
                })
                if already:
                    summary["skipped"] += 1
                    continue

                prev_assigned = str(sa.get("surveyor_id", "")) or None
                target = get_escalation_target("survey", prev_assigned,
                                               str(sa.get("parcel_id", "")))
                if not target:
                    summary["errors"] += 1
                    continue

                new_level = current_level + 1
                if not dry_run:
                    res = db.survey_assignments.update_one(
                        {"_id": sa["_id"], "escalation_level": current_level},
                        {"$set": {"escalation_level": new_level,
                                  "escalated_to": target["user_id"],
                                  "escalated_at": now, "is_overdue": True}}
                    )
                    if res.modified_count == 0:
                        summary["skipped"] += 1
                        continue
                    nid = _notify(db, target["user_id"],
                        "Survey Assignment Escalated",
                        f"Survey {app_hid} escalated to you — surveyor overdue (Level {new_level}).",
                        "survey", app_id)
                    record_escalation_history(db, "survey", app_id,
                        prev_assigned, str(target["user_id"]),
                        current_level, new_level,
                        f"Due date missed by {(now-due_date).days} days",
                        due_date, "escalated", nid)
                    _audit(db, "ESCALATED", app_id, "survey",
                           prev_val={"level": current_level},
                           new_val={"level": new_level},
                           reason="Due date missed", risk="HIGH")
                summary["escalated"] += 1
                logger.info("ESCALATED survey=%s level=%d", app_hid, new_level)

        except Exception as exc:
            logger.error("Error processing survey %s: %s", sa.get("assignment_id"), exc)
            summary["errors"] += 1

    return summary


# ═══════════════════════════════════════════════════════════════════════════════
# MAIN ENTRY POINTS
# ═══════════════════════════════════════════════════════════════════════════════

def check_overdue_applications(dry_run: bool = False, app_type: str = None) -> dict:
    """
    Main entry point. Processes all application types unless app_type is specified.
    Returns combined summary dict.
    """
    policies = get_policies()
    combined = {
        "dry_run":    dry_run,
        "ran_at":     now_utc().isoformat(),
        "mutations":  {},
        "disputes":   {},
        "surveys":    {},
        "totals":     {},
    }

    if not app_type or app_type == "mutation":
        combined["mutations"] = process_mutations(policies, dry_run=dry_run)
    if not app_type or app_type == "dispute":
        combined["disputes"] = process_disputes(policies, dry_run=dry_run)
    if not app_type or app_type == "survey":
        combined["surveys"] = process_surveys(policies, dry_run=dry_run)

    # Totals
    keys = ["scanned", "reminders", "overdue", "escalated", "skipped", "errors"]
    for k in keys:
        combined["totals"][k] = (
            combined["mutations"].get(k, 0) +
            combined["disputes"].get(k, 0) +
            combined["surveys"].get(k, 0)
        )
    return combined


def get_escalation_summary(user_id: str = None, role: str = None,
                            days: int = 30) -> dict:
    """Return escalation summary for dashboards."""
    db = get_db()
    since = now_utc() - timedelta(days=days)
    base_q = {"event_timestamp": {"$gte": since}}

    return {
        "total_escalations": db.escalation_history.count_documents(base_q),
        "mutations_overdue": db.mutation_requests.count_documents({"is_overdue": True, "status": {"$in": ["pending", "under_review"]}}),
        "disputes_overdue":  db.land_disputes.count_documents({"is_overdue": True, "status": {"$in": ["open", "under_investigation"]}}),
        "surveys_overdue":   db.survey_assignments.count_documents({"is_overdue": True, "status": "assigned"}),
        "escalation_level_1": db.escalation_history.count_documents({**base_q, "new_escalation_level": 1}),
        "escalation_level_2": db.escalation_history.count_documents({**base_q, "new_escalation_level": 2}),
        "recent_escalations": list(db.escalation_history.find(base_q).sort("event_timestamp", -1).limit(10)),
    }
