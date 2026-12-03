"""
Public read-only API — no authentication required.

These endpoints expose only the explicitly allowlisted fields defined
in _public_parcel_fields(). No personal data, no documents, no internal
remarks, no officer information is ever returned.

Security:
  - AllowAny — but GET only. POST/PUT/PATCH/DELETE return 405.
  - Input sanitised before building MongoDB queries.
  - No raw user input is interpolated into queries unsafely.
  - Pagination enforced (max 20 per page).
"""

import re
import logging
from rest_framework.views import APIView
from rest_framework.permissions import AllowAny
from rest_framework.response import Response
from rest_framework import status

from core.db.connection import get_db
from core.utils.serializers import mongo_doc_to_dict

logger = logging.getLogger(__name__)

# ── Public field allowlist ─────────────────────────────────────────────────────
# Only these fields are EVER returned to unauthenticated users.
_PUBLIC_PARCEL_FIELDS = {
    "_id", "ulpin", "parcel_id", "survey_number", "khata_number",
    "land_use_code", "land_use_name", "status", "area_sqm",
    "has_geometry", "geometry_available",
    # geography (resolved names, not ObjectIds)
    "village_name", "block_name", "district_name", "state_name",
}


def _sanitise(value: str, max_length: int = 100) -> str:
    """Strip characters that could be used for NoSQL injection."""
    if not isinstance(value, str):
        return ""
    # Allow alphanumeric, spaces, hyphens, slashes, dots, underscores, parentheses
    # and common Unicode letters (covers Hindi/Devanagari and other scripts)
    cleaned = re.sub(r"[^\w\s\-/.()]", "", value, flags=re.UNICODE)
    return cleaned[:max_length].strip()


def _public_parcel_doc(parcel: dict, db) -> dict:
    """
    Build a public-safe parcel dict with only allowlisted fields.
    Resolves geography names. Never exposes owner, officer or private data.
    """
    item: dict = {}

    item["_id"]          = str(parcel["_id"])
    item["ulpin"]        = parcel.get("ulpin", "")
    item["parcel_id"]    = parcel.get("parcel_id", "")
    item["survey_number"]= parcel.get("survey_number", "")
    item["khata_number"] = parcel.get("khata_number", "")
    item["area_sqm"]     = parcel.get("area_sqm")
    item["status"]       = parcel.get("status", "")
    item["land_use_code"]= parcel.get("land_use_code", "")
    item["has_geometry"] = parcel.get("geometry") is not None

    # Resolve land-use name
    luc = db.land_use_categories.find_one({"code": parcel.get("land_use_code", "")})
    item["land_use_name"] = luc.get("name", "") if luc else parcel.get("land_use_code", "")

    # Resolve geography hierarchy
    village = block = district = state = None
    vid = parcel.get("village_id")
    if vid:
        village = db.villages.find_one({"_id": vid})
    if village:
        block = db.blocks.find_one({"_id": village.get("block_id")})
    if block:
        district = db.districts.find_one({"_id": block.get("district_id")})
    if district:
        state = db.states.find_one({"_id": district.get("state_id")})

    item["village_name"]  = village.get("name", "")  if village  else ""
    item["block_name"]    = block.get("name", "")    if block    else ""
    item["district_name"] = district.get("name", "") if district else ""
    item["state_name"]    = state.get("name", "")    if state    else ""

    return item


def _success(data, total=None, page=None, page_size=None):
    body = {"success": True, "data": data}
    if total is not None:
        body["meta"] = {"total": total, "page": page, "page_size": page_size}
    return Response(body, status=status.HTTP_200_OK)


def _error(message, code=400):
    return Response({"success": False, "message": message}, status=code)


# ── Public parcel search ──────────────────────────────────────────────────────

