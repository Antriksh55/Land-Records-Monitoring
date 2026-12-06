"""
Management command: python manage.py backfill_jurisdiction

Assigns jurisdiction fields to all demo officer accounts.
Safe to re-run (uses $set, never destructive).
"""
from django.core.management.base import BaseCommand
from core.db.connection import get_db
from bson import ObjectId


class Command(BaseCommand):
    help = "Backfill jurisdiction / designation fields on demo officer profiles."

    def handle(self, *args, **options):
        db = get_db()

        def district_id(name_fragment):
            d = db.districts.find_one({"name": {"$regex": name_fragment, "$options": "i"}})
            return d["_id"] if d else None

        ludhiana  = district_id("Ludhiana")
        patiala   = district_id("Patiala")
        lucknow   = district_id("Lucknow")
        patna     = district_id("Patna")
        bhopal    = district_id("Bhopal")
        gurugram  = district_id("Gurugram")
        delhi     = district_id("South West")
        kangra    = district_id("Kangra")

        ASSIGNMENTS = {
            # District Collectors
            "amarjit.sandhu@bhusetu-demo.in":   {"assigned_districts": [d for d in [ludhiana]  if d], "designation": "District Collector", "department": "Revenue Department", "employee_id": "DC-PB-001"},
            "gurpreet.bains@bhusetu-demo.in":   {"assigned_districts": [d for d in [patiala]   if d], "designation": "District Collector", "department": "Revenue Department", "employee_id": "DC-PB-002"},
            "harjinder.pal@bhusetu-demo.in":    {"assigned_districts": [d for d in [lucknow]   if d], "designation": "District Collector", "department": "Revenue Department", "employee_id": "DC-UP-001"},
            "navneet.cheema@bhusetu-demo.in":   {"assigned_districts": [d for d in [patna]     if d], "designation": "District Collector", "department": "Revenue Department", "employee_id": "DC-BR-001"},
            "paramjit.grewal@bhusetu-demo.in":  {"assigned_districts": [d for d in [bhopal]    if d], "designation": "District Collector", "department": "Revenue Department", "employee_id": "DC-MP-001"},
            # Revenue Officers
            "balwinder.sodhi@bhusetu-demo.in":  {"assigned_districts": [d for d in [ludhiana, patiala] if d], "designation": "Revenue Officer", "department": "Revenue Department", "employee_id": "RO-PB-001"},
            "daljit.sidhu@bhusetu-demo.in":     {"assigned_districts": [d for d in [ludhiana] if d], "designation": "Revenue Officer", "department": "Revenue Department", "employee_id": "RO-PB-002"},
            "harpinder.mann@bhusetu-demo.in":   {"assigned_districts": [d for d in [lucknow]  if d], "designation": "Revenue Officer", "department": "Revenue Department", "employee_id": "RO-UP-001"},
            "jaswant.dhillon@bhusetu-demo.in":  {"assigned_districts": [d for d in [patna]    if d], "designation": "Revenue Officer", "department": "Revenue Department", "employee_id": "RO-BR-001"},
            "kiranjot.bajwa@bhusetu-demo.in":   {"assigned_districts": [d for d in [bhopal]   if d], "designation": "Revenue Officer", "department": "Revenue Department", "employee_id": "RO-MP-001"},
            # Surveyors — assigned to multiple districts
            "lakhwinder.rana@bhusetu-demo.in":  {"assigned_districts": [d for d in [ludhiana, patiala] if d], "designation": "Land Surveyor",    "department": "Survey Department", "employee_id": "SV-PB-001"},
            "manjit.bhullar@bhusetu-demo.in":   {"assigned_districts": [d for d in [ludhiana]          if d], "designation": "Land Surveyor",    "department": "Survey Department", "employee_id": "SV-PB-002"},
            "narinder.atwal@bhusetu-demo.in":   {"assigned_districts": [d for d in [lucknow]           if d], "designation": "Land Surveyor",    "department": "Survey Department", "employee_id": "SV-UP-001"},
            "parminder.sekhon@bhusetu-demo.in": {"assigned_districts": [d for d in [lucknow]           if d], "designation": "Land Surveyor",    "department": "Survey Department", "employee_id": "SV-UP-002"},
            "ranjit.toor@bhusetu-demo.in":      {"assigned_districts": [d for d in [patna]             if d], "designation": "Land Surveyor",    "department": "Survey Department", "employee_id": "SV-BR-001"},
            "sarabjit.kalsi@bhusetu-demo.in":   {"assigned_districts": [d for d in [bhopal]            if d], "designation": "Land Surveyor",    "department": "Survey Department", "employee_id": "SV-MP-001"},
            "tejinder.pannu@bhusetu-demo.in":   {"assigned_districts": [d for d in [gurugram]          if d], "designation": "Land Surveyor",    "department": "Survey Department", "employee_id": "SV-HR-001"},
            "upinder.chawla@bhusetu-demo.in":   {"assigned_districts": [d for d in [delhi]             if d], "designation": "Land Surveyor",    "department": "Survey Department", "employee_id": "SV-DL-001"},
            "varinder.basra@bhusetu-demo.in":   {"assigned_districts": [d for d in [kangra]            if d], "designation": "Land Surveyor",    "department": "Survey Department", "employee_id": "SV-HP-001"},
            "waryam.deol@bhusetu-demo.in":      {"assigned_districts": [d for d in [patiala]           if d], "designation": "Land Surveyor",    "department": "Survey Department", "employee_id": "SV-PB-003"},
        }

        updated = 0
        skipped = 0
        for email, data in ASSIGNMENTS.items():
            user = db.users.find_one({"email": email})
            if not user:
                self.stdout.write(f"  NOT FOUND: {email}")
                skipped += 1
                continue
            db.user_profiles.update_one(
                {"user_id": user["_id"]},
                {"$set": data},
                upsert=True,
            )
            updated += 1

        self.stdout.write(self.style.SUCCESS(
            f"Jurisdiction backfill complete — updated: {updated}  skipped: {skipped}"
        ))
