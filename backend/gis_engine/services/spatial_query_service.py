"""
Spatial query service — wraps all MongoDB geospatial queries.

Supported operations:
  - parcels within a bounding polygon  ($geoWithin)
  - parcels intersecting a geometry    ($geoIntersects)
  - parcels near a point               ($near / $nearSphere)
  - GeoJSON FeatureCollection export   (for Leaflet rendering)
"""

import logging
from typing import Optional

from bson import ObjectId

from core.db.connection import get_db
from core.utils.serializers import mongo_doc_to_dict

logger = logging.getLogger(__name__)


class SpatialQueryService:

    # ── Within ────────────────────────────────────────────────────────────

    @staticmethod
    def parcels_within(polygon_geojson: dict, village_id: Optional[str] = None) -> list:
        """
        Return parcels whose geometry is entirely within the supplied polygon.
        Uses MongoDB $geoWithin.
        """
        db = get_db()
        query = {
            "geometry": {"$geoWithin": {"$geometry": polygon_geojson}},
            "status": {"$nin": ["cancelled"]},
        }
        if village_id:
            query["village_id"] = ObjectId(village_id)
        docs = list(db.land_parcels.find(query))
        return [mongo_doc_to_dict(d) for d in docs]

    # ── Intersects ────────────────────────────────────────────────────────

    @staticmethod
    def parcels_intersecting(geometry_geojson: dict, village_id: Optional[str] = None) -> list:
        """
        Return parcels that intersect the supplied geometry.
        Uses MongoDB $geoIntersects.
        """
        db = get_db()
        query = {
            "geometry": {"$geoIntersects": {"$geometry": geometry_geojson}},
            "status": {"$nin": ["cancelled"]},
        }
        if village_id:
            query["village_id"] = ObjectId(village_id)
        docs = list(db.land_parcels.find(query))
        return [mongo_doc_to_dict(d) for d in docs]

    # ── Near ──────────────────────────────────────────────────────────────

    @staticmethod
    def parcels_near(
        longitude: float,
        latitude: float,
        max_distance_m: float = 1000,
        min_distance_m: float = 0,
    ) -> list:
        """
        Return parcels near a point, sorted by distance.
        Uses MongoDB $nearSphere (requires 2dsphere index).
        """
        db = get_db()
        query = {
            "geometry": {
                "$nearSphere": {
                    "$geometry": {"type": "Point", "coordinates": [longitude, latitude]},
                    "$maxDistance": max_distance_m,
                    "$minDistance": min_distance_m,
                }
            },
            "status": {"$nin": ["cancelled"]},
        }
        docs = list(db.land_parcels.find(query).limit(50))
        return [mongo_doc_to_dict(d) for d in docs]

    # ── GeoJSON FeatureCollection ─────────────────────────────────────────

    @staticmethod
    def parcels_as_feature_collection(
        village_id: Optional[str] = None,
        bbox: Optional[list] = None,
        status: Optional[str] = None,
    ) -> dict:
        """
        Return parcels as a GeoJSON FeatureCollection for direct Leaflet rendering.

        Args:
            village_id: Filter by village.
            bbox:       [min_lon, min_lat, max_lon, max_lat] bounding box.
            status:     Filter by parcel status.
        """
        db = get_db()
        query = {}
        if village_id:
            query["village_id"] = ObjectId(village_id)
        if status:
            query["status"] = status

        if bbox and len(bbox) == 4:
            min_lon, min_lat, max_lon, max_lat = bbox
            bbox_polygon = {
                "type": "Polygon",
                "coordinates": [[
                    [min_lon, min_lat],
                    [max_lon, min_lat],
                    [max_lon, max_lat],
                    [min_lon, max_lat],
                    [min_lon, min_lat],
                ]],
            }
            query["geometry"] = {"$geoIntersects": {"$geometry": bbox_polygon}}

        docs = list(db.land_parcels.find(query).limit(500))

        features = []
        for doc in docs:
            geometry = doc.get("geometry")
            if not geometry:
                continue
            features.append({
                "type": "Feature",
                "geometry": geometry,
                "properties": {
                    "parcel_id": doc.get("parcel_id"),
                    "survey_number": doc.get("survey_number"),
                    "khata_number": doc.get("khata_number"),
                    "status": doc.get("status"),
                    "area_sqm": doc.get("area_sqm"),
                    "land_use_code": doc.get("land_use_code"),
                    "_id": str(doc["_id"]),
                },
            })

        return {"type": "FeatureCollection", "features": features}

    # ── Village boundary ──────────────────────────────────────────────────

    @staticmethod
    def village_as_feature(village_id: str) -> Optional[dict]:
        """Return a village boundary as a GeoJSON Feature."""
        db = get_db()
        doc = db.villages.find_one({"_id": ObjectId(village_id)})
        if not doc or not doc.get("geometry"):
            return None
        return {
            "type": "Feature",
            "geometry": doc["geometry"],
            "properties": {
                "_id": str(doc["_id"]),
                "name": doc.get("name"),
                "village_code": doc.get("village_code"),
            },
        }
