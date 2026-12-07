"""
Management command: python manage.py seed_escalations

Seeds demo escalation records into the `escalations` collection by
picking two existing mutations and two existing disputes that already
have escalation_level >= 1, then creating proper escalation records for them.
Idempotent — does nothing if records already exist.
"""
import uuid
from datetime import datetime, timezone, timedelta
from django.core.management.base import BaseCommand
from core.db.connection import get_db
from bson import ObjectId


def now():
    return datetime.now(timezone.utc)


def _user_name(db, uid):
    if not uid:
        return ""
    try:
        p = db.user_profiles.find_one({"user_id": ObjectId(str(uid))})
        if p and p.get("full_name"):
            return p["full_name"]
        u = db.users.find_one({"_id": ObjectId(str(uid))}, {"username": 1})
        return u.get("username", "") if u else ""
    except Exception:
        return ""


def _geography(db, parcel_id):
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
    except Exception:
        pass
    return ctx


CATEGORIES = [
    "conflicting_ownership_records",
    "suspected_fraudulent_documentation",
    "complex_inheritance_succession",
    "inconclusive_field_survey",
]

PRIORITIES = ["high", "urgent", "normal", "high"]


class Command(BaseCommand):
    help = "Seed demo escalation records for District Collector testing."

    def handle(self, *args, **options):
        db = get_db()

        # Find the DC
        dc = db.users.find_one({"role": "district_collector", "is_active": True})
        if not dc:
            self.stdout.write(self.style.WARNING("No district_collector found. Skipping."))
            return

        # Find an RO to be the escalating officer
        ro = db.users.find_one({"role": "revenue_officer", "is_active": True})
        if not ro:
            self.stdout.write(self.style.WARNING("No revenue_officer found. Skipping."))
            return

        created_count = 0

        # ── Mutations ─────────────────────────────────────────────────────
        muts = list(db.mutation_requests.find(
            {"status": {"$nin": ["approved", "rejected", "withdrawn"]}},
        ).limit(4))

        for i, m in enumerate(muts[:2]):
            app_id = str(m["_id"])
            # Skip if already has escalation record
            if db.escalations.find_one({"app_type": "mutation", "app_id": app_id}):
                continue

            cat = CATEGORIES[i % len(CATEGORIES)]
            pri = PRIORITIES[i % len(PRIORITIES)]
            geo = _geography(db, m.get("parcel_id"))
            escalated_at = now() - timedelta(days=3 - i)
            deadline_at  = escalated_at + timedelta(days=7)
            esc_id = f"ESC-{escalated_at.strftime('%Y%m%d')}-{str(uuid.uuid4())[:8].upper()}"

            record = {
                "escalation_id": esc_id,
                "app_type": "mutation",
                "app_id": app_id,
                "application_id": m.get("application_id", app_id),
                "tracking_id": m.get("tracking_id", ""),
                "category": cat,
                "reason": f"[DEMO] {cat.replace('_', ' ').title()} — requires Collector review.",
                "detailed_explanation": (
                    f"[DEMO] Revenue Officer identified {cat.replace('_', ' ')} on this mutation. "
                    "All available documents have been verified. The issue remains unresolved "
                    "at the Revenue Officer level and requires the District Collector's authority."
                ),
                "verification_performed": "Ownership records checked, documents verified, site visit completed.",
                "evidence_examined": "Sale deed, khasra records, previous mutation orders.",
                "unresolved_matters": "Conflicting claims cannot be resolved without higher authority.",
                "survey_required": "conducted",
                "guidance_requested": "Please review the full case and issue appropriate orders.",
                "priority": pri,
                "status": "AWAITING_COLLECTOR_REVIEW" if i == 0 else "UNDER_COLLECTOR_REVIEW",
                "escalated_by": ro["_id"],
                "escalated_by_name": _user_name(db, ro["_id"]),
                "collector_id": dc["_id"],
                "collector_name": _user_name(db, dc["_id"]),
                "responsible_officer": ro["_id"],
                "responsible_officer_name": _user_name(db, ro["_id"]),
                "citizen_id": m.get("applicant_id"),
                "citizen_name": _user_name(db, m.get("applicant_id")),
                "parcel_id": m.get("parcel_id"),
                "village_id": geo["village_id"],
                "village_name": geo["village_name"],
                "tehsil_name": geo["tehsil_name"],
                "district_id": geo["district_id"],
                "district_name": geo["district_name"],
                "escalated_at": escalated_at,
                "deadline_at": deadline_at,
                "last_action": "escalated",
                "last_action_at": escalated_at,
                "next_required_action": "collector_review",
                "action_history": [{"action": "ESCALATED_TO_DISTRICT_COLLECTOR",
                                    "actor": str(ro["_id"]),
                                    "actor_name": _user_name(db, ro["_id"]),
                                    "at": escalated_at,
                                    "summary": f"[DEMO] Escalated — {cat.replace('_', ' ')}"}],
                "created_at": escalated_at,
                "updated_at": escalated_at,
            }
            db.escalations.insert_one(record)
            # Mark application escalated
            db.mutation_requests.update_one(
                {"_id": m["_id"]},
                {"$set": {
                    "escalation_level": 1,
                    "escalated_to": dc["_id"],
                    "escalated_by": ro["_id"],
                    "escalated_at": escalated_at,
                    "escalation_reason": record["reason"],
                    "escalation_category": cat,
                    "escalation_priority": pri,
                    "escalation_status": record["status"],
                    "escalation_id": esc_id,
                    "escalation_deadline_at": deadline_at,
                }}
            )
            # Notify DC
            db.notifications.insert_one({
                "user_id": dc["_id"],
                "title": f"[DEMO] Escalated Mutation Requires Review — {m.get('application_id','')[:20]}",
                "message": f"Category: {cat.replace('_',' ')}. Priority: {pri}. {record['reason']}",
                "ref_type": "mutation",
                "ref_id": app_id,
                "is_read": False,
                "created_at": escalated_at,
            })
            created_count += 1
            self.stdout.write(f"  ✓ mutation escalation {esc_id} → {m.get('application_id')}")

        # ── Disputes ──────────────────────────────────────────────────────
        disps = list(db.land_disputes.find(
            {"status": {"$nin": ["resolved", "closed"]}},
        ).limit(4))

        for i, d in enumerate(disps[:2]):
            app_id = str(d["_id"])
            if db.escalations.find_one({"app_type": "dispute", "app_id": app_id}):
                continue

            cat = CATEGORIES[(i + 2) % len(CATEGORIES)]
            pri = PRIORITIES[(i + 2) % len(PRIORITIES)]
            geo = _geography(db, d.get("parcel_id"))
            escalated_at = now() - timedelta(days=5 - i)
            deadline_at  = escalated_at + timedelta(days=10)
            esc_id = f"ESC-{escalated_at.strftime('%Y%m%d')}-{str(uuid.uuid4())[:8].upper()}"

            record = {
                "escalation_id": esc_id,
                "app_type": "dispute",
                "app_id": app_id,
                "application_id": d.get("dispute_id", app_id),
                "tracking_id": d.get("tracking_id", ""),
                "category": cat,
                "reason": f"[DEMO] {cat.replace('_', ' ').title()} — requires Collector review.",
                "detailed_explanation": (
                    f"[DEMO] Dispute investigation revealed {cat.replace('_', ' ')}. "
                    "Complainant and respondent have conflicting evidence. "
                    "Matter is beyond Revenue Officer's delegated authority."
                ),
                "verification_performed": "Site inspection, Jamabandi records verified.",
                "evidence_examined": "Fard copy, revenue maps, witness statements.",
                "unresolved_matters": "Boundary determination requires authoritative order.",
                "survey_required": "yes",
                "guidance_requested": "Issue final order on boundary demarcation.",
                "priority": pri,
                "status": "AWAITING_COLLECTOR_REVIEW",
                "escalated_by": ro["_id"],
                "escalated_by_name": _user_name(db, ro["_id"]),
                "collector_id": dc["_id"],
                "collector_name": _user_name(db, dc["_id"]),
                "responsible_officer": ro["_id"],
                "responsible_officer_name": _user_name(db, ro["_id"]),
                "citizen_id": d.get("complainant_id"),
                "citizen_name": _user_name(db, d.get("complainant_id")),
                "parcel_id": d.get("parcel_id"),
                "village_id": geo["village_id"],
                "village_name": geo["village_name"],
                "tehsil_name": geo["tehsil_name"],
                "district_id": geo["district_id"],
                "district_name": geo["district_name"],
                "escalated_at": escalated_at,
                "deadline_at": deadline_at,
                "last_action": "escalated",
                "last_action_at": escalated_at,
                "next_required_action": "collector_review",
                "action_history": [{"action": "ESCALATED_TO_DISTRICT_COLLECTOR",
                                    "actor": str(ro["_id"]),
                                    "actor_name": _user_name(db, ro["_id"]),
                                    "at": escalated_at,
                                    "summary": f"[DEMO] Escalated — {cat.replace('_', ' ')}"}],
                "created_at": escalated_at,
                "updated_at": escalated_at,
            }
            db.escalations.insert_one(record)
            db.land_disputes.update_one(
                {"_id": d["_id"]},
                {"$set": {
                    "escalation_level": 1,
                    "escalated_to": dc["_id"],
                    "escalated_by": ro["_id"],
                    "escalated_at": escalated_at,
                    "escalation_reason": record["reason"],
                    "escalation_category": cat,
                    "escalation_priority": pri,
                    "escalation_status": record["status"],
                    "escalation_id": esc_id,
                    "escalation_deadline_at": deadline_at,
                }}
            )
            db.notifications.insert_one({
                "user_id": dc["_id"],
                "title": f"[DEMO] Escalated Dispute Requires Review — {d.get('dispute_id','')[:20]}",
                "message": f"Category: {cat.replace('_',' ')}. Priority: {pri}. {record['reason']}",
                "ref_type": "dispute",
                "ref_id": app_id,
                "is_read": False,
                "created_at": escalated_at,
            })
            created_count += 1
            self.stdout.write(f"  ✓ dispute escalation {esc_id} → {d.get('dispute_id')}")

        if created_count == 0:
            self.stdout.write(self.style.WARNING("No new escalation records created (may already exist)."))
        else:
            self.stdout.write(self.style.SUCCESS(f"Seeded {created_count} escalation records."))