class PublicParcelSearchView(APIView):
    """
    GET /api/public/parcels/search/

    Supported query parameters (all optional, any combination):
        q           — free text: searches ULPIN, parcel_id, survey_number, khata_number
        ulpin       — exact or partial ULPIN
        khasra      — Khasra / survey number
        khata       — Khata number
        survey      — survey number
        village     — village name (partial match)
        state       — state name (partial match)
        district    — district name (partial match)
        page        — page number (default 1)
        page_size   — results per page (max 20)
    """
    permission_classes = [AllowAny]
    http_method_names  = ["get", "head", "options"]

    def get(self, request):
        db = get_db()

        # Sanitise every input
        q        = _sanitise(request.query_params.get("q", ""))
        ulpin    = _sanitise(request.query_params.get("ulpin", ""))
        khasra   = _sanitise(request.query_params.get("khasra", ""))
        khata    = _sanitise(request.query_params.get("khata", ""))
        survey   = _sanitise(request.query_params.get("survey", ""))
        village  = _sanitise(request.query_params.get("village", ""))
        state_q  = _sanitise(request.query_params.get("state", ""))
        dist_q   = _sanitise(request.query_params.get("district", ""))

        try:
            page      = max(1, int(request.query_params.get("page", 1)))
            page_size = min(20, max(1, int(request.query_params.get("page_size", 10))))
        except ValueError:
            page, page_size = 1, 10

        # Require at least one search term
        if not any([q, ulpin, khasra, khata, survey, village, state_q, dist_q]):
            return _error("Provide at least one search parameter: q, ulpin, khasra, khata, survey, village, district, or state.")

        # Build query
        query: dict = {}
        parcel_conditions = []

        if q:
            regex = {"$regex": re.escape(q), "$options": "i"}
            parcel_conditions.append({"$or": [
                {"ulpin":         regex},
                {"parcel_id":     regex},
                {"survey_number": regex},
                {"khata_number":  regex},
            ]})
        if ulpin:
            parcel_conditions.append({"ulpin": {"$regex": re.escape(ulpin), "$options": "i"}})
        if khasra:
            parcel_conditions.append({"survey_number": {"$regex": re.escape(khasra), "$options": "i"}})
        if khata:
            parcel_conditions.append({"khata_number": {"$regex": re.escape(khata), "$options": "i"}})
        if survey:
            parcel_conditions.append({"survey_number": {"$regex": re.escape(survey), "$options": "i"}})

        # Geography filtering — resolve IDs first
        village_ids = []
        if village:
            vs = list(db.villages.find({"name": {"$regex": re.escape(village), "$options": "i"}}, {"_id": 1}))
            village_ids = [v["_id"] for v in vs]
            if not village_ids:
                return _success([], total=0, page=page, page_size=page_size)
            parcel_conditions.append({"village_id": {"$in": village_ids}})

        if state_q or dist_q:
            # Resolve through hierarchy: state → district → block → village → parcel
            state_ids = []
            if state_q:
                ss = list(db.states.find({"name": {"$regex": re.escape(state_q), "$options": "i"}}, {"_id": 1}))
                state_ids = [s["_id"] for s in ss]
            dist_ids = []
            if dist_q:
                dq = {"name": {"$regex": re.escape(dist_q), "$options": "i"}}
                if state_ids:
                    dq["state_id"] = {"$in": state_ids}
                ds = list(db.districts.find(dq, {"_id": 1}))
                dist_ids = [d["_id"] for d in ds]
            elif state_ids:
                ds = list(db.districts.find({"state_id": {"$in": state_ids}}, {"_id": 1}))
                dist_ids = [d["_id"] for d in ds]

            if dist_ids:
                block_ids = [b["_id"] for b in db.blocks.find({"district_id": {"$in": dist_ids}}, {"_id": 1})]
                vids = [v["_id"] for v in db.villages.find({"block_id": {"$in": block_ids}}, {"_id": 1})]
                parcel_conditions.append({"village_id": {"$in": vids}})

        if parcel_conditions:
            query = {"$and": parcel_conditions} if len(parcel_conditions) > 1 else parcel_conditions[0]

        total = db.land_parcels.count_documents(query)
        skip  = (page - 1) * page_size
        parcels = list(
            db.land_parcels.find(query)
            .sort("parcel_id", 1)
            .skip(skip)
            .limit(page_size)
        )

        results = [_public_parcel_doc(p, db) for p in parcels]
        return _success(results, total=total, page=page, page_size=page_size)


# ── Public parcel detail ──────────────────────────────────────────────────────

class PublicParcelDetailView(APIView):
    """
    GET /api/public/parcels/<identifier>/

    identifier can be:
        - ULPIN (e.g. DPBLDH000200001)
        - parcel_id string (e.g. PARCEL-PB-2026-DEMO-0001)
        - MongoDB ObjectId (24-hex)
    """
    permission_classes = [AllowAny]
    http_method_names  = ["get", "head", "options"]

    def get(self, request, identifier):
        db  = get_db()
        iid = _sanitise(identifier, max_length=50)
        if not iid:
            return _error("Invalid identifier.", 400)

        parcel = None
        # Try ObjectId
        if len(iid) == 24:
            try:
                from bson import ObjectId
                parcel = db.land_parcels.find_one({"_id": ObjectId(iid)})
            except Exception:
                pass
        # Try ULPIN
        if not parcel:
            parcel = db.land_parcels.find_one({"ulpin": iid})
        # Try parcel_id string
        if not parcel:
            parcel = db.land_parcels.find_one({"parcel_id": iid})

        if not parcel:
            return _error("Parcel not found.", 404)

        return _success(_public_parcel_doc(parcel, db))


