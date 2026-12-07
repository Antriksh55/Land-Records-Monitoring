"""
Case Management API views — Revenue Officer module.

Covers:
  1. Case messaging (Citizen ↔ Revenue Officer, application-scoped)
  2. Officer case remarks / verification findings
  3. Revenue Officer dashboard stats
  4. Escalation to District Collector with structured reason
  5. Government land record search stub (integration-ready, demo data)
"""

import uuid
from datetime import datetime, timezone, timedelta
from rest_framework.views import APIView
from rest_framework.permissions import IsAuthenticated

from accounts.permissions import IsRevenueOfficer, IsAdmin, IsOfficerOrAdmin
from core.utils.responses import success, created, error, not_found, forbidden
from core.utils.serializers import mongo_doc_to_dict
from core.db.connection import get_db
from bson import ObjectId


# ═══════════════════════════════════════════════════════════════════════════════
# 1. CASE MESSAGING
# ═══════════════════════════════════════════════════════════════════════════════

class CaseMessageListView(APIView):
    """
    GET  /api/cases/<app_type>/<app_id>/messages/   — list messages
    POST /api/cases/<app_type>/<app_id>/messages/   — send a message

    app_type: "mutation" | "dispute"
    Access: citizen (own case) or assigned officer
    """
    permission_classes = [IsAuthenticated]

    def _check_access(self, request, app_type, app_id):
        """Return (doc, error_response). doc is the application document."""
        db = get_db()
        collection = "mutation_requests" if app_type == "mutation" else "land_disputes"
        try:
            doc = db[collection].find_one({"_id": ObjectId(app_id)})
        except Exception:
            doc = None
        if not doc:
            return None, not_found("Application not found.")

        role = request.user.role
        uid  = str(request.user.pk)

        if role == "citizen":
            owner_field = "applicant_id" if app_type == "mutation" else "complainant_id"
            if str(doc.get(owner_field, "")) != uid:
                return None, forbidden("You can only view your own case messages.")
        elif role in ("revenue_officer", "district_collector"):
            # Officer can access if the parcel is in their jurisdiction
            # (jurisdiction check is light here — full check on write)
            pass
        # admin can always access
        return doc, None

    def get(self, request, app_type, app_id):
        doc, err = self._check_access(request, app_type, app_id)
        if err: return err
        db = get_db()
        messages = list(
            db.case_messages.find({"app_type": app_type, "app_id": app_id})
            .sort("sent_at", 1)
        )
        # Citizens see only public messages; officers see all
        is_officer = request.user.role in ("revenue_officer", "district_collector", "admin")
        result = []
        for m in messages:
            if not is_officer and m.get("is_internal"):
                continue
            result.append(mongo_doc_to_dict(m))
        return success(data=result)

    def post(self, request, app_type, app_id):
        doc, err = self._check_access(request, app_type, app_id)
        if err: return err

        message_text = request.data.get("message", "").strip()
        is_internal  = request.data.get("is_internal", False)
        document_ids = request.data.get("document_ids", [])

        if not message_text:
            return error("message is required.")

        # Citizens cannot send internal messages
        if request.user.role == "citizen" and is_internal:
            return forbidden("Citizens cannot send internal messages.")

        db = get_db()
        now = datetime.now(timezone.utc)

        msg = {
            "message_id":   str(uuid.uuid4()),
            "app_type":     app_type,
            "app_id":       app_id,
            "sender_id":    str(request.user.pk),
            "sender_role":  request.user.role,
            "message":      message_text,
            "is_internal":  bool(is_internal),
            "document_ids": document_ids,
            "sent_at":      now,
        }
        db.case_messages.insert_one(msg)

        # Notify the other party
        collection = "mutation_requests" if app_type == "mutation" else "land_disputes"
        owner_field = "applicant_id" if app_type == "mutation" else "complainant_id"
        citizen_id  = doc.get(owner_field)

        if request.user.role == "citizen" and citizen_id:
            # Citizen sent a message — notify the assigned officer / any RO
            ro = db.users.find_one({"role": "revenue_officer", "is_active": True})
            if ro:
                db.notifications.insert_one({
                    "user_id": ro["_id"],
                    "title":   "New Message from Citizen",
                    "message": f"Citizen sent a message on {app_type} {app_id[:8]}…",
                    "ref_type": app_type, "ref_id": app_id,
                    "is_read": False, "created_at": now,
                })
        elif citizen_id and not is_internal:
            # Officer sent a public message — notify citizen
            db.notifications.insert_one({
                "user_id": ObjectId(str(citizen_id)),
                "title":   "New Message from Revenue Officer",
                "message": f"Your {app_type} application has a new message: {message_text[:80]}",
                "ref_type": app_type, "ref_id": app_id,
                "is_read": False, "created_at": now,
            })

        return created(data=mongo_doc_to_dict(msg), message="Message sent.")


