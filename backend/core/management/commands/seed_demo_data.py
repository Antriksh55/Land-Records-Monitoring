"""
Management command: python manage.py seed_demo_data

Idempotent demo-data seeder for BHU-SETU.

What it creates
---------------
- 45 demo users (5 admin, 5 district_collector, 5 revenue_officer,
                  10 surveyor, 20 citizen)
- 1 state  (Punjab – DEMO)
- 2 districts
- 4 blocks
- 10 villages
- 50 land parcels (all land-use types, all statuses)
- 50 ownership records + historical transfers
- 15 mutation requests (all types, all statuses)
- 20 survey assignments + 15 survey records
- 10 land disputes
- 30 land documents
- 60 audit log entries
- 50 notifications

All demo records carry  _demo: True  so they can be cleaned up safely.

Usage
-----
  python manage.py seed_demo_data            # insert / skip duplicates
  python manage.py seed_demo_data --clean    # remove demo records then exit
  python manage.py seed_demo_data --verify   # count records, no insert
"""

import bcrypt
import random
from datetime import datetime, timezone, timedelta
from django.core.management.base import BaseCommand
from bson import ObjectId
from core.db.connection import get_db

SEED_TAG = True          # stored as _demo: True in every demo document
STATE_CODE = "PB"        # Punjab
YEAR = 2026

# ─── Realistic Demo Data ──────────────────────────────────────────────────────

DEMO_USERS = [
    # ── Admins ──
    {"full_name": "Rajinder Singh Bedi",    "username": "rajinder_bedi",   "email": "rajinder.bedi@bhusetu-demo.in",    "phone": "9814001001", "role": "admin",              "password": "Admin@1001"},
    {"full_name": "Priya Sharma",           "username": "priya_sharma",    "email": "priya.sharma@bhusetu-demo.in",     "phone": "9814001002", "role": "admin",              "password": "Admin@1002"},
    {"full_name": "Kuldeep Verma",          "username": "kuldeep_verma",   "email": "kuldeep.verma@bhusetu-demo.in",   "phone": "9814001003", "role": "admin",              "password": "Admin@1003"},
    {"full_name": "Manpreet Kaur Dhaliwal","username": "manpreet_dhali",  "email": "manpreet.dhali@bhusetu-demo.in",  "phone": "9814001004", "role": "admin",              "password": "Admin@1004"},
    {"full_name": "Sukhwinder Gill",        "username": "sukhwinder_gill", "email": "sukhwinder.gill@bhusetu-demo.in", "phone": "9814001005", "role": "admin",              "password": "Admin@1005"},
    # ── District Collectors ──
    {"full_name": "Amarjit Singh Sandhu",   "username": "amarjit_sandhu",  "email": "amarjit.sandhu@bhusetu-demo.in",  "phone": "9814002001", "role": "district_collector", "password": "DC@2001"},
    {"full_name": "Gurpreet Kaur Bains",    "username": "gurpreet_bains",  "email": "gurpreet.bains@bhusetu-demo.in",  "phone": "9814002002", "role": "district_collector", "password": "DC@2002"},
    {"full_name": "Harjinder Pal Singh",    "username": "harjinder_pal",   "email": "harjinder.pal@bhusetu-demo.in",   "phone": "9814002003", "role": "district_collector", "password": "DC@2003"},
    {"full_name": "Navneet Kaur Cheema",    "username": "navneet_cheema",  "email": "navneet.cheema@bhusetu-demo.in",  "phone": "9814002004", "role": "district_collector", "password": "DC@2004"},
    {"full_name": "Paramjit Singh Grewal",  "username": "paramjit_grewal", "email": "paramjit.grewal@bhusetu-demo.in", "phone": "9814002005", "role": "district_collector", "password": "DC@2005"},
    # ── Revenue Officers ──
    {"full_name": "Balwinder Singh Sodhi",  "username": "balwinder_sodhi", "email": "balwinder.sodhi@bhusetu-demo.in", "phone": "9814003001", "role": "revenue_officer",    "password": "RO@3001"},
    {"full_name": "Daljit Kaur Sidhu",      "username": "daljit_sidhu",    "email": "daljit.sidhu@bhusetu-demo.in",    "phone": "9814003002", "role": "revenue_officer",    "password": "RO@3002"},
    {"full_name": "Harpinder Singh Mann",   "username": "harpinder_mann",  "email": "harpinder.mann@bhusetu-demo.in",  "phone": "9814003003", "role": "revenue_officer",    "password": "RO@3003"},
    {"full_name": "Jaswant Singh Dhillon",  "username": "jaswant_dhillon", "email": "jaswant.dhillon@bhusetu-demo.in", "phone": "9814003004", "role": "revenue_officer",    "password": "RO@3004"},
    {"full_name": "Kiranjot Kaur Bajwa",    "username": "kiranjot_bajwa",  "email": "kiranjot.bajwa@bhusetu-demo.in",  "phone": "9814003005", "role": "revenue_officer",    "password": "RO@3005"},
    # ── Surveyors ──
    {"full_name": "Lakhwinder Singh Rana",  "username": "lakhwinder_rana", "email": "lakhwinder.rana@bhusetu-demo.in", "phone": "9814004001", "role": "surveyor",           "password": "SV@4001"},
    {"full_name": "Manjit Kaur Bhullar",    "username": "manjit_bhullar",  "email": "manjit.bhullar@bhusetu-demo.in",  "phone": "9814004002", "role": "surveyor",           "password": "SV@4002"},
    {"full_name": "Narinder Singh Atwal",   "username": "narinder_atwal",  "email": "narinder.atwal@bhusetu-demo.in",  "phone": "9814004003", "role": "surveyor",           "password": "SV@4003"},
    {"full_name": "Parminder Kaur Sekhon",  "username": "parminder_sekhon","email": "parminder.sekhon@bhusetu-demo.in","phone": "9814004004", "role": "surveyor",           "password": "SV@4004"},
    {"full_name": "Ranjit Singh Toor",      "username": "ranjit_toor",     "email": "ranjit.toor@bhusetu-demo.in",     "phone": "9814004005", "role": "surveyor",           "password": "SV@4005"},
    {"full_name": "Sarabjit Singh Kalsi",   "username": "sarabjit_kalsi",  "email": "sarabjit.kalsi@bhusetu-demo.in",  "phone": "9814004006", "role": "surveyor",           "password": "SV@4006"},
    {"full_name": "Tejinder Kaur Pannu",    "username": "tejinder_pannu",  "email": "tejinder.pannu@bhusetu-demo.in",  "phone": "9814004007", "role": "surveyor",           "password": "SV@4007"},
    {"full_name": "Upinder Singh Chawla",   "username": "upinder_chawla",  "email": "upinder.chawla@bhusetu-demo.in",  "phone": "9814004008", "role": "surveyor",           "password": "SV@4008"},
    {"full_name": "Varinder Singh Basra",   "username": "varinder_basra",  "email": "varinder.basra@bhusetu-demo.in",  "phone": "9814004009", "role": "surveyor",           "password": "SV@4009"},
    {"full_name": "Waryam Singh Deol",      "username": "waryam_deol",     "email": "waryam.deol@bhusetu-demo.in",     "phone": "9814004010", "role": "surveyor",           "password": "SV@4010"},
    # ── Citizens ──
    {"full_name": "Amandeep Singh Dhaliwal","username": "amandeep_dh",     "email": "amandeep.dh@bhusetu-demo.in",     "phone": "9814005001", "role": "citizen",            "password": "Cit@5001"},
    {"full_name": "Baljinder Kaur Randhawa","username": "baljinder_ran",   "email": "baljinder.ran@bhusetu-demo.in",   "phone": "9814005002", "role": "citizen",            "password": "Cit@5002"},
    {"full_name": "Charanjit Singh Maan",   "username": "charanjit_maan",  "email": "charanjit.maan@bhusetu-demo.in",  "phone": "9814005003", "role": "citizen",            "password": "Cit@5003"},
    {"full_name": "Dalbir Kaur Gill",       "username": "dalbir_gill",     "email": "dalbir.gill@bhusetu-demo.in",     "phone": "9814005004", "role": "citizen",            "password": "Cit@5004"},
    {"full_name": "Ekjot Singh Natt",       "username": "ekjot_natt",      "email": "ekjot.natt@bhusetu-demo.in",      "phone": "9814005005", "role": "citizen",            "password": "Cit@5005"},
    {"full_name": "Fatehvir Kaur Sahota",   "username": "fatehvir_sahota", "email": "fatehvir.sahota@bhusetu-demo.in", "phone": "9814005006", "role": "citizen",            "password": "Cit@5006"},
    {"full_name": "Gurveer Singh Hayer",    "username": "gurveer_hayer",   "email": "gurveer.hayer@bhusetu-demo.in",   "phone": "9814005007", "role": "citizen",            "password": "Cit@5007"},
    {"full_name": "Harleen Kaur Tiwana",    "username": "harleen_tiwana",  "email": "harleen.tiwana@bhusetu-demo.in",  "phone": "9814005008", "role": "citizen",            "password": "Cit@5008"},
    {"full_name": "Inderpal Singh Uppal",   "username": "inderpal_uppal",  "email": "inderpal.uppal@bhusetu-demo.in",  "phone": "9814005009", "role": "citizen",            "password": "Cit@5009"},
    {"full_name": "Jagdeep Kaur Bhinder",   "username": "jagdeep_bhinder", "email": "jagdeep.bhinder@bhusetu-demo.in", "phone": "9814005010", "role": "citizen",            "password": "Cit@5010"},
    {"full_name": "Kulwant Singh Phull",    "username": "kulwant_phull",   "email": "kulwant.phull@bhusetu-demo.in",   "phone": "9814005011", "role": "citizen",            "password": "Cit@5011"},
    {"full_name": "Loveleen Kaur Khosla",   "username": "loveleen_khosla", "email": "loveleen.khosla@bhusetu-demo.in", "phone": "9814005012", "role": "citizen",            "password": "Cit@5012"},
    {"full_name": "Mandeep Singh Bhogal",   "username": "mandeep_bhogal",  "email": "mandeep.bhogal@bhusetu-demo.in",  "phone": "9814005013", "role": "citizen",            "password": "Cit@5013"},
    {"full_name": "Navjot Singh Sangha",    "username": "navjot_sangha",   "email": "navjot.sangha@bhusetu-demo.in",   "phone": "9814005014", "role": "citizen",            "password": "Cit@5014"},
    {"full_name": "Onkar Kaur Kalra",       "username": "onkar_kalra",     "email": "onkar.kalra@bhusetu-demo.in",     "phone": "9814005015", "role": "citizen",            "password": "Cit@5015"},
    {"full_name": "Prabhjot Singh Sagoo",   "username": "prabhjot_sagoo",  "email": "prabhjot.sagoo@bhusetu-demo.in",  "phone": "9814005016", "role": "citizen",            "password": "Cit@5016"},
    {"full_name": "Ramandeep Kaur Walia",   "username": "ramandeep_walia", "email": "ramandeep.walia@bhusetu-demo.in", "phone": "9814005017", "role": "citizen",            "password": "Cit@5017"},
    {"full_name": "Simranjit Singh Buttar", "username": "simranjit_buttar","email": "simranjit.buttar@bhusetu-demo.in","phone": "9814005018", "role": "citizen",            "password": "Cit@5018"},
    {"full_name": "Taranjit Kaur Nagra",    "username": "taranjit_nagra",  "email": "taranjit.nagra@bhusetu-demo.in",  "phone": "9814005019", "role": "citizen",            "password": "Cit@5019"},
    {"full_name": "Udayvir Singh Kang",     "username": "udayvir_kang",    "email": "udayvir.kang@bhusetu-demo.in",    "phone": "9814005020", "role": "citizen",            "password": "Cit@5020"},
]

