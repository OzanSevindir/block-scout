"""The area as the neighborhood, not a circle. Plain Python, standard library only: no network.

Polygons come from the City of Seattle's neighborhood layer, saved once in data/ by tools/fetch_neighborhoods.py
("Seattle Neighborhoods - Top 50 American Community Survey Data"). shape(name) finds the neighborhood by name:
its Community Reporting Area, which is the City's neighborhood geography. A growth "center" of the same name
is a planning area inside the neighborhood and is used only when there is no reporting area.

A shop is in the area when it sits inside the polygon, or within BUFFER_MI of its edge: boundary streets have
shops on both sides. Distances are measured from the polygon's centroid. A place with no polygon has no
shape, and the caller falls back to a radius around the shops.
"""
from __future__ import annotations

import json
import math
import os
import re

import settings

ROOT = os.path.dirname(os.path.abspath(__file__))
DATA = os.path.join(ROOT, "data", "seattle_neighborhoods_top50_acs.geojson")
SOURCE = DATA.replace(".geojson", ".source.json")
NEIGHBORHOOD_TYPES = ("CRA", "CNTR")          # Community Reporting Area first; a center only when there is none
MILES_PER_DEGREE = 69.172                     # one degree of latitude, in miles
_features: list[dict] | None = None


def _norm(name: str | None) -> str:
    return re.sub(r"[^a-z0-9]+", " ", (name or "").lower()).strip()


def features() -> list[dict]:
    """The saved layer's features, read once. [] when the file is not there."""
    global _features
    if _features is None:
        try:
            with open(DATA, encoding="utf-8") as f:
                _features = json.load(f).get("features") or []
        except (OSError, ValueError):
            _features = []
    return _features


def source() -> dict:
    try:
        with open(SOURCE, encoding="utf-8") as f:
            return json.load(f)
    except (OSError, ValueError):
        return {}


def polygons(feature: dict) -> list[list[list[tuple[float, float]]]]:
    """A feature's geometry as polygons of rings of (lat, lng); the first ring of each is the outer edge."""
    geo = feature.get("geometry") or {}
    parts = geo.get("coordinates") or []
    if geo.get("type") == "Polygon":
        parts = [parts]
    elif geo.get("type") != "MultiPolygon":
        return []
    return [[[(lat, lng) for lng, lat, *_ in ring] for ring in poly] for poly in parts]


def _xy(point: tuple[float, float], origin: tuple[float, float]) -> tuple[float, float]:
    """Miles east and north of origin: flat enough for a neighborhood."""
    return ((point[1] - origin[1]) * MILES_PER_DEGREE * math.cos(math.radians(origin[0])),
            (point[0] - origin[0]) * MILES_PER_DEGREE)


def inside(polys, lat: float, lng: float) -> bool:
    """Inside any polygon's outer ring and outside its holes (even-odd rule)."""
    def in_ring(ring) -> bool:
        hit, j = False, len(ring) - 1
        for i in range(len(ring)):
            (a_lat, a_lng), (b_lat, b_lng) = ring[i], ring[j]
            if (a_lat > lat) != (b_lat > lat) and lng < (b_lng - a_lng) * (lat - a_lat) / (b_lat - a_lat) + a_lng:
                hit = not hit
            j = i
        return hit
    return any(in_ring(poly[0]) and not any(in_ring(hole) for hole in poly[1:]) for poly in polys if poly)


def miles_to_edge(polys, lat: float, lng: float) -> float | None:
    """Distance to the nearest edge of any ring, in miles."""
    best, here = None, (lat, lng)
    for poly in polys:
        for ring in poly:
            for a, b in zip(ring, ring[1:] + ring[:1]):
                (ax, ay), (bx, by) = _xy(a, here), _xy(b, here)
                dx, dy = bx - ax, by - ay
                t = 0.0 if not (dx or dy) else max(0.0, min(1.0, -(ax * dx + ay * dy) / (dx * dx + dy * dy)))
                d = math.hypot(ax + t * dx, ay + t * dy)
                best = d if best is None or d < best else best
    return best


def centroid(polys) -> tuple[float, float] | None:
    """Area-weighted middle of the outer rings, as (lat, lng)."""
    outer = [poly[0] for poly in polys if poly and len(poly[0]) >= 3]
    if not outer:
        return None
    origin = outer[0][0]
    area = cx = cy = 0.0
    for ring in outer:
        pts = [_xy(p, origin) for p in ring]
        for (x0, y0), (x1, y1) in zip(pts, pts[1:] + pts[:1]):
            cross = x0 * y1 - x1 * y0
            area += cross
            cx += (x0 + x1) * cross
            cy += (y0 + y1) * cross
    if not area:
        return None
    cx, cy = cx / (3 * area), cy / (3 * area)
    return (origin[0] + cy / MILES_PER_DEGREE, origin[1] + cx / (MILES_PER_DEGREE * math.cos(math.radians(origin[0]))))


def shape(name: str | None, buffer_miles: float | None = None, kind: str | None = None) -> dict | None:
    """The neighborhood called name: its polygons, centroid, buffer, and which features of the layer were used.
    kind ("CRA" or "CNTR") picks that type only; without it a reporting area comes before a center.
    None when the layer has no neighborhood of that name."""
    wanted = _norm(name)
    named = [f for f in features() if wanted and _norm((f.get("properties") or {}).get("NEIGH_NAME")) == wanted]
    used = next(([f for f in named if (f.get("properties") or {}).get("NEIGH_TYPE") == k] for k in ([kind] if kind else NEIGHBORHOOD_TYPES)
                 if any((f.get("properties") or {}).get("NEIGH_TYPE") == k for f in named)), [])
    polys = [p for f in used for p in polygons(f)]
    middle = centroid(polys)
    if not polys or middle is None:
        return None
    src = source()
    return {
        "name": (used[0].get("properties") or {}).get("NEIGH_NAME"), "polygons": polys,
        "centroid": {"lat": middle[0], "lng": middle[1]},
        "buffer_miles": settings.AREA_BUFFER_MI if buffer_miles is None else buffer_miles,
        "features": [{"name": (f["properties"]).get("NEIGH_NAME"), "type": f["properties"].get("NEIGH_TYPE"),
                      "sub_type": f["properties"].get("NEIGH_SUB_TYPE"), "neigh_no": f["properties"].get("NEIGH_NO"),
                      "area_sq_mi": f["properties"].get("AREA_SQMI"), "acs_vintage": f["properties"].get("ACS_VINTAGE")} for f in used],
        "not_used": [{"name": f["properties"].get("NEIGH_NAME"), "type": f["properties"].get("NEIGH_TYPE"),
                      "sub_type": f["properties"].get("NEIGH_SUB_TYPE")} for f in named if f not in used],
        "source": {"title": src.get("title"), "url": src.get("source_url"), "downloaded": src.get("downloaded"),
                   "acs_vintage": src.get("acs_vintage")},
    }


def locate(area_shape: dict, lat: float | None, lng: float | None) -> dict:
    """Where a point sits: inside the polygon, on a boundary street (within the buffer), or outside.
    A point with no coordinates stays in the area: we cannot show it is outside."""
    if lat is None or lng is None:
        return {"where": "unknown", "edge_miles": None, "in_area": True}
    polys = area_shape["polygons"]
    if inside(polys, lat, lng):
        return {"where": "inside", "edge_miles": 0.0, "in_area": True}
    edge = miles_to_edge(polys, lat, lng)
    near = edge is not None and edge <= area_shape["buffer_miles"]
    return {"where": "boundary street" if near else "outside", "edge_miles": None if edge is None else round(edge, 2), "in_area": near}