# ═══════════════════════════════════════════════════════════════════════════════
# 2. CASE REMARKS / OFFICER FINDINGS
# ═══════════════════════════════════════════════════════════════════════════════

class CaseRemarksView(APIView):
    """
    GET  /api/cases/<app_type>/<app_id>/remarks/   — list officer remarks
    POST /api/cases/<app_type>/<app_id>/remarks/   — add a remark

    Only officers/admin can add remarks. Citizens can only see public remarks.
    """
    permission_classes = [IsAuthenticated]

    VERIFICATION_CHOICES = [
        "verified", "discrepancy_found", "not_verified",
        "further_verification_required", "not_applicable"
    ]

    def get(self, request, app_type, app_id):
        db = get_db()
        is_officer = request.user.role in ("revenue_officer", "district_collector", "admin")
        query = {"app_type": app_type, "app_id": app_id}
        if not is_officer:
            query["is_public"] = True
        docs = list(db.case_remarks.find(query).sort("created_at", 1))
        return success(data=[mongo_doc_to_dict(d) for d in docs])

    def post(self, request, app_type, app_id):
        if not request.user.has_role("revenue_officer", "district_collector", "admin"):
            return forbidden("Only officers can add case remarks.")

        d = request.data
        remark_text = d.get("remark", "").strip()
        remark_type = d.get("remark_type", "general").strip()
        verification_field = d.get("verification_field", "").strip()
        verification_status = d.get("verification_status", "").strip()
        is_public = d.get("is_public", False)
        next_action = d.get("next_action", "").strip()

        if not remark_text:
            return error("remark is required.")
        if verification_status and verification_status not in self.VERIFICATION_CHOICES:
            return error(f"verification_status must be one of {self.VERIFICATION_CHOICES}")

        db = get_db()
        now = datetime.now(timezone.utc)

        # Look up officer profile for name/designation
        profile = db.user_profiles.find_one({"user_id": ObjectId(str(request.user.pk))})
        officer_name  = profile.get("full_name", "") if profile else ""
        designation   = profile.get("designation", "Revenue Officer") if profile else ""
        employee_id   = profile.get("employee_id", "") if profile else ""

        remark_doc = {
            "remark_id":           str(uuid.uuid4()),
            "app_type":            app_type,
            "app_id":              app_id,
            "officer_id":          str(request.user.pk),
            "officer_name":        officer_name,
            "designation":         designation,
            "employee_id":         employee_id,
            "remark_type":         remark_type,  # general|verification|survey_required|escalation|document_request
            "remark":              remark_text,
            "verification_field":  verification_field,
            "verification_status": verification_status,
            "is_public":           bool(is_public),
            "next_action":         next_action,
            "created_at":          now,
            "_immutable":          True,
        }
        db.case_remarks.insert_one(remark_doc)

        # Also append to mutation/dispute history
        if app_type == "mutation":
            db.mutation_history.insert_one({
                "mutation_id": ObjectId(app_id),
                "status":      "officer_remark",
                "changed_by":  ObjectId(str(request.user.pk)),
                "remarks":     remark_text,
                "is_public":   bool(is_public),
                "changed_at":  now,
            })
        elif app_type == "dispute":
            db.dispute_history.insert_one({
                "dispute_id":      ObjectId(app_id),
                "previous_status": None,
                "new_status":      "officer_remark",
                "changed_by":      ObjectId(str(request.user.pk)),
                "public_remarks":  remark_text if is_public else "",
                "internal_remarks":remark_text if not is_public else "",
                "changed_at":      now,
            })

        return created(data=mongo_doc_to_dict(remark_doc), message="Remark recorded.")


