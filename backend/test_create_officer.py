import requests
BASE = "http://127.0.0.1:8000"

def login(email, pw):
    r = requests.post(f"{BASE}/api/auth/login/", json={"email": email, "password": pw})
    return {"Authorization": "Bearer " + r.json()["data"]["tokens"]["access_token"]}

adm = login("rajinder.bedi@bhusetu-demo.in", "Admin@1001")
ro_h = login("balwinder.sodhi@bhusetu-demo.in", "RO@3001")

results = []
def chk(label, cond, detail=""):
    status = "PASS" if cond else "FAIL"
    results.append((status, label))
    print(f"  [{status}] {label}" + (f" — {detail}" if detail else ""))

# 1. Admin creates RO
r = requests.post(f"{BASE}/api/auth/users/", headers=adm, json={
    "full_name": "Test RO User", "email": "test.ro.create@bhusetu-test.in",
    "username": "test_ro_create", "password": "TestPass@123",
    "role": "revenue_officer", "designation": "Revenue Officer",
})
chk("Admin creates Revenue Officer (201)", r.status_code == 201, r.status_code)
uid = r.json().get("data", {}).get("_id")

# 2. Admin creates Surveyor
r = requests.post(f"{BASE}/api/auth/users/", headers=adm, json={
    "full_name": "Test Surveyor", "email": "test.sv.create@bhusetu-test.in",
    "username": "test_sv_create", "password": "TestPass@123", "role": "surveyor",
})
chk("Admin creates Surveyor (201)", r.status_code == 201, r.status_code)
uid2 = r.json().get("data", {}).get("_id")

# 3. Admin creates DC
r = requests.post(f"{BASE}/api/auth/users/", headers=adm, json={
    "full_name": "Test DC", "email": "test.dc.create@bhusetu-test.in",
    "username": "test_dc_create", "password": "TestPass@123", "role": "district_collector",
})
chk("Admin creates District Collector (201)", r.status_code == 201, r.status_code)
uid3 = r.json().get("data", {}).get("_id")

# 4. Duplicate email
r = requests.post(f"{BASE}/api/auth/users/", headers=adm, json={
    "full_name": "Dup", "email": "test.ro.create@bhusetu-test.in",
    "username": "test_dup2", "password": "TestPass@123", "role": "revenue_officer",
})
chk("Duplicate email rejected (400)", r.status_code == 400, r.status_code)

# 5. Citizen role blocked
r = requests.post(f"{BASE}/api/auth/users/", headers=adm, json={
    "full_name": "Cit", "email": "cit.block@test.in",
    "username": "cit_block", "password": "TestPass@123", "role": "citizen",
})
chk("Citizen role blocked (400)", r.status_code == 400)

# 6. Admin role blocked
r = requests.post(f"{BASE}/api/auth/users/", headers=adm, json={
    "full_name": "Adm", "email": "adm.block@test.in",
    "username": "adm_block", "password": "TestPass@123", "role": "admin",
})
chk("Admin role blocked (400)", r.status_code == 400)

# 7. Weak password
r = requests.post(f"{BASE}/api/auth/users/", headers=adm, json={
    "full_name": "Weak", "email": "weak@test.in",
    "username": "weak_pw", "password": "123", "role": "surveyor",
})
chk("Weak password rejected (400)", r.status_code == 400)

# 8. Revenue Officer cannot create accounts
r = requests.post(f"{BASE}/api/auth/users/", headers=ro_h, json={
    "full_name": "Hacker", "email": "hacker@test.in",
    "username": "hacker_ro", "password": "TestPass@123", "role": "revenue_officer",
})
chk("Revenue Officer blocked (403)", r.status_code == 403, r.status_code)

# 9. Missing required fields
r = requests.post(f"{BASE}/api/auth/users/", headers=adm, json={
    "email": "nofullname@test.in", "username": "nofn", "password": "TestPass@123", "role": "surveyor",
})
chk("Missing full_name rejected (400)", r.status_code == 400)

# Clean up
for uid_c in [uid, uid2, uid3]:
    if uid_c:
        requests.patch(f"{BASE}/api/auth/users/{uid_c}/", headers=adm, json={"is_active": False})

passed = sum(1 for s, _ in results if s == "PASS")
failed = sum(1 for s, _ in results if s == "FAIL")
print(f"\n{'='*40}")
print(f"{'✅ ALL PASSED' if failed == 0 else f'❌ {failed} FAILED'} ({passed}/{len(results)})")
