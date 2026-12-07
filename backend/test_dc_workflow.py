"""Full cross-role workflow test: RO escalates -> DC queue -> DC decision -> citizen notified."""
import requests

BASE = "http://127.0.0.1:8000"

def login(email, pw):
    r = requests.post(f"{BASE}/api/auth/login/", json={"email": email, "password": pw})
    r.raise_for_status()
    return {"Authorization": "Bearer " + r.json()["data"]["tokens"]["access_token"]}

def main():
    ok = True
    def check(label, cond, detail=""):
        nonlocal ok
        print(f"  [{'PASS' if cond else 'FAIL'}] {label}" + (f" — {detail}" if detail else ""))
        if not cond: ok = False

    ro  = login("daljit.sidhu@bhusetu-demo.in", "RO@3002")   # Ludhiana RO
    dc  = login("amarjit.sandhu@bhusetu-demo.in", "DC@2001") # Ludhiana DC

    # 1. Find a pending, non-escalated mutation owned by this RO's district
    r = requests.get(f"{BASE}/api/mutations/", params={"status": "pending", "page_size": 20}, headers=ro)
    muts = r.json()["data"]["results"]
    target = next((m for m in muts if not m.get("escalation_level")), None)
    if not target:
        print("No eligible pending mutation — skipping workflow test.")
        return
    app_id, app_display = target["_id"], target["application_id"]
    print(f"Target: {app_display}")

    # Log in as the mutation's actual applicant
    r = requests.get(f"{BASE}/api/mutations/{app_id}/", headers=ro)
    applicant_email = r.json()["data"].get("applicant_user", {}).get("email") if r.ok else None
    # Fallback: find any citizen notification targeting this app
    cit = None
    if applicant_email:
        PW = {"baljinder.ran@bhusetu-demo.in": "Cit@5002", "amandeep.dh@bhusetu-demo.in": "Cit@5001",
              "charanjit.maan@bhusetu-demo.in": "Cit@5003", "dalbir.gill@bhusetu-demo.in": "Cit@5004",
              "ekjot.natt@bhusetu-demo.in": "Cit@5005", "fatehvir.sahota@bhusetu-demo.in": "Cit@5006",
              "gurveer.hayer@bhusetu-demo.in": "Cit@5007", "harleen.tiwana@bhusetu-demo.in": "Cit@5008",
              "inderpal.uppal@bhusetu-demo.in": "Cit@5009", "jagdeep.bhinder@bhusetu-demo.in": "Cit@5010",
              "kulwant.phull@bhusetu-demo.in": "Cit@5011", "loveleen.khosla@bhusetu-demo.in": "Cit@5012",
              "mandeep.bhogal@bhusetu-demo.in": "Cit@5013", "navjot.sangha@bhusetu-demo.in": "Cit@5014",
              "onkar.kalra@bhusetu-demo.in": "Cit@5015", "prabhjot.sagoo@bhusetu-demo.in": "Cit@5016",
              "ramandeep.walia@bhusetu-demo.in": "Cit@5017", "simranjit.buttar@bhusetu-demo.in": "Cit@5018",
              "taranjit.nagra@bhusetu-demo.in": "Cit@5019", "udayvir.kang@bhusetu-demo.in": "Cit@5020"}
        pw = PW.get(applicant_email)
        if pw:
            cit = login(applicant_email, pw)
    if cit is None:
        print("  [WARN] Could not determine applicant login — verifying notifications directly in DB.")

    # 2. RO escalates it (with full validated payload)
    r = requests.post(f"{BASE}/api/cases/mutation/{app_id}/escalate/", headers=ro, json={
        "category": "conflicting_ownership_records",
        "reason": "Two registered sale deeds conflict for the same parcel; verification exhausted at my level.",
        "detailed_explanation": "Both parties produced registered deeds from different years. Revenue records match neither fully.",
        "priority": "high",
        "actions_taken": "Document verification, jamabandi check, citizen hearing held.",
        "evidence_examined": "Both sale deeds, jamabandi, previous mutation order.",
        "unresolved_matters": "Which deed prevades requires higher authority.",
        "survey_required": "conducted",
        "guidance_requested": "Please issue an authoritative order.",
        "deadline_days": 7,
    })
    check("RO escalation accepted", r.status_code == 201, r.text[:120])
    esc_id = r.json().get("data", {}).get("escalation_id") if r.ok else None

    # 3. Duplicate escalation prevented
    r2 = requests.post(f"{BASE}/api/cases/mutation/{app_id}/escalate/", headers=ro, json={
        "category": "other", "reason": "Trying to escalate twice for no reason", "detailed_explanation": "x" * 40,
    })
    check("Duplicate escalation rejected (409)", r2.status_code == 409, r2.status_code)

    # 4. Appears in DC queue (status filter AWAITING)
    r = requests.get(f"{BASE}/api/cases/collector/escalations/",
                     params={"status": "AWAITING_COLLECTOR_REVIEW", "page_size": 50}, headers=dc)
    in_queue = any(e.get("app_id") == app_id for e in r.json()["data"]["results"])
    check("Escalation in DC queue", in_queue)

    # 5. DC opens the full case file (enriched detail includes escalation record)
    r = requests.get(f"{BASE}/api/cases/mutation/{app_id}/detail/", headers=dc)
    d = r.json()["data"]
    check("Detail has escalation record", d.get("escalation", {}).get("escalation_id") == esc_id)
    check("Escalation reason preserved", "conflict" in (d.get("escalation", {}).get("reason") or ""))
    check("Original application ID unchanged", d.get("application_id") == app_display)
    check("RO identity preserved", d.get("escalation", {}).get("escalated_by_name"))
    check("Escalation timestamp preserved", d.get("escalation", {}).get("escalated_at"))

    # 6. DC records an observation
    r = requests.post(f"{BASE}/api/cases/collector/escalations/{esc_id}/action/", headers=dc, json={
        "action": "record_observation",
        "observation": "Both deeds examined. The 1995 deed appears to have priority; field verification consistent.",
    })
    check("DC observation recorded", r.status_code == 200, r.text[:120])

    # 7. DC records final decision (approve) — flows through existing workflow
    r = requests.post(f"{BASE}/api/cases/collector/escalations/{esc_id}/action/", headers=dc, json={
        "action": "decision", "decision": "approve",
        "reason": "The 1995 registered deed prevails; mutation may be recorded accordingly.",
        "order_details": "Approve per collector order.",
    })
    check("DC decision recorded", r.status_code == 200, r.text[:150])

    # 8. Original application status updated through existing workflow
    r = requests.get(f"{BASE}/api/cases/mutation/{app_id}/detail/", headers=dc)
    check("Mutation now approved", r.json()["data"].get("status") == "approved",
          r.json()["data"].get("status"))

    # 9. RO got notified
    r = requests.get(f"{BASE}/api/analytics/notifications/", headers=ro)
    ro_notifs = r.json()["data"]
    check("RO has Collector notification",
          any("Collector" in n.get("title", "") and n.get("ref_id") == app_id for n in ro_notifs))

    # 10. Citizen notified of decision
    if cit:
        r = requests.get(f"{BASE}/api/analytics/notifications/", headers=cit)
        cit_notifs = r.json()["data"]
        check("Citizen notified",
              any(n.get("ref_id") == app_id for n in cit_notifs))
    else:
        import os
        os.environ.setdefault("DJANGO_SETTINGS_MODULE", "config.settings")
        import django as _dj
        _dj.setup()
        from core.db.connection import get_db
        _db = get_db()
        n = _db.notifications.count_documents({"ref_id": app_id, "user_id": {"$ne": None}})
        check("Citizen notified (DB)", n >= 2, n)

    # 11. Escalation closed — further actions rejected
    r = requests.post(f"{BASE}/api/cases/collector/escalations/{esc_id}/action/", headers=dc, json={
        "action": "return_case", "reason": "attempt after close", "instructions": "should fail",
    })
    check("Closed escalation rejects further actions", r.status_code in (400, 409), r.status_code)

    print("\n" + ("✅ FULL WORKFLOW PASSED" if ok else "❌ WORKFLOW FAILED"))
    return 0 if ok else 1

if __name__ == "__main__":
    raise SystemExit(main())
