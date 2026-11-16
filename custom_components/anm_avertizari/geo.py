"""Geometry helpers: ANM sends areas as WKT MULTIPOLYGONs in Web Mercator (EPSG:3857)."""

from __future__ import annotations

import math
import re

_EARTH_RADIUS = 6378137.0

Ring = list[tuple[float, float]]
Polygon = list[Ring]  # outer ring first, then holes


def to_web_mercator(lat: float, lon: float) -> tuple[float, float]:
    """Convert WGS84 degrees to EPSG:3857 metres."""
    x = math.radians(lon) * _EARTH_RADIUS
    y = math.log(math.tan(math.pi / 4 + math.radians(lat) / 2)) * _EARTH_RADIUS
    return x, y


def parse_multipolygon(wkt: str | None) -> list[Polygon]:
    """Parse 'MULTIPOLYGON (((x y, ...), (hole)), ((...)))' (POLYGON works too)."""
    if not wkt:
        return []
    body = wkt.strip()
    start = body.find("(")
    if start < 0:
        return []
    body = body[start:]
    polygons: list[Polygon] = []
    depth = 0
    current: Polygon = []
    ring_start = 0
    single = not wkt.lstrip().upper().startswith("MULTI")
    poly_depth = 1 if single else 2
    for i, ch in enumerate(body):
        if ch == "(":
            depth += 1
            if depth == poly_depth:
                current = []
            elif depth == poly_depth + 1:
                ring_start = i + 1
        elif ch == ")":
            if depth == poly_depth + 1:
                ring = _parse_ring(body[ring_start:i])
                if len(ring) >= 3:
                    current.append(ring)
            elif depth == poly_depth and current:
                polygons.append(current)
            depth -= 1
    return polygons


_NUM = re.compile(r"-?\d+(?:\.\d+)?(?:[eE][-+]?\d+)?")


def _parse_ring(text: str) -> Ring:
    ring: Ring = []
    for pair in text.split(","):
        nums = _NUM.findall(pair)
        if len(nums) >= 2:
            ring.append((float(nums[0]), float(nums[1])))
    return ring


def _in_ring(x: float, y: float, ring: Ring) -> bool:
    inside = False
    j = len(ring) - 1
    for i in range(len(ring)):
        xi, yi = ring[i]
        xj, yj = ring[j]
        if (yi > y) != (yj > y) and x < (xj - xi) * (y - yi) / (yj - yi) + xi:
            inside = not inside
        j = i
    return inside


def contains(polygons: list[Polygon], lat: float, lon: float) -> bool:
    """True when the WGS84 point lies inside any of the polygons (holes respected)."""
    x, y = to_web_mercator(lat, lon)
    for poly in polygons:
        if poly and _in_ring(x, y, poly[0]) and not any(_in_ring(x, y, h) for h in poly[1:]):
            return True
    return False