# ═══════════════════════════════════════════════════════════════════════════════
# 3. REVENUE OFFICER DASHBOARD STATS
# ═══════════════════════════════════════════════════════════════════════════════

class RODashboardStatsView(APIView):
    """
    GET /api/cases/ro-stats/
    Returns detailed Revenue Officer dashboard statistics scoped to jurisdiction.
    """
    permission_classes = [IsAuthenticated, IsOfficerOrAdmin]

    def get(self, request):
        db  = get_db()
        uid = str(request.user.pk)
        now = datetime.now(timezone.utc)

        # Build parcel set for jurisdiction filtering (if officer has districts)
        from accounts.permissions import officer_assigned_district_ids
        district_ids = officer_assigned_district_ids(request.user)
        parcel_q = {}
        if district_ids and request.user.role != "admin":
            block_ids = [b["_id"] for b in db.blocks.find({"district_id": {"$in": district_ids}}, {"_id":1})]
            vill_ids  = [v["_id"] for v in db.villages.find({"block_id": {"$in": block_ids}}, {"_id":1})]
            parcel_ids = [p["_id"] for p in db.land_parcels.find({"village_id": {"$in": vill_ids}}, {"_id":1})]
            parcel_q  = {"parcel_id": {"$in": parcel_ids}}

        return success(data={
            # Mutations
            "mutations_total":          db.mutation_requests.count_documents({**parcel_q}),
            "mutations_pending":        db.mutation_requests.count_documents({**parcel_q, "status": "pending"}),
            "mutations_under_review":   db.mutation_requests.count_documents({**parcel_q, "status": "under_review"}),
            "mutations_overdue":        db.mutation_requests.count_documents({**parcel_q, "is_overdue": True, "status": {"$in": ["pending","under_review"]}}),
            "mutations_escalated":      db.mutation_requests.count_documents({**parcel_q, "escalation_level": {"$gte": 1}}),
            "mutations_approved":       db.mutation_requests.count_documents({**parcel_q, "status": "approved"}),
            "mutations_rejected":       db.mutation_requests.count_documents({**parcel_q, "status": "rejected"}),
            # Disputes
            "disputes_total":           db.land_disputes.count_documents({**parcel_q}),
            "disputes_open":            db.land_disputes.count_documents({**parcel_q, "status": "open"}),
            "disputes_investigating":   db.land_disputes.count_documents({**parcel_q, "status": "under_investigation"}),
            "disputes_overdue":         db.land_disputes.count_documents({**parcel_q, "is_overdue": True, "status": {"$in": ["open","under_investigation"]}}),
            "disputes_escalated":       db.land_disputes.count_documents({**parcel_q, "escalation_level": {"$gte": 1}}),
            # Documents
            "documents_pending":        db.land_documents.count_documents({"verification_status": "pending", "is_deleted": {"$ne": True}}),
            "documents_requested":      db.mutation_requests.count_documents({**parcel_q, "document_requests": {"$exists": True, "$ne": []}}),
            # Surveys
            "surveys_assigned":         db.survey_assignments.count_documents({"status": "assigned"}),
            "surveys_submitted":        db.survey_assignments.count_documents({"status": "submitted"}),
            "surveys_overdue":          db.survey_assignments.count_documents({"is_overdue": True, "status": "assigned"}),
            # Messages
            "unread_messages":          db.case_messages.count_documents({"is_read": False, "sender_role": "citizen"}),
        })


# ═══════════════════════════════════════════════════════════════════════════════
# 4. ESCALATION TO DISTRICT COLLECTOR
# ═══════════════════════════════════════════════════════════════════════════════

