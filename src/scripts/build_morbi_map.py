"""Bake an OpenStreetMap extract of Morbi into a compact vector layer for the Command Centre map.

Input: an Overpass `out geom` JSON (bbox 22.785,70.80 – 22.85,70.875). Output: web/src/assets/morbi_osm.json,
coordinates in metres east/south of the Jhulto Pul (OSM way 604295549), Douglas–Peucker simplified.
Data © OpenStreetMap contributors, ODbL 1.0 — attribution is shown on the map.
Usage: python scripts/build_morbi_map.py path/to/overpass.json
"""
import json
import math
import sys

LAT0, LON0 = 22.8183, 70.84285          # Zulta pul (Hanging Bridge), OSM way 604295549
KX = math.cos(math.radians(LAT0)) * 111_320
KY = 110_574
CLASS = {
    "trunk": "major", "primary": "major", "secondary": "major", "motorway": "major",
    "tertiary": "minor", "unclassified": "minor", "road": "minor",
    "residential": "res", "living_street": "res", "service": "res", "pedestrian": "res", "footway": "res",
}


def xy(p):
    return [round((p["lon"] - LON0) * KX), round(-(p["lat"] - LAT0) * KY)]


def dp(pts, eps):
    if len(pts) < 3:
        return pts
    (x1, y1), (x2, y2) = pts[0], pts[-1]
    L = math.hypot(x2 - x1, y2 - y1) or 1e-9
    best, idx = -1.0, 0
    for i in range(1, len(pts) - 1):
        x0, y0 = pts[i]
        d = abs((y2 - y1) * x0 - (x2 - x1) * y0 + x2 * y1 - y2 * x1) / L
        if d > best:
            best, idx = d, i
    if best <= eps:
        return [pts[0], pts[-1]]
    return dp(pts[: idx + 1], eps)[:-1] + dp(pts[idx:], eps)


def main(path, out="web/src/assets/morbi_osm.json"):
    d = json.load(open(path))
    layers = {k: [] for k in ("major", "minor", "res", "rail", "river", "canal", "water")}
    for e in d["elements"]:
        t = e.get("tags", {})
        geoms = []
        if e["type"] == "way" and "geometry" in e:
            geoms = [e["geometry"]]
        elif e["type"] == "relation":
            geoms = [m["geometry"] for m in e.get("members", []) if m.get("role") == "outer" and "geometry" in m]
        if t.get("natural") == "water":
            key = "water"
        elif t.get("waterway") in ("river", "stream"):
            key = "river"
        elif t.get("waterway") in ("canal", "dam", "weir"):
            key = "canal"
        elif t.get("railway") == "rail":
            key = "rail"
        else:
            key = CLASS.get(t.get("highway"))
        if not key:
            continue
        eps = 2.5 if key in ("water", "river", "major") else 4
        for g in geoms:
            pts = dp([xy(p) for p in g], eps)
            if len(pts) >= 2:
                layers[key].append([c for p in pts for c in p])
    landmarks = {"jhulto_pul": [0, 0], "darbargadh": xy({"lat": 22.8178, "lon": 70.84122})}
    res = {"attribution": "© OpenStreetMap contributors (ODbL)", "origin": [LAT0, LON0], "units": "m", "layers": layers,
           "landmarks": landmarks}
    json.dump(res, open(out, "w"), separators=(",", ":"))
    print({k: len(v) for k, v in layers.items()}, out)


if __name__ == "__main__":
    main(*sys.argv[1:])
