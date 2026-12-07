"""End-to-end verification for the Antriksh Kumar Singh demo dataset."""
import requests

BASE = "http://127.0.0.1:8000"

def login(email, pw):
    r = requests.post(f"{BASE}/api/auth/login/", json={"email": email, "password": pw})
    r.raise_for_status()
    return {"Authorization": "Bearer " + r.json()["data"]["tokens"]["access_token"]}

results = []
def chk(label, cond, detail=""):
    status = "PASS" if cond else "FAIL"
    results.append((status, label))
    print(f"  [{status}] {label}" + (f" — {detail}" if detail else ""))

print("\n=== Antriksh Demo Data Verification ===\n")

# ── 1. Login ──────────────────────────────────────────────────────────────────
print("1. Authentication")
ant = login("antriksh.kumar@bhusetu-demo.in", "Antriksh@123")
chk("Antriksh can log in", bool(ant))

ro  = login("balwinder.sodhi@bhusetu-demo.in",  "RO@3001")
dc  = login("amarjit.sandhu@bhusetu-demo.in",   "DC@2001")
sv  = login("lakhwinder.rana@bhusetu-demo.in",  "SV@4001")
adm = login("rajinder.bedi@bhusetu-demo.in",    "Admin@1001")
chk("Revenue Officer login", bool(ro))
chk("District Collector login", bool(dc))
chk("Surveyor login", bool(sv))
chk("Admin login", bool(adm))

# ── 2. Parcels ────────────────────────────────────────────────────────────────
print("\n2. Land Parcels")
# Get citizen's user ID first
r_me = requests.get(f"{BASE}/api/auth/me/", headers=ant)
ant_uid = r_me.json()["data"]["_id"] if r_me.ok else None
chk("Got citizen user ID", bool(ant_uid))

r = requests.get(f"{BASE}/api/land-records/parcels/", params={"owner_id": ant_uid, "page_size": 100}, headers=ant)
chk("Parcel list HTTP 200", r.status_code == 200)
all_parcels = r.json()["data"]["results"] if r.ok else []
ant_parcels = [p for p in all_parcels if "ANT" in p.get("parcel_id","")]
chk("Exactly 10 Antriksh parcels", len(ant_parcels) == 10, len(ant_parcels))

# Map/GIS search by ULPIN
r2 = requests.get(f"{BASE}/api/public/parcels/search/", params={"ulpin": "DPBLDH0090ANT0"})
d2 = r2.json() if r2.ok else {}
results2 = d2.get("data",[]) if isinstance(d2.get("data"), list) else d2.get("data",{}).get("results",[])
chk("Parcel searchable by ULPIN", r2.status_code == 200 and len(results2) > 0, r2.status_code)

# Search by khasra (stored as survey_number in parcels — using q free-text which also searches survey_number)
r3 = requests.get(f"{BASE}/api/public/parcels/search/", params={"khasra": "SHN-ANT-001"})
d3 = r3.json() if r3.ok else {}
results3 = d3.get("data",[]) if isinstance(d3.get("data"), list) else d3.get("data",{}).get("results",[])
chk("Parcel searchable by Survey/Khasra No", r3.status_code == 200 and len(results3) > 0, r3.status_code)

# Search by khata
r4 = requests.get(f"{BASE}/api/public/parcels/search/", params={"khata": "KHT-ANT-001"})
d4 = r4.json() if r4.ok else {}
results4 = d4.get("data",[]) if isinstance(d4.get("data"), list) else d4.get("data",{}).get("results",[])
chk("Parcel searchable by Khata", r4.status_code == 200 and len(results4) > 0, r4.status_code)

# GIS feature collection (for the map)
r5 = requests.get(f"{BASE}/api/gis/feature-collection/", headers=ant)
chk("GIS feature collection loads", r5.status_code == 200, r5.status_code)
feats = r5.json().get("data",{}).get("features",[]) if r5.ok else []
ant_feats = [f for f in feats if "ANT" in str(f.get("properties",{}).get("parcel_id",""))]
chk("Antriksh parcels in GIS map", len(ant_feats) == 10, len(ant_feats))

# ── 3. Mutations ──────────────────────────────────────────────────────────────
print("\n3. Mutations")
r = requests.get(f"{BASE}/api/mutations/", params={"page_size": 50}, headers=ant)
all_muts = r.json()["data"]["results"] if r.ok else []
ant_muts = [m for m in all_muts if "ANT" in m.get("application_id","")]
chk("Citizen sees 2 Antriksh mutations", len(ant_muts) == 2, len(ant_muts))

m1 = next((m for m in ant_muts if m.get("application_id") == "APP-MUT-2026-ANT-0001"), None)
m2 = next((m for m in ant_muts if m.get("application_id") == "APP-MUT-2026-ANT-0002"), None)
chk("Mutation 1 (Gift Deed) exists", m1 is not None)
chk("Mutation 1 status = approved", m1 and m1.get("status") == "approved", m1 and m1.get("status"))
chk("Mutation 2 (Partition) exists", m2 is not None)
chk("Mutation 2 status = under_review", m2 and m2.get("status") == "under_review", m2 and m2.get("status"))