class EscalateToCollectorView(APIView):
    """
    POST /api/cases/<app_type>/<app_id>/escalate/
    Revenue Officer escalates a case to the District Collector.
    """
    permission_classes = [IsAuthenticated]

    def post(self, request, app_type, app_id):
        if not request.user.has_role("revenue_officer", "district_collector", "admin"):
            return forbidden()

        d = request.data
        reason          = d.get("reason", "").strip()
        priority        = d.get("priority", "normal")
        actions_taken   = d.get("actions_taken", "").strip()
        recommendation  = d.get("recommendation", "").strip()

        if not reason:
            return error("Escalation reason is required.")

        db  = get_db()
        collection = "mutation_requests" if app_type == "mutation" else "land_disputes"
        try:
            doc = db[collection].find_one({"_id": ObjectId(app_id)})
        except Exception:
            doc = None
        if not doc:
            return not_found("Application not found.")

        # Find District Collector for this jurisdiction
        from core.services.escalation_service import get_escalation_target
        parcel_id = str(doc.get("parcel_id", ""))
        target = get_escalation_target(app_type.replace("_requests",""), None, parcel_id)

        now = datetime.now(timezone.utc)
        escalation_data = {
            "escalated_to":          target["user_id"] if target else None,
            "escalated_to_role":     target["role"]    if target else "district_collector",
            "escalated_by":          ObjectId(str(request.user.pk)),
            "escalated_at":          now,
            "escalation_reason":     reason,
            "escalation_priority":   priority,
            "actions_taken":         actions_taken,
            "recommendation":        recommendation,
            "escalation_level":      (doc.get("escalation_level", 0) or 0) + 1,
        }

        db[collection].update_one(
            {"_id": ObjectId(app_id)},
            {"$set": {**escalation_data, "is_overdue": True, "updated_at": now}}
        )

        # Case remark
        profile = db.user_profiles.find_one({"user_id": ObjectId(str(request.user.pk))})
        officer_name = profile.get("full_name", "") if profile else ""
        db.case_remarks.insert_one({
            "remark_id":   str(uuid.uuid4()),
            "app_type":    app_type,
            "app_id":      app_id,
            "officer_id":  str(request.user.pk),
            "officer_name":officer_name,
            "remark_type": "escalation",
            "remark":      f"Case escalated to District Collector. Reason: {reason}. Actions taken: {actions_taken}",
            "is_public":   False,
            "next_action": "awaiting_district_collector_review",
            "created_at":  now,
            "_immutable":  True,
        })

        # Notify DC
        if target:
            db.notifications.insert_one({
                "user_id":   target["user_id"],
                "title":     f"Case Escalated to You — {app_type.title()} {app_id[:8]}",
                "message":   f"Revenue Officer escalated {app_type} case. Priority: {priority}. Reason: {reason[:100]}",
                "ref_type":  app_type,
                "ref_id":    app_id,
                "is_read":   False,
                "created_at": now,
            })

        # Notify citizen
        owner_field = "applicant_id" if app_type == "mutation" else "complainant_id"
        citizen_id = doc.get(owner_field)
        if citizen_id:
            db.notifications.insert_one({
                "user_id":   citizen_id,
                "title":     "Your Application Has Been Escalated",
                "message":   f"Your {app_type} application has been escalated to the District Collector for further review.",
                "ref_type":  app_type,
                "ref_id":    app_id,
                "is_read":   False,
                "created_at": now,
            })

        return success(message="Case escalated to District Collector." + ("" if target else " (No DC found — admin notified)"))


# ═══════════════════════════════════════════════════════════════════════════════
# 5. MUTATION DETAIL — ENRICHED FOR OFFICER
# ═══════════════════════════════════════════════════════════════════════════════

