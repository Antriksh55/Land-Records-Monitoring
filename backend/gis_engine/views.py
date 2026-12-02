"""GIS Engine API views."""

import logging
from rest_framework.views import APIView
from rest_framework.permissions import IsAuthenticated, AllowAny

from gis_engine.services.geometry_service import validate_geometry, calculate_area_sqm
from gis_engine.services.overlap_service import OverlapService
from gis_engine.services.spatial_query_service import SpatialQueryService
from core.utils.responses import success, error

logger = logging.getLogger(__name__)


class ValidateGeometryView(APIView):
    permission_classes = [IsAuthenticated]

    def post(self, request):
        geometry = request.data.get("geometry")
        if not geometry:
            return error("'geometry' field is required.")
        result = validate_geometry(geometry)
        return success(data=result)


class CalculateAreaView(APIView):
    permission_classes = [IsAuthenticated]

    def post(self, request):
        geometry = request.data.get("geometry")
        if not geometry:
            return error("'geometry' field is required.")
        try:
            area = calculate_area_sqm(geometry)
            return success(data={"area_sqm": round(area, 4), "area_hectares": round(area / 10000, 6)})
        except ValueError as exc:
            return error(str(exc))


class OverlapCheckView(APIView):
    """
    POST /api/gis/overlap-check/
    Body: { "geometry": <GeoJSON>, "exclude_parcel_id": "...", "village_id": "..." }
    Returns overlap flags for officer review. No records are modified.
    """
    permission_classes = [IsAuthenticated]

    def post(self, request):
        geometry = request.data.get("geometry")
        if not geometry:
            return error("'geometry' field is required.")
        result = OverlapService.check_overlaps(
            new_geometry=geometry,
            exclude_parcel_id=request.data.get("exclude_parcel_id"),
            village_id=request.data.get("village_id"),
        )
        return success(data=result)


class ParcelsWithinView(APIView):
    """POST body: { "polygon": <GeoJSON Polygon>, "village_id": "..." }"""
    permission_classes = [IsAuthenticated]

    def post(self, request):
        polygon = request.data.get("polygon")
        if not polygon:
            return error("'polygon' field is required.")
        parcels = SpatialQueryService.parcels_within(
            polygon_geojson=polygon,
            village_id=request.data.get("village_id"),
        )
        return success(data={"count": len(parcels), "parcels": parcels})


class ParcelsIntersectingView(APIView):
    """POST body: { "geometry": <GeoJSON> }"""
    permission_classes = [IsAuthenticated]

    def post(self, request):
        geometry = request.data.get("geometry")
        if not geometry:
            return error("'geometry' field is required.")
        parcels = SpatialQueryService.parcels_intersecting(
            geometry_geojson=geometry,
            village_id=request.data.get("village_id"),
        )
        return success(data={"count": len(parcels), "parcels": parcels})


class ParcelsNearView(APIView):
    """GET ?lon=<>&lat=<>&max_distance=<metres>"""
    permission_classes = [IsAuthenticated]

    def get(self, request):
        try:
            lon = float(request.query_params["lon"])
            lat = float(request.query_params["lat"])
        except (KeyError, ValueError):
            return error("'lon' and 'lat' query parameters are required and must be numbers.")
        max_dist = float(request.query_params.get("max_distance", 1000))
        parcels = SpatialQueryService.parcels_near(
            longitude=lon, latitude=lat, max_distance_m=max_dist
        )
        return success(data={"count": len(parcels), "parcels": parcels})


class FeatureCollectionView(APIView):
    """
    GET /api/gis/feature-collection/?village_id=&status=&bbox=min_lon,min_lat,max_lon,max_lat
    Returns GeoJSON FeatureCollection for Leaflet rendering.
    """
    permission_classes = [IsAuthenticated]

    def get(self, request):
        village_id = request.query_params.get("village_id")
        status = request.query_params.get("status")
        bbox_str = request.query_params.get("bbox")
        bbox = None
        if bbox_str:
            try:
                bbox = [float(x) for x in bbox_str.split(",")]
                if len(bbox) != 4:
                    return error("bbox must be: min_lon,min_lat,max_lon,max_lat")
            except ValueError:
                return error("bbox values must be numbers.")
        fc = SpatialQueryService.parcels_as_feature_collection(
            village_id=village_id, bbox=bbox, status=status
        )
        return success(data=fc)


class VillageFeatureView(APIView):
    """GET /api/gis/villages/<village_id>/feature/"""
    permission_classes = [IsAuthenticated]

    def get(self, request, village_id):
        feature = SpatialQueryService.village_as_feature(village_id)
        if not feature:
            from core.utils.responses import not_found
            return not_found("Village geometry not found.")
        return success(data=feature)


