"""
Management command: python manage.py seed_multistate

Adds 6 states × 10 villages each = 60 villages, plus 2 parcels per village
= 120 parcels with ULPINs, tracking IDs on disputes and mutations.

States:
  1. Uttar Pradesh  (UP)
  2. Bihar          (BR)
  3. Madhya Pradesh (MP)
  4. Haryana        (HR)
  5. Delhi          (DL)
  6. Himachal Pradesh (HP)

Preserves all existing Punjab data.
All new records tagged _demo: True.
"""

import random
import uuid
from datetime import datetime, timezone, timedelta
from django.core.management.base import BaseCommand
from bson import ObjectId
from core.db.connection import get_db
from core.utils.id_generator import generate_tracking_id

SEED_TAG = True
YEAR = 2026


def _t(days_ago=0):
    return datetime.now(timezone.utc) - timedelta(days=days_ago)


def _poly(cx, cy, w=0.004, h=0.003):
    return {
        "type": "Polygon",
        "coordinates": [[
            [cx - w, cy - h], [cx + w, cy - h],
            [cx + w, cy + h], [cx - w, cy + h],
            [cx - w, cy - h],
        ]],
    }


# ── Geography Data ─────────────────────────────────────────────────────────────
# Coordinates are approximate centres for real villages/towns in each state.

