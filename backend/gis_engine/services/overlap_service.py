"""
Parcel overlap detection service.

Flow (matches spec section 5):
  1. Validate the submitted geometry with Shapely.
  2. Query MongoDB for candidate parcels using $geoIntersects.
  3. Perform precise intersection checks with Shapely.
  4. Calculate overlapping area using PyProj-projected geometries.
  5. Return structured conflict flags for officer review.

An overlap flag does NOT automatically mean encroachment.
Human review is required before any authoritative record is changed.
"""

import logging
from typing import Optional

from bson import ObjectId

from core.db.connection import get_db
from core.utils.serializers import mongo_doc_to_dict
from gis_engine.services.geometry_service import (
    geojson_to_shapely,
    validate_geometry,
    calculate_area_sqm,
    shapely_to_geojson,
)

logger = logging.getLogger(__name__)


class OverlapService:

    @staticmethod
    def check_overlaps(
        new_geometry: dict,
        exclude_parcel_id: Optional[str] = None,
        village_id: Optional[str] = None,
    ) -> dict:
        """
        Check a proposed GeoJSON geometry against all existing parcels.

        Args:
            new_geometry:      GeoJSON geometry of the proposed parcel/survey.
            exclude_parcel_id: ObjectId string of a parcel to exclude (e.g. self on edit).
            village_id:        Restrict search to a specific village.

        Returns a dict:
          {
            "valid": bool,
            "validation_message": str,
            "overlaps": [
              {
                "parcel_id": str,
                "parcel_human_id": str,
                "survey_number": str,
                "overlap_area_sqm": float,
                "overlap_percentage_of_new": float,
                "overlap_geometry": GeoJSON dict,
              },
              ...
            ],
            "has_conflicts": bool,
          }
        """
        # Step 1 — Validate geometry
        validation = validate_geometry(new_geometry)
        if not validation["valid"]:
            return {
                "valid": False,
                "validation_message": validation["reason"],
                "overlaps": [],
                "has_conflicts": False,
            }

        # Step 2 — MongoDB $geoIntersects to get candidates fast
        db = get_db()
        mongo_query = {
            "geometry": {
                "$geoIntersects": {"$geometry": new_geometry}
            },
            "status": {"$nin": ["cancelled"]},
        }
        if village_id:
            mongo_query["village_id"] = ObjectId(village_id)
        if exclude_parcel_id:
            try:
                mongo_query["_id"] = {"$ne": ObjectId(exclude_parcel_id)}
            except Exception:
                pass

        candidates = list(db.land_parcels.find(mongo_query))

        # Step 3 & 4 — Precise Shapely intersection
        new_geom = geojson_to_shapely(new_geometry)
        new_area = calculate_area_sqm(new_geometry)

        overlaps = []
        for candidate in candidates:
            cand_geom_json = candidate.get("geometry")
            if not cand_geom_json:
                continue
            try:
                cand_geom = geojson_to_shapely(cand_geom_json)
            except ValueError:
                continue

            if not new_geom.intersects(cand_geom):
                continue

            intersection = new_geom.intersection(cand_geom)
            if intersection.is_empty:
                continue

            # Only count area overlaps, not boundary touches
            if intersection.area == 0:
                continue

            overlap_geojson = intersection if intersection.geom_type in (
                "Polygon", "MultiPolygon"
            ) else None

            try:
                overlap_area = calculate_area_sqm(shapely_to_geojson(intersection))
            except Exception:
                overlap_area = 0.0

            overlap_pct = (overlap_area / new_area * 100) if new_area > 0 else 0.0

            overlaps.append({
                "parcel_object_id": str(candidate["_id"]),
                "parcel_id": candidate.get("parcel_id", ""),
                "survey_number": candidate.get("survey_number", ""),
                "overlap_area_sqm": round(overlap_area, 4),
                "overlap_percentage_of_new": round(overlap_pct, 2),
                "overlap_geometry": shapely_to_geojson(intersection) if overlap_geojson else None,
            })

        return {
            "valid": True,
            "validation_message": validation["reason"],
            "overlaps": overlaps,
            "has_conflicts": len(overlaps) > 0,
        }