class ParcelLocationView(APIView):
    """
    GET /api/gis/parcel-location/<parcel_id>/

    Returns full GeoJSON geometry + enriched display metadata for a single
    parcel, identified by either its MongoDB ObjectId or human-readable
    parcel_id string.

    Used by the interactive "View on Map" feature to zoom Leaflet to the
    exact polygon stored in MongoDB.
    """
    permission_classes = [IsAuthenticated]

    def get(self, request, parcel_id):
        from core.db.connection import get_db
        from bson import ObjectId
        from core.utils.serializers import mongo_doc_to_dict
        from gis_engine.services.geometry_service import validate_geometry

        db = get_db()

        # Resolve parcel by ObjectId or human-readable ID
        parcel = None
        if len(parcel_id) == 24:
            try:
                parcel = db.land_parcels.find_one({"_id": ObjectId(parcel_id)})
            except Exception:
                pass
        if not parcel:
            parcel = db.land_parcels.find_one({"parcel_id": parcel_id})
        if not parcel:
            from core.utils.responses import not_found
            return not_found("Parcel not found.")

        geometry = parcel.get("geometry")

        # Validate geometry with Shapely
        geo_valid = False
        centroid = None
        bounds = None
        if geometry:
            val = validate_geometry(geometry)
            geo_valid = val["valid"]
            if geo_valid:
                try:
                    from gis_engine.services.geometry_service import geojson_to_shapely
                    geom = geojson_to_shapely(geometry)
                    # representative_point() guarantees the point is inside the polygon
                    rp = geom.representative_point()
                    centroid = [rp.x, rp.y]  # [lon, lat]
                    b = geom.bounds  # (minx, miny, maxx, maxy)
                    # Leaflet fitBounds expects [[lat,lon],[lat,lon]]
                    bounds = [[b[1], b[0]], [b[3], b[2]]]
                except Exception:
                    pass

        # Enrich with village / district names
        village_name = ""
        district_name = ""
        village_id = parcel.get("village_id")
        if village_id:
            village = db.villages.find_one({"_id": village_id})
            if village:
                village_name = village.get("name", "")
                block_id = village.get("block_id")
                if block_id:
                    block = db.blocks.find_one({"_id": block_id})
                    if block:
                        dist_id = block.get("district_id")
                        if dist_id:
                            dist = db.districts.find_one({"_id": dist_id})
                            if dist:
                                district_name = dist.get("name", "")

        # Current owner info
        owner_name = ""
        owner_record = db.ownership_records.find_one(
            {"parcel_id": parcel["_id"], "is_current": True}
        )
        if owner_record:
            owner = db.users.find_one({"_id": owner_record.get("owner_id")})
            if owner:
                profile = db.user_profiles.find_one({"user_id": owner["_id"]})
                owner_name = profile.get("full_name", "") if profile else owner.get("username", "")

        land_use_name = ""
        luc = db.land_use_categories.find_one({"code": parcel.get("land_use_code", "")})
        if luc:
            land_use_name = luc.get("name", parcel.get("land_use_code", ""))

        result = {
            "_id": str(parcel["_id"]),
            "parcel_id": parcel.get("parcel_id", ""),
            "survey_number": parcel.get("survey_number", ""),
            "khata_number": parcel.get("khata_number", ""),
            "status": parcel.get("status", ""),
            "area_sqm": parcel.get("area_sqm"),
            "land_use_code": parcel.get("land_use_code", ""),
            "land_use_name": land_use_name,
            "village_name": village_name,
            "district_name": district_name,
            "owner_name": owner_name,
            "geometry": geometry,
            "geometry_valid": geo_valid,
            "centroid": centroid,       # [lon, lat] representative point inside polygon
            "bounds": bounds,           # [[lat,lon],[lat,lon]] for Leaflet fitBounds
            "has_geometry": geometry is not None,
        }
        return success(data=result)


class ParcelSearchView(APIView):
    """
    GET /api/gis/parcel-search/?q=<query>

    Searches parcels by parcel_id, survey_number, or village name.
    Returns lightweight list for the map search box.
    """
    permission_classes = [IsAuthenticated]

    def get(self, request):
        from core.db.connection import get_db
        from core.utils.serializers import mongo_doc_to_dict

        q = request.query_params.get("q", "").strip()
        if len(q) < 2:
            return success(data=[])

        db = get_db()
        results = []
        seen = set()

        # 1. Match by parcel_id or survey_number (case-insensitive)
        regex = {"$regex": q, "$options": "i"}
        parcels = list(db.land_parcels.find(
            {"$or": [{"parcel_id": regex}, {"survey_number": regex}]}
        ).limit(10))

        # 2. Match by village name → get village ids → find parcels
        villages = list(db.villages.find({"name": regex}).limit(5))
        village_ids = [v["_id"] for v in villages]
        if village_ids:
            parcels += list(db.land_parcels.find(
                {"village_id": {"$in": village_ids}}
            ).limit(10))

        for p in parcels:
            pid = str(p["_id"])
            if pid in seen:
                continue
            seen.add(pid)

            # Village name
            vname = ""
            v = db.villages.find_one({"_id": p.get("village_id")})
            if v:
                vname = v.get("name", "")

            results.append({
                "_id": pid,
                "parcel_id": p.get("parcel_id", ""),
                "survey_number": p.get("survey_number", ""),
                "status": p.get("status", ""),
                "village_name": vname,
                "land_use_code": p.get("land_use_code", ""),
                "has_geometry": p.get("geometry") is not None,
            })

        return success(data=results[:15])
