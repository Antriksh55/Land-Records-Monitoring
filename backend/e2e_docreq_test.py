"""End-to-end test: officer requests doc -> citizen uploads (mutation + dispute)."""
import requests

BASE = "http://127.0.0.1:8000"


def login(email, pw):
    r = requests.post(f"{BASE}/api/auth/login/", json={"email": email, "password": pw})
    r.raise_for_status()
    tok = r.json()["data"]["tokens"]["access_token"]
    return {"Authorization": f"Bearer {tok}"}


def main():
    # --- Officer login ---
    off = login("balwinder.sodhi@bhusetu-demo.in", "RO@3001")
    print("officer login OK")

    # --- Citizen login (complainant of DISP-2026-DEMO-0001) ---
    cit = login("amandeep.dh@bhusetu-demo.in", "Cit@5001")
    print("citizen login OK")

    # ═══ 1. DISPUTE FLOW ═══
    dispute_oid = "6b0fa4c0e9ebfbefff86fc02"  # DISP-2026-DEMO-0001

    # 1a. Officer requests a document
    r = requests.post(f"{BASE}/api/disputes/{dispute_oid}/request-document/",
                      headers=off,
                      json={"document_name": "Fard Copy", "reason": "Ownership proof needed", "deadline_days": 5})
    print("dispute request-doc:", r.status_code, r.json())
    r.raise_for_status()

    # 1b. Citizen sees the pending request in detail
    r = requests.get(f"{BASE}/api/cases/dispute/{dispute_oid}/detail/", headers=cit)
    r.raise_for_status()
    detail = r.json()["data"]
    drs = detail.get("document_requests", [])
    pending = [i for i, d in enumerate(drs) if d["status"] == "pending"]
    print("dispute pending doc requests:", [(i, drs[i]["document_name"]) for i in pending])
    assert pending, "no pending doc requests visible to citizen"

    # 1c. Citizen uploads
    files = {"file": ("fard.pdf", b"%PDF-1.4 test fard copy", "application/pdf")}
    data = {"request_index": pending[-1], "document_type": "khasra"}
    r = requests.post(f"{BASE}/api/disputes/{dispute_oid}/respond-document/",
                      headers=cit, files=files, data=data)
    print("dispute respond-doc:", r.status_code, r.json())
    r.raise_for_status()

    # 1d. Verify fulfilled + document attached
    r = requests.get(f"{BASE}/api/cases/dispute/{dispute_oid}/detail/", headers=off)
    r.raise_for_status()
    d = r.json()["data"]
    idx = pending[-1]
    print("dispute doc request status now:", d["document_requests"][idx]["status"])
    print("dispute documents count:", len(d.get("documents", [])))
    assert d["document_requests"][idx]["status"] == "fulfilled"

    # 1e. Officer notification generated?
    import os
    os.environ.setdefault("DJANGO_SETTINGS_MODULE", "config.settings")
    import django
    django.setup()
    from core.db.connection import get_db
    db = get_db()
    n = db.notifications.count_documents({"title": "Citizen Uploaded Requested Document"})
    print("officer notifications for uploaded doc:", n)

    # ═══ 2. MUTATION FLOW ═══
    mut_oid = None
    for m in db.mutation_requests.find({"document_requests.0": {"$exists": True}}):
        if str(m["applicant_id"]) == "6b0fa333a4b6f5cb91fbae00":
            mut_oid = str(m["_id"])
            break
    print("mutation for amandeep:", mut_oid)

    r = requests.get(f"{BASE}/api/cases/mutation/{mut_oid}/detail/", headers=cit)
    r.raise_for_status()
    md = r.json()["data"]
    mpend = [i for i, d in enumerate(md.get("document_requests", [])) if d["status"] == "pending"]
    print("mutation pending doc requests:", [(i, md["document_requests"][i]["document_name"]) for i in mpend])
    assert mpend

    files = {"file": ("sale_deed.pdf", b"%PDF-1.4 test sale deed", "application/pdf")}
    data = {"request_index": mpend[0], "document_type": "sale_deed"}
    r = requests.post(f"{BASE}/api/mutations/{mut_oid}/respond-document/",
                      headers=cit, files=files, data=data)
    print("mutation respond-doc:", r.status_code, r.json())
    r.raise_for_status()

    r = requests.get(f"{BASE}/api/cases/mutation/{mut_oid}/detail/", headers=cit)
    r.raise_for_status()
    md = r.json()["data"]
    print("mutation doc request status now:", md["document_requests"][mpend[0]]["status"])
    assert md["document_requests"][mpend[0]]["status"] == "fulfilled"

    print("\n✅ END-TO-END PASSED: officer request -> citizen upload, both mutation and dispute")


if __name__ == "__main__":
    main()