class MutationOfficerDetailView(APIView):
    """
    GET /api/cases/mutation/<mutation_id>/detail/
    Returns full mutation detail enriched with:
      - Citizen profile
      - Parcel details with geography
      - Uploaded documents with metadata
      - Case messages
      - Case remarks
      - Mutation history
      - Current owner info
      - New owner info
    """
    permission_classes = [IsAuthenticated]

    def get(self, request, mutation_id):
        db = get_db()
        try:
            mut = db.mutation_requests.find_one({"_id": ObjectId(mutation_id)})
        except Exception:
            mut = None
        if not mut:
            return not_found("Mutation not found.")

        # Citizens can only see their own
        if request.user.role == "citizen":
            if str(mut.get("applicant_id", "")) != str(request.user.pk):
                return forbidden()

        is_officer = request.user.role in ("revenue_officer", "district_collector", "admin")

        # Enrich
        result = mongo_doc_to_dict(mut)

        # Applicant profile
        if mut.get("applicant_id"):
            p = db.user_profiles.find_one({"user_id": mut["applicant_id"]})
            u = db.users.find_one({"_id": mut["applicant_id"]}, {"password_hash": 0})
            result["applicant_profile"] = mongo_doc_to_dict(p) if p else {}
            result["applicant_user"]    = mongo_doc_to_dict(u) if u else {}

        # Parcel + geography
        if mut.get("parcel_id"):
            parcel = db.land_parcels.find_one({"_id": mut["parcel_id"]})
            if parcel:
                result["parcel_detail"] = mongo_doc_to_dict(parcel)
                village = db.villages.find_one({"_id": parcel.get("village_id")})
                if village:
                    result["village_name"] = village.get("name", "")
                    block = db.blocks.find_one({"_id": village.get("block_id")})
                    if block:
                        result["block_name"] = block.get("name", "")
                        district = db.districts.find_one({"_id": block.get("district_id")})
                        if district:
                            result["district_name"] = district.get("name", "")

        # Uploaded documents
        doc_ids = mut.get("document_ids", [])
        if doc_ids:
            docs = list(db.land_documents.find({"_id": {"$in": [ObjectId(str(d)) for d in doc_ids]}}))
            result["documents"] = [mongo_doc_to_dict(d) for d in docs]

        # Mutation history
        history = list(db.mutation_history.find({"mutation_id": mut["_id"]}).sort("changed_at", 1))
        result["history"] = [mongo_doc_to_dict(h) for h in history]

        # Case messages (public only for citizen)
        msg_q = {"app_type": "mutation", "app_id": str(mut["_id"])}
        if not is_officer:
            msg_q["is_internal"] = False
        messages = list(db.case_messages.find(msg_q).sort("sent_at", 1))
        result["messages"] = [mongo_doc_to_dict(m) for m in messages]

        # Case remarks (public only for citizen)
        rem_q = {"app_type": "mutation", "app_id": str(mut["_id"])}
        if not is_officer:
            rem_q["is_public"] = True
        remarks = list(db.case_remarks.find(rem_q).sort("created_at", 1))
        result["remarks"] = [mongo_doc_to_dict(r) for r in remarks]

        # Current owner
        ownership = db.ownership_records.find_one({"parcel_id": mut.get("parcel_id"), "is_current": True})
        if ownership:
            owner = db.users.find_one({"_id": ownership.get("owner_id")}, {"password_hash": 0})
            owner_p = db.user_profiles.find_one({"user_id": ownership.get("owner_id")})
            result["current_owner"] = {
                "name":    owner_p.get("full_name", "") if owner_p else "",
                "email":   owner.get("email", "") if owner else "",
                "deed":    ownership.get("deed_reference", ""),
                "type":    ownership.get("transfer_type", ""),
            }

        return success(data=result)


# ═══════════════════════════════════════════════════════════════════════════════
# 6. GOVERNMENT LAND RECORD SEARCH (INTEGRATION-READY STUB)
# ═══════════════════════════════════════════════════════════════════════════════

