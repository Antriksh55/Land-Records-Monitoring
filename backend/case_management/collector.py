"""
District Collector module — escalation records, queue, actions, summary.

Architecture notes:
- Escalation state stays INLINE on mutation_requests / land_disputes
  (escalation_level, escalated_to, ...) — the `escalations` collection below
  holds ONE supervisory record per escalated case that REFERENCES the
  original application (app_type + app_id). It is not a copy of the case.
- The auto-escalation engine (core.services.escalation_service) continues to
  work unchanged; manual RO escalation now also writes escalation_history
  and audit_logs so both paths are unified.
- Collector decisions flow through the EXISTING application workflows:
  MutationService.review_mutation / DisputeService.update_status — no
  parallel decision path is created.
"""
import logging
import uuid
from datetime import datetime, timezone, timedelta

from bson import ObjectId
from rest_framework.views import APIView
from rest_framework.permissions import IsAuthenticated

from core.db.connection import get_db
from core.utils.responses import success, error, forbidden, not_found
from core.utils.serializers import mongo_doc_to_dict
from accounts.permissions import officer_assigned_district_ids

logger = logging.getLogger(__name__)


# ── Escalation categories (operational, not legal conclusions) ──────────────
ESCALATION_CATEGORIES = [
    "conflicting_ownership_records",
    "multiple_ownership_claims",
    "complex_inheritance_succession",
    "conflicting_registered_transactions",
    "suspected_fraudulent_documentation",
    "serious_land_record_discrepancies",
    "boundary_dispute_higher_intervention",
    "inconclusive_field_survey",
    "government_land_competent_authority",
    "repeated_objections",
    "exceeds_officer_delegated_authority",
    "unresolved_investigation",
    "other",
]

# ── Escalation workflow statuses ─────────────────────────────────────────────
ESCALATION_STATUSES = [
    "ESCALATED_TO_DISTRICT_COLLECTOR",
    "AWAITING_COLLECTOR_REVIEW",
    "UNDER_COLLECTOR_REVIEW",
    "CLARIFICATION_REQUIRED",
    "RETURNED_FOR_FURTHER_INVESTIGATION",
    "AWAITING_REVENUE_OFFICER_RESPONSE",
    "FURTHER_SURVEY_REQUIRED",
    "AWAITING_ADDITIONAL_EVIDENCE",
    "AWAITING_COLLECTOR_DECISION",
    "DECISION_RECORDED",
    "INSTRUCTED_FOR_COMPLIANCE",
    "COMPLETED",
    "REFERRED_TO_COMPETENT_AUTHORITY",
]

PRIORITIES = {"low", "normal", "high", "urgent"}

COLLECTOR_ACTION_TYPES = {
    "record_observation", "request_investigation", "request_survey",
    "return_case", "reassign", "clarification", "decision",
}


def _now():
    return datetime.now(timezone.utc)


def _user_name(db, user_id):
    try:
        p = db.user_profiles.find_one({"user_id": ObjectId(str(user_id))})
        if p and p.get("full_name"):
            return p["full_name"]
        u = db.users.find_one({"_id": ObjectId(str(user_id))}, {"username": 1})
        return u.get("username", "") if u else ""
    except Exception:
        return ""


def _geography(db, parcel_id):
    """Resolve parcel → village → block(tehsil) → district context."""
    ctx = {"district_id": None, "district_name": "", "tehsil_name": "",
           "village_id": None, "village_name": ""}
    try:
        parcel = db.land_parcels.find_one({"_id": ObjectId(str(parcel_id))})
        if not parcel:
            return ctx
        village = db.villages.find_one({"_id": parcel.get("village_id")})
        if not village:
            return ctx
        ctx["village_id"] = village["_id"]
        ctx["village_name"] = village.get("name", "")
        block = db.blocks.find_one({"_id": village.get("block_id")})
        if block:
            ctx["tehsil_name"] = block.get("name", "")
            district = db.districts.find_one({"_id": block.get("district_id")})
            if district:
                ctx["district_id"] = district["_id"]
                ctx["district_name"] = district.get("name", "")
    except Exception as exc:
        logger.warning("Geography resolution failed for parcel %s: %s", parcel_id, exc)
    return ctx


def _audit(db, action, resource_type, resource_id, user, detail, risk="HIGH"):
    # `user` may be the DRF request or the authenticated user object itself
    u = getattr(user, "user", None) or user
    db.audit_logs.insert_one({
        "audit_id":       str(uuid.uuid4()),
        "actor_user_id":  str(u.pk),
        "actor_username": getattr(u, "email", ""),
        "actor_role":     getattr(u, "role", ""),
        "action":         action,
        "path":           "/api/cases/collector/",
        "resource_type": resource_type,
        "resource_id":    str(resource_id),
        "previous_values": {},
        "new_values":     detail,
        "action_reason":  detail.get("reason", ""),
        "risk_level":     risk,
        "status_code":    200,
        "ip_address":    "collector-module",
        "timestamp":     _now(),
        "_immutable":    True,
    })


def _notify(db, user_id, title, message, ref_type, ref_id):
    if not user_id:
        return
    try:
        db.notifications.insert_one({
            "user_id":    ObjectId(str(user_id)),
            "title":      title,
            "message":    message,
            "ref_type":   ref_type,
            "ref_id":     str(ref_id),
            "is_read":    False,
            "created_at": _now(),
        })
    except Exception as exc:
        logger.warning("Notification insert failed: %s", exc)


# ═════════════════════════════════════════════════════════════════════════════
# ESCALATION CREATION — called by the (upgraded) RO escalate endpoint
# ═════════════════════════════════════════════════════════════════════════════