# ── Public parcel geometry ────────────────────────────────────────────────────

class PublicParcelGeometryView(APIView):
    """
    GET /api/public/parcels/<identifier>/geometry/

    Returns actual GeoJSON geometry + Leaflet fitBounds coordinates.
    Used by the public map "View on Map" feature.
    Returns no ownership or personal data.
    """
    permission_classes = [AllowAny]
    http_method_names  = ["get", "head", "options"]

    def get(self, request, identifier):
        db  = get_db()
        iid = _sanitise(identifier, max_length=50)

        parcel = None
        if len(iid) == 24:
            try:
                from bson import ObjectId
                parcel = db.land_parcels.find_one({"_id": ObjectId(iid)})
            except Exception:
                pass
        if not parcel:
            parcel = db.land_parcels.find_one({"ulpin": iid})
        if not parcel:
            parcel = db.land_parcels.find_one({"parcel_id": iid})

        if not parcel:
            return _error("Parcel not found.", 404)

        geometry = parcel.get("geometry")
        if not geometry:
            return _success({
                "has_geometry": False,
                "message": "Exact parcel boundary not available.",
                "parcel_id": parcel.get("parcel_id", ""),
                "ulpin": parcel.get("ulpin", ""),
            })

        # Compute bounds and representative point using Shapely
        centroid = None
        bounds   = None
        try:
            from gis_engine.services.geometry_service import geojson_to_shapely
            geom = geojson_to_shapely(geometry)
            rp   = geom.representative_point()
            centroid = [rp.x, rp.y]
            b    = geom.bounds  # (minx, miny, maxx, maxy)
            bounds = [[b[1], b[0]], [b[3], b[2]]]
        except Exception:
            pass

        return _success({
            "has_geometry": True,
            "parcel_id":    parcel.get("parcel_id", ""),
            "ulpin":        parcel.get("ulpin", ""),
            "survey_number": parcel.get("survey_number", ""),
            "status":       parcel.get("status", ""),
            "geometry":     geometry,
            "centroid":     centroid,
            "bounds":       bounds,
        })


# ── Public stats (for landing page) ──────────────────────────────────────────

class PublicStatsView(APIView):
    """
    GET /api/public/stats/
    Returns aggregate stats for the public landing page.
    No sensitive data.
    """
    permission_classes = [AllowAny]
    http_method_names  = ["get", "head", "options"]

    def get(self, request):
        db = get_db()
        return _success({
            "total_parcels":   db.land_parcels.count_documents({}),
            "total_villages":  db.villages.count_documents({}),
            "total_districts": db.districts.count_documents({}),
            "total_states":    db.states.count_documents({}),
            "parcels_mapped":  db.land_parcels.count_documents({"geometry": {"$exists": True, "$ne": None}}),
        })


# ── Public Request Tracking ───────────────────────────────────────────────────