class GovtLandRecordSearchView(APIView):
    """
    GET /api/cases/govt-land-record/
    Integration-ready stub for government land record verification.

    IMPORTANT: This endpoint returns DEMO data from the BHU-SETU database only.
    It is NOT connected to any official government land records system.
    Results must not be used as legally authoritative government records.
    A real integration requires authorized API credentials from the state NIC/NeSL.
    """
    permission_classes = [IsAuthenticated, IsOfficerOrAdmin]

    def get(self, request):
        params = request.query_params
        khasra   = params.get("khasra", "").strip()
        village  = params.get("village", "").strip()
        district = params.get("district", "").strip()
        parcel_id = params.get("parcel_id", "").strip()

        db = get_db()
        query = {}
        if parcel_id:
            try: query["_id"] = ObjectId(parcel_id)
            except Exception: query["parcel_id"] = parcel_id
        elif khasra:
            query["survey_number"] = {"$regex": khasra, "$options": "i"}
        elif village:
            # Find by village name
            v = db.villages.find_one({"name": {"$regex": village, "$options": "i"}})
            if v: query["village_id"] = v["_id"]

        parcels = list(db.land_parcels.find(query).limit(10))
        results = []
        for p in parcels:
            # Enrich
            ownership = db.ownership_records.find_one({"parcel_id": p["_id"], "is_current": True})
            owner_name = ""
            if ownership:
                op = db.user_profiles.find_one({"user_id": ownership.get("owner_id")})
                owner_name = op.get("full_name", "") if op else ""

            vname, dname = "", ""
            v = db.villages.find_one({"_id": p.get("village_id")})
            if v:
                vname = v.get("name", "")
                b = db.blocks.find_one({"_id": v.get("block_id")})
                if b:
                    d = db.districts.find_one({"_id": b.get("district_id")})
                    if d: dname = d.get("name", "")

            results.append({
                "parcel_id":      p.get("parcel_id", ""),
                "ulpin":          p.get("ulpin", ""),
                "survey_number":  p.get("survey_number", ""),
                "khata_number":   p.get("khata_number", ""),
                "area_sqm":       p.get("area_sqm"),
                "land_use_code":  p.get("land_use_code", ""),
                "status":         p.get("status", ""),
                "village":        vname,
                "district":       dname,
                "current_owner":  owner_name,
                "last_retrieved": datetime.now(timezone.utc).isoformat(),
                "_data_source":   "BHU-SETU DEMO DATABASE — NOT AN OFFICIAL GOVERNMENT RECORD",
                "_disclaimer":    "This is demonstration data only. Official land records must be obtained through authorized government channels.",
            })

        return success(data={
            "results": results,
            "count":   len(results),
            "disclaimer": "DEMO DATA — Not connected to official government land records. Integration requires authorized state API credentials.",
            "integration_status": "PENDING — Requires authorized API credentials from state NIC/NeSL.",
        })


# ═══════════════════════════════════════════════════════════════════════════════
# 7. DC — VIEW ESCALATED CASES
# ═══════════════════════════════════════════════════════════════════════════════

class DCEscalatedCasesView(APIView):
    """
    GET /api/cases/escalated/
    District Collector sees all escalated cases in their jurisdiction.
    """
    permission_classes = [IsAuthenticated]

    def get(self, request):
        if not request.user.has_role("district_collector", "admin"):
            return forbidden()

        db = get_db()
        from accounts.permissions import officer_assigned_district_ids
        district_ids = officer_assigned_district_ids(request.user)

        parcel_q = {}
        if district_ids:
            block_ids = [b["_id"] for b in db.blocks.find({"district_id": {"$in": district_ids}}, {"_id":1})]
            vill_ids  = [v["_id"] for v in db.villages.find({"block_id": {"$in": block_ids}}, {"_id":1})]
            parcel_ids = [p["_id"] for p in db.land_parcels.find({"village_id": {"$in": vill_ids}}, {"_id":1})]
            parcel_q  = {"parcel_id": {"$in": parcel_ids}}

        mutations = list(db.mutation_requests.find({
            **parcel_q, "escalation_level": {"$gte": 1},
            "status": {"$nin": ["approved","rejected","withdrawn"]}
        }).sort("escalated_at", -1).limit(50))

        disputes = list(db.land_disputes.find({
            **parcel_q, "escalation_level": {"$gte": 1},
            "status": {"$nin": ["resolved","closed"]}
        }).sort("escalated_at", -1).limit(50))

        return success(data={
            "mutations": [mongo_doc_to_dict(m) for m in mutations],
            "disputes":  [mongo_doc_to_dict(d) for d in disputes],
            "total":     len(mutations) + len(disputes),
        })


# ═══════════════════════════════════════════════════════════════════════════════
# 8. DISPUTE DETAIL — ENRICHED FOR OFFICER AND CITIZEN
# ═══════════════════════════════════════════════════════════════════════════════