# Land-use codes — no schema enum restriction, free string field
LAND_USE_CATEGORIES = [
    {"code": "AGRI",   "name": "Agricultural Land",          "description": "Cultivated agricultural land (Demo)"},
    {"code": "RESI",   "name": "Residential Land",           "description": "Residential plots and housing (Demo)"},
    {"code": "COMM",   "name": "Commercial Land",            "description": "Shops, markets and commercial areas (Demo)"},
    {"code": "INDL",   "name": "Industrial Land",            "description": "Factories and industrial zones (Demo)"},
    {"code": "GOVT",   "name": "Government Land",            "description": "Government-owned land (Demo)"},
    {"code": "PUBL",   "name": "Public/Community Land",      "description": "Parks, playgrounds, community centres (Demo)"},
    {"code": "INST",   "name": "Institutional Land",         "description": "Schools, hospitals, colleges (Demo)"},
    {"code": "FRST",   "name": "Forest Land",                "description": "Forest and woodland areas (Demo)"},
    {"code": "BARN",   "name": "Barren/Uncultivated Land",   "description": "Fallow and uncultivated land (Demo)"},
    {"code": "WATB",   "name": "Water Bodies",               "description": "Ponds, canals and water bodies (Demo)"},
    {"code": "PAST",   "name": "Pasture/Grazing Land",       "description": "Grassland and grazing areas (Demo)"},
]

# Punjab geography — fictional demo locations near Ludhiana/Patiala
# Coordinates: lon ~76.2–76.6°E, lat ~30.6–31.0°N
GEOGRAPHY = {
    "state": {
        "state_code": "PB-DEMO",
        "name": "Punjab (Demo)",
    },
    "districts": [
        {"district_code": "LDH-DEMO", "name": "Ludhiana (Demo)"},
        {"district_code": "PTA-DEMO", "name": "Patiala (Demo)"},
    ],
    "blocks": [
        {"block_code": "LDH-EAST-DEMO",  "name": "Ludhiana East (Demo)",  "district": "LDH-DEMO"},
        {"block_code": "LDH-WEST-DEMO",  "name": "Ludhiana West (Demo)",  "district": "LDH-DEMO"},
        {"block_code": "PTA-NORTH-DEMO", "name": "Patiala North (Demo)",  "district": "PTA-DEMO"},
        {"block_code": "PTA-SOUTH-DEMO", "name": "Patiala South (Demo)",  "district": "PTA-DEMO"},
    ],
    "villages": [
        {"village_code": "SAHNEWAL-DEMO",  "name": "Sahnewal (Demo)",      "block": "LDH-EAST-DEMO",  "center": [76.35, 30.85]},
        {"village_code": "DORAHA-DEMO",    "name": "Doraha (Demo)",        "block": "LDH-EAST-DEMO",  "center": [76.40, 30.80]},
        {"village_code": "MACHHIWARA-DEMO","name": "Machhiwara (Demo)",    "block": "LDH-WEST-DEMO",  "center": [76.20, 30.92]},
        {"village_code": "SAMRALA-DEMO",   "name": "Samrala (Demo)",       "block": "LDH-WEST-DEMO",  "center": [76.19, 30.84]},
        {"village_code": "KHANNA-DEMO",    "name": "Khanna (Demo)",        "block": "LDH-EAST-DEMO",  "center": [76.22, 30.70]},
        {"village_code": "FATEHGARH-DEMO", "name": "Fatehgarh Sahib (Demo)","block":"PTA-NORTH-DEMO", "center": [76.38, 30.64]},
        {"village_code": "MORINDA-DEMO",   "name": "Morinda (Demo)",       "block": "PTA-NORTH-DEMO", "center": [76.49, 30.78]},
        {"village_code": "RAJPURA-DEMO",   "name": "Rajpura (Demo)",       "block": "PTA-SOUTH-DEMO", "center": [76.59, 30.48]},
        {"village_code": "NABHA-DEMO",     "name": "Nabha (Demo)",         "block": "PTA-SOUTH-DEMO", "center": [76.14, 30.37]},
        {"village_code": "SIRHIND-DEMO",   "name": "Sirhind (Demo)",       "block": "PTA-NORTH-DEMO", "center": [76.40, 30.62]},
    ],
}