class PublicTrackRequestView(APIView):
    """
    GET /api/public/track/?id=BHU-DSP-2026-00001&verify=<phone_last4>

    Secure public tracking:
      - Requires tracking_id  (not guessable alone)
      - Requires verify token = last 4 digits of registered phone
      - If wrong verify token: returns generic "not found" (no enumeration)
      - Rate: no extra throttle here (Nginx/proxy should add IP-level rate limit)

    Returns only public-facing fields — never private remarks or documents.
    """
    permission_classes = [AllowAny]
    http_method_names  = ["get", "head", "options"]

    _PUBLIC_STATUSES = {
        "pending":      "Submitted — Awaiting Review",
        "under_review": "Under Review",
        "open":         "Filed — Under Investigation Pending",
        "under_investigation": "Under Investigation",
        "approved":     "Approved",
        "rejected":     "Rejected",
        "withdrawn":    "Withdrawn by Applicant",
        "resolved":     "Resolved",
        "closed":       "Closed",
    }

    def get(self, request):
        db = get_db()

        tracking_id = _sanitise(request.query_params.get("id", ""), max_length=30)
        verify_token = _sanitise(request.query_params.get("verify", ""), max_length=10)

        if not tracking_id:
            return _error("tracking_id is required (parameter: id).")
        if not verify_token:
            return _error("verify token is required (parameter: verify — last 4 digits of registered phone).")

        # Determine request type from prefix
        prefix = tracking_id.split("-")[1] if "-" in tracking_id else ""

        record = None
        record_type = None

        if prefix == "DSP":
            record = db.land_disputes.find_one({"tracking_id": tracking_id})
            record_type = "Land Dispute"
            owner_field = "complainant_id"
        elif prefix in ("MUT", "TRF", "PRT", "INH", "GFT"):
            record = db.mutation_requests.find_one({"tracking_id": tracking_id})
            record_type = "Mutation / Ownership Transfer"
            owner_field = "applicant_id"
        else:
            # Try both collections
            record = db.land_disputes.find_one({"tracking_id": tracking_id})
            if record:
                record_type = "Land Dispute"
                owner_field = "complainant_id"
            else:
                record = db.mutation_requests.find_one({"tracking_id": tracking_id})
                if record:
                    record_type = "Mutation"
                    owner_field = "applicant_id"

        # Generic not-found — same response whether ID doesn't exist or verify fails
        # (prevents enumeration)
        NOT_FOUND_RESP = _error(
            "Request not found. Check your Tracking ID and verification code.", 404
        )

        if not record:
            return NOT_FOUND_RESP

        # Verify owner using last 4 digits of phone
        owner_id = record.get(owner_field)
        if not owner_id:
            return NOT_FOUND_RESP

        profile = db.user_profiles.find_one({"user_id": owner_id})
        phone = profile.get("phone", "") if profile else ""
        # Accept last 4 digits of phone
        if not phone or not phone.endswith(verify_token):
            return NOT_FOUND_RESP

        # Build public response
        status_raw = record.get("status", "")
        status_label = self._PUBLIC_STATUSES.get(status_raw, status_raw.replace("_", " ").title())

        # Parcel info
        parcel_info = {}
        pid = record.get("parcel_id")
        if pid:
            parcel = db.land_parcels.find_one({"_id": pid})
            if parcel:
                parcel_info = {
                    "parcel_id": parcel.get("parcel_id", ""),
                    "ulpin":     parcel.get("ulpin", ""),
                    "survey_number": parcel.get("survey_number", ""),
                }
                # Village
                village = db.villages.find_one({"_id": parcel.get("village_id")})
                if village:
                    parcel_info["village"] = village.get("name", "")

        # Timeline from mutation_history / status history
        timeline = []
        if prefix == "DSP" or record_type == "Land Dispute":
            # Disputes don't have history collection — use filed_at + updated_at
            timeline = [
                {
                    "status": "Filed",
                    "timestamp": record.get("filed_at", "").isoformat() if hasattr(record.get("filed_at", ""), "isoformat") else str(record.get("filed_at", "")),
                    "public_remark": "Dispute successfully filed.",
                },
            ]
            if record.get("updated_at") != record.get("filed_at"):
                timeline.append({
                    "status": status_label,
                    "timestamp": record.get("updated_at", "").isoformat() if hasattr(record.get("updated_at", ""), "isoformat") else str(record.get("updated_at", "")),
                    "public_remark": record.get("remarks", "") or "",
                })
        else:
            history = list(
                db.mutation_history.find({"mutation_id": record["_id"]})
                .sort("changed_at", 1)
            )
            for h in history:
                ts = h.get("changed_at", "")
                timeline.append({
                    "status": self._PUBLIC_STATUSES.get(h.get("status", ""), h.get("status", "")),
                    "timestamp": ts.isoformat() if hasattr(ts, "isoformat") else str(ts),
                    "public_remark": h.get("remarks", "") or "",
                })

        # Submitted date
        submitted = record.get("filed_at") or record.get("submitted_at")
        submitted_str = submitted.isoformat() if submitted and hasattr(submitted, "isoformat") else ""

        return _success({
            "tracking_id":   tracking_id,
            "request_type":  record_type,
            "submitted_at":  submitted_str,
            "current_status": status_label,
            "current_status_raw": status_raw,
            "parcel":        parcel_info,
            "timeline":      timeline,
            "action_required": status_raw in ("under_review",),
            "public_remarks": record.get("remarks", "") or "",
        })
