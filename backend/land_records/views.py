"""Land records API views."""

import logging
from rest_framework.views import APIView
from rest_framework.permissions import IsAuthenticated, AllowAny

from land_records.services.parcel_service import ParcelService
from land_records.services.geography_service import GeographyService
from accounts.permissions import IsRevenueOfficer, IsAdmin, IsOfficerOrAdmin
from core.utils.responses import success, created, error, not_found

logger = logging.getLogger(__name__)


# ── Geography ──────────────────────────────────────────────────────────────────

class StateListView(APIView):
    permission_classes = [AllowAny]

    def get(self, request):
        return success(data=GeographyService.list_states())

    def post(self, request):
        d = request.data
        try:
            state = GeographyService.create_state(
                state_code=d["state_code"],
                name=d["name"],
                geometry=d.get("geometry"),
            )
            return created(data=state)
        except (KeyError, ValueError) as exc:
            return error(str(exc))


class DistrictListView(APIView):
    permission_classes = [AllowAny]

    def get(self, request):
        state_id = request.query_params.get("state_id")
        return success(data=GeographyService.list_districts(state_id=state_id))

    def post(self, request):
        d = request.data
        try:
            district = GeographyService.create_district(
                district_code=d["district_code"],
                name=d["name"],
                state_id=d["state_id"],
            )
            return created(data=district)
        except (KeyError, ValueError) as exc:
            return error(str(exc))


class BlockListView(APIView):
    permission_classes = [AllowAny]

    def get(self, request):
        district_id = request.query_params.get("district_id")
        return success(data=GeographyService.list_blocks(district_id=district_id))

    def post(self, request):
        d = request.data
        try:
            block = GeographyService.create_block(
                block_code=d["block_code"],
                name=d["name"],
                district_id=d["district_id"],
            )
            return created(data=block)
        except (KeyError, ValueError) as exc:
            return error(str(exc))


class VillageListView(APIView):
    permission_classes = [AllowAny]

    def get(self, request):
        block_id = request.query_params.get("block_id")
        return success(data=GeographyService.list_villages(block_id=block_id))

    def post(self, request):
        d = request.data
        try:
            village = GeographyService.create_village(
                village_code=d["village_code"],
                name=d["name"],
                block_id=d["block_id"],
                geometry=d.get("geometry"),
            )
            return created(data=village)
        except (KeyError, ValueError) as exc:
            return error(str(exc))


class VillageDetailView(APIView):
    permission_classes = [AllowAny]

    def get(self, request, village_id):
        village = GeographyService.get_village(village_id)
        if not village:
            return not_found("Village not found.")
        return success(data=village)


# ── Parcels ────────────────────────────────────────────────────────────────────

class ParcelListView(APIView):
    permission_classes = [IsAuthenticated]

    def get(self, request):
        params = request.query_params
        result = ParcelService.search_parcels(
            village_id=params.get("village_id"),
            survey_number=params.get("survey_number"),
            status=params.get("status"),
            owner_id=params.get("owner_id"),
            page=int(params.get("page", 1)),
            page_size=int(params.get("page_size", 20)),
        )
        return success(data=result)

    def post(self, request):
        if not request.user.has_role("revenue_officer", "district_collector", "admin"):
            from core.utils.responses import forbidden
            return forbidden()
        d = request.data
        required = ["village_id", "survey_number", "geometry", "area_sqm", "land_use_code", "owner_id"]
        missing = [f for f in required if not d.get(f)]
        if missing:
            return error(f"Missing fields: {', '.join(missing)}")
        try:
            parcel = ParcelService.create_parcel(
                village_id=d["village_id"],
                survey_number=d["survey_number"],
                geometry=d["geometry"],
                area_sqm=float(d["area_sqm"]),
                land_use_code=d["land_use_code"],
                owner_id=d["owner_id"],
                state_code=d.get("state_code", "XX"),
                khata_number=d.get("khata_number", ""),
                notes=d.get("notes", ""),
            )
            return created(data=parcel, message="Land parcel created.")
        except ValueError as exc:
            return error(str(exc))


class ParcelDetailView(APIView):
    permission_classes = [IsAuthenticated]

    def get(self, request, parcel_id):
        parcel = ParcelService.get_by_parcel_id(parcel_id)
        if not parcel:
            # Try ObjectId
            try:
                parcel = ParcelService.get_by_id(parcel_id)
            except Exception:
                pass
        if not parcel:
            return not_found("Parcel not found.")
        return success(data=parcel)

    def patch(self, request, parcel_id):
        if not request.user.has_role("revenue_officer", "district_collector", "admin"):
            from core.utils.responses import forbidden
            return forbidden()
        d = request.data
        try:
            if "status" in d:
                parcel = ParcelService.update_parcel_status(
                    parcel_id, d["status"], str(request.user.pk)
                )
            elif "geometry" in d:
                parcel = ParcelService.update_geometry(
                    parcel_id,
                    d["geometry"],
                    float(d.get("area_sqm", 0)),
                    str(request.user.pk),
                )
            else:
                return error("Nothing to update. Provide 'status' or 'geometry'.")
            return success(data=parcel, message="Parcel updated.")
        except ValueError as exc:
            return error(str(exc))


class LandUseCategoryListView(APIView):
    permission_classes = [IsAuthenticated]

    def get(self, request):
        return success(data=ParcelService.list_land_use_categories())

    def post(self, request):
        if not request.user.has_role("admin"):
            from core.utils.responses import forbidden
            return forbidden()
        d = request.data
        try:
            cat = ParcelService.create_land_use_category(
                code=d["code"], name=d["name"], description=d.get("description", "")
            )
            return created(data=cat)
        except (KeyError, ValueError) as exc:
            return error(str(exc))