STATES_DATA = [
    {
        "state_code": "UP-DEMO",
        "name": "Uttar Pradesh (Demo)",
        "abbr": "UP",
        "districts": [
            {
                "district_code": "UP-LKO-DEMO",
                "name": "Lucknow (Demo)",
                "blocks": [
                    {
                        "block_code": "UP-LKO-MAL-DEMO",
                        "name": "Malihabad (Demo)",
                        "villages": [
                            {"code": "UP-V001", "name": "Malihabad (Demo)",     "center": [80.705, 26.925], "pin": "227111"},
                            {"code": "UP-V002", "name": "Kakori (Demo)",        "center": [80.783, 26.901], "pin": "226101"},
                            {"code": "UP-V003", "name": "Mohanlalganj (Demo)",  "center": [80.941, 26.760], "pin": "226301"},
                            {"code": "UP-V004", "name": "Chinhat (Demo)",       "center": [81.040, 26.882], "pin": "226028"},
                            {"code": "UP-V005", "name": "Gomti Nagar (Demo)",   "center": [81.012, 26.866], "pin": "226010"},
                        ],
                    },
                    {
                        "block_code": "UP-LKO-BGO-DEMO",
                        "name": "Bakshi Ka Talab (Demo)",
                        "villages": [
                            {"code": "UP-V006", "name": "Bakshi Ka Talab (Demo)", "center": [80.882, 26.978], "pin": "226201"},
                            {"code": "UP-V007", "name": "Itaunja (Demo)",         "center": [80.823, 27.049], "pin": "226201"},
                            {"code": "UP-V008", "name": "Sarojini Nagar (Demo)",  "center": [80.892, 26.822], "pin": "226008"},
                            {"code": "UP-V009", "name": "Gosainganj (Demo)",      "center": [81.189, 26.761], "pin": "226501"},
                            {"code": "UP-V010", "name": "Malhour (Demo)",         "center": [81.070, 26.851], "pin": "226101"},
                        ],
                    },
                ],
            },
        ],
    },
    {
        "state_code": "BR-DEMO",
        "name": "Bihar (Demo)",
        "abbr": "BR",
        "districts": [
            {
                "district_code": "BR-PAT-DEMO",
                "name": "Patna (Demo)",
                "blocks": [
                    {
                        "block_code": "BR-PAT-DAN-DEMO",
                        "name": "Danapur (Demo)",
                        "villages": [
                            {"code": "BR-V001", "name": "Danapur (Demo)",     "center": [85.044, 25.621], "pin": "801503"},
                            {"code": "BR-V002", "name": "Phulwari Sharif (Demo)", "center": [85.091, 25.556], "pin": "801505"},
                            {"code": "BR-V003", "name": "Maner (Demo)",       "center": [84.882, 25.646], "pin": "804506"},
                            {"code": "BR-V004", "name": "Naubatpur (Demo)",   "center": [84.999, 25.498], "pin": "801110"},
                            {"code": "BR-V005", "name": "Bikram (Demo)",      "center": [84.888, 25.414], "pin": "804101"},
                        ],
                    },
                    {
                        "block_code": "BR-PAT-FUL-DEMO",
                        "name": "Fatuha (Demo)",
                        "villages": [
                            {"code": "BR-V006", "name": "Fatuha (Demo)",      "center": [85.312, 25.511], "pin": "803201"},
                            {"code": "BR-V007", "name": "Barh (Demo)",        "center": [85.726, 25.479], "pin": "803213"},
                            {"code": "BR-V008", "name": "Mokama (Demo)",      "center": [85.919, 25.400], "pin": "803301"},
                            {"code": "BR-V009", "name": "Khusrupur (Demo)",   "center": [85.530, 25.515], "pin": "803201"},
                            {"code": "BR-V010", "name": "Athmalgola (Demo)",  "center": [85.396, 25.494], "pin": "803201"},
                        ],
                    },
                ],
            },
        ],
    },
    {
        "state_code": "MP-DEMO",
        "name": "Madhya Pradesh (Demo)",
        "abbr": "MP",
        "districts": [
            {
                "district_code": "MP-BPL-DEMO",
                "name": "Bhopal (Demo)",
                "blocks": [
                    {
                        "block_code": "MP-BPL-BER-DEMO",
                        "name": "Berasia (Demo)",
                        "villages": [
                            {"code": "MP-V001", "name": "Berasia (Demo)",       "center": [77.432, 23.633], "pin": "462038"},
                            {"code": "MP-V002", "name": "Phanda (Demo)",        "center": [77.291, 23.344], "pin": "462030"},
                            {"code": "MP-V003", "name": "Huzur (Demo)",         "center": [77.449, 23.218], "pin": "462001"},
                            {"code": "MP-V004", "name": "Kolua Khedi (Demo)",   "center": [77.520, 23.291], "pin": "462010"},
                            {"code": "MP-V005", "name": "Ratibad (Demo)",       "center": [77.357, 23.055], "pin": "462044"},
                        ],
                    },
                    {
                        "block_code": "MP-BPL-GSB-DEMO",
                        "name": "Goharganj (Demo)",
                        "villages": [
                            {"code": "MP-V006", "name": "Goharganj (Demo)",     "center": [77.736, 23.023], "pin": "464111"},
                            {"code": "MP-V007", "name": "Bhaironpur (Demo)",    "center": [77.611, 23.126], "pin": "464111"},
                            {"code": "MP-V008", "name": "Obedullaganj (Demo)",  "center": [77.609, 22.961], "pin": "464993"},
                            {"code": "MP-V009", "name": "Semra (Demo)",         "center": [77.551, 23.188], "pin": "464651"},
                            {"code": "MP-V010", "name": "Mandideep (Demo)",     "center": [77.567, 23.097], "pin": "462046"},
                        ],
                    },
                ],
            },
        ],
    },
    {
        "state_code": "HR-DEMO",
        "name": "Haryana (Demo)",
        "abbr": "HR",
        "districts": [
            {
                "district_code": "HR-GGN-DEMO",
                "name": "Gurugram (Demo)",
                "blocks": [
                    {
                        "block_code": "HR-GGN-SHO-DEMO",
                        "name": "Sohna (Demo)",
                        "villages": [
                            {"code": "HR-V001", "name": "Sohna (Demo)",         "center": [77.070, 28.244], "pin": "122103"},
                            {"code": "HR-V002", "name": "Nuh (Demo)",           "center": [77.001, 28.097], "pin": "122107"},
                            {"code": "HR-V003", "name": "Tauru (Demo)",         "center": [76.978, 28.221], "pin": "122105"},
                            {"code": "HR-V004", "name": "Ferozepur Jhirka (Demo)", "center": [76.943, 27.991], "pin": "122104"},
                            {"code": "HR-V005", "name": "Punhana (Demo)",       "center": [76.992, 28.148], "pin": "122508"},
                        ],
                    },
                    {
                        "block_code": "HR-GGN-PAT-DEMO",
                        "name": "Pataudi (Demo)",
                        "villages": [
                            {"code": "HR-V006", "name": "Pataudi (Demo)",       "center": [76.756, 28.323], "pin": "122503"},
                            {"code": "HR-V007", "name": "Farrukhnagar (Demo)",  "center": [76.843, 28.456], "pin": "122506"},
                            {"code": "HR-V008", "name": "Dhankot (Demo)",       "center": [76.871, 28.388], "pin": "122413"},
                            {"code": "HR-V009", "name": "Bilaspur (Demo)",      "center": [76.890, 28.298], "pin": "122413"},
                            {"code": "HR-V010", "name": "Hailymandi (Demo)",    "center": [76.831, 28.210], "pin": "122503"},
                        ],
                    },
                ],
            },
        ],
    },
    {
        "state_code": "DL-DEMO",
        "name": "Delhi (Demo)",
        "abbr": "DL",
        "districts": [
            {
                "district_code": "DL-SWD-DEMO",
                "name": "South West Delhi (Demo)",
                "blocks": [
                    {
                        "block_code": "DL-SWD-DWK-DEMO",
                        "name": "Dwarka (Demo)",
                        "villages": [
                            {"code": "DL-V001", "name": "Dwarka Sector 7 (Demo)",  "center": [77.072, 28.586], "pin": "110045"},
                            {"code": "DL-V002", "name": "Palam Vihar (Demo)",      "center": [77.059, 28.566], "pin": "110045"},
                            {"code": "DL-V003", "name": "Bindapur (Demo)",         "center": [77.051, 28.633], "pin": "110059"},
                            {"code": "DL-V004", "name": "Kapashera (Demo)",        "center": [77.056, 28.520], "pin": "110037"},
                            {"code": "DL-V005", "name": "Mahipalpur (Demo)",       "center": [77.118, 28.544], "pin": "110037"},
                        ],
                    },
                    {
                        "block_code": "DL-SWD-NDR-DEMO",
                        "name": "Najafgarh (Demo)",
                        "villages": [
                            {"code": "DL-V006", "name": "Najafgarh (Demo)",        "center": [76.978, 28.609], "pin": "110043"},
                            {"code": "DL-V007", "name": "Dhansa (Demo)",           "center": [76.961, 28.566], "pin": "110043"},
                            {"code": "DL-V008", "name": "Goela Khurd (Demo)",      "center": [77.012, 28.577], "pin": "110043"},
                            {"code": "DL-V009", "name": "Jharoda Kalan (Demo)",    "center": [76.988, 28.643], "pin": "110043"},
                            {"code": "DL-V010", "name": "Hasanpur Jatav (Demo)",   "center": [76.930, 28.638], "pin": "110043"},
                        ],
                    },
                ],
            },
        ],
    },
    {
        "state_code": "HP-DEMO",
        "name": "Himachal Pradesh (Demo)",
        "abbr": "HP",
        "districts": [
            {
                "district_code": "HP-KAP-DEMO",
                "name": "Kangra (Demo)",
                "blocks": [
                    {
                        "block_code": "HP-KAP-PAL-DEMO",
                        "name": "Palampur (Demo)",
                        "villages": [
                            {"code": "HP-V001", "name": "Palampur (Demo)",      "center": [76.537, 32.110], "pin": "176061"},
                            {"code": "HP-V002", "name": "Baijnath (Demo)",      "center": [76.650, 32.054], "pin": "176125"},
                            {"code": "HP-V003", "name": "Bir (Demo)",           "center": [76.714, 32.038], "pin": "176077"},
                            {"code": "HP-V004", "name": "Billing (Demo)",       "center": [76.721, 32.054], "pin": "176077"},
                            {"code": "HP-V005", "name": "Lohna (Demo)",         "center": [76.564, 32.097], "pin": "176061"},
                        ],
                    },
                    {
                        "block_code": "HP-KAP-DHA-DEMO",
                        "name": "Dharamshala (Demo)",
                        "villages": [
                            {"code": "HP-V006", "name": "McLeod Ganj (Demo)",   "center": [76.323, 32.244], "pin": "176219"},
                            {"code": "HP-V007", "name": "Sidhpur (Demo)",       "center": [76.276, 32.198], "pin": "176057"},
                            {"code": "HP-V008", "name": "Ramnagar (Demo)",      "center": [76.291, 32.161], "pin": "176053"},
                            {"code": "HP-V009", "name": "Shahpur (Demo)",       "center": [76.550, 32.230], "pin": "176206"},
                            {"code": "HP-V010", "name": "Nurpur (Demo)",        "center": [75.894, 32.296], "pin": "176202"},
                        ],
                    },
                ],
            },
        ],
    },
]