def create_escalation(request, app_type: str, app_id: str, payload: dict):
    """
    Validate the RO's escalation request and write:
      1. an `escalations` record referencing the original application
      2. inline escalation fields on the application
      3. escalation_history + audit_logs (unified with the auto engine)
      4. notifications to the Collector, citizen, and (fallback) admin
    Returns (ok, data_or_message, status_code).
    """
    db = get_db()

    category    = payload.get("category", "").strip()
    reason      = payload.get("reason", "").strip()
    explanation = payload.get("detailed_explanation", "").strip()
    priority    = payload.get("priority", "normal")
    actions     = payload.get("actions_taken", "").strip()       # verification already performed
    evidence    = payload.get("evidence_examined", "").strip()   # documents/evidence examined
    unresolved  = payload.get("unresolved_matters", "").strip()  # what remains unresolved
    survey_req  = payload.get("survey_required", "unknown")       # yes|no|conducted|unknown
    guidance    = payload.get("guidance_requested", "").strip()   # what is asked of the Collector
    deadline_days = payload.get("deadline_days", 7)

    # ── Validation ───────────────────────────────────────────────────────
    if category not in ESCALATION_CATEGORIES:
        return False, f"category must be one of: {', '.join(ESCALATION_CATEGORIES)}", 400
    if category == "other" and len(explanation) < 30:
        return False, "A detailed explanation (min 30 characters) is mandatory for the 'other' category.", 400
    if not reason or len(reason) < 15:
        return False, "A meaningful escalation reason (min 15 characters) is required.", 400
    if priority not in PRIORITIES:
        return False, f"priority must be one of: {', '.join(sorted(PRIORITIES))}", 400
    try:
        deadline_days = int(deadline_days)
        if not 1 <= deadline_days <= 30:
            raise ValueError
    except (TypeError, ValueError):
        return False, "deadline_days must be between 1 and 30.", 400
    if survey_req not in ("yes", "no", "conducted", "unknown"):
        survey_req = "unknown"

    collection = "mutation_requests" if app_type == "mutation" else "land_disputes"
    try:
        doc = db[collection].find_one({"_id": ObjectId(app_id)})
    except Exception:
        doc = None
    if not doc:
        return False, "Application not found.", 404

    # Only ONE open escalation per application
    existing = db.escalations.find_one({
        "app_type": app_type, "app_id": app_id,
        "status": {"$nin": ["COMPLETED", "REFERRED_TO_COMPETENT_AUTHORITY"]},
    })
    if existing:
        return False, "This application already has an open escalation.", 409

    # ── Resolve collector target (jurisdiction-aware) ─────────────────────
    from core.services.escalation_service import get_escalation_target
    geo = _geography(db, doc.get("parcel_id"))
    target = get_escalation_target(app_type, None, str(doc.get("parcel_id", "")))

    now = _now()
    deadline_at = now + timedelta(days=deadline_days)
    citizen_field = "applicant_id" if app_type == "mutation" else "complainant_id"
    escalation_id = f"ESC-{now.strftime('%Y%m%d')}-{str(uuid.uuid4())[:8].upper()}"

    record = {
        "escalation_id":  escalation_id,
        "app_type":       app_type,
        "app_id":         app_id,
        "application_id": doc.get("application_id") or doc.get("dispute_id") or app_id,
        "tracking_id":    doc.get("tracking_id", ""),
        # escalation-specific
        "category":       category,
        "reason":         reason,
        "detailed_explanation": explanation or reason,
        "verification_performed": actions,
        "evidence_examined":     evidence,
        "unresolved_matters":    unresolved,
        "survey_required":       survey_req,
        "guidance_requested":    guidance,
        "priority":       priority,
        "status":         "AWAITING_COLLECTOR_REVIEW",
        "escalated_by":   ObjectId(str(request.user.pk)),
        "escalated_by_name": _user_name(db, request.user.pk),
        "collector_id":   target["user_id"] if target else None,
        "collector_name": _user_name(db, target["user_id"]) if target else "",
        "responsible_officer": target["user_id"] if target else None,
        "responsible_officer_name": _user_name(db, target["user_id"]) if target else "",
        # case context
        "citizen_id":     doc.get(citizen_field),
        "citizen_name":   _user_name(db, doc.get(citizen_field)) if doc.get(citizen_field) else "",
        "parcel_id":      doc.get("parcel_id"),
        "village_id":     geo["village_id"],
        "village_name":   geo["village_name"],
        "tehsil_name":    geo["tehsil_name"],
        "district_id":    geo["district_id"],
        "district_name":  geo["district_name"],
        "state_id":       None,
        # tracking
        "escalated_at":   now,
        "deadline_at":    deadline_at,
        "last_action":    "escalated",
        "last_action_at": now,
        "next_required_action": "collector_review",
        "action_history": [{
            "action": "ESCALATED_TO_DISTRICT_COLLECTOR",
            "actor":  str(request.user.pk),
            "actor_name": _user_name(db, request.user.pk),
            "at":     now,
            "summary": reason,
        }],
        "created_at": now,
        "updated_at": now,
    }
    db.escalations.insert_one(record)

    # ── Inline fields on the original application ─────────────────────────
    db[collection].update_one(
        {"_id": ObjectId(app_id)},
        {"$set": {
            "escalation_level":  (doc.get("escalation_level", 0) or 0) + 1,
            "escalated_to":      target["user_id"] if target else None,
            "escalated_to_role": target["role"] if target else "district_collector",
            "escalated_by":      ObjectId(str(request.user.pk)),
            "escalated_at":      now,
            "escalation_reason": reason,
            "escalation_category": category,
            "escalation_priority": priority,
            "escalation_status": "AWAITING_COLLECTOR_REVIEW",
            "escalation_id":     escalation_id,
            "escalation_deadline_at": deadline_at,
            "actions_taken":     actions,
            "recommendation":    guidance,
            "updated_at":        now,
        }},
    )

    # ── Unified history + audit (same collections the engine uses) ────────
    db.escalation_history.insert_one({
        "event_id":          str(uuid.uuid4()),
        "application_id":    app_id,
        "application_type":  app_type,
        "prev_assigned_to":  str(doc.get("reviewed_by", "") or ""),
        "new_assigned_to":   str(target["user_id"]) if target else None,
        "prev_escalation_level": doc.get("escalation_level", 0) or 0,
        "new_escalation_level":  (doc.get("escalation_level", 0) or 0) + 1,
        "reason":            f"[{category}] {reason}",
        "missed_deadline":   None,
        "event_timestamp":   now,
        "result":            "escalated",
        "notification_id":   None,
        "actor":             str(request.user.pk),
    })
    _audit(db, "CASE_ESCALATED", app_type, app_id, request,
           {"reason": reason, "category": category, "priority": priority,
            "escalation_id": escalation_id}, risk="HIGH")

    # ── Notifications ──────────────────────────────────────────────────────
    app_display = record["application_id"]
    if target:
        _notify(db, target["user_id"],
                f"Escalated Case Requires Your Review — {app_type.title()} {app_display}",
                f"Escalated by {record['escalated_by_name']}. Category: {category.replace('_',' ')}. "
                f"Priority: {priority}. Deadline: {deadline_at.strftime('%d %b %Y')}. Reason: {reason[:120]}",
                app_type, app_id)
    else:
        admin = db.users.find_one({"role": "admin", "is_active": True})
        if admin:
            _notify(db, admin["_id"],
                    "Escalation Unroutable — No District Collector Found",
                    f"{app_type.title()} {app_display} was escalated but no District Collector "
                    f"is configured for district {geo['district_name'] or '(unknown)'}.",
                    app_type, app_id)

    citizen_id = doc.get(citizen_field)
    if citizen_id:
        _notify(db, citizen_id,
                "Your Application Has Been Escalated",
                f"Your {app_type} application {app_display} has been escalated to the "
                f"District Collector for supervisory review.",
                app_type, app_id)

    # Immutable case remark
    db.case_remarks.insert_one({
        "remark_id":   str(uuid.uuid4()),
        "app_type":    app_type,
        "app_id":      app_id,
        "officer_id":  str(request.user.pk),
        "officer_name": record["escalated_by_name"],
        "remark_type": "escalation",
        "remark":      f"Case escalated to District Collector. Category: {category}. Reason: {reason}.",
        "is_public":   False,
        "next_action": "awaiting_district_collector_review",
        "created_at":  now,
        "_immutable":  True,
    })

    return True, {"escalation_id": escalation_id, "collector": record["collector_name"],
                  "deadline_at": deadline_at}, 201


