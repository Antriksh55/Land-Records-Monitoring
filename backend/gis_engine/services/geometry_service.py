"""
Geometry validation, area calculation, and overlap detection.

Uses:
  - Shapely for geometry validation and intersection
  - PyProj for accurate area calculation (EPSG:4326 → UTM projection)
  - MongoDB $geoIntersects for fast candidate retrieval
"""

import logging
from typing import Optional

from shapely.geometry import shape, mapping
from shapely.validation import make_valid
from pyproj import Transformer, CRS

logger = logging.getLogger(__name__)

# EPSG:4326 → UTM auto-selection uses pyproj's CRS.from_user_input
# We project each polygon to its local UTM zone for accurate area in m².
_CRS_WGS84 = CRS.from_epsg(4326)


def geojson_to_shapely(geojson: dict):
    """Convert a GeoJSON geometry dict to a Shapely geometry object."""
    try:
        geom = shape(geojson)
        if not geom.is_valid:
            geom = make_valid(geom)
        return geom
    except Exception as exc:
        raise ValueError(f"Invalid GeoJSON geometry: {exc}") from exc


def validate_geometry(geojson: dict) -> dict:
    """
    Validate a GeoJSON geometry.
    Returns {"valid": bool, "reason": str}.
    """
    try:
        geom = shape(geojson)
    except Exception as exc:
        return {"valid": False, "reason": str(exc)}

    if not geom.is_valid:
        try:
            make_valid(geom)
            return {"valid": True, "reason": "Geometry was auto-corrected (was self-intersecting)."}
        except Exception as exc:
            return {"valid": False, "reason": f"Cannot repair geometry: {exc}"}

    return {"valid": True, "reason": "Geometry is valid."}


def calculate_area_sqm(geojson: dict) -> float:
    """
    Calculate the area of a GeoJSON Polygon or MultiPolygon in square metres.

    Projects to a UTM CRS appropriate for the centroid's longitude so that
    area is accurate.  Never uses raw degree arithmetic.
    """
    geom = geojson_to_shapely(geojson)
    centroid = geom.centroid
    lon, lat = centroid.x, centroid.y

    # Determine UTM zone EPSG from centroid
    utm_crs = _utm_crs_for_lonlat(lon, lat)

    transformer = Transformer.from_crs(_CRS_WGS84, utm_crs, always_xy=True)
    projected = _transform_geometry(geom, transformer)
    return projected.area


def _utm_crs_for_lonlat(lon: float, lat: float) -> CRS:
    """Return an appropriate UTM CRS for the given WGS84 coordinate."""
    zone_number = int((lon + 180) / 6) + 1
    hemisphere = "north" if lat >= 0 else "south"
    epsg = 32600 + zone_number if hemisphere == "north" else 32700 + zone_number
    return CRS.from_epsg(epsg)


def _transform_geometry(geom, transformer):
    """Transform a Shapely geometry using a PyProj Transformer."""
    from shapely.ops import transform
    return transform(transformer.transform, geom)


def shapely_to_geojson(geom) -> dict:
    """Convert a Shapely geometry back to GeoJSON dict."""
    return mapping(geom)