LAND_USE_CODES = ["AGRI", "RESI", "COMM", "INDL", "GOVT", "PUBL", "INST", "FRST", "BARN", "WATB", "PAST"]
PARCEL_STATUSES = ["active", "active", "active", "disputed", "under_mutation"]


class Command(BaseCommand):
    help = "Seed 6 multi-state geography with 60 villages and 120 parcels."

    def add_arguments(self, parser):
        parser.add_argument("--clean", action="store_true", help="Remove multi-state demo data.")
        parser.add_argument("--verify", action="store_true", help="Print counts only.")

    def handle(self, *args, **options):
        db = get_db()

        if options["clean"]:
            self._clean(db)
            return
        if options["verify"]:
            self._verify(db)
            return

        self.ins = 0; self.skp = 0

        # Get one demo citizen and officer to link parcels
        citizens = list(db.users.find({"role": "citizen", "_demo": True}))
        officers  = list(db.users.find({"role": "revenue_officer", "_demo": True}))
        if not citizens:
            self.stdout.write(self.style.ERROR("Run seed_demo_data first."))
            return

        for state_data in STATES_DATA:
            state_id = self._seed_state(db, state_data)
            for district_data in state_data["districts"]:
                district_id = self._seed_district(db, district_data, state_id)
                for block_data in district_data["blocks"]:
                    block_id = self._seed_block(db, block_data, district_id)
                    for vdata in block_data["villages"]:
                        village_id = self._seed_village(db, vdata, block_id)
                        self._seed_parcels(db, vdata, village_id, state_data["abbr"], citizens, officers)

        # Backfill tracking IDs on disputes and mutations that lack them
        self._backfill_tracking_ids(db)

        # Update ULPINs for new parcels
        self._backfill_ulpins(db)

        self.stdout.write(self.style.SUCCESS(
            f"Multi-state seed complete — inserted: {self.ins}  skipped: {self.skp}"
        ))
        self._verify(db)

    def _seed_state(self, db, s):
        ex = db.states.find_one({"state_code": s["state_code"]})
        if ex:
            self.skp += 1
            return ex["_id"]
        oid = ObjectId()
        db.states.insert_one({"_id": oid, "state_code": s["state_code"], "name": s["name"],
                               "created_at": _t(400), "_demo": True})
        self.ins += 1
        return oid

    def _seed_district(self, db, d, state_id):
        ex = db.districts.find_one({"district_code": d["district_code"]})
        if ex:
            self.skp += 1
            return ex["_id"]
        oid = ObjectId()
        db.districts.insert_one({"_id": oid, "district_code": d["district_code"], "name": d["name"],
                                  "state_id": state_id, "created_at": _t(390), "_demo": True})
        self.ins += 1
        return oid

    def _seed_block(self, db, b, district_id):
        ex = db.blocks.find_one({"block_code": b["block_code"]})
        if ex:
            self.skp += 1
            return ex["_id"]
        oid = ObjectId()
        db.blocks.insert_one({"_id": oid, "block_code": b["block_code"], "name": b["name"],
                               "district_id": district_id, "created_at": _t(380), "_demo": True})
        self.ins += 1
        return oid

    def _seed_village(self, db, v, block_id):
        ex = db.villages.find_one({"village_code": v["code"]})
        if ex:
            self.skp += 1
            return ex["_id"]
        cx, cy = v["center"]
        oid = ObjectId()
        db.villages.insert_one({
            "_id": oid, "village_code": v["code"], "name": v["name"],
            "block_id": block_id,
            "pin_code": v.get("pin", ""),
            "geometry": _poly(cx, cy, w=0.025, h=0.020),
            "created_at": _t(370), "_demo": True,
        })
        self.ins += 1
        return oid

    def _seed_parcels(self, db, vdata, village_id, state_abbr, citizens, officers):
        cx, cy = vdata["center"]
        for i in range(2):
            parcel_id_str = f"PARCEL-{state_abbr}-{YEAR}-DEMO-{vdata['code']}-{i+1:02d}"
            if db.land_parcels.find_one({"parcel_id": parcel_id_str}):
                self.skp += 1
                continue
            owner = citizens[(hash(vdata["code"]) + i) % len(citizens)]
            luc = LAND_USE_CODES[(hash(vdata["code"]) + i * 3) % len(LAND_USE_CODES)]
            status = PARCEL_STATUSES[(hash(vdata["code"]) + i) % len(PARCEL_STATUSES)]
            dlon = (i * 0.009)
            geom = _poly(cx + dlon, cy, w=0.004, h=0.003)
            area = round((0.008 * 85000) * (0.006 * 111000), 2)
            pid = ObjectId()
            db.land_parcels.insert_one({
                "_id": pid,
                "parcel_id": parcel_id_str,
                "village_id": village_id,
                "survey_number": f"{(hash(vdata['code']) % 900) + 100 + i}/A",
                "khata_number": f"K-{(hash(vdata['code']) % 900) + 100 + i}",
                "geometry": geom, "area_sqm": area,
                "land_use_code": luc, "status": status,
                "current_owner_id": owner["_id"],
                "notes": f"[DEMO] {vdata['name']} parcel {i+1}",
                "created_at": _t(random.randint(30, 365)),
                "updated_at": _t(random.randint(1, 29)),
                "_demo": True,
            })
            # Initial ownership
            if not db.ownership_records.find_one({"parcel_id": pid}):
                officer = officers[i % len(officers)] if officers else owner
                db.ownership_records.insert_one({
                    "parcel_id": pid,
                    "owner_id": owner["_id"],
                    "is_current": True,
                    "transfer_type": "initial",
                    "deed_reference": f"DEED-{state_abbr}-{vdata['code']}-{i+1:02d}",
                    "acquired_date": _t(random.randint(60, 400)),
                    "created_by": officer["_id"],
                    "remarks": "[DEMO] Initial ownership",
                    "created_at": _t(random.randint(60, 400)),
                    "_demo": True,
                })
                self.ins += 1
            self.ins += 1

    def _backfill_tracking_ids(self, db):
        """Add tracking_id to disputes and mutations that don't have one."""
        n = 0
        for doc in db.land_disputes.find({"tracking_id": {"$exists": False}}):
            tid = generate_tracking_id("dispute")
            db.land_disputes.update_one({"_id": doc["_id"]}, {"$set": {"tracking_id": tid}})
            n += 1
        for doc in db.mutation_requests.find({"tracking_id": {"$exists": False}}):
            mtype = doc.get("mutation_type", "mutation")
            type_map = {"sale": "transfer", "inheritance": "inheritance", "gift": "gift",
                        "partition": "partition", "court_order": "mutation"}
            rtype = type_map.get(mtype, "mutation")
            tid = generate_tracking_id(rtype)
            db.mutation_requests.update_one({"_id": doc["_id"]}, {"$set": {"tracking_id": tid}})
            n += 1
        self.stdout.write(f"  Backfilled tracking_id on {n} existing records")

    def _backfill_ulpins(self, db):
        """Generate ULPINs for parcels that don't have one yet."""
        from core.management.commands.backfill_ulpin import Command as UlpinCmd
        UlpinCmd().handle()

    def _verify(self, db):
        self.stdout.write("\n── Multi-state counts ────────────────────────────────")
        self.stdout.write(f"  States      : {db.states.count_documents({})}")
        self.stdout.write(f"  Districts   : {db.districts.count_documents({})}")
        self.stdout.write(f"  Blocks      : {db.blocks.count_documents({})}")
        self.stdout.write(f"  Villages    : {db.villages.count_documents({})}")
        self.stdout.write(f"  Parcels     : {db.land_parcels.count_documents({})}")
        self.stdout.write(f"  Disputes with tracking_id : {db.land_disputes.count_documents({'tracking_id': {'$exists': True}})}")
        self.stdout.write(f"  Mutations with tracking_id: {db.mutation_requests.count_documents({'tracking_id': {'$exists': True}})}")
        self.stdout.write("\n── Villages per state ────────────────────────────────")
        pipeline = [{"$lookup": {"from": "blocks", "localField": "block_id", "foreignField": "_id", "as": "block"}},
                    {"$unwind": "$block"},
                    {"$lookup": {"from": "districts", "localField": "block.district_id", "foreignField": "_id", "as": "district"}},
                    {"$unwind": "$district"},
                    {"$lookup": {"from": "states", "localField": "district.state_id", "foreignField": "_id", "as": "state"}},
                    {"$unwind": "$state"},
                    {"$group": {"_id": "$state.name", "count": {"$sum": 1}}},
                    {"$sort": {"count": -1}}]
        for r in db.villages.aggregate(pipeline):
            self.stdout.write(f"  {r['_id']:<40} {r['count']:>3}")

    def _clean(self, db):
        # Only removes multi-state records (not Punjab/existing)
        NEW_STATE_CODES = [s["state_code"] for s in STATES_DATA]
        new_states = list(db.states.find({"state_code": {"$in": NEW_STATE_CODES}}))
        state_ids = [s["_id"] for s in new_states]
        self.stdout.write(f"Removing {len(state_ids)} new states and their data…")
        # Find all districts → blocks → villages → parcels in new states
        dist_ids = [d["_id"] for d in db.districts.find({"state_id": {"$in": state_ids}})]
        block_ids = [b["_id"] for b in db.blocks.find({"district_id": {"$in": dist_ids}})]
        village_ids = [v["_id"] for v in db.villages.find({"block_id": {"$in": block_ids}})]
        parcel_ids = [p["_id"] for p in db.land_parcels.find({"village_id": {"$in": village_ids}})]
        db.ownership_records.delete_many({"parcel_id": {"$in": parcel_ids}})
        db.land_parcels.delete_many({"_id": {"$in": parcel_ids}})
        db.villages.delete_many({"_id": {"$in": village_ids}})
        db.blocks.delete_many({"_id": {"$in": block_ids}})
        db.districts.delete_many({"_id": {"$in": dist_ids}})
        db.states.delete_many({"_id": {"$in": state_ids}})
        self.stdout.write(self.style.SUCCESS("Multi-state demo data removed."))