# ═════════════════════════════════════════════════════════════════════════════
# VIEWS
# ═════════════════════════════════════════════════════════════════════════════

def _dc_jurisdiction_filter(db, request):
    """Return district_ids list for scoping. Admin → None (unrestricted)."""
    if request.user.role == "admin":
        return None
    districts = officer_assigned_district_ids(request.user)
    return [d for d in (districts or [])]


class CollectorEscalationsView(APIView):
    """
    GET /api/cases/collector/escalations/
    District Collector's escalated-case queue (filters + pagination).
    """
    permission_classes = [IsAuthenticated]

    def get(self, request):
        if not request.user.has_role("district_collector", "admin"):
            return forbidden("Only the District Collector can view the escalation queue.")

        db = get_db()
        q = {}
        p = request.query_params

        district_ids = _dc_jurisdiction_filter(db, request)
        if district_ids is not None:
            if not district_ids:
                # DC with no assigned districts sees nothing (no fail-open)
                q["district_id"] = "___none___"
            else:
                q["district_id"] = {"$in": district_ids}

        if p.get("app_type"):       q["app_type"] = p["app_type"]
        if p.get("category"):       q["category"] = p["category"]
        if p.get("priority"):       q["priority"] = p["priority"]
        if p.get("status"):         q["status"] = p["status"]
        if p.get("village_id"):     q["village_id"] = ObjectId(p["village_id"])
        if p.get("district_id"):    q["district_id"] = ObjectId(p["district_id"])
        if p.get("app_id"):         q["app_id"] = p["app_id"]
        if p.get("application_id"):
            q["application_id"] = {"$regex": p["application_id"], "$options": "i"}
        if p.get("overdue") in ("true", "1"):
            q["deadline_at"] = {"$lt": _now()}
            q["status"] = {"$nin": ["COMPLETED", "DECISION_RECORDED",
                                    "REFERRED_TO_COMPETENT_AUTHORITY"]}
        if p.get("pending_action") in ("true", "1"):
            q["status"] = {"$in": ["AWAITING_COLLECTOR_REVIEW", "UNDER_COLLECTOR_REVIEW",
                                  "AWAITING_COLLECTOR_DECISION", "CLARIFICATION_REQUIRED"]}

        total = db.escalations.count_documents(q)
        page  = max(1, int(p.get("page", 1)))
        size  = min(100, int(p.get("page_size", 20)))
        docs = list(db.escalations.find(q).sort("escalated_at", -1)
                    .skip((page - 1) * size).limit(size))

        return success(data={
            "results": [mongo_doc_to_dict(d) for d in docs],
            "total": total, "page": page, "page_size": size,
        })


class CollectorEscalationDetailView(APIView):
    """
    GET /api/cases/collector/escalations/<esc_id>/
    One escalation record (referenced application data is fetched through the
    existing enriched detail endpoints).
    """
    permission_classes = [IsAuthenticated]

    def get(self, request, esc_id):
        if not request.user.has_role("district_collector", "admin"):
            return forbidden()
        db = get_db()
        doc = db.escalations.find_one({"escalation_id": esc_id})
        if not doc:
            try:
                doc = db.escalations.find_one({"_id": ObjectId(esc_id)})
            except Exception:
                doc = None
        if not doc:
            return not_found("Escalation not found.")
        # Jurisdiction
        if request.user.role != "admin":
            districts = [d for d in (officer_assigned_district_ids(request.user) or [])]
            if not districts or doc.get("district_id") not in districts:
                return forbidden("This escalation is outside your jurisdiction.")
        return success(data=mongo_doc_to_dict(doc))


