"""
Management command: python manage.py check_overdue_cases

Runs the BHU-SETU deadline-based escalation engine.
Processes mutations, disputes, and survey assignments.

Usage:
    python manage.py check_overdue_cases
    python manage.py check_overdue_cases --dry-run
    python manage.py check_overdue_cases --type mutation
    python manage.py check_overdue_cases --type dispute --dry-run
"""

import logging
import os
import time
from datetime import datetime, timezone

from django.core.management.base import BaseCommand, CommandError

from core.services.escalation_service import check_overdue_applications

# Configure dedicated escalation log file
LOG_DIR = os.path.join(os.path.dirname(os.path.dirname(os.path.dirname(
    os.path.dirname(os.path.abspath(__file__))))), "logs")
os.makedirs(LOG_DIR, exist_ok=True)

logger = logging.getLogger("escalation_engine")
if not logger.handlers:
    fh = logging.FileHandler(os.path.join(LOG_DIR, "escalation_engine.log"))
    fh.setFormatter(logging.Formatter(
        "%(asctime)s [%(levelname)s] %(message)s", datefmt="%Y-%m-%d %H:%M:%S"
    ))
    logger.addHandler(fh)
    logger.setLevel(logging.INFO)


class Command(BaseCommand):
    help = "BHU-SETU escalation engine: checks deadlines, sends reminders, escalates overdue cases."

    def add_arguments(self, parser):
        parser.add_argument(
            "--dry-run", action="store_true",
            help="Report what would happen without modifying MongoDB or sending notifications."
        )
        parser.add_argument(
            "--type", choices=["mutation", "dispute", "survey"], default=None,
            help="Process only this application type."
        )

    def handle(self, *args, **options):
        dry_run  = options["dry_run"]
        app_type = options.get("type")
        start_ts = time.time()
        run_start = datetime.now(timezone.utc)

        self.stdout.write(
            f"\n{'='*60}\n BHU-SETU Escalation Engine\n"
            f" Started : {run_start.strftime('%Y-%m-%d %H:%M:%S UTC')}\n"
            f" Dry run : {dry_run}\n"
            f" Type    : {app_type or 'all'}\n{'='*60}"
        )
        logger.info("=== Escalation engine started | dry_run=%s type=%s ===", dry_run, app_type or "all")

        # Record scheduler run start
        try:
            from core.db.connection import get_db
            db = get_db()
            run_doc_id = db.scheduler_runs.insert_one({
                "command":    "check_overdue_cases",
                "started_at": run_start,
                "status":     "running",
                "dry_run":    dry_run,
                "app_type":   app_type or "all",
            }).inserted_id
        except Exception as exc:
            self.stderr.write(self.style.ERROR(f"MongoDB connection failed: {exc}"))
            logger.critical("MongoDB connection failed: %s", exc)
            raise CommandError(f"Cannot connect to MongoDB: {exc}")

        try:
            results = check_overdue_applications(dry_run=dry_run, app_type=app_type)
        except Exception as exc:
            logger.error("Fatal error in escalation engine: %s", exc)
            db.scheduler_runs.update_one(
                {"_id": run_doc_id},
                {"$set": {"status": "failed", "error": str(exc),
                           "completed_at": datetime.now(timezone.utc)}}
            )
            raise CommandError(f"Escalation engine error: {exc}")

        elapsed = round(time.time() - start_ts, 2)
        totals  = results.get("totals", {})

        # Pretty output
        self.stdout.write("\n-- Results -----------------------------------------")
        for app_t in ["mutations", "disputes", "surveys"]:
            s = results.get(app_t, {})
            if s:
                self.stdout.write(
                    f"  {app_t.upper():<12} "
                    f"scanned={s.get('scanned',0):>3}  "
                    f"reminders={s.get('reminders',0):>3}  "
                    f"overdue={s.get('overdue',0):>3}  "
                    f"escalated={s.get('escalated',0):>3}  "
                    f"errors={s.get('errors',0):>3}"
                )

        self.stdout.write("-- Totals ------------------------------------------")
        self.stdout.write(f"  Applications scanned : {totals.get('scanned', 0)}")
        self.stdout.write(f"  Reminders sent       : {totals.get('reminders', 0)}")
        self.stdout.write(f"  Marked overdue       : {totals.get('overdue', 0)}")
        self.stdout.write(f"  Cases escalated      : {totals.get('escalated', 0)}")
        self.stdout.write(f"  Skipped (idempotent) : {totals.get('skipped', 0)}")
        self.stdout.write(f"  Errors               : {totals.get('errors', 0)}")
        self.stdout.write(f"  Elapsed              : {elapsed}s")
        if dry_run:
            self.stdout.write(self.style.WARNING("  [DRY RUN — no changes made]"))
        self.stdout.write("=" * 60 + "\n")

        logger.info(
            "Engine complete | scanned=%d reminders=%d overdue=%d escalated=%d errors=%d elapsed=%.2fs",
            totals.get("scanned", 0), totals.get("reminders", 0),
            totals.get("overdue", 0), totals.get("escalated", 0),
            totals.get("errors", 0), elapsed
        )

        # Update scheduler_runs record
        db.scheduler_runs.update_one(
            {"_id": run_doc_id},
            {"$set": {
                "status":        "completed",
                "completed_at":  datetime.now(timezone.utc),
                "elapsed_sec":   elapsed,
                "results":       results.get("totals", {}),
                "dry_run":       dry_run,
            }}
        )
