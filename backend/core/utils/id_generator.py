"""
Human-readable unique ID generators for applications, parcels, disputes, etc.

Format examples:
  PARCEL-MH-2024-000001
  APP-MUT-2024-000042
  DISP-2024-000007
  SURV-2024-000003
"""

import threading
from datetime import datetime

_counters: dict = {}
_lock = threading.Lock()


def _next(prefix: str) -> int:
    with _lock:
        _counters[prefix] = _counters.get(prefix, 0) + 1
        return _counters[prefix]


def generate_parcel_id(state_code: str = "XX") -> str:
    year = datetime.utcnow().year
    n = _next(f"parcel-{year}")
    return f"PARCEL-{state_code.upper()}-{year}-{n:06d}"


def generate_application_id(app_type: str = "GEN") -> str:
    year = datetime.utcnow().year
    n = _next(f"app-{app_type}-{year}")
    return f"APP-{app_type.upper()}-{year}-{n:06d}"


def generate_dispute_id() -> str:
    year = datetime.utcnow().year
    n = _next(f"disp-{year}")
    return f"DISP-{year}-{n:06d}"


def generate_survey_id() -> str:
    year = datetime.utcnow().year
    n = _next(f"surv-{year}")
    return f"SURV-{year}-{n:06d}"


def generate_assignment_id() -> str:
    year = datetime.utcnow().year
    n = _next(f"assign-{year}")
    return f"ASSIGN-{year}-{n:06d}"


# ── BHU-SETU Public Tracking IDs ─────────────────────────────────────────────
# Format: BHU-{TYPE}-{YEAR}-{SEQ:05d}
# Example: BHU-DSP-2026-00001

_TYPE_MAP = {
    "dispute":    "DSP",
    "mutation":   "MUT",
    "transfer":   "TRF",
    "survey":     "SRV",
    "document":   "DOC",
    "correction": "COR",
    "partition":  "PRT",
    "inheritance":"INH",
    "gift":       "GFT",
    "general":    "GEN",
}


def generate_tracking_id(request_type: str = "general") -> str:
    """
    Generate a human-readable public Tracking ID.
    Thread-safe and unique within a process.
    Uses atomic counter — combine with DB unique index for multi-process safety.
    """
    year = datetime.utcnow().year
    code = _TYPE_MAP.get(request_type.lower(), "GEN")
    n = _next(f"track-{code}-{year}")
    return f"BHU-{code}-{year}-{n:05d}"