class CollectorActionView(APIView):
    """
    POST /api/cases/collector/escalations/<esc_id>/action/
    Unified District Collector action endpoint.
    Body: { action, ...action-specific fields }
    """
    permission_classes = [IsAuthenticated]

    def post(self, request, esc_id):
        if not request.user.has_role("district_collector", "admin"):
            return forbidden("Only the District Collector can act on escalated cases.")

        db = get_db()
        esc = db.escalations.find_one({"escalation_id": esc_id})
        if not esc:
            return not_found("Escalation not found.")

        # Jurisdiction
        if request.user.role != "admin":
            districts = [d for d in (officer_assigned_district_ids(request.user) or [])]
            if not districts or esc.get("district_id") not in districts:
                return forbidden("This escalation is outside your jurisdiction.")

        d = request.data or {}
        action = d.get("action", "")
        if action not in COLLECTOR_ACTION_TYPES:
            return error(f"action must be one of: {', '.join(sorted(COLLECTOR_ACTION_TYPES))}")

        if esc["status"] in ("COMPLETED", "DECISION_RECORDED",
                             "REFERRED_TO_COMPETENT_AUTHORITY") and action != "record_observation":
            return error(f"This escalation is already closed (status {esc['status']}).")

        now = _now()
        collector_id = str(request.user.pk)
        collector_name = _user_name(db, request.user.pk)
        app_type, app_id = esc["app_type"], esc["app_id"]
        app_display = esc["application_id"]
        collection = "mutation_requests" if app_type == "mutation" else "land_disputes"
        ro_id = str(esc.get("escalated_by", "") or "")

        def _push_history(summary, new_status=None, extra_set=None):
            entry = {
                "action": action, "actor": collector_id, "actor_name": collector_name,
                "at": now, "summary": summary,
            }
            db.escalations.update_one(
                {"_id": esc["_id"]},
                {"$push": {"action_history": entry},
                 "$set": {"last_action": action, "last_action_at": now, "updated_at": now,
                          **({"status": new_status} if new_status else {}),
                          **(extra_set or {})}},
            )

        # ── A. record_observation ──────────────────────────────────────────
        if action == "record_observation":
            obs = d.get("observation", "").strip()
            if len(obs) < 10:
                return error("observation is required (min 10 characters).")
            missing = d.get("missing_information", "").strip()
            findings = d.get("findings", "").strip()
            instructions = d.get("instructions", "").strip()
            new_status = "UNDER_COLLECTOR_REVIEW" if esc["status"] == "AWAITING_COLLECTOR_REVIEW" else esc["status"]
            _push_history(f"Observation: {obs[:200]}", new_status=new_status,
                          extra_set={"next_required_action": "collector_review_continues"})
            # Timestamped official remark linked to the collector
            db.case_remarks.insert_one({
                "remark_id": str(uuid.uuid4()),
                "app_type": app_type, "app_id": app_id,
                "officer_id": collector_id, "officer_name": collector_name,
                "designation": "district_collector",
                "remark_type": "collector_observation",
                "remark": obs + (f" | Missing info: {missing}" if missing else "")
                          + (f" | Findings: {findings}" if findings else "")
                          + (f" | Instructions: {instructions}" if instructions else ""),
                "is_public": False,
                "next_action": instructions or "under_collector_review",
                "created_at": now,
                "_immutable": True,
            })
            _audit(db, "COLLECTOR_OBSERVATION", app_type, app_id, request,
                   {"observation": obs[:300]}, risk="LOW")
            return success(message="Observation recorded.")

        # ── B. request_investigation / D. return_case ──────────────────────
        if action in ("request_investigation", "return_case"):
            reason = d.get("reason", "").strip()
            instructions = d.get("instructions", "").strip()
            if not reason or not instructions:
                return error("reason and instructions are mandatory when returning a case.")
            deadline_days = d.get("deadline_days", 7)
            try:
                deadline_days = int(deadline_days)
            except (TypeError, ValueError):
                deadline_days = 7
            compliance_at = now + timedelta(days=deadline_days)
            _push_history(
                f"Returned to Revenue Officer. Reason: {reason[:150]}. "
                f"Instructions: {instructions[:150]}. Deadline: {compliance_at.date()}.",
                new_status="RETURNED_FOR_FURTHER_INVESTIGATION",
                extra_set={
                    "compliance_deadline_at": compliance_at,
                    "next_required_action": "revenue_officer_investigation",
                    "responsible_officer": esc.get("escalated_by"),
                    "responsible_officer_name": esc.get("escalated_by_name", ""),
                    "return_reason": reason,
                    "return_instructions": instructions,
                    "missing_information": d.get("missing_information", "").strip(),
                    "required_evidence": d.get("required_evidence", "").strip(),
                },
            )
            # Application inline status
            db[collection].update_one(
                {"_id": ObjectId(app_id)},
                {"$set": {"escalation_status": "RETURNED_FOR_FURTHER_INVESTIGATION",
                          "updated_at": now}},
            )
            _notify(db, ro_id,
                    f"Collector Returned Escalated {app_type.title()} {app_display}",
                    f"The District Collector returned the case for further investigation. "
                    f"Instructions: {instructions[:150]}. Compliance deadline: {compliance_at.strftime('%d %b %Y')}.",
                    app_type, app_id)
            db.case_remarks.insert_one({
                "remark_id": str(uuid.uuid4()),
                "app_type": app_type, "app_id": app_id,
                "officer_id": collector_id, "officer_name": collector_name,
                "designation": "district_collector",
                "remark_type": "collector_return",
                "remark": f"Returned for further investigation. Reason: {reason}. Instructions: {instructions}.",
                "is_public": False,
                "next_action": "revenue_officer_investigation",
                "created_at": now, "_immutable": True,
            })
            _audit(db, "COLLECTOR_RETURNED_CASE", app_type, app_id, request,
                   {"reason": reason, "deadline": str(compliance_at.date())}, risk="HIGH")
            return success(message="Case returned to the Revenue Officer for further investigation.")

        # ── C. request_survey ──────────────────────────────────────────────
        if action == "request_survey":
            reason = d.get("reason", "").strip()
            issue = d.get("issue_to_verify", "").strip()
            if not reason or not issue:
                return error("reason and issue_to_verify are required to request a survey.")
            _push_history(
                f"Further survey requested. Issue: {issue[:150]}. Reason: {reason[:150]}.",
                new_status="FURTHER_SURVEY_REQUIRED",
                extra_set={
                    "next_required_action": "revenue_officer_arrange_survey",
                    "responsible_officer": esc.get("escalated_by"),
                    "responsible_officer_name": esc.get("escalated_by_name", ""),
                    "survey_issue": issue,
                },
            )
            db[collection].update_one(
                {"_id": ObjectId(app_id)},
                {"$set": {"escalation_status": "FURTHER_SURVEY_REQUIRED", "updated_at": now}},
            )
            # Existing survey reports are preserved — the RO arranges the
            # surveyor through the existing assignment workflow.
            _notify(db, ro_id,
                    f"Collector Requires Further Survey — {app_type.title()} {app_display}",
                    f"Please arrange an authorized surveyor. Issue to verify: {issue[:150]}. Reason: {reason[:120]}.",
                    app_type, app_id)
            _audit(db, "COLLECTOR_SURVEY_REQUESTED", app_type, app_id, request,
                   {"issue": issue, "reason": reason}, risk="MEDIUM")
            return success(message="Survey request sent to the Revenue Officer (existing assignment workflow applies).")

        # ── clarification ──────────────────────────────────────────────────
        if action == "clarification":
            question = d.get("clarification", "").strip()
            if not question:
                return error("clarification text is required.")
            _push_history(f"Clarification requested: {question[:200]}",
                          new_status="CLARIFICATION_REQUIRED",
                          extra_set={"next_required_action": "revenue_officer_response",
                                     "responsible_officer": esc.get("escalated_by"),
                                     "responsible_officer_name": esc.get("escalated_by_name", "")})
            db[collection].update_one(
                {"_id": ObjectId(app_id)},
                {"$set": {"escalation_status": "CLARIFICATION_REQUIRED", "updated_at": now}},
            )
            _notify(db, ro_id,
                    f"Collector Requires Clarification — {app_type.title()} {app_display}",
                    question[:300], app_type, app_id)
            _audit(db, "COLLECTOR_CLARIFICATION_REQUESTED", app_type, app_id, request,
                   {"question": question[:200]}, risk="LOW")
            return success(message="Clarification requested from the Revenue Officer.")

        # ── E. reassign ─────────────────────────────────────────────────────
        if action == "reassign":
            new_officer = d.get("new_officer_id", "").strip()
            reason = d.get("reason", "").strip()
            if not new_officer or not reason:
                return error("new_officer_id and reason are required.")
            officer = db.users.find_one({"_id": ObjectId(new_officer), "is_active": True,
                                          "role": "revenue_officer"})
            if not officer:
                return error("Target officer is not an active Revenue Officer.")
            # Jurisdiction: officer must be assigned to the escalation's district
            o_profile = db.user_profiles.find_one({"user_id": officer["_id"]})
            assigned = [str(x) for x in (o_profile.get("assigned_districts", []) if o_profile else [])]
            if esc.get("district_id") and assigned and str(esc["district_id"]) not in assigned:
                return error("Target Revenue Officer is not assigned to this district.")
            prev_officer = esc.get("responsible_officer_name", "")
            _push_history(
                f"Reassigned to {officer.get('username','')}. Reason: {reason[:150]}.",
                new_status=esc["status"],
                extra_set={"responsible_officer": officer["_id"],
                           "responsible_officer_name": _user_name(db, officer["_id"]) or officer.get("username", ""),
                           "reassigned_from": esc.get("responsible_officer"),
                           "reassignment_reason": reason},
            )
            _notify(db, officer["_id"],
                    f"Escalated {app_type.title()} {app_display} Reassigned to You",
                    f"Reassigned by the District Collector. Reason: {reason[:150]}.",
                    app_type, app_id)
            if esc.get("responsible_officer"):
                _notify(db, esc["responsible_officer"],
                        f"Escalated {app_type.title()} {app_display} Reassigned",
                        f"The case was reassigned. Reason: {reason[:150]}.",
                        app_type, app_id)
            _audit(db, "COLLECTOR_REASSIGNED", app_type, app_id, request,
                   {"from": str(esc.get("responsible_officer")),
                    "to": new_officer, "reason": reason}, risk="HIGH")
            return success(message="Escalation reassigned. All case history is preserved.")

        # ── F. decision ─────────────────────────────────────────────────────
        if action == "decision":
            decision = d.get("decision", "").strip()
            reason = d.get("reason", "").strip()
            if decision not in ("approve", "reject", "issue_order", "refer", "direct_compliance"):
                return error("decision must be one of: approve, reject, issue_order, refer, direct_compliance")
            if len(reason) < 10:
                return error("A decision reason (min 10 characters) is required.")

            # Load the ORIGINAL application and decide through its existing workflow
            app = db[collection].find_one({"_id": ObjectId(app_id)})
            if not app:
                return not_found("Original application not found.")

            try:
                if app_type == "mutation":
                    from mutations.services.mutation_service import MutationService
                    if decision == "approve":
                        MutationService.review_mutation(
                            app_id, "approved", collector_id,
                            remarks=f"[Collector Order] {reason}")
                        new_status, notify_citizen = "DECISION_RECORDED", True
                    elif decision == "reject":
                        MutationService.review_mutation(
                            app_id, "rejected", collector_id,
                            remarks=f"[Collector Order] {reason}")
                        new_status, notify_citizen = "DECISION_RECORDED", True
                    elif decision == "refer":
                        new_status, notify_citizen = "REFERRED_TO_COMPETENT_AUTHORITY", True
                    else:  # issue_order / direct_compliance
                        new_status, notify_citizen = "INSTRUCTED_FOR_COMPLIANCE", False
                else:
                    from disputes.services.dispute_service import DisputeService
                    if decision == "approve":
                        DisputeService.update_status(
                            app_id, "resolved", collector_id,
                            public_remarks=f"[Collector Order] {reason}")
                        new_status, notify_citizen = "DECISION_RECORDED", True
                    elif decision == "reject":
                        DisputeService.update_status(
                            app_id, "closed", collector_id,
                            public_remarks=f"[Collector Order] {reason}")
                        new_status, notify_citizen = "DECISION_RECORDED", True
                    elif decision == "refer":
                        new_status, notify_citizen = "REFERRED_TO_COMPETENT_AUTHORITY", True
                    else:
                        new_status, notify_citizen = "INSTRUCTED_FOR_COMPLIANCE", False
            except (ValueError, PermissionError) as exc:
                return error(f"Decision could not be recorded through the application workflow: {exc}", 409)

            order_details = d.get("order_details", "").strip()
            _push_history(
                f"Collector decision: {decision}. Reason: {reason[:200]}.",
                new_status=new_status,
                extra_set={
                    "decision": decision,
                    "decision_reason": reason,
                    "decision_order_details": order_details,
                    "decision_by": collector_id,
                    "decision_by_name": collector_name,
                    "decision_at": now,
                    "next_required_action": "none" if new_status == "DECISION_RECORDED" else "compliance_follow_up",
                },
            )
            # Reflect on the application
            db[collection].update_one(
                {"_id": ObjectId(app_id)},
                {"$set": {"escalation_status": new_status, "updated_at": now,
                          **({"collector_decision": decision,
                              "collector_decision_reason": reason,
                              "collector_decision_at": now} if new_status == "DECISION_RECORDED" else {})}},
            )
            # Immutable decision document (remark)
            db.case_remarks.insert_one({
                "remark_id": str(uuid.uuid4()),
                "app_type": app_type, "app_id": app_id,
                "officer_id": collector_id, "officer_name": collector_name,
                "designation": "district_collector",
                "remark_type": "collector_decision",
                "remark": f"DECISION: {decision}. Reason: {reason}."
                          + (f" Order details: {order_details}" if order_details else ""),
                "is_public": True,
                "next_action": "none",
                "created_at": now, "_immutable": True,
            })
            # Notify RO
            _notify(db, ro_id,
                    f"Collector Decision Recorded — {app_type.title()} {app_display}",
                    f"Decision: {decision}. Reason: {reason[:200]}.",
                    app_type, app_id)
            # Citizen notification (approve/reject/refer already notify via the
            # application workflow; refer/issue handled here)
            if decision == "refer" and esc.get("citizen_id"):
                _notify(db, esc["citizen_id"],
                        "Your Application Has Been Referred",
                        f"Your {app_type} application {app_display} was referred to the competent "
                        f"authority by the District Collector.",
                        app_type, app_id)
            _audit(db, "COLLECTOR_DECISION", app_type, app_id, request,
                   {"decision": decision, "reason": reason}, risk="CRITICAL")
            return success(message=f"Decision '{decision}' recorded and the application workflow was updated.")

        return error("Unsupported action.")


