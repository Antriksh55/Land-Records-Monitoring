"""
Management command: python manage.py backfill_ulpin

Assigns a ULPIN (Unique Land Parcel Identification Number) to every
land parcel that does not already have one.

ULPIN format for DEMO records:
    PB-{district_code_short}-{village_seq}-{parcel_seq}
    Example: PB-LDH-0001-00001

NOTE: These are FICTIONAL DEMO ULPINs for testing purposes only.
They are NOT officially assigned by the Government of India's DILRMP system.

Real ULPINs follow the 14-digit format defined by DoLR (NIC).
"""

import hashlib
from django.core.management.base import BaseCommand
from core.db.connection import get_db


def _generate_demo_ulpin(parcel: dict, state_code: str, district_code: str,
                          village_seq: int, parcel_seq: int) -> str:
    """
    Generate a fictional DEMO ULPIN.

    Format: {state_abbr}{district_abbr}{village_seq:04d}{parcel_seq:05d}
    Length: 14 characters — mirrors the real ULPIN length.
    Prefix is always 'D' (Demo) to distinguish from genuine government ULPINs.
    """
    s  = (state_code[:2]    .upper().ljust(2, "X"))[:2]
    d  = (district_code[:3] .upper().ljust(3, "X"))[:3]
    return f"D{s}{d}{village_seq:04d}{parcel_seq:05d}"


class Command(BaseCommand):
    help = "Backfill ULPIN field on all land parcels that do not have one."

    def handle(self, *args, **options):
        db = get_db()

        # Build lookup tables
        state_map    = {s["_id"]: s for s in db.states.find({})}
        district_map = {d["_id"]: d for d in db.districts.find({})}
        block_map    = {b["_id"]: b for b in db.blocks.find({})}
        village_map  = {v["_id"]: v for v in db.villages.find({})}

        # Village sequential numbers (stable across runs)
        village_ids  = sorted([str(v) for v in village_map.keys()])
        village_seq  = {vid: idx + 1 for idx, vid in enumerate(village_ids)}

        parcels_without_ulpin = list(
            db.land_parcels.find({"ulpin": {"$exists": False}})
        )
        self.stdout.write(f"Parcels without ULPIN: {len(parcels_without_ulpin)}")

        updated = 0
        skipped = 0

        # Keep per-village counters for the parcel sequence number
        per_village_counter: dict = {}

        # Process in a stable order (village, then parcel_id)
        parcels_sorted = sorted(
            parcels_without_ulpin,
            key=lambda p: (str(p.get("village_id", "")), p.get("parcel_id", ""))
        )

        for parcel in parcels_sorted:
            vid = parcel.get("village_id")
            village = village_map.get(vid)
            if not village:
                skipped += 1
                continue

            # Resolve geography
            block    = block_map.get(village.get("block_id"))
            district = district_map.get(block.get("district_id")) if block else None
            state    = state_map.get(district.get("state_id")) if district else None

            state_code    = (state.get("state_code", "XX")     if state    else "XX")[:5]
            district_code = (district.get("district_code", "XX") if district else "XX")[:5]

            vid_str = str(vid)
            vseq    = village_seq.get(vid_str, 9999)
            per_village_counter[vid_str] = per_village_counter.get(vid_str, 0) + 1
            pseq    = per_village_counter[vid_str]

            ulpin = _generate_demo_ulpin(parcel, state_code, district_code, vseq, pseq)

            # Ensure uniqueness — append a suffix if collision (rare)
            attempt = 0
            base_ulpin = ulpin
            while db.land_parcels.find_one({"ulpin": ulpin, "_id": {"$ne": parcel["_id"]}}):
                attempt += 1
                ulpin = f"{base_ulpin[:-2]}{attempt:02d}"

            db.land_parcels.update_one(
                {"_id": parcel["_id"]},
                {"$set": {"ulpin": ulpin}},
            )
            updated += 1

        self.stdout.write(self.style.SUCCESS(
            f"ULPIN backfill complete — updated: {updated}  skipped: {skipped}"
        ))

        # Print sample
        self.stdout.write("\nSample ULPINs:")
        for p in db.land_parcels.find({"ulpin": {"$exists": True}}).limit(5):
            self.stdout.write(f"  {p.get('parcel_id')} → {p.get('ulpin')}")
