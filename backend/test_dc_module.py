"""
End-to-end test for the District Collector module (Part 2 completion).
Tests: summary, escalation queue, analytics, officers, pending actions,
permissions, notifications, and the OPEN_ESC bug fix.
"""
import sys, requests, json
BASE = "http://127.0.0.1:8000"

def login(email, pw):
    r = requests.post(f"{BASE}/api/auth/login/", json={"email": email, "password": pw})
    r.raise_for_status()
    return {"Authorization": "Bearer " + r.json()["data"]["tokens"]["access_token"]}

def check(label, cond, detail=""):
    status = "PASS" if cond else "FAIL"
    print(f"  [{status}] {label}" + (f" — {detail}" if detail else ""))
    return cond

def main():
    failures = 0
    print("\n=== BHU-SETU DC Module E2E Tests ===\n")

    # Logins
    dc  = login("amarjit.sandhu@bhusetu-demo.in", "DC@2001")
    ro  = login("balwinder.sodhi@bhusetu-demo.in", "RO@3001")
    cit = login("amandeep.dh@bhusetu-demo.in",    "Cit@5001")
    adm = login("rajinder.bedi@bhusetu-demo.in",  "Admin@1001")
    srv = login("lakhwinder.rana@bhusetu-demo.in", "SV@4001")
    print("Logins: OK\n")

    # ── 1. Collector Summary (OPEN_ESC bug fix) ───────────────────────────
    print("1. CollectorSummaryView")
    r = requests.get(f"{BASE}/api/cases/collector/summary/", headers=dc)
    failures += not check("HTTP 200", r.status_code == 200, r.status_code)
    if r.ok:
        d = r.json()["data"]
        for key in ["mutations_total","disputes_total","surveys_total","escalations_total",
                    "escalations_awaiting_review","escalations_open"]:
            failures += not check(f"  field {key} present", key in d)
        failures += not check("escalations_open is int", isinstance(d.get("escalations_open"), int))

    # ── 2. Escalation queue with filters ────────────────────────────────
    print("\n2. CollectorEscalationsView")
    r = requests.get(f"{BASE}/api/cases/collector/escalations/", headers=dc)
    failures += not check("HTTP 200", r.status_code == 200)
    if r.ok:
        d = r.json()["data"]
        failures += not check("Has results/total", "results" in d and "total" in d)
        failures += not check("4 escalation records present", d["total"] >= 4, d["total"])
    # filter by status
    r2 = requests.get(f"{BASE}/api/cases/collector/escalations/",
                      params={"status": "AWAITING_COLLECTOR_REVIEW"}, headers=dc)
    failures += not check("Status filter works", r2.status_code == 200)
    # filter by pending_action
    r3 = requests.get(f"{BASE}/api/cases/collector/escalations/",
                      params={"pending_action": "true"}, headers=dc)
    failures += not check("Pending action filter works", r3.status_code == 200)

    # ── 3. Pending Actions endpoint (Phase 9) ────────────────────────────
    print("\n3. Pending Collector Actions")
    r = requests.get(f"{BASE}/api/cases/collector/escalations/",
                     params={"pending_action": "true", "page_size": 20}, headers=dc)
    failures += not check("HTTP 200", r.status_code == 200)
    if r.ok:
        items = r.json()["data"]["results"]
        for item in items:
            failures += not check(f"  Item has status", "status" in item)
            failures += not check(f"  Status is pending type",
                item.get("status") in [
                    "AWAITING_COLLECTOR_REVIEW","UNDER_COLLECTOR_REVIEW",
                    "AWAITING_COLLECTOR_DECISION","CLARIFICATION_REQUIRED",
                    "FURTHER_SURVEY_REQUIRED","AWAITING_REVENUE_OFFICER_RESPONSE",
                    "AWAITING_ADDITIONAL_EVIDENCE","RETURNED_FOR_FURTHER_INVESTIGATION",
                    "INSTRUCTED_FOR_COMPLIANCE",
                ], item.get("status"))

    # ── 4. Officer monitoring (Phase 10) ─────────────────────────────────
    print("\n4. CollectorOfficersView")
    r = requests.get(f"{BASE}/api/cases/collector/officers/", headers=dc)
    failures += not check("HTTP 200", r.status_code == 200)
    if r.ok:
        d = r.json()["data"]
        failures += not check("revenue_officers key present", "revenue_officers" in d)
        failures += not check("surveyors key present", "surveyors" in d)
        for o in d.get("revenue_officers", []):
            for f in ["user_id","name","mutations_open","disputes_open","escalated_by_me"]:
                failures += not check(f"  RO field {f}", f in o)
        for sv in d.get("surveyors", []):
            for f in ["user_id","name","assignments_active","assignments_overdue","assignments_completed"]:
                failures += not check(f"  Surveyor field {f}", f in sv)

    # ── 5. District analytics (Phase 11) ─────────────────────────────────
    print("\n5. CollectorAnalyticsView")
    r = requests.get(f"{BASE}/api/cases/collector/analytics/", params={"days": 90}, headers=dc)
    failures += not check("HTTP 200", r.status_code == 200, r.status_code)
    if r.ok:
        d = r.json()["data"]
        for section in ["mutations","disputes","surveys","escalations","geographic"]:
            failures += not check(f"  Section '{section}' present", section in d)
        m = d.get("mutations", {})
        for k in ["total","pending","approved","rejected","overdue","escalated","by_type"]:
            failures += not check(f"  mutations.{k}", k in m)
        esc = d.get("escalations", {})
        for k in ["total","mutations","disputes","open","pending_action","returned","completed","by_category","by_officer"]:
            failures += not check(f"  escalations.{k}", k in esc)
    # days filter
    r2 = requests.get(f"{BASE}/api/cases/collector/analytics/", params={"days": 30}, headers=dc)
    failures += not check("days=30 filter works", r2.status_code == 200)

    # ── 6. Security: non-DC cannot access collector endpoints ────────────
    print("\n6. Security Tests")
    for label, headers in [("RO", ro), ("citizen", cit), ("surveyor", srv)]:
        r = requests.get(f"{BASE}/api/cases/collector/escalations/", headers=headers)
        failures += not check(f"{label} gets 403 on escalations queue", r.status_code == 403, r.status_code)
        r = requests.get(f"{BASE}/api/cases/collector/analytics/", headers=headers)
        failures += not check(f"{label} gets 403 on analytics", r.status_code == 403, r.status_code)
        r = requests.get(f"{BASE}/api/cases/collector/officers/", headers=headers)
        failures += not check(f"{label} gets 403 on officers", r.status_code == 403, r.status_code)
    # Admin can access
    r = requests.get(f"{BASE}/api/cases/collector/analytics/", headers=adm)
    failures += not check("Admin can access analytics", r.status_code == 200)

    # ── 7. Escalation action — DC records observation ────────────────────
    print("\n7. Collector Actions")
    r = requests.get(f"{BASE}/api/cases/collector/escalations/",
                     params={"status": "AWAITING_COLLECTOR_REVIEW", "page_size": 1}, headers=dc)
    escs = r.json()["data"]["results"] if r.ok else []
    if escs:
        esc_id = escs[0].get("escalation_id")
        r2 = requests.post(f"{BASE}/api/cases/collector/escalations/{esc_id}/action/",
                           json={"action": "record_observation", "observation": "Reviewed the full case. Documents appear consistent."},
                           headers=dc)
        failures += not check("record_observation 200", r2.status_code == 200, r2.text[:100])
        # Verify status changed
        r3 = requests.get(f"{BASE}/api/cases/collector/escalations/{esc_id}/", headers=dc)
        new_status = r3.json()["data"].get("status") if r3.ok else None
        failures += not check("Status moved to UNDER_COLLECTOR_REVIEW",
                              new_status == "UNDER_COLLECTOR_REVIEW", new_status)
    else:
        print("  [SKIP] No AWAITING_COLLECTOR_REVIEW escalations available")

    # ── 8. Notifications ─────────────────────────────────────────────────
    print("\n8. Notifications")
    r = requests.get(f"{BASE}/api/analytics/notifications/", headers=dc)
    failures += not check("DC can read notifications", r.status_code == 200)
    if r.ok:
        notifs = r.json()["data"]
        escalation_notifs = [n for n in notifs if "Escalated" in n.get("title","") or "escalat" in n.get("message","").lower()]
        failures += not check(f"DC has escalation notifications", len(escalation_notifs) > 0, len(escalation_notifs))
        # Each escalation notification has ref_type mutation or dispute
        for n in escalation_notifs:
            failures += not check(f"  Notif has ref_type", n.get("ref_type") in ("mutation","dispute","escalation"), n.get("ref_type"))

    # ── 9. Non-escalated mutation list (monitoring only, DC can view) ────
    print("\n9. Monitoring Access")
    r = requests.get(f"{BASE}/api/mutations/", headers=dc)
    failures += not check("DC can list mutations (monitoring)", r.status_code == 200)
    r = requests.get(f"{BASE}/api/disputes/", headers=dc)
    failures += not check("DC can list disputes (monitoring)", r.status_code == 200)
    r = requests.get(f"{BASE}/api/surveys/assignments/", headers=dc)
    failures += not check("DC can list surveys (monitoring)", r.status_code == 200)
    # Citizen cannot access collector endpoints
    r = requests.post(f"{BASE}/api/cases/collector/escalations/fake-id/action/",
                      json={"action": "decision"}, headers=cit)
    failures += not check("Citizen cannot POST collector actions", r.status_code in (403, 404))

    # ── 10. Summary ───────────────────────────────────────────────────────
    print(f"\n{'='*40}")
    if failures == 0:
        print("✅ ALL TESTS PASSED")
    else:
        print(f"❌ {failures} TEST(S) FAILED")
    return failures

if __name__ == "__main__":
    import os
    os.environ.setdefault("DJANGO_SETTINGS_MODULE", "config.settings")
    sys.exit(main())