class CollectorSummaryView(APIView):
    """
    GET /api/cases/collector/summary/
    District-wide overview statistics for the Collector dashboard.
    """
    permission_classes = [IsAuthenticated]

    def get(self, request):
        if not request.user.has_role("district_collector", "admin"):
            return forbidden()
        db = get_db()

        district_ids = _dc_jurisdiction_filter(db, request)
        if district_ids is None:
            parcel_q = {}
            esc_q = {}
        elif not district_ids:
            parcel_q = {"parcel_id": "___none___"}
            esc_q = {"district_id": "___none___"}
        else:
            block_ids = [b["_id"] for b in db.blocks.find({"district_id": {"$in": district_ids}}, {"_id": 1})]
            vill_ids  = [v["_id"] for v in db.villages.find({"block_id": {"$in": block_ids}}, {"_id": 1})]
            parcel_ids = [p["_id"] for p in db.land_parcels.find({"village_id": {"$in": vill_ids}}, {"_id": 1})]
            parcel_q = {"parcel_id": {"$in": parcel_ids}}
            esc_q = {"district_id": {"$in": district_ids}}

        OPEN_STATUSES = ["COMPLETED", "DECISION_RECORDED", "REFERRED_TO_COMPETENT_AUTHORITY"]

        return success(data={
            # district-wide monitoring
            "mutations_total":    db.mutation_requests.count_documents(parcel_q),
            "mutations_pending":  db.mutation_requests.count_documents({**parcel_q, "status": {"$in": ["pending", "under_review"]}}),
            "mutations_approved": db.mutation_requests.count_documents({**parcel_q, "status": "approved"}),
            "mutations_overdue":  db.mutation_requests.count_documents({**parcel_q, "is_overdue": True, "status": {"$in": ["pending", "under_review"]}}),
            "disputes_total":     db.land_disputes.count_documents(parcel_q),
            "disputes_open":      db.land_disputes.count_documents({**parcel_q, "status": {"$in": ["open", "under_investigation"]}}),
            "disputes_resolved":  db.land_disputes.count_documents({**parcel_q, "status": "resolved"}),
            "disputes_overdue":   db.land_disputes.count_documents({**parcel_q, "is_overdue": True, "status": {"$in": ["open", "under_investigation"]}}),
            "surveys_total":      db.survey_assignments.count_documents(parcel_q),
            "surveys_pending":    db.survey_assignments.count_documents({**parcel_q, "status": "assigned"}),
            "surveys_completed":  db.survey_assignments.count_documents({**parcel_q, "status": "completed"}),
            "surveys_overdue":    db.survey_assignments.count_documents({**parcel_q, "is_overdue": True, "status": "assigned"}),
            # escalation queue
            "escalations_total":             db.escalations.count_documents(esc_q),
            "escalations_open":              db.escalations.count_documents({**esc_q, "status": {"$nin": OPEN_STATUSES}}),
            "escalations_awaiting_review":   db.escalations.count_documents({**esc_q, "status": "AWAITING_COLLECTOR_REVIEW"}),
            "escalations_under_review":      db.escalations.count_documents({**esc_q, "status": "UNDER_COLLECTOR_REVIEW"}),
            "escalations_returned":          db.escalations.count_documents({**esc_q, "status": "RETURNED_FOR_FURTHER_INVESTIGATION"}),
            "escalations_survey_required":   db.escalations.count_documents({**esc_q, "status": "FURTHER_SURVEY_REQUIRED"}),
            "escalations_awaiting_decision": db.escalations.count_documents({**esc_q, "status": "AWAITING_COLLECTOR_DECISION"}),
            "escalations_overdue":           db.escalations.count_documents({**esc_q, "deadline_at": {"$lt": _now()}, "status": {"$nin": OPEN_STATUSES}}),
            "escalations_decided":           db.escalations.count_documents({**esc_q, "status": {"$in": OPEN_STATUSES}}),
        })


