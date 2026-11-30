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