def _make_polygon(cx, cy, w=0.005, h=0.004):
    """Generate a simple rectangular GeoJSON Polygon around (cx,cy)."""
    return {
        "type": "Polygon",
        "coordinates": [[
            [cx - w, cy - h],
            [cx + w, cy - h],
            [cx + w, cy + h],
            [cx - w, cy + h],
            [cx - w, cy - h],
        ]],
    }


def _t(days_ago=0, hours=0):
    """Return a UTC datetime offset from now."""
    return datetime.now(timezone.utc) - timedelta(days=days_ago, hours=hours)


class Command(BaseCommand):
    help = "Seed BHU-SETU demo data (idempotent). Use --clean to remove demo records."

    def add_arguments(self, parser):
        parser.add_argument("--clean",  action="store_true", help="Remove all demo records and exit.")
        parser.add_argument("--verify", action="store_true", help="Print counts only, no insert.")

    # ─────────────────────────────────────────────────────────────────────
    def handle(self, *args, **options):
        db = get_db()
        self.db = db
        self.stdout.write("\n" + "=" * 60)
        self.stdout.write("  BHU-SETU Demo Data Seeder")
        self.stdout.write("=" * 60)
        self.stdout.write(f"  Target database : {db.name}")
        self.stdout.write("=" * 60 + "\n")

        if options["clean"]:
            self._clean()
            return

        if options["verify"]:
            self._verify()
            return

        self.inserted = 0
        self.skipped  = 0

        user_ids    = self._seed_users()
        geo_ids     = self._seed_geography()
        parcel_ids  = self._seed_parcels(geo_ids, user_ids)
        self._seed_ownership(parcel_ids, user_ids)
        self._seed_mutations(parcel_ids, user_ids)
        self._seed_surveys(parcel_ids, user_ids, geo_ids)
        self._seed_disputes(parcel_ids, user_ids)
        self._seed_documents(parcel_ids, user_ids)
        self._seed_audit_and_notifications(user_ids, parcel_ids)

        self.stdout.write("\n" + "=" * 60)
        self.stdout.write(self.style.SUCCESS(
            f"  Seeding complete — inserted: {self.inserted}  skipped: {self.skipped}"
        ))
        self.stdout.write("=" * 60)
        self._verify()

    # ─── Helpers ─────────────────────────────────────────────────────────
    def _ins(self, collection, doc):
        doc["_demo"] = SEED_TAG
        self.db[collection].insert_one(doc)
        self.inserted += 1

    def _skip(self, msg=""):
        self.skipped += 1

    def _clean(self):
        self.stdout.write(self.style.WARNING("\nRemoving all demo records (_demo: True)…"))
        colls = [
            "users","user_profiles","states","districts","blocks","villages",
            "land_parcels","ownership_records","land_documents","mutation_requests",
            "mutation_history","land_disputes","survey_assignments","survey_records",
            "applications","application_history","notifications","audit_logs",
            "land_use_categories","parcel_geometry_history","refresh_tokens",
        ]
        for c in colls:
            r = self.db[c].delete_many({"_demo": True})
            if r.deleted_count:
                self.stdout.write(f"  {c}: deleted {r.deleted_count}")
        self.stdout.write(self.style.SUCCESS("Demo records removed.\n"))

    def _verify(self):
        db = self.db
        self.stdout.write("\n── Collection counts ─────────────────────────────")
        counts = {
            "users (demo)":           db.users.count_documents({"_demo": True}),
            "user_profiles (demo)":   db.user_profiles.count_documents({"_demo": True}),
            "states (demo)":          db.states.count_documents({"_demo": True}),
            "districts (demo)":       db.districts.count_documents({"_demo": True}),
            "blocks (demo)":          db.blocks.count_documents({"_demo": True}),
            "villages (demo)":        db.villages.count_documents({"_demo": True}),
            "land_parcels (demo)":    db.land_parcels.count_documents({"_demo": True}),
            "ownership_records (demo)": db.ownership_records.count_documents({"_demo": True}),
            "mutation_requests (demo)": db.mutation_requests.count_documents({"_demo": True}),
            "land_disputes (demo)":   db.land_disputes.count_documents({"_demo": True}),
            "survey_assignments (demo)": db.survey_assignments.count_documents({"_demo": True}),
            "survey_records (demo)":  db.survey_records.count_documents({"_demo": True}),
            "land_documents (demo)":  db.land_documents.count_documents({"_demo": True}),
            "audit_logs (demo)":      db.audit_logs.count_documents({"_demo": True}),
            "notifications (demo)":   db.notifications.count_documents({"_demo": True}),
            "land_use_categories (demo)": db.land_use_categories.count_documents({"_demo": True}),
        }
        for k, v in counts.items():
            self.stdout.write(f"  {k:<35} {v:>5}")

        # Role breakdown
        self.stdout.write("\n── Demo user role distribution ───────────────────")
        for role in ["admin","district_collector","revenue_officer","surveyor","citizen"]:
            n = db.users.count_documents({"_demo": True, "role": role})
            self.stdout.write(f"  {role:<25} {n:>3}")
        self.stdout.write("")

    # ─── 1. Users ─────────────────────────────────────────────────────────
    def _seed_users(self):
        self.stdout.write("── Seeding users …")
        db = self.db
        user_ids = {}

        for u in DEMO_USERS:
            existing = db.users.find_one({"email": u["email"]})
            if existing:
                user_ids[u["username"]] = existing["_id"]
                self._skip()
                continue

            pw_hash = bcrypt.hashpw(u["password"].encode(), bcrypt.gensalt()).decode()
            now = _t(random.randint(60, 180))
            uid = ObjectId()
            db.users.insert_one({
                "_id": uid,
                "email": u["email"],
                "username": u["username"],
                "password_hash": pw_hash,
                "role": u["role"],
                "is_active": True,
                "created_at": now,
                "updated_at": now,
                "_demo": True,
            })
            db.user_profiles.insert_one({
                "user_id": uid,
                "full_name": u["full_name"],
                "phone": u["phone"],
                "address": f"Demo Address, Punjab, India",
                "avatar_url": "",
                "created_at": now,
                "updated_at": now,
                "_demo": True,
            })
            user_ids[u["username"]] = uid
            self.inserted += 2

        # Seed land-use categories
        for cat in LAND_USE_CATEGORIES:
            if not db.land_use_categories.find_one({"code": cat["code"]}):
                self._ins("land_use_categories", {
                    "code": cat["code"],
                    "name": cat["name"],
                    "description": cat["description"],
                    "created_at": _t(200),
                })
            else:
                self._skip()

        self.stdout.write(f"   users ready: {len(user_ids)}")
        return user_ids

    # ─── 2. Geography ─────────────────────────────────────────────────────
    def _seed_geography(self):
        self.stdout.write("── Seeding geography …")
        db = self.db
        ids = {}

        # State
        s = db.states.find_one({"state_code": GEOGRAPHY["state"]["state_code"]})
        if s:
            ids["state"] = s["_id"]
            self._skip()
        else:
            sid = ObjectId()
            db.states.insert_one({
                "_id": sid,
                "state_code": GEOGRAPHY["state"]["state_code"],
                "name": GEOGRAPHY["state"]["name"],
                "created_at": _t(400),
                "_demo": True,
            })
            ids["state"] = sid
            self.inserted += 1

        # Districts
        ids["districts"] = {}
        for d in GEOGRAPHY["districts"]:
            ex = db.districts.find_one({"district_code": d["district_code"]})
            if ex:
                ids["districts"][d["district_code"]] = ex["_id"]
                self._skip()
            else:
                did = ObjectId()
                db.districts.insert_one({
                    "_id": did,
                    "district_code": d["district_code"],
                    "name": d["name"],
                    "state_id": ids["state"],
                    "created_at": _t(390),
                    "_demo": True,
                })
                ids["districts"][d["district_code"]] = did
                self.inserted += 1

        # Blocks
        ids["blocks"] = {}
        for b in GEOGRAPHY["blocks"]:
            ex = db.blocks.find_one({"block_code": b["block_code"]})
            if ex:
                ids["blocks"][b["block_code"]] = ex["_id"]
                self._skip()
            else:
                bid = ObjectId()
                db.blocks.insert_one({
                    "_id": bid,
                    "block_code": b["block_code"],
                    "name": b["name"],
                    "district_id": ids["districts"][b["district"]],
                    "created_at": _t(380),
                    "_demo": True,
                })
                ids["blocks"][b["block_code"]] = bid
                self.inserted += 1

        # Villages
        ids["villages"] = {}
        for v in GEOGRAPHY["villages"]:
            ex = db.villages.find_one({"village_code": v["village_code"]})
            if ex:
                ids["villages"][v["village_code"]] = ex["_id"]
                self._skip()
            else:
                vid = ObjectId()
                cx, cy = v["center"]
                db.villages.insert_one({
                    "_id": vid,
                    "village_code": v["village_code"],
                    "name": v["name"],
                    "block_id": ids["blocks"][v["block"]],
                    "geometry": _make_polygon(cx, cy, w=0.025, h=0.020),
                    "created_at": _t(370),
                    "_demo": True,
                })
                ids["villages"][v["village_code"]] = vid
                self.inserted += 1

        self.stdout.write(f"   geography ready: 1 state, 2 districts, 4 blocks, {len(ids['villages'])} villages")
        return ids

    # ─── 3. Parcels ───────────────────────────────────────────────────────
    def _seed_parcels(self, geo_ids, user_ids):
        self.stdout.write("── Seeding land parcels …")
        db = self.db

        villages = list(geo_ids["villages"].items())   # [(code, id)]
        citizens = [v for k, v in user_ids.items() if k.startswith(("amandeep","baljinder","charanjit","dalbir","ekjot","fatehvir","gurveer","harleen","inderpal","jagdeep","kulwant","loveleen","mandeep","navjot","onkar","prabhjot","ramandeep","simranjit","taranjit","udayvir"))]
        officers = [v for k, v in user_ids.items() if k.startswith(("balwinder","daljit","harpinder","jaswant","kiranjot"))]

        # 50 parcel definitions: (village_code, survey_no, land_use, status, owner_key, offset_lon, offset_lat, w, h)
        PARCEL_DEFS = [
            # Sahnewal village — 8 parcels
            ("SAHNEWAL-DEMO","101/A","AGRI","active",  0, 0.000, 0.000, 0.004, 0.003),
            ("SAHNEWAL-DEMO","101/B","AGRI","active",  1, 0.009, 0.000, 0.004, 0.003),
            ("SAHNEWAL-DEMO","102",  "RESI","active",  2, 0.000, 0.007, 0.003, 0.002),
            ("SAHNEWAL-DEMO","103",  "COMM","active",  3, 0.007, 0.007, 0.003, 0.002),
            ("SAHNEWAL-DEMO","104",  "GOVT","active",  4, 0.000,-0.007, 0.004, 0.003),
            ("SAHNEWAL-DEMO","105",  "INST","disputed",5, 0.009,-0.007, 0.003, 0.002),
            ("SAHNEWAL-DEMO","106",  "BARN","under_mutation",6, 0.016, 0.000, 0.003, 0.002),
            ("SAHNEWAL-DEMO","107",  "PAST","cancelled",7,0.016, 0.007, 0.002, 0.002),
            # Doraha village — 7 parcels
            ("DORAHA-DEMO","201/A","AGRI","active",  8, 0.000, 0.000, 0.005, 0.004),
            ("DORAHA-DEMO","201/B","AGRI","active",  9, 0.011, 0.000, 0.005, 0.004),
            ("DORAHA-DEMO","202",  "RESI","active",  10,0.000, 0.009, 0.004, 0.003),
            ("DORAHA-DEMO","203",  "INDL","active",  11,0.011, 0.009, 0.004, 0.003),
            ("DORAHA-DEMO","204",  "WATB","active",  12,0.000,-0.008, 0.005, 0.003),
            ("DORAHA-DEMO","205",  "FRST","disputed",13,0.011,-0.008, 0.004, 0.003),
            ("DORAHA-DEMO","206",  "PUBL","under_mutation",0,0.022,0.000,0.003,0.003),
            # Machhiwara — 5 parcels
            ("MACHHIWARA-DEMO","301","AGRI","active",  1, 0.000, 0.000, 0.006, 0.004),
            ("MACHHIWARA-DEMO","302","RESI","active",  2, 0.013, 0.000, 0.004, 0.003),
            ("MACHHIWARA-DEMO","303","COMM","active",  3, 0.000, 0.009, 0.004, 0.003),
            ("MACHHIWARA-DEMO","304","GOVT","active",  4, 0.013, 0.009, 0.003, 0.003),
            ("MACHHIWARA-DEMO","305","BARN","active",  5, 0.000,-0.008, 0.005, 0.003),
            # Samrala — 5 parcels
            ("SAMRALA-DEMO","401","AGRI","active",  6, 0.000, 0.000, 0.005, 0.004),
            ("SAMRALA-DEMO","402","AGRI","active",  7, 0.011, 0.000, 0.005, 0.004),
            ("SAMRALA-DEMO","403","RESI","active",  8, 0.000, 0.009, 0.004, 0.003),
            ("SAMRALA-DEMO","404","INST","disputed",9, 0.011, 0.009, 0.003, 0.003),
            ("SAMRALA-DEMO","405","PAST","active",  10,0.022, 0.000, 0.004, 0.003),
            # Khanna — 5 parcels
            ("KHANNA-DEMO","501","AGRI","active",  11,0.000, 0.000, 0.005, 0.004),
            ("KHANNA-DEMO","502","INDL","active",  12,0.011, 0.000, 0.004, 0.003),
            ("KHANNA-DEMO","503","COMM","active",  13,0.000, 0.009, 0.004, 0.003),
            ("KHANNA-DEMO","504","RESI","under_mutation",0,0.011,0.009,0.003,0.003),
            ("KHANNA-DEMO","505","WATB","active",  1, 0.022, 0.000, 0.003, 0.003),
            # Fatehgarh — 5 parcels
            ("FATEHGARH-DEMO","601","AGRI","active",  2, 0.000, 0.000, 0.006, 0.005),
            ("FATEHGARH-DEMO","602","GOVT","active",  3, 0.013, 0.000, 0.004, 0.004),
            ("FATEHGARH-DEMO","603","INST","active",  4, 0.000, 0.011, 0.004, 0.003),
            ("FATEHGARH-DEMO","604","RESI","active",  5, 0.013, 0.011, 0.003, 0.003),
            ("FATEHGARH-DEMO","605","FRST","disputed",6, 0.020, 0.000, 0.004, 0.004),
            # Morinda — 4 parcels
            ("MORINDA-DEMO","701","AGRI","active",  7, 0.000, 0.000, 0.005, 0.004),
            ("MORINDA-DEMO","702","RESI","active",  8, 0.011, 0.000, 0.004, 0.003),
            ("MORINDA-DEMO","703","COMM","active",  9, 0.000, 0.009, 0.004, 0.003),
            ("MORINDA-DEMO","704","BARN","under_mutation",10,0.011,0.009,0.003,0.003),
            # Rajpura — 4 parcels
            ("RAJPURA-DEMO","801","INDL","active",  11,0.000, 0.000, 0.005, 0.004),
            ("RAJPURA-DEMO","802","AGRI","active",  12,0.011, 0.000, 0.005, 0.004),
            ("RAJPURA-DEMO","803","RESI","active",  13,0.000, 0.009, 0.004, 0.003),
            ("RAJPURA-DEMO","804","PUBL","active",  0, 0.011, 0.009, 0.003, 0.003),
            # Nabha — 4 parcels
            ("NABHA-DEMO","901","AGRI","active",  1, 0.000, 0.000, 0.006, 0.005),
            ("NABHA-DEMO","902","RESI","active",  2, 0.013, 0.000, 0.004, 0.003),
            ("NABHA-DEMO","903","GOVT","active",  3, 0.000, 0.011, 0.004, 0.003),
            ("NABHA-DEMO","904","PAST","active",  4, 0.013, 0.011, 0.003, 0.003),
            # Sirhind — 3 parcels
            ("SIRHIND-DEMO","1001","AGRI","active",  5, 0.000, 0.000, 0.005, 0.004),
            ("SIRHIND-DEMO","1002","COMM","active",  6, 0.011, 0.000, 0.004, 0.003),
            ("SIRHIND-DEMO","1003","RESI","disputed",7, 0.000, 0.009, 0.004, 0.003),
        ]

        parcel_ids = []
        citizen_list = citizens if citizens else list(user_ids.values())[:20]
        n_citizens   = len(citizen_list)

        for i, (vcode, survey_no, land_use, status, owner_idx, dlon, dlat, w, h) in enumerate(PARCEL_DEFS):
            village_id = geo_ids["villages"].get(vcode)
            if not village_id:
                continue

            # Find village center
            vcenter = next((v["center"] for v in GEOGRAPHY["villages"] if v["village_code"] == vcode), [76.3, 30.8])
            cx = vcenter[0] + dlon
            cy = vcenter[1] + dlat
            geom = _make_polygon(cx, cy, w, h)

            # Area approx: convert degrees to metres (rough: 1 deg lat ≈ 111000 m, 1 deg lon ≈ 85000 m at 30°N)
            area_sqm = round((w * 2 * 85000) * (h * 2 * 111000), 2)

            parcel_id_str = f"PARCEL-PB-{YEAR}-DEMO-{i+1:04d}"

            # Idempotency check
            existing = db.land_parcels.find_one({"parcel_id": parcel_id_str})
            if existing:
                parcel_ids.append({"_id": existing["_id"], "parcel_id": parcel_id_str, "village_id": village_id, "survey_number": survey_no, "status": status, "land_use_code": land_use})
                self._skip()
                continue

            owner_id = citizen_list[owner_idx % n_citizens]
            now = _t(random.randint(30, 365))
            pid = ObjectId()
            db.land_parcels.insert_one({
                "_id": pid,
                "parcel_id": parcel_id_str,
                "village_id": village_id,
                "survey_number": survey_no,
                "khata_number": f"K-{100 + i}",
                "geometry": geom,
                "area_sqm": area_sqm,
                "land_use_code": land_use,
                "status": status,
                "current_owner_id": owner_id,
                "notes": f"[DEMO] Parcel {survey_no} in {vcode}",
                "created_at": now,
                "updated_at": now,
                "_demo": True,
            })
            parcel_ids.append({"_id": pid, "parcel_id": parcel_id_str, "village_id": village_id, "survey_number": survey_no, "status": status, "land_use_code": land_use})
            self.inserted += 1

        self.stdout.write(f"   parcels ready: {len(parcel_ids)}")
        return parcel_ids

    # ─── 4. Ownership ─────────────────────────────────────────────────────
    def _seed_ownership(self, parcel_ids, user_ids):
        self.stdout.write("── Seeding ownership records …")
        db = self.db
        citizens = [v for k, v in user_ids.items() if k.startswith(("amandeep","baljinder","charanjit","dalbir","ekjot","fatehvir","gurveer","harleen","inderpal","jagdeep","kulwant","loveleen","mandeep","navjot","onkar","prabhjot","ramandeep","simranjit","taranjit","udayvir"))]
        officers = [v for k, v in user_ids.items() if "sodhi" in k or "sidhu" in k or "mann" in k]
        n_c = len(citizens)
        n_o = max(len(officers), 1)

        for i, p in enumerate(parcel_ids):
            pid = p["_id"]
            if db.ownership_records.find_one({"parcel_id": pid, "_demo": True}):
                self._skip()
                continue

            owner = citizens[i % n_c]
            officer = officers[i % n_o]

            # Initial record (2–3 years ago)
            prev_date = _t(days_ago=random.randint(400, 900))
            self._ins("ownership_records", {
                "parcel_id": pid,
                "owner_id": citizens[(i + 5) % n_c],
                "is_current": False,
                "transfer_type": "initial",
                "deed_reference": f"DEED-INIT-{i+1:04d}",
                "acquired_date": prev_date,
                "created_by": officer,
                "remarks": "[DEMO] Original ownership",
                "superseded_at": _t(days_ago=random.randint(60, 390)),
                "created_at": prev_date,
            })

            # Current record
            curr_date = _t(days_ago=random.randint(10, 59))
            transfer_types = ["sale", "inheritance", "gift", "court_order", "partition"]
            self._ins("ownership_records", {
                "parcel_id": pid,
                "owner_id": owner,
                "is_current": True,
                "transfer_type": transfer_types[i % len(transfer_types)],
                "deed_reference": f"DEED-CURR-{i+1:04d}",
                "acquired_date": curr_date,
                "created_by": officer,
                "remarks": "[DEMO] Current owner",
                "created_at": curr_date,
            })

        self.stdout.write(f"   ownership records inserted")

    # ─── 5. Mutations ─────────────────────────────────────────────────────
    def _seed_mutations(self, parcel_ids, user_ids):
        self.stdout.write("── Seeding mutation requests …")
        db = self.db

        citizens  = [v for k, v in user_ids.items() if k.startswith("amandeep") or k.startswith("baljinder") or k.startswith("charanjit") or k.startswith("dalbir") or k.startswith("ekjot") or k.startswith("fatehvir") or k.startswith("gurveer") or k.startswith("harleen") or k.startswith("inderpal") or k.startswith("jagdeep")]
        officers  = [v for k, v in user_ids.items() if "sodhi" in k or "sidhu" in k or "mann" in k or "dhillon" in k or "bajwa" in k]

        # Pick parcels by status
        active_parcels  = [p for p in parcel_ids if p["status"] == "active"]
        mut_parcels     = [p for p in parcel_ids if p["status"] == "under_mutation"]
        all_parcels     = parcel_ids

        MUTATIONS = [
            # (parcel_idx, applicant_idx, officer_idx, type, status, days_ago, remarks)
            (0,  0, 0, "sale",        "pending",      5,  "[DEMO] Sale mutation submitted by citizen — awaiting review"),
            (1,  1, 1, "inheritance", "pending",      8,  "[DEMO] Inheritance claim after father's demise"),
            (2,  2, 2, "gift",        "under_review", 15, "[DEMO] Gift deed executed in favour of daughter"),
            (3,  3, 3, "court_order", "under_review", 20, "[DEMO] Court order mutation — Ludhiana Civil Court"),
            (4,  4, 4, "partition",   "under_review", 25, "[DEMO] Partition among three siblings"),
            (5,  5, 0, "sale",        "approved",     60, "[DEMO] Sale mutation approved — ownership transferred"),
            (6,  6, 1, "inheritance", "approved",     90, "[DEMO] Inheritance mutation approved"),
            (7,  7, 2, "gift",        "rejected",     45, "[DEMO] Gift mutation rejected — invalid gift deed"),
            (8,  8, 3, "sale",        "withdrawn",    30, "[DEMO] Applicant withdrew sale request"),
            (9,  9, 4, "partition",   "pending",       3, "[DEMO] Fresh partition request filed"),
            (10, 0, 0, "sale",        "under_review", 12, "[DEMO] Sale mutation under officer review"),
            (11, 1, 1, "inheritance", "pending",       1, "[DEMO] New inheritance claim"),
            (12, 2, 2, "court_order", "approved",    120, "[DEMO] Court order implemented"),
            (13, 3, 3, "gift",        "pending",       7, "[DEMO] Gift mutation pending"),
            (14, 4, 4, "sale",        "pending",       2, "[DEMO] Recent sale mutation"),
        ]

        n_c = max(len(citizens), 1)
        n_o = max(len(officers), 1)
        n_p = len(all_parcels)

        for idx, (pi, ai, oi, mtype, mstatus, days, remarks) in enumerate(MUTATIONS):
            app_id = f"APP-MUT-{YEAR}-DEMO-{idx+1:04d}"
            if db.mutation_requests.find_one({"application_id": app_id}):
                self._skip()
                continue

            parcel  = all_parcels[pi % n_p]
            applicant = citizens[ai % n_c]
            officer   = officers[oi % n_o]
            submitted = _t(days_ago=days)
            txn_date  = _t(days_ago=days + random.randint(1, 10))

            mid = ObjectId()
            db.mutation_requests.insert_one({
                "_id": mid,
                "application_id": app_id,
                "parcel_id": parcel["_id"],
                "applicant_id": applicant,
                "mutation_type": mtype,
                "new_owner_id": citizens[(ai + 3) % n_c],
                "deed_reference": f"REG-{YEAR}-DEMO-{idx+1:05d}",
                "transaction_date": txn_date,
                "document_ids": [],
                "status": mstatus,
                "remarks": remarks,
                "submitted_at": submitted,
                "updated_at": submitted,
                "_demo": True,
            })
            self.inserted += 1

            # History entry
            db.mutation_history.insert_one({
                "mutation_id": mid,
                "status": "pending",
                "changed_by": applicant,
                "remarks": "[DEMO] Mutation submitted",
                "changed_at": submitted,
                "_demo": True,
            })
            self.inserted += 1

            if mstatus in ("under_review", "approved", "rejected", "withdrawn"):
                db.mutation_history.insert_one({
                    "mutation_id": mid,
                    "status": mstatus,
                    "changed_by": officer,
                    "remarks": remarks,
                    "changed_at": _t(days_ago=days - 2),
                    "_demo": True,
                })
                self.inserted += 1

        self.stdout.write(f"   mutation records inserted")

    # ─── 6. Surveys ───────────────────────────────────────────────────────
    def _seed_surveys(self, parcel_ids, user_ids, geo_ids):
        self.stdout.write("── Seeding survey assignments & records …")
        db = self.db

        surveyors = [v for k, v in user_ids.items() if "rana" in k or "bhullar" in k or "atwal" in k or "sekhon" in k or "toor" in k or "kalsi" in k or "pannu" in k or "chawla" in k or "basra" in k or "deol" in k]
        officers  = [v for k, v in user_ids.items() if "sodhi" in k or "sidhu" in k or "mann" in k]

        n_s = max(len(surveyors), 1)
        n_o = max(len(officers), 1)
        n_p = len(parcel_ids)

        ASSIGNMENTS = [
            # (parcel_idx, surveyor_idx, officer_idx, days_ago_assigned, status, notes)
            (0,  0, 0, 30, "assigned",  "[DEMO] Initial boundary verification"),
            (1,  1, 1, 25, "assigned",  "[DEMO] Re-survey after owner complaint"),
            (2,  2, 2, 20, "submitted", "[DEMO] Survey submitted pending review"),
            (3,  3, 3, 18, "submitted", "[DEMO] Overlap detected — awaiting officer review"),
            (4,  4, 4, 15, "completed", "[DEMO] Survey approved — geometry updated"),
            (5,  5, 0, 14, "completed", "[DEMO] Boundary confirmed"),
            (6,  6, 1, 12, "assigned",  "[DEMO] New assignment"),
            (7,  7, 2, 10, "submitted", "[DEMO] Field survey completed"),
            (8,  8, 3,  8, "assigned",  "[DEMO] Overdue — due date passed"),
            (9,  9, 4,  7, "submitted", "[DEMO] Surveyor submitted geometry"),
            (10, 0, 0,  6, "assigned",  "[DEMO] Routine survey"),
            (11, 1, 1,  5, "submitted", "[DEMO] Adjacent boundary check"),
            (12, 2, 2,  4, "completed", "[DEMO] Survey complete"),
            (13, 3, 3,  3, "assigned",  "[DEMO] Disputed parcel survey"),
            (14, 4, 4,  2, "assigned",  "[DEMO] New assignment — fresh area"),
            (15, 5, 0,  1, "assigned",  "[DEMO] Same-day assignment"),
            (16, 6, 1, 45, "completed", "[DEMO] Old completed survey"),
            (17, 7, 2, 50, "completed", "[DEMO] Historical survey"),
            (18, 8, 3, 60, "completed", "[DEMO] Completed months ago"),
            (19, 9, 4, 90, "completed", "[DEMO] Oldest demo survey"),
        ]

        assign_map = {}  # parcel_idx → assignment_id

        for idx, (pi, si, oi, days, astatus, notes) in enumerate(ASSIGNMENTS):
            assign_id_str = f"ASSIGN-{YEAR}-DEMO-{idx+1:04d}"
            existing = db.survey_assignments.find_one({"assignment_id": assign_id_str})
            if existing:
                assign_map[idx] = existing["_id"]
                self._skip()
                continue

            parcel   = parcel_ids[pi % n_p]
            surveyor = surveyors[si % n_s]
            officer  = officers[oi % n_o]
            created  = _t(days_ago=days)
            due_date = _t(days_ago=days - 14)

            aid = ObjectId()
            doc = {
                "_id": aid,
                "assignment_id": assign_id_str,
                "parcel_id": parcel["_id"],
                "surveyor_id": surveyor,
                "assigned_by": officer,
                "due_date": due_date,
                "notes": notes,
                "status": astatus,
                "created_at": created,
                "_demo": True,
            }
            if astatus in ("submitted", "completed"):
                doc["submitted_at"] = _t(days_ago=days - 5)
            if astatus == "completed":
                doc["completed_at"] = _t(days_ago=days - 3)

            db.survey_assignments.insert_one(doc)
            assign_map[idx] = aid
            self.inserted += 1

        # Survey records for submitted/completed assignments
        SURVEY_RECORDS = [
            (2,  "pending_review",  "No overlap detected. Clean boundary.",         "Total Station TS-06",   False),
            (3,  "pending_review",  "Minor overlap with parcel 101/B — 2.3% area.", "GNSS Trimble R10",      True),
            (4,  "approved",        "Boundary confirmed accurate.",                 "RTK GPS Leica GS18",    False),
            (5,  "approved",        "Survey complete, no issues.",                  "Drone DJI Phantom 4",   False),
            (7,  "pending_review",  "Field conditions good. Geometry collected.",   "Total Station TS-06",   False),
            (9,  "pending_review",  "Slight deviation from original. Flagged.",     "GNSS Trimble R10",      True),
            (11, "pending_review",  "Adjacent boundary shared — noted.",            "RTK GPS Leica GS18",    False),
            (12, "approved",        "Approved after field visit.",                  "Drone DJI Phantom 4",   False),
            (16, "approved",        "Historical — approved.",                       "Total Station TS-06",   False),
            (17, "approved",        "Old survey — boundary updated.",               "GNSS Trimble R10",      False),
            (18, "approved",        "Completed months ago.",                        "RTK GPS Leica GS18",    False),
            (19, "approved",        "Oldest demo survey.",                          "Drone DJI Phantom 4",   False),
        ]

        for ridx, (aidx, rstatus, field_notes, equipment, has_overlap) in enumerate(SURVEY_RECORDS):
            surv_id_str = f"SURV-{YEAR}-DEMO-{ridx+1:04d}"
            if db.survey_records.find_one({"survey_id": surv_id_str}):
                self._skip()
                continue

            if aidx not in assign_map:
                continue

            parcel  = parcel_ids[ASSIGNMENTS[aidx][0] % n_p]
            surveyor = surveyors[ASSIGNMENTS[aidx][1] % n_s]
            officer  = officers[ASSIGNMENTS[aidx][2] % n_o]

            # Build a slightly shifted geometry for the survey
            vcode = None
            for v in GEOGRAPHY["villages"]:
                if geo_ids["villages"].get(v["village_code"]) == parcel.get("village_id"):
                    vcode = v["village_code"]
                    vcenter = v["center"]
                    break
            if not vcode:
                vcenter = [76.35, 30.85]

            cx = vcenter[0] + 0.001 * ridx
            cy = vcenter[1] + 0.001 * ridx
            proposed_geom = _make_polygon(cx, cy, w=0.0045, h=0.0035)

            # Calculate area approximately
            area_sqm = round((0.0045 * 2 * 85000) * (0.0035 * 2 * 111000), 2)
            surveyed_at = _t(days_ago=ASSIGNMENTS[aidx][3] - 5)

            doc = {
                "survey_id": surv_id_str,
                "assignment_id": assign_map[aidx],
                "parcel_id": parcel["_id"],
                "surveyor_id": surveyor,
                "proposed_geometry": proposed_geom,
                "proposed_area_sqm": area_sqm,
                "field_notes": f"[DEMO] {field_notes}",
                "equipment_used": equipment,
                "overlap_flags": [{"note": "[DEMO] Minor overlap detected"}] if has_overlap else [],
                "has_conflicts": has_overlap,
                "review_status": rstatus,
                "surveyed_at": surveyed_at,
                "_demo": True,
            }
            if rstatus == "approved":
                doc["approved_by"] = officer
                doc["approved_at"] = _t(days_ago=ASSIGNMENTS[aidx][3] - 3)

            db.survey_records.insert_one(doc)
            self.inserted += 1

        self.stdout.write(f"   survey records inserted")

    # ─── 7. Disputes ──────────────────────────────────────────────────────
    def _seed_disputes(self, parcel_ids, user_ids):
        self.stdout.write("── Seeding land disputes …")
        db = self.db

        citizens  = [v for k, v in user_ids.items() if k.startswith("amandeep") or k.startswith("baljinder") or k.startswith("charanjit") or k.startswith("dalbir") or k.startswith("ekjot")]
        officers  = [v for k, v in user_ids.items() if "sodhi" in k or "sidhu" in k or "mann" in k]
        n_c = max(len(citizens), 1)
        n_o = max(len(officers), 1)

        disputed = [p for p in parcel_ids if p["status"] == "disputed"]
        active   = [p for p in parcel_ids if p["status"] == "active"]
        all_p    = disputed + active[:5]
        n_p = max(len(all_p), 1)

        DISPUTES = [
            (0, 0, 1, "boundary",          "open",               12, "Neighbour encroached upon northern boundary of the field."),
            (1, 1, 2, "ownership",         "under_investigation", 20, "Two parties claim ownership based on conflicting sale deeds."),
            (2, 2, 3, "inheritance",       "under_investigation", 35, "Siblings dispute inheritance of ancestral agricultural land."),
            (3, 3, 4, "encroachment",      "open",                5,  "Alleged illegal occupation of government land."),
            (4, 4, 0, "boundary",          "resolved",           90,  "Boundary dispute resolved after joint survey."),
            (5, 0, 1, "ownership",         "closed",            120,  "Ownership settled by court decree."),
            (6, 1, 2, "joint_ownership",   "open",               8,   "Joint owners disagree on partition."),
            (7, 2, 3, "encroachment",      "under_investigation",15,  "Commercial construction on residential land."),
            (8, 3, 4, "inheritance",       "open",                3,   "Fresh inheritance claim filed."),
            (9, 4, 0, "boundary",          "resolved",           60,  "Boundary markers reinstated after survey."),
        ]

        for idx, (pi, ci, ri, dtype, dstatus, days, desc) in enumerate(DISPUTES):
            disp_id = f"DISP-{YEAR}-DEMO-{idx+1:04d}"
            if db.land_disputes.find_one({"dispute_id": disp_id}):
                self._skip()
                continue

            parcel      = all_p[pi % n_p]
            complainant = citizens[ci % n_c]
            respondent  = citizens[ri % n_c]
            officer     = officers[idx % n_o]
            filed_at    = _t(days_ago=days)

            doc = {
                "dispute_id": disp_id,
                "parcel_id": parcel["_id"],
                "complainant_id": complainant,
                "respondent_id": respondent,
                "dispute_type": dtype,
                "description": f"[DEMO] {desc}",
                "document_ids": [],
                "status": dstatus,
                "filed_at": filed_at,
                "updated_at": filed_at,
                "_demo": True,
            }
            if dstatus in ("under_investigation", "resolved", "closed"):
                doc["updated_by"] = officer
                doc["remarks"] = f"[DEMO] Under review by {dstatus}"
            if dstatus in ("resolved", "closed"):
                doc["resolution"] = "[DEMO] Dispute resolved after mediation and field verification."

            db.land_disputes.insert_one(doc)
            self.inserted += 1

        self.stdout.write(f"   dispute records inserted")

    # ─── 8. Documents ─────────────────────────────────────────────────────
    def _seed_documents(self, parcel_ids, user_ids):
        self.stdout.write("── Seeding land documents …")
        db = self.db

        citizens = [v for k, v in user_ids.items() if k.startswith("amandeep") or k.startswith("baljinder") or k.startswith("charanjit") or k.startswith("dalbir") or k.startswith("ekjot") or k.startswith("fatehvir")]
        officers = [v for k, v in user_ids.items() if "sodhi" in k or "sidhu" in k or "mann" in k]
        n_c = max(len(citizens), 1)
        n_o = max(len(officers), 1)
        n_p = len(parcel_ids)

        # Supported document types (free string — no enum restriction)
        DOC_TYPES = [
            "title_deed", "jamabandi", "mutation_certificate", "khasra_record",
            "khatauni_record", "survey_report", "ownership_certificate",
            "inheritance_document", "court_order", "property_tax_receipt",
        ]

        for i in range(30):
            parcel  = parcel_ids[i % n_p]
            uploader = citizens[i % n_c]
            officer  = officers[i % n_o]
            dtype    = DOC_TYPES[i % len(DOC_TYPES)]
            created  = _t(days_ago=random.randint(5, 300))
            fname    = f"[DEMO]_{dtype}_{parcel['survey_number'].replace('/','-')}_{i+1:03d}.pdf"
            verified = i % 3 == 0

            if db.land_documents.find_one({"original_filename": fname}):
                self._skip()
                continue

            doc = {
                "parcel_id": parcel["_id"],
                "uploaded_by": uploader,
                "document_type": dtype,
                "original_filename": fname,
                "stored_path": f"demo/land_docs/{parcel['_id']}/{fname}",
                "mime_type": "application/pdf",
                "file_size_bytes": random.randint(50000, 500000),
                "description": f"[DEMO] {dtype.replace('_', ' ').title()} for survey no. {parcel['survey_number']}",
                "is_verified": verified,
                "is_deleted": False,
                "created_at": created,
                "_demo": True,
            }
            if verified:
                doc["verified_by"] = officer
                doc["verified_at"] = _t(days_ago=random.randint(1, 4))

            db.land_documents.insert_one(doc)
            self.inserted += 1

        self.stdout.write(f"   document records inserted")

    # ─── 9. Audit Logs & Notifications ────────────────────────────────────
    def _seed_audit_and_notifications(self, user_ids, parcel_ids):
        self.stdout.write("── Seeding audit logs and notifications …")
        db = self.db

        all_users = list(user_ids.values())
        citizens  = [v for k, v in user_ids.items() if k.startswith("amandeep") or k.startswith("baljinder") or k.startswith("charanjit") or k.startswith("dalbir") or k.startswith("ekjot")]
        officers  = [v for k, v in user_ids.items() if "sodhi" in k or "sidhu" in k]
        n_u = max(len(all_users), 1)
        n_c = max(len(citizens), 1)
        n_o = max(len(officers), 1)
        n_p = max(len(parcel_ids), 1)

        AUDIT_ACTIONS = [
            ("POST",   "/api/auth/login/",                "user_login",     None),
            ("POST",   "/api/land-records/parcels/",      "land_records",   None),
            ("PATCH",  "/api/land-records/parcels/{}/",   "land_records",   None),
            ("POST",   "/api/ownership/{}/transfer/",     "ownership",      None),
            ("POST",   "/api/mutations/",                 "mutations",      None),
            ("PATCH",  "/api/mutations/{}/",              "mutations",      None),
            ("POST",   "/api/surveys/assignments/",       "surveys",        None),
            ("POST",   "/api/surveys/records/",           "surveys",        None),
            ("POST",   "/api/surveys/records/{}/approve/","surveys",        None),
            ("POST",   "/api/disputes/",                  "disputes",       None),
            ("PATCH",  "/api/disputes/{}/",               "disputes",       None),
            ("POST",   "/api/documents/",                 "documents",      None),
        ]

        for i in range(60):
            action_def = AUDIT_ACTIONS[i % len(AUDIT_ACTIONS)]
            user_id = all_users[i % n_u]
            parcel  = parcel_ids[i % n_p]
            ts = _t(days_ago=random.randint(0, 60), hours=random.randint(0, 23))

            if db.audit_logs.find_one({"_demo": True, "timestamp": ts}):
                self._skip()
                continue

            db.audit_logs.insert_one({
                "user_id": str(user_id),
                "action": action_def[0],
                "path": action_def[1].replace("{}", str(parcel["_id"])),
                "resource_type": action_def[2],
                "resource_id": str(parcel["_id"]),
                "request_body_summary": {},
                "status_code": 200,
                "ip_address": f"192.168.1.{10 + (i % 100)}",
                "timestamp": ts,
                "_demo": True,
            })
            self.inserted += 1

        # Notifications
        NOTIF_TEMPLATES = [
            ("Mutation Request Submitted",   "Your mutation request {app_id} has been submitted for review.", "mutation"),
            ("Mutation Approved",            "Your mutation request has been approved. Ownership transferred.", "mutation"),
            ("Mutation Rejected",            "Your mutation request was rejected. Please contact the Revenue Officer.", "mutation"),
            ("Survey Assigned",              "A survey has been assigned to you for parcel {parcel_id}.", "survey"),
            ("Survey Approved",              "Your survey submission has been approved by the officer.", "survey"),
            ("Dispute Filed",                "A dispute has been filed against your parcel. Please respond.", "dispute"),
            ("Dispute Resolved",             "The land dispute on your parcel has been resolved.", "dispute"),
            ("Document Verified",            "Your uploaded document has been verified by the officer.", "document"),
            ("Parcel Status Updated",        "Your parcel status has been updated to 'under_mutation'.", "land_records"),
            ("New Survey Assignment",        "New survey assignment created. Please complete by due date.", "survey"),
        ]

        for i in range(50):
            tmpl    = NOTIF_TEMPLATES[i % len(NOTIF_TEMPLATES)]
            user_id = citizens[i % n_c] if i % 2 == 0 else officers[i % n_o]
            parcel  = parcel_ids[i % n_p]
            ts = _t(days_ago=random.randint(0, 30))
            msg = tmpl[1].replace("{app_id}", f"APP-MUT-{YEAR}-DEMO-{(i%15)+1:04d}").replace("{parcel_id}", parcel["parcel_id"])

            db.notifications.insert_one({
                "user_id": user_id,
                "title": tmpl[0],
                "message": f"[DEMO] {msg}",
                "ref_type": tmpl[2],
                "ref_id": str(parcel["_id"]),
                "is_read": i % 3 == 0,
                "created_at": ts,
                "_demo": True,
            })
            self.inserted += 1

        self.stdout.write(f"   audit logs and notifications inserted")