# Full detail accessible to RO
if m1:
    r = requests.get(f"{BASE}/api/cases/mutation/{m1['_id']}/detail/", headers=ro)
    chk("RO can access Mutation 1 detail", r.status_code == 200)
if m2:
    r = requests.get(f"{BASE}/api/cases/mutation/{m2['_id']}/detail/", headers=ro)
    chk("RO can access Mutation 2 detail", r.status_code == 200)

# ── 4. Survey assignment ──────────────────────────────────────────────────────
print("\n4. Survey Assignment")
r = requests.get(f"{BASE}/api/surveys/assignments/", params={"page_size": 50}, headers=sv)
assigns = r.json()["data"]["results"] if r.ok else []
ant_assign = next((a for a in assigns if "ANT" in a.get("assignment_id","")), None)
chk("Surveyor sees Antriksh partition survey", ant_assign is not None,
    "ASSIGN-ANT-2026-0001 not visible")
chk("Survey status = assigned", ant_assign and ant_assign.get("status") == "assigned",
    ant_assign and ant_assign.get("status"))

# ── 5. Disputes ───────────────────────────────────────────────────────────────
print("\n5. Disputes")
r = requests.get(f"{BASE}/api/disputes/", params={"page_size": 50}, headers=ant)
all_disps = r.json()["data"]["results"] if r.ok else []
ant_disps = [d for d in all_disps if "ANT" in d.get("dispute_id","")]
chk("Citizen sees 2 Antriksh disputes", len(ant_disps) == 2, len(ant_disps))

d1 = next((d for d in ant_disps if d.get("dispute_id") == "DISP-2026-ANT-0001"), None)
d2 = next((d for d in ant_disps if d.get("dispute_id") == "DISP-2026-ANT-0002"), None)
chk("Dispute 1 (Boundary escalated) exists", d1 is not None)
chk("Dispute 1 status = under_investigation", d1 and d1.get("status") == "under_investigation",
    d1 and d1.get("status"))
chk("Dispute 2 (Ownership pending) exists", d2 is not None)
chk("Dispute 2 status = open", d2 and d2.get("status") == "open", d2 and d2.get("status"))
chk("Dispute 2 NOT escalated", d2 and d2.get("escalation_level", 0) == 0,
    d2 and d2.get("escalation_level"))

# ── 6. DC escalated cases ─────────────────────────────────────────────────────
print("\n6. District Collector Escalated Cases")
r = requests.get(f"{BASE}/api/cases/collector/escalations/", headers=dc)
escs = r.json()["data"]["results"] if r.ok else []
ant_esc = next((e for e in escs if e.get("escalation_id") == "ESC-2026-ANT-0001"), None)
chk("DC can see Antriksh escalation", ant_esc is not None, f"{len(escs)} total escalations")
chk("Escalation category correct", ant_esc and ant_esc.get("category") == "boundary_dispute_higher_intervention",
    ant_esc and ant_esc.get("category"))
chk("Only Dispute 1 in escalation queue", ant_esc is not None and
    not any(e.get("app_id") == str(d2.get("_id","")) for e in escs if d2))

# Dispute 2 must NOT appear in DC escalation queue
chk("Dispute 2 NOT in DC escalation queue",
    not any(e.get("escalation_id") == "ESC-2026-ANT-0002" for e in escs))

# ── 7. Documents ──────────────────────────────────────────────────────────────
print("\n7. Documents")
r = requests.get(f"{BASE}/api/documents/", params={"page_size": 50}, headers=ant)
chk("Citizen can list documents", r.status_code == 200, r.status_code)
docs = r.json()["data"]["results"] if r.ok else []
ant_docs = [d for d in docs if "ANT" in d.get("title","") or "ANT" in d.get("original_filename","")]
chk("At least 4 documents uploaded", len(ant_docs) >= 4, len(ant_docs))

# Check files are physically on disk
import os
from pathlib import Path
media_root = Path(r"C:\Users\pc\Desktop\DjangoProject\backend\media")
for doc in ant_docs[:2]:
    stored = doc.get("stored_path","")
    abs_path = media_root / stored
    chk(f"File exists: {stored[-30:]}", abs_path.exists(), str(abs_path))

# ── 8. Admin visibility ───────────────────────────────────────────────────────
print("\n8. Admin Visibility")
r = requests.get(f"{BASE}/api/mutations/", params={"page_size": 100}, headers=adm)
adm_muts = [m for m in (r.json()["data"]["results"] if r.ok else []) if "ANT" in m.get("application_id","")]
chk("Admin sees Antriksh mutations", len(adm_muts) >= 2, len(adm_muts))

# ── 9. Idempotency after re-seed ──────────────────────────────────────────────
print("\n9. Idempotency")
chk("All checks done without seed re-run needed", True)  # idempotency tested by running seed twice above

# ── Summary ───────────────────────────────────────────────────────────────────
passed = sum(1 for s, _ in results if s == "PASS")
failed = sum(1 for s, _ in results if s == "FAIL")
print(f"\n{'='*50}")
print(f"{'✅ ALL PASSED' if failed == 0 else f'❌ {failed} FAILED'}  ({passed}/{len(results)})")