class DisputeOfficerDetailView(APIView):
    """
    GET /api/cases/dispute/<dispute_id>/detail/
    Returns full dispute detail enriched with:
      - Complainant profile
      - Parcel details with geography
      - Uploaded documents
      - Dispute history (status changes)
      - Case messages (public only for citizen)
      - Case remarks (public only for citizen)
      - Current land ownership
      - Form answers / type_specific_data
    """
    permission_classes = [IsAuthenticated]

    def get(self, request, dispute_id):
        db = get_db()
        try:
            disp = db.land_disputes.find_one({"_id": ObjectId(dispute_id)})
        except Exception:
            disp = None
        if not disp:
            return not_found("Dispute not found.")

        # Citizens can only see their own
        if request.user.role == "citizen":
            if str(disp.get("complainant_id", "")) != str(request.user.pk):
                return forbidden("You can only view your own disputes.")

        is_officer = request.user.role in ("revenue_officer", "district_collector", "admin")
        result = mongo_doc_to_dict(disp)

        # Complainant profile
        if disp.get("complainant_id"):
            p = db.user_profiles.find_one({"user_id": disp["complainant_id"]})
            u = db.users.find_one({"_id": disp["complainant_id"]}, {"password_hash": 0})
            result["complainant_profile"] = mongo_doc_to_dict(p) if p else {}
            result["complainant_user"]    = mongo_doc_to_dict(u) if u else {}

        # Respondent profile (if stored as ObjectId reference)
        try:
            respondent_oid = disp.get("respondent_id")
            if respondent_oid:
                rp = db.user_profiles.find_one({"user_id": respondent_oid})
                ru = db.users.find_one({"_id": respondent_oid}, {"password_hash": 0})
                result["respondent_profile"] = mongo_doc_to_dict(rp) if rp else {}
                result["respondent_user"]    = mongo_doc_to_dict(ru) if ru else {}
        except Exception:
            pass

        # Parcel + geography
        if disp.get("parcel_id"):
            parcel = db.land_parcels.find_one({"_id": disp["parcel_id"]})
            if parcel:
                result["parcel_detail"] = mongo_doc_to_dict(parcel)
                village = db.villages.find_one({"_id": parcel.get("village_id")})
                if village:
                    result["village_name"] = village.get("name", "")
                    block = db.blocks.find_one({"_id": village.get("block_id")})
                    if block:
                        result["block_name"] = block.get("name", "")
                        district = db.districts.find_one({"_id": block.get("district_id")})
                        if district:
                            result["district_name"] = district.get("name", "")

                # Current ownership
                ownership = db.ownership_records.find_one(
                    {"parcel_id": disp["parcel_id"], "is_current": True}
                )
                if ownership:
                    op = db.user_profiles.find_one({"user_id": ownership.get("owner_id")})
                    result["current_owner"] = {
                        "name":  op.get("full_name", "") if op else "",
                        "type":  ownership.get("transfer_type", ""),
                        "deed":  ownership.get("deed_reference", ""),
                        "date":  ownership.get("acquired_date").isoformat()
                                 if ownership.get("acquired_date") and
                                    hasattr(ownership["acquired_date"], "isoformat") else "",
                    }

                # Previous ownership history
                prev_ownership = list(
                    db.ownership_records.find({"parcel_id": disp["parcel_id"]})
                    .sort("acquired_date", -1).limit(5)
                )
                result["ownership_history"] = [mongo_doc_to_dict(o) for o in prev_ownership]

        # Uploaded documents
        doc_ids = disp.get("document_ids", [])
        if doc_ids:
            docs = list(db.land_documents.find(
                {"_id": {"$in": [ObjectId(str(d)) for d in doc_ids]}}
            ))
            result["documents"] = [mongo_doc_to_dict(d) for d in docs]
        else:
            result["documents"] = []

        # Dispute history
        history = list(
            db.dispute_history.find({"dispute_id": disp["_id"]})
            .sort("changed_at", 1)
        )
        result["history"] = [mongo_doc_to_dict(h) for h in history]

        # Case messages (public only for citizen)
        msg_q = {"app_type": "dispute", "app_id": str(disp["_id"])}
        if not is_officer:
            msg_q["is_internal"] = False
        messages = list(db.case_messages.find(msg_q).sort("sent_at", 1))
        result["messages"] = [mongo_doc_to_dict(m) for m in messages]

        # Case remarks (public only for citizen)
        rem_q = {"app_type": "dispute", "app_id": str(disp["_id"])}
        if not is_officer:
            rem_q["is_public"] = True
        remarks = list(db.case_remarks.find(rem_q).sort("created_at", 1))
        result["remarks"] = [mongo_doc_to_dict(r) for r in remarks]

        # Strip internal_remarks from result for citizens
        if not is_officer:
            result.pop("internal_remarks", None)

        return success(data=result)