class CollectorOfficersView(APIView):
    """
    GET /api/cases/collector/officers/
    Revenue Officers and Surveyors in the Collector's district with
    workload counts (officer/surveyor monitoring, Part 1 scope).
    """
    permission_classes = [IsAuthenticated]

    def get(self, request):
        if not request.user.has_role("district_collector", "admin"):
            return forbidden()
        db = get_db()
        district_ids = _dc_jurisdiction_filter(db, request)

        if district_ids is None:
            officers = list(db.users.find({"role": "revenue_officer", "is_active": True}))
            surveyors = list(db.users.find({"role": "surveyor", "is_active": True}))
        elif not district_ids:
            return success(data={"revenue_officers": [], "surveyors": []})
        else:
            dist_set = [str(x) for x in district_ids]
            def _in_district(u):
                prof = db.user_profiles.find_one({"user_id": u["_id"]})
                assigned = [str(x) for x in (prof.get("assigned_districts", []) if prof else [])]
                return (not assigned) or any(d in dist_set for d in assigned)
            officers = [u for u in db.users.find({"role": "revenue_officer", "is_active": True}) if _in_district(u)]
            surveyors = [u for u in db.users.find({"role": "surveyor", "is_active": True}) if _in_district(u)]

        def _ro_stats(u):
            uid = u["_id"]
            return {
                "user_id": str(uid),
                "name": _user_name(db, uid) or u.get("username", ""),
                "email": u.get("email", ""),
                "mutations_open": db.mutation_requests.count_documents(
                    {"reviewed_by": uid, "status": {"$in": ["pending", "under_review"]}}),
                "disputes_open": db.land_disputes.count_documents(
                    {"updated_by": uid, "status": {"$in": ["open", "under_investigation"]}}),
                "escalated_by_me": db.escalations.count_documents({"escalated_by": uid}),
            }

        def _sv_stats(u):
            uid = u["_id"]
            return {
                "user_id": str(uid),
                "name": _user_name(db, uid) or u.get("username", ""),
                "email": u.get("email", ""),
                "assignments_active": db.survey_assignments.count_documents(
                    {"surveyor_id": uid, "status": "assigned"}),
                "assignments_overdue": db.survey_assignments.count_documents(
                    {"surveyor_id": uid, "is_overdue": True, "status": "assigned"}),
                "assignments_completed": db.survey_assignments.count_documents(
                    {"surveyor_id": uid, "status": "completed"}),
            }

        return success(data={
            "revenue_officers": [_ro_stats(u) for u in officers],
            "surveyors":        [_sv_stats(u) for u in surveyors],
        })


