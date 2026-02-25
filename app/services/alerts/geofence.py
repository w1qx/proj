"""Geofence utilities — load zones, point-in-polygon checks."""

from __future__ import annotations

import json
from pathlib import Path

from app.core.logging import get_logger

logger = get_logger(__name__)

# Default path for geofence configuration
GEOFENCE_CONFIG_PATH = Path("config/geofences.json")


def load_restricted_zones(path: Path | None = None) -> list[dict]:
    """
    Load restricted geofence zones from a JSON file.

    Expected format:
    [
        {
            "name": "Zone Alpha",
            "geometry": {
                "type": "Polygon",
                "coordinates": [[[lon, lat], [lon, lat], ...]]
            }
        }
    ]
    """
    config_path = path or GEOFENCE_CONFIG_PATH
    if not config_path.exists():
        logger.info("geofence_config_not_found", path=str(config_path))
        return []

    try:
        with open(config_path) as f:
            zones = json.load(f)
        logger.info("geofence_zones_loaded", count=len(zones))
        return zones
    except (json.JSONDecodeError, OSError) as e:
        logger.error("geofence_load_error", path=str(config_path), error=str(e))
        return []


def point_in_polygon_simple(lat: float, lon: float, polygon_coords: list[list[float]]) -> bool:
    """
    Simple ray-casting point-in-polygon (fallback if shapely unavailable).

    polygon_coords: list of [lon, lat] pairs.
    """
    n = len(polygon_coords)
    inside = False
    j = n - 1

    for i in range(n):
        xi, yi = polygon_coords[i][0], polygon_coords[i][1]
        xj, yj = polygon_coords[j][0], polygon_coords[j][1]

        if ((yi > lat) != (yj > lat)) and (lon < (xj - xi) * (lat - yi) / (yj - yi) + xi):
            inside = not inside
        j = i

    return inside