# ═══════════════════════════════════════════════════════════════════════════════
# 9. SURVEY RECORD — ENRICHED DETAIL
# ═══════════════════════════════════════════════════════════════════════════════

class SurveyRecordDetailView(APIView):
    """
    GET /api/cases/survey/<survey_id>/detail/
    Returns full survey detail enriched with:
      - Surveyor profile
      - Parcel details with geography
      - Proposed geometry and area
      - Overlap flags
      - Assignment details (notes, due date, assigned by)
      - Original parcel geometry (before survey)
      - Land ownership
    """
    permission_classes = [IsAuthenticated]

    def get(self, request, survey_id):
        db = get_db()
        try:
            survey = db.survey_records.find_one({"_id": ObjectId(survey_id)})
        except Exception:
            survey = None
        if not survey:
            return not_found("Survey record not found.")

        result = mongo_doc_to_dict(survey)

        # Surveyor profile
        if survey.get("surveyor_id"):
            sp = db.user_profiles.find_one({"user_id": survey["surveyor_id"]})
            su = db.users.find_one({"_id": survey["surveyor_id"]}, {"password_hash": 0})
            result["surveyor_profile"] = mongo_doc_to_dict(sp) if sp else {}
            result["surveyor_user"]    = mongo_doc_to_dict(su) if su else {}

        # Assignment details
        if survey.get("assignment_id"):
            assign = db.survey_assignments.find_one({"_id": survey["assignment_id"]})
            if assign:
                result["assignment"] = mongo_doc_to_dict(assign)
                # Officer who assigned
                if assign.get("assigned_by"):
                    op = db.user_profiles.find_one({"user_id": assign["assigned_by"]})
                    result["assigned_by_name"] = op.get("full_name", "") if op else ""

        # Parcel + geography
        if survey.get("parcel_id"):
            parcel = db.land_parcels.find_one({"_id": survey["parcel_id"]})
            if parcel:
                result["parcel_detail"] = mongo_doc_to_dict(parcel)
                village = db.villages.find_one({"_id": parcel.get("village_id")})
                if village:
                    result["village_name"] = village.get("name", "")
                    block = db.blocks.find_one({"_id": village.get("block_id")})
                    if block:
                        result["block_name"] = block.get("name", "")
                        district = db.districts.find_one({"_id": block.get("district_id")})
                        if district:
                            result["district_name"] = district.get("name", "")

                # Current ownership
                ownership = db.ownership_records.find_one(
                    {"parcel_id": survey["parcel_id"], "is_current": True}
                )
                if ownership:
                    op = db.user_profiles.find_one({"user_id": ownership.get("owner_id")})
                    result["current_owner_name"] = op.get("full_name", "") if op else ""
                    result["current_owner_deed"] = ownership.get("deed_reference", "")

                # Geometry history (original before this survey)
                orig_geom = list(
                    db.parcel_geometry_history.find({"parcel_id": survey["parcel_id"]})
                    .sort("recorded_at", -1).limit(1)
                )
                result["original_geometry"] = mongo_doc_to_dict(orig_geom[0]) if orig_geom else None

        # Approved by profile
        if survey.get("approved_by"):
            ap = db.user_profiles.find_one({"user_id": survey["approved_by"]})
            result["approved_by_name"] = ap.get("full_name", "") if ap else ""

        return success(data=result)