class CollectorAnalyticsView(APIView):
    """
    GET /api/cases/collector/analytics/
    District-scoped analytics for the DC module.
    Covers mutations, disputes, surveys and escalations from actual DB data.
    Params: days (default 90), district_id (optional sub-filter)
    """
    permission_classes = [IsAuthenticated]

    def get(self, request):
        if not request.user.has_role("district_collector", "admin"):
            return forbidden()

        db = get_db()
        from datetime import timedelta
        days = int(request.query_params.get("days", 90))
        since = _now() - timedelta(days=days)

        district_ids = _dc_jurisdiction_filter(db, request)
        if district_ids is None:
            parcel_q = {}
            esc_q    = {}
        elif not district_ids:
            return success(data={"error": "No districts assigned to this Collector."})
        else:
            block_ids  = [b["_id"] for b in db.blocks.find({"district_id": {"$in": district_ids}}, {"_id": 1})]
            vill_ids   = [v["_id"] for v in db.villages.find({"block_id": {"$in": block_ids}}, {"_id": 1})]
            parcel_ids = [p["_id"] for p in db.land_parcels.find({"village_id": {"$in": vill_ids}}, {"_id": 1})]
            parcel_q   = {"parcel_id": {"$in": parcel_ids}}
            esc_q      = {"district_id": {"$in": district_ids}}

        # ── Mutation analytics ────────────────────────────────────────────
        mut_pipeline_by_type = list(db.mutation_requests.aggregate([
            {"$match": parcel_q},
            {"$group": {"_id": "$mutation_type", "count": {"$sum": 1}}},
            {"$sort": {"count": -1}},
        ]))
        mutations_analytics = {
            "total":     db.mutation_requests.count_documents(parcel_q),
            "pending":   db.mutation_requests.count_documents({**parcel_q, "status": {"$in": ["pending", "under_review"]}}),
            "approved":  db.mutation_requests.count_documents({**parcel_q, "status": "approved"}),
            "rejected":  db.mutation_requests.count_documents({**parcel_q, "status": "rejected"}),
            "overdue":   db.mutation_requests.count_documents({**parcel_q, "is_overdue": True}),
            "escalated": db.mutation_requests.count_documents({**parcel_q, "escalation_level": {"$gte": 1}}),
            "by_type":   [{"type": r["_id"] or "unknown", "count": r["count"]} for r in mut_pipeline_by_type],
        }
        # Average processing time (approved/rejected with both dates)
        processed = list(db.mutation_requests.find(
            {**parcel_q, "status": {"$in": ["approved", "rejected"]},
             "submitted_at": {"$exists": True}, "reviewed_at": {"$exists": True}},
            {"submitted_at": 1, "reviewed_at": 1}
        ).limit(500))
        if processed:
            diffs = []
            for m in processed:
                s = m["submitted_at"]
                r = m["reviewed_at"]
                if hasattr(s, "tzinfo") and s.tzinfo is None:
                    from datetime import timezone; s = s.replace(tzinfo=timezone.utc)
                if hasattr(r, "tzinfo") and r.tzinfo is None:
                    from datetime import timezone; r = r.replace(tzinfo=timezone.utc)
                diffs.append((r - s).days)
            mutations_analytics["avg_processing_days"] = round(sum(diffs) / len(diffs), 1)
        else:
            mutations_analytics["avg_processing_days"] = None

        # ── Dispute analytics ─────────────────────────────────────────────
        disp_pipeline_by_type = list(db.land_disputes.aggregate([
            {"$match": parcel_q},
            {"$group": {"_id": "$dispute_type", "count": {"$sum": 1}}},
            {"$sort": {"count": -1}},
        ]))
        disputes_analytics = {
            "total":     db.land_disputes.count_documents(parcel_q),
            "pending":   db.land_disputes.count_documents({**parcel_q, "status": {"$in": ["open", "under_investigation"]}}),
            "resolved":  db.land_disputes.count_documents({**parcel_q, "status": "resolved"}),
            "closed":    db.land_disputes.count_documents({**parcel_q, "status": "closed"}),
            "overdue":   db.land_disputes.count_documents({**parcel_q, "is_overdue": True}),
            "escalated": db.land_disputes.count_documents({**parcel_q, "escalation_level": {"$gte": 1}}),
            "by_type":   [{"type": r["_id"] or "unknown", "count": r["count"]} for r in disp_pipeline_by_type],
        }

        # ── Survey analytics ──────────────────────────────────────────────
        surveys_analytics = {
            "total":          db.survey_assignments.count_documents(parcel_q),
            "pending":        db.survey_assignments.count_documents({**parcel_q, "status": "assigned"}),
            "submitted":      db.survey_assignments.count_documents({**parcel_q, "status": "submitted"}),
            "completed":      db.survey_assignments.count_documents({**parcel_q, "status": "completed"}),
            "overdue":        db.survey_assignments.count_documents({**parcel_q, "is_overdue": True}),
            "escalated":      db.survey_assignments.count_documents({**parcel_q, "escalation_level": {"$gte": 1}}),
        }
        total_sa = surveys_analytics["total"]
        surveys_analytics["completion_rate"] = (
            round(surveys_analytics["completed"] / total_sa * 100, 1) if total_sa else 0
        )

        # ── Escalation analytics ──────────────────────────────────────────
        CLOSED = ["COMPLETED", "DECISION_RECORDED", "REFERRED_TO_COMPETENT_AUTHORITY"]
        esc_by_category = list(db.escalations.aggregate([
            {"$match": esc_q},
            {"$group": {"_id": "$category", "count": {"$sum": 1}}},
            {"$sort": {"count": -1}},
        ]))
        esc_by_officer = list(db.escalations.aggregate([
            {"$match": esc_q},
            {"$group": {"_id": "$escalated_by_name", "count": {"$sum": 1}}},
            {"$sort": {"count": -1}},
            {"$limit": 10},
        ]))
        escalations_analytics = {
            "total":           db.escalations.count_documents(esc_q),
            "mutations":       db.escalations.count_documents({**esc_q, "app_type": "mutation"}),
            "disputes":        db.escalations.count_documents({**esc_q, "app_type": "dispute"}),
            "open":            db.escalations.count_documents({**esc_q, "status": {"$nin": CLOSED}}),
            "pending_action":  db.escalations.count_documents({**esc_q, "status": {"$in": [
                "AWAITING_COLLECTOR_REVIEW", "AWAITING_COLLECTOR_DECISION", "CLARIFICATION_REQUIRED",
            ]}}),
            "returned":        db.escalations.count_documents({**esc_q, "status": "RETURNED_FOR_FURTHER_INVESTIGATION"}),
            "completed":       db.escalations.count_documents({**esc_q, "status": {"$in": CLOSED}}),
            "overdue":         db.escalations.count_documents({**esc_q, "deadline_at": {"$lt": _now()}, "status": {"$nin": CLOSED}}),
            "by_category":     [{"category": r["_id"] or "other", "count": r["count"]} for r in esc_by_category],
            "by_officer":      [{"officer": r["_id"] or "unknown", "count": r["count"]} for r in esc_by_officer],
        }

        # ── Geographic summary (village-level) ────────────────────────────
        # Only if parcel scope is set (don't scan all villages for admin)
        geo_summary = []
        if parcel_q and parcel_ids:
            vill_pipeline = list(db.mutation_requests.aggregate([
                {"$match": parcel_q},
                {"$group": {"_id": "$parcel_id", "count": {"$sum": 1}}},
            ]))
            # Resolve village names for top parcels
            parcel_to_village = {}
            for item in vill_pipeline:
                pid = item["_id"]
                if pid not in parcel_to_village:
                    p = db.land_parcels.find_one({"_id": pid}, {"village_id": 1})
                    if p:
                        v = db.villages.find_one({"_id": p.get("village_id")}, {"name": 1})
                        parcel_to_village[str(pid)] = v.get("name", "Unknown") if v else "Unknown"
            # Group by village
            village_counts = {}
            for item in vill_pipeline:
                vname = parcel_to_village.get(str(item["_id"]), "Unknown")
                village_counts[vname] = village_counts.get(vname, 0) + item["count"]
            geo_summary = sorted(
                [{"village": k, "mutations": v} for k, v in village_counts.items()],
                key=lambda x: x["mutations"], reverse=True
            )[:20]

        return success(data={
            "period_days":  days,
            "mutations":    mutations_analytics,
            "disputes":     disputes_analytics,
            "surveys":      surveys_analytics,
            "escalations":  escalations_analytics,
            "geographic":   geo_summary,
        })
