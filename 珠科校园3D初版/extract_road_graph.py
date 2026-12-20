from __future__ import annotations

import argparse
from collections import Counter, defaultdict, deque
import heapq
import json
import math
from pathlib import Path
import re
import sys
from typing import Any

from shapely.geometry import LineString, Point, Polygon
from shapely.strtree import STRtree

ROOT = Path(__file__).resolve().parent
WORKSPACE_ROOT = ROOT.parent
OSM_PATH = ROOT / "campus-osm.json"
BUILD_CAMPUS_PATH = ROOT / "build_campus.py"
GAME_JS_PATH = WORKSPACE_ROOT / "珠小科迎新问答" / "game" / "game.js"
OUTPUT_JSON_PATH = WORKSPACE_ROOT / "珠小科迎新问答" / "game" / "assets" / "campus-road-graph.json"

MANDATORY_LANDMARKS = [
    "东门",
    "东门地球仪",
    "图书馆",
    "明德楼",
    "博文楼",
    "至善楼",
    "国学院",
    "五环体育馆",
    "第一饭堂",
    "梅园宿舍区",
    "兰园宿舍区",
]

DEFAULT_HIGHWAYS = {
    "residential",
    "service",
    "unclassified",
    "footway",
    "cycleway",
    "path",
    "steps",
    "secondary",
    "primary",
    "primary_link",
    "secondary_link",
    "tertiary",
    "track",
    "pedestrian",
}


def parse_build_campus_config(path: Path) -> dict[str, Any]:
    text = path.read_text(encoding="utf-8")
    map_match = re.search(r"MAP_ID\s*=\s*(\d+)", text)
    if not map_match:
        raise ValueError(f"Could not parse MAP_ID from {path}")
    map_id = int(map_match.group(1))

    east_match = re.search(r"east\s*=\s*Vector\(\(([^,]+),\s*([^)]+)\)\)", text)
    if not east_match:
        raise ValueError(f"Could not parse east Vector from {path}")
    east_bl = (float(east_match.group(1)), float(east_match.group(2)))

    hw_match = re.search(r"if\s+highway\s+not\s+in\s+\{([^}]+)\}", text)
    if hw_match:
        highways = set(re.findall(r'"([^"]+)"', hw_match.group(1)))
    else:
        highways = set(DEFAULT_HIGHWAYS)

    globe_rad_match = re.search(r'disk\("东门地球仪 · 圆形花池".*?,\s*([0-9.]+)\s*,', text)
    ratio_match = re.search(r'ratio\s*=\s*([0-9.]+)\s+if\s+"花池"', text)
    if globe_rad_match and ratio_match:
        globe_flowerbed_radius = float(globe_rad_match.group(1)) * float(ratio_match.group(1))
    else:
        globe_flowerbed_radius = 9.7 * 0.49  # 4.753 m

    return {
        "map_id": map_id,
        "east_bl": east_bl,
        "highways": highways,
        "globe_flowerbed_radius": globe_flowerbed_radius,
    }


def parse_game_js_landmarks(path: Path) -> dict[str, tuple[float, float]]:
    text = path.read_text(encoding="utf-8")

    named_vars: dict[str, tuple[float, float]] = {}
    for var_name in ("start", "globe", "welcome"):
        m = re.search(
            rf"const\s+{var_name}\s*=\s*new\s+THREE\.Vector3\(\s*([^,]+)\s*,\s*[^,]+\s*,\s*([^)]+)\s*\)",
            text,
        )
        if not m:
            raise ValueError(f"Could not parse THREE.Vector3 `{var_name}` from {path}")
        named_vars[var_name] = (float(m.group(1)), float(m.group(2)))

    landmarks: dict[str, tuple[float, float]] = {}

    loc_block = re.search(r"const\s+CAMPUS_LOCATIONS\s*=\s*\[(.*?)\n\];", text, re.DOTALL)
    if loc_block:
        # Split into individual object blocks
        for obj_m in re.finditer(r"\{([^{}]*(?:\{[^{}]*\}[^{}]*)*)\}", loc_block.group(1)):
            body = obj_m.group(1)
            nm = re.search(r'name:\s*"([^"]+)"', body)
            pm = re.search(
                r"position:\s*(?:new\s+THREE\.Vector3\(\s*([^,]+)\s*,\s*[^,]+\s*,\s*([^)]+)\s*\)|(\w+))",
                body,
            )
            if not nm or not pm:
                continue
            name = nm.group(1)
            gk = re.search(r'graphKey:\s*"([^"]+)"', body)
            key = gk.group(1) if gk else name
            coord = named_vars[pm.group(3)] if pm.group(3) else (float(pm.group(1)), float(pm.group(2)))
            landmarks[key] = coord
    else:
        dest_block = re.search(r"const\s+destinations\s*=\s*\[(.*?)\];", text, re.DOTALL)
        if not dest_block:
            raise ValueError(f"Could not parse `CAMPUS_LOCATIONS` or `destinations` from {path}")
        entry_pattern = re.compile(
            r'\{\s*name:\s*"([^"]+)"\s*,\s*position:\s*(?:new\s+THREE\.Vector3\(\s*([^,]+)\s*,\s*[^,]+\s*,\s*([^)]+)\s*\)|(\w+))'
        )
        for m in entry_pattern.finditer(dest_block.group(1)):
            name = m.group(1)
            landmarks[name] = named_vars[m.group(4)] if m.group(4) else (float(m.group(2)), float(m.group(3)))

    for req in ("东门", "东门地球仪", "图书馆", "明德楼", "博文楼", "至善楼", "国学院", "五环体育馆", "第一饭堂", "梅园宿舍区", "迎新演示点"):
        if req not in landmarks:
            raise ValueError(f"Missing landmark `{req}` parsed from {path}")

    return landmarks


class CampusOSMContext:
    def __init__(self, osm_path: Path, build_cfg: dict[str, Any]) -> None:
        raw_elements = json.loads(osm_path.read_text(encoding="utf-8"))["elements"]
        self.elements = raw_elements
        self.nodes = {el["id"]: el for el in raw_elements if el["type"] == "node"}
        self.ways = {el["id"]: el for el in raw_elements if el["type"] == "way"}
        self.map_id: int = build_cfg["map_id"]
        self.east_bl: tuple[float, float] = build_cfg["east_bl"]
        self.highways: set[str] = build_cfg["highways"]
        self.globe_radius: float = build_cfg["globe_flowerbed_radius"]

        boundary_ids = self.ways[self.map_id]["nodes"][:-1]
        self.lon0 = sum(self.nodes[i]["lon"] for i in boundary_ids) / len(boundary_ids)
        self.lat0 = sum(self.nodes[i]["lat"] for i in boundary_ids) / len(boundary_ids)
        self.lon_scale = 111319.49 * math.cos(math.radians(self.lat0))
        self.lat_scale = 110747.0

        self.boundary_bl = self.outline_bl(boundary_ids)
        self.min_x = min(p[0] for p in self.boundary_bl)
        self.max_x = max(p[0] for p in self.boundary_bl)
        self.min_y = min(p[1] for p in self.boundary_bl)
        self.max_y = max(p[1] for p in self.boundary_bl)

        self.buildings: list[tuple[int, str, Polygon]] = []
        self.waters: list[tuple[int, str, Polygon]] = []
        self.sports: list[tuple[int, str, Polygon]] = []
        self.courtyard_hole_count = 0
        self._build_obstacles()

        east_xz = (self.east_bl[0], -self.east_bl[1])
        self.globe_base = Point(east_xz[0], east_xz[1]).buffer(self.globe_radius)

    def geo_bl(self, node_id: int) -> tuple[float, float]:
        n = self.nodes[node_id]
        return ((n["lon"] - self.lon0) * self.lon_scale, (n["lat"] - self.lat0) * self.lat_scale)

    def geo_xz(self, node_id: int) -> tuple[float, float]:
        bx, by = self.geo_bl(node_id)
        return (bx, -by)

    def outline_bl(self, node_ids: list[int]) -> list[tuple[float, float]]:
        pts: list[tuple[float, float]] = []
        for nid in node_ids:
            if nid not in self.nodes:
                return []
            p = self.geo_bl(nid)
            if not pts or math.hypot(p[0] - pts[-1][0], p[1] - pts[-1][1]) > 0.002:
                pts.append(p)
        return pts

    def outline_xz_with_ids(self, node_ids: list[int]) -> list[tuple[int, tuple[float, float]]]:
        out: list[tuple[int, tuple[float, float]]] = []
        for nid in node_ids:
            if nid not in self.nodes:
                return []
            p = self.geo_xz(nid)
            if not out or math.hypot(p[0] - out[-1][1][0], p[1] - out[-1][1][1]) > 0.002:
                out.append((nid, p))
        return out

    @staticmethod
    def inside(p: tuple[float, float], polygon: list[tuple[float, float]]) -> bool:
        if not polygon:
            return False
        match = False
        for a, b in zip(polygon, polygon[1:] + polygon[:1]):
            if (a[1] > p[1]) != (b[1] > p[1]) and p[0] < (b[0] - a[0]) * (p[1] - a[1]) / (b[1] - a[1]) + a[0]:
                match = not match
        return match

    @staticmethod
    def centroid(pts: list[tuple[float, float]]) -> tuple[float, float]:
        return (sum(p[0] for p in pts) / len(pts), sum(p[1] for p in pts) / len(pts))

    def as_ring(self, ids: list[int]) -> list[tuple[float, float]]:
        if not ids or len(ids) < 4 or ids[0] != ids[-1]:
            return []
        return self.outline_bl(ids[:-1])

    def linked_rings(self, relation: dict[str, Any], role: str) -> list[list[tuple[float, float]]]:
        pending = [
            list(self.ways[m["ref"]]["nodes"])
            for m in relation["members"]
            if m["role"] == role and m["type"] == "way" and m["ref"] in self.ways
        ]
        output: list[list[tuple[float, float]]] = []
        while pending:
            chain = pending.pop()
            while chain[0] != chain[-1]:
                match = next((idx for idx, row in enumerate(pending) if chain[-1] in (row[0], row[-1])), None)
                if match is None:
                    break
                part = pending.pop(match)
                if part[-1] == chain[-1]:
                    part.reverse()
                chain.extend(part[1:])
            ring = self.as_ring(chain)
            if ring:
                output.append(ring)
        return output

    @staticmethod
    def _to_xz_ring(ring_bl: list[tuple[float, float]]) -> list[tuple[float, float]]:
        return [(x, -y) for x, y in ring_bl]

    @staticmethod
    def _valid_polygon(outer_xz: list[tuple[float, float]], holes_xz: list[list[tuple[float, float]]]) -> Polygon:
        poly = Polygon(outer_xz, holes_xz)
        if not poly.is_valid:
            poly = poly.buffer(0)
        return poly

    def _build_obstacles(self) -> None:
        rel_buildings = [e for e in self.elements if e["type"] == "relation" and e.get("tags", {}).get("building")]
        member_ways = {m["ref"] for rel in rel_buildings for m in rel["members"] if m["type"] == "way"}

        for rel in rel_buildings:
            holes_bl = self.linked_rings(rel, "inner")
            name = rel.get("tags", {}).get("name", str(rel["id"]))
            for outer_bl in self.linked_rings(rel, "outer"):
                if self.inside(self.centroid(outer_bl), self.boundary_bl):
                    inner_bl = [h for h in holes_bl if self.inside(self.centroid(h), outer_bl)]
                    self.courtyard_hole_count += len(inner_bl)
                    poly = self._valid_polygon(
                        self._to_xz_ring(outer_bl),
                        [self._to_xz_ring(h) for h in inner_bl],
                    )
                    self.buildings.append((rel["id"], name, poly))

        for way in self.ways.values():
            tags = way.get("tags", {})
            if not tags.get("building") or way["id"] in member_ways:
                continue
            ring_bl = self.as_ring(way["nodes"])
            if ring_bl and self.inside(self.centroid(ring_bl), self.boundary_bl):
                name = tags.get("name", str(way["id"]))
                poly = self._valid_polygon(self._to_xz_ring(ring_bl), [])
                self.buildings.append((way["id"], name, poly))

        for way in self.ways.values():
            tags = way.get("tags", {})
            ids = way.get("nodes", [])
            if not tags or len(ids) < 2:
                continue
            pts = self.outline_bl(ids)
            if not pts or not any(
                self.min_x - 110 < p[0] < self.max_x + 110 and self.min_y - 100 < p[1] < self.max_y + 100
                for p in pts
            ):
                continue
            closed = ids[0] == ids[-1] and len(pts) > 3
            region = pts[:-1] if closed else []
            if not region or not self.inside(self.centroid(region), self.boundary_bl):
                continue
            name = tags.get("name", str(way["id"]))
            if tags.get("natural") == "water":
                self.waters.append((way["id"], name, self._valid_polygon(self._to_xz_ring(region), [])))
            elif tags.get("leisure") in {"pitch", "track", "swimming_pool", "golf_course"}:
                self.sports.append((way["id"], name, self._valid_polygon(self._to_xz_ring(region), [])))


def extract_clean_osm_comp0(ctx: CampusOSMContext) -> tuple[dict[int, tuple[float, float]], list[dict[str, Any]], dict[str, int]]:
    raw_segments: list[dict[str, Any]] = []
    filtered_ways_count = 0

    for way in sorted(ctx.ways.values(), key=lambda w: w["id"]):
        tags = way.get("tags", {})
        ids = way.get("nodes", [])
        if not tags or len(ids) < 2:
            continue
        pts_bl = ctx.outline_bl(ids)
        if not pts_bl or not any(
            ctx.min_x - 110 < p[0] < ctx.max_x + 110 and ctx.min_y - 100 < p[1] < ctx.max_y + 100
            for p in pts_bl
        ):
            continue
        highway = tags.get("highway", "")
        if highway not in ctx.highways:
            continue
        if not any(
            ctx.inside(p, ctx.boundary_bl)
            or math.hypot(p[0] - ctx.east_bl[0], p[1] - ctx.east_bl[1]) < 190
            or (ctx.min_x - 50 < p[0] < ctx.max_x + 50 and ctx.min_y - 35 < p[1] < ctx.min_y + 120)
            for p in pts_bl
        ):
            continue

        filtered_ways_count += 1
        pairs = ctx.outline_xz_with_ids(ids)
        road_name = tags.get("name", "").strip()
        for (u, pu), (v, pv) in zip(pairs, pairs[1:]):
            if u == v:
                continue
            raw_segments.append(
                {
                    "way_id": way["id"],
                    "u": u,
                    "v": v,
                    "pu": pu,
                    "pv": pv,
                    "highway": highway,
                    "roadName": road_name,
                }
            )

    # Initial connected components before building-intersection exclusion
    raw_adj: dict[int, set[int]] = defaultdict(set)
    for seg in raw_segments:
        raw_adj[seg["u"]].add(seg["v"])
        raw_adj[seg["v"]].add(seg["u"])
    raw_comps = _connected_components(raw_adj)
    raw_comp0_nodes = raw_comps[0] if raw_comps else set()

    # Exclude raw segments that intersect any building footprint, water body, or globe base
    bldg_polys = [p for _, _, p in ctx.buildings]
    water_polys = [p for _, _, p in ctx.waters]
    bldg_tree = STRtree(bldg_polys)
    water_tree = STRtree(water_polys)

    non_intersecting: list[dict[str, Any]] = []
    excluded_bldg_segs = 0
    for seg in raw_segments:
        line = LineString([seg["pu"], seg["pv"]])
        hits_bldg = any(line.intersects(bldg_polys[idx]) for idx in bldg_tree.query(line))
        hits_water = any(line.intersects(water_polys[idx]) for idx in water_tree.query(line))
        hits_globe = line.intersects(ctx.globe_base)
        if hits_bldg or hits_water or hits_globe:
            if seg["u"] in raw_comp0_nodes:
                excluded_bldg_segs += 1
            continue
        non_intersecting.append(seg)

    clean_adj: dict[int, set[int]] = defaultdict(set)
    for seg in non_intersecting:
        clean_adj[seg["u"]].add(seg["v"])
        clean_adj[seg["v"]].add(seg["u"])
    clean_comps = _connected_components(clean_adj)
    comp0_nodes = clean_comps[0]

    # Deduplicate undirected edges within Comp 0
    unique_edges: dict[tuple[int, int], dict[str, Any]] = {}
    node_coords: dict[int, tuple[float, float]] = {}
    for seg in non_intersecting:
        u, v = seg["u"], seg["v"]
        if u not in comp0_nodes or v not in comp0_nodes:
            continue
        node_coords[u] = seg["pu"]
        node_coords[v] = seg["pv"]
        ekey = (min(u, v), max(u, v))
        if ekey not in unique_edges:
            unique_edges[ekey] = {
                "u": ekey[0],
                "v": ekey[1],
                "way_id": seg["way_id"],
                "highway": seg["highway"],
                "roadName": seg["roadName"],
            }
        elif not unique_edges[ekey]["roadName"] and seg["roadName"]:
            unique_edges[ekey]["roadName"] = seg["roadName"]

    stats = {
        "filtered_ways": filtered_ways_count,
        "raw_comp0_nodes": len(raw_comp0_nodes),
        "raw_comp1_nodes": len(raw_comps[1]) if len(raw_comps) > 1 else 0,
        "excluded_comp0_segments": excluded_bldg_segs,
        "clean_comp0_nodes": len(comp0_nodes),
        "clean_comp0_edges": len(unique_edges),
    }
    return node_coords, list(unique_edges.values()), stats


def _connected_components(adj: dict[int, set[int]]) -> list[set[int]]:
    seen: set[int] = set()
    comps: list[set[int]] = []
    for start in sorted(adj):
        if start in seen:
            continue
        q = deque([start])
        seen.add(start)
        comp = {start}
        while q:
            cur = q.popleft()
            for nb in sorted(adj[cur]):
                if nb not in seen:
                    seen.add(nb)
                    comp.add(nb)
                    q.append(nb)
        comps.append(comp)
    comps.sort(key=len, reverse=True)
    return comps


def compute_visibility_route(
    start_pt: tuple[float, float],
    goal_pt: tuple[float, float],
    bldg_polys: list[Polygon],
    water_polys: list[Polygon],
    globe_base: Polygon,
    buffer_m: float = 5.0,
) -> list[tuple[float, float]] | None:
    """Algorithmic Shapely visibility-graph fallback around buffered obstacles."""
    all_obs = bldg_polys + water_polys + [globe_base]
    obs_tree = STRtree(all_obs)

    def segment_clear(a: tuple[float, float], b: tuple[float, float], min_clr: float = 1.5) -> bool:
        ls = LineString([a, b])
        for idx in obs_tree.query(ls.buffer(min_clr)):
            if ls.distance(all_obs[idx]) < min_clr:
                return False
        return True

    if segment_clear(start_pt, goal_pt, min_clr=5.0):
        return [start_pt, goal_pt]

    # Collect obstacle vertices near the bounding box of start & goal
    minx = min(start_pt[0], goal_pt[0]) - 150.0
    maxx = max(start_pt[0], goal_pt[0]) + 150.0
    minz = min(start_pt[1], goal_pt[1]) - 150.0
    maxz = max(start_pt[1], goal_pt[1]) + 150.0
    roi = Polygon([(minx, minz), (maxx, minz), (maxx, maxz), (minx, maxz)])

    vertices: list[tuple[float, float]] = [start_pt, goal_pt]
    for idx in obs_tree.query(roi):
        buffered = all_obs[idx].buffer(buffer_m, join_style=2, resolution=4).simplify(1.5, preserve_topology=True)
        rings = [buffered.exterior] + list(buffered.interiors)
        for ring in rings:
            for vx, vz in ring.coords[:-1]:
                if minx <= vx <= maxx and minz <= vz <= maxz:
                    pt = Point(vx, vz)
                    if all(pt.distance(all_obs[j]) >= 1.5 for j in obs_tree.query(pt.buffer(1.5))):
                        vertices.append((vx, vz))

    n = len(vertices)
    adj: dict[int, list[tuple[int, float]]] = defaultdict(list)
    for i in range(n):
        for j in range(i + 1, n):
            d = math.hypot(vertices[j][0] - vertices[i][0], vertices[j][1] - vertices[i][1])
            if d < 1e-3:
                continue
            if segment_clear(vertices[i], vertices[j], min_clr=1.5):
                adj[i].append((j, d))
                adj[j].append((i, d))

    # Dijkstra from 0 (start_pt) to 1 (goal_pt)
    dist_map = {0: 0.0}
    prev_map: dict[int, int] = {}
    pq: list[tuple[float, int]] = [(0.0, 0)]
    while pq:
        d, u = heapq.heappop(pq)
        if u == 1:
            path = []
            cur = 1
            while cur in prev_map or cur == 0:
                path.append(vertices[cur])
                if cur == 0:
                    break
                cur = prev_map[cur]
            path.reverse()
            return path
        if d > dist_map.get(u, float("inf")):
            continue
        for v, w in adj[u]:
            nd = d + w
            if nd < dist_map.get(v, float("inf")):
                dist_map[v] = nd
                prev_map[v] = u
                heapq.heappush(pq, (nd, v))
    return None


def snap_landmarks_and_build_graph(
    ctx: CampusOSMContext,
    osm_coords: dict[int, tuple[float, float]],
    osm_edges: list[dict[str, Any]],
    landmarks_xz: dict[str, tuple[float, float]],
) -> tuple[dict[str, Any], list[dict[str, Any]]]:
    bldg_polys = [p for _, _, p in ctx.buildings]
    water_polys = [p for _, _, p in ctx.waters]
    bldg_tree = STRtree(bldg_polys)
    water_tree = STRtree(water_polys)

    def obstacle_clearances(geom) -> tuple[float, float, float]:
        b_idxs = bldg_tree.query(geom.buffer(30.0))
        clr_b = min((geom.distance(bldg_polys[i]) for i in b_idxs), default=min(geom.distance(p) for p in bldg_polys))
        w_idxs = water_tree.query(geom.buffer(30.0))
        clr_w = min((geom.distance(water_polys[i]) for i in w_idxs), default=min(geom.distance(p) for p in water_polys))
        clr_g = geom.distance(ctx.globe_base)
        return clr_b, clr_w, clr_g

    # Unique landmark coordinates in deterministic order (all parsed CAMPUS_LOCATIONS)
    ordered_names = list(landmarks_xz.keys())
    snap_records: list[dict[str, Any]] = []
    # Map canonical edge index -> list of split requests
    edge_splits: dict[int, list[dict[str, Any]]] = defaultdict(list)

    for lname in ordered_names:
        lx, lz = landmarks_xz[lname]
        best_direct: tuple[float, dict[str, Any]] | None = None
        pt_clr_b, pt_clr_w, pt_clr_g = obstacle_clearances(Point(lx, lz))
        req_clr = min(1.5, max(0.25, min(pt_clr_b, pt_clr_w, pt_clr_g) * 0.8))

        for edge_idx, edge in enumerate(osm_edges):
            u, v = edge["u"], edge["v"]
            ax, az = osm_coords[u]
            bx, bz = osm_coords[v]
            dx, dz = bx - ax, bz - az
            len2 = dx * dx + dz * dz
            t = 0.0 if len2 == 0.0 else max(0.0, min(1.0, ((lx - ax) * dx + (lz - az) * dz) / len2))
            qx, qz = ax + t * dx, az + t * dz
            dist = math.hypot(lx - qx, lz - qz)

            geom = LineString([(lx, lz), (qx, qz)]) if dist > 1e-3 else Point(lx, lz)
            clr_b, clr_w, clr_g = obstacle_clearances(geom)
            min_clr = min(clr_b, clr_w, clr_g)
            if min_clr < req_clr:
                continue

            # Soft preference: avoid external primary arterials & prefer >= 5m building/water clearance (>= 2.5m globe)
            hw_penalty = 5.0 if edge["highway"] in {"primary", "primary_link"} and dist > 0.5 else 0.0
            clr_penalty = 20.0 if (min(clr_b, clr_w) < 5.0 or clr_g < 2.5) else 0.0
            score = dist + hw_penalty + clr_penalty

            cand = {
                "edge_idx": edge_idx,
                "t": t,
                "qx": qx,
                "qz": qz,
                "dist": dist,
                "clr_b": clr_b,
                "clr_w": clr_w,
                "clr_g": clr_g,
                "waypoints": [],
                "way_id": edge["way_id"],
                "roadName": edge["roadName"],
            }
            if best_direct is None or score < best_direct[0]:
                best_direct = (score, cand)

        # Fallback: if no direct candidate achieved comfortable >= 5m building/water clearance, check visibility graph
        if best_direct is None or min(best_direct[1]["clr_b"], best_direct[1]["clr_w"]) < 5.0:
            best_vis: tuple[float, dict[str, Any]] | None = best_direct
            # Evaluate top 8 nearest edges using visibility-graph detour
            nearest_edges: list[tuple[float, int, float, float, float]] = []
            for edge_idx, edge in enumerate(osm_edges):
                ax, az = osm_coords[edge["u"]]
                bx, bz = osm_coords[edge["v"]]
                dx, dz = bx - ax, bz - az
                len2 = dx * dx + dz * dz
                t = 0.0 if len2 == 0.0 else max(0.0, min(1.0, ((lx - ax) * dx + (lz - az) * dz) / len2))
                qx, qz = ax + t * dx, az + t * dz
                d = math.hypot(lx - qx, lz - qz)
                nearest_edges.append((d, edge_idx, t, qx, qz))
            nearest_edges.sort(key=lambda item: item[0])

            for _, edge_idx, t, qx, qz in nearest_edges[:8]:
                route = compute_visibility_route((qx, qz), (lx, lz), bldg_polys, water_polys, ctx.globe_base)
                if not route or len(route) < 2:
                    continue
                route_len = sum(
                    math.hypot(b[0] - a[0], b[1] - a[1]) for a, b in zip(route, route[1:])
                )
                edge = osm_edges[edge_idx]
                hw_penalty = 5.0 if edge["highway"] in {"primary", "primary_link"} and route_len > 0.5 else 0.0
                score = route_len + hw_penalty
                seg_clrs = [obstacle_clearances(LineString([a, b])) for a, b in zip(route, route[1:])]
                cand = {
                    "edge_idx": edge_idx,
                    "t": t,
                    "qx": qx,
                    "qz": qz,
                    "dist": route_len,
                    "clr_b": min(c[0] for c in seg_clrs),
                    "clr_w": min(c[1] for c in seg_clrs),
                    "clr_g": min(c[2] for c in seg_clrs),
                    "waypoints": route[1:-1],
                    "way_id": edge["way_id"],
                    "roadName": edge["roadName"],
                }
                if best_vis is None or score < best_vis[0]:
                    best_vis = (score, cand)
            best_direct = best_vis

        if best_direct is None:
            raise RuntimeError(f"Failed to find any obstacle-free connector for landmark `{lname}`")

        chosen = best_direct[1]
        edge_idx = chosen["edge_idx"]
        edge = osm_edges[edge_idx]
        u, v = edge["u"], edge["v"]
        ux, uz = osm_coords[u]
        vx, vz = osm_coords[v]
        qx, qz = chosen["qx"], chosen["qz"]

        dist_u = math.hypot(qx - ux, qz - uz)
        dist_v = math.hypot(qx - vx, qz - vz)

        snap_info: dict[str, Any] = {
            "landmark": lname,
            "lx": lx,
            "lz": lz,
            "edge_idx": edge_idx,
            "way_id": chosen["way_id"],
            "roadName": chosen["roadName"],
            "waypoints": chosen["waypoints"],
            "clr_b": chosen["clr_b"],
            "clr_w": chosen["clr_w"],
            "clr_g": chosen["clr_g"],
        }

        if dist_u <= 0.5:
            snap_info["mode"] = "existing_node"
            snap_info["osm_node_id"] = u
            snap_info["snap_pt"] = (ux, uz)
        elif dist_v <= 0.5:
            snap_info["mode"] = "existing_node"
            snap_info["osm_node_id"] = v
            snap_info["snap_pt"] = (vx, vz)
        else:
            promote_landmark = chosen["dist"] <= 0.1 and not chosen["waypoints"]
            split_pt = (lx, lz) if promote_landmark else (qx, qz)
            split_key = f"split_{edge_idx}_{len(edge_splits[edge_idx])}"
            edge_splits[edge_idx].append(
                {
                    "split_key": split_key,
                    "t": chosen["t"],
                    "pt": split_pt,
                    "promote_landmark": promote_landmark,
                    "landmark": lname if promote_landmark else None,
                }
            )
            snap_info["mode"] = "promoted_split" if promote_landmark else "split_node"
            snap_info["split_key"] = split_key
            snap_info["snap_pt"] = split_pt

        snap_records.append(snap_info)

    # Build final graph nodes (OSM nodes -> split nodes -> plaza waypoints -> landmark nodes)
    internal_nodes: dict[str, dict[str, Any]] = {}
    osm_to_id: dict[int, str] = {}
    node_counter = 0

    def add_node(x: float, z: float, kind: str, name: str | None = None) -> str:
        nonlocal node_counter
        nid = f"n{node_counter}"
        node_counter += 1
        rec: dict[str, Any] = {
            "id": nid,
            "x": round(x, 3),
            "z": round(z, 3),
            "kind": kind,
        }
        if name:
            rec["name"] = name
        internal_nodes[nid] = rec
        return nid

    for osm_id in sorted(osm_coords):
        ox, oz = osm_coords[osm_id]
        osm_to_id[osm_id] = add_node(ox, oz, "osm")

    # Apply collected splits per OSM edge monotonically by t
    split_key_to_id: dict[str, str] = {}
    final_edges_raw: list[dict[str, Any]] = []

    for edge_idx, edge in enumerate(osm_edges):
        u_id = osm_to_id[edge["u"]]
        v_id = osm_to_id[edge["v"]]
        splits = sorted(edge_splits.get(edge_idx, []), key=lambda s: s["t"])

        chain_ids: list[str] = [u_id]
        for sp in splits:
            # Reuse previous split/endpoint node if within 0.1m
            sx, sz = sp["pt"]
            prev_node = internal_nodes[chain_ids[-1]]
            if math.hypot(sx - prev_node["x"], sz - prev_node["z"]) <= 0.1:
                if sp["promote_landmark"]:
                    prev_node["kind"] = "landmark"
                    prev_node["name"] = sp["landmark"]
                    prev_node["x"] = round(sx, 3)
                    prev_node["z"] = round(sz, 3)
                split_key_to_id[sp["split_key"]] = chain_ids[-1]
                continue

            kind = "landmark" if sp["promote_landmark"] else "plaza"
            sid = add_node(sx, sz, kind, sp["landmark"])
            split_key_to_id[sp["split_key"]] = sid
            chain_ids.append(sid)

        if len(chain_ids) > 1:
            end_node = internal_nodes[v_id]
            last_split = internal_nodes[chain_ids[-1]]
            if math.hypot(end_node["x"] - last_split["x"], end_node["z"] - last_split["z"]) <= 0.1:
                # Merge last split into endpoint if essentially coincident
                if last_split["kind"] == "landmark":
                    end_node["kind"] = "landmark"
                    end_node["name"] = last_split["name"]
                for k, mapped in list(split_key_to_id.items()):
                    if mapped == chain_ids[-1]:
                        split_key_to_id[k] = v_id
                del internal_nodes[chain_ids[-1]]
                chain_ids[-1] = v_id
            else:
                chain_ids.append(v_id)
        else:
            chain_ids.append(v_id)

        for a_id, b_id in zip(chain_ids, chain_ids[1:]):
            if a_id == b_id:
                continue
            final_edges_raw.append(
                {
                    "from": a_id,
                    "to": b_id,
                    "kind": "osm",
                    "roadName": edge["roadName"],
                }
            )

    # Create landmark nodes and plaza_connector chains
    landmark_node_ids: dict[str, str] = {}
    for info in snap_records:
        lname = info["landmark"]
        if info["mode"] == "existing_node":
            snap_id = osm_to_id[info["osm_node_id"]]
        else:
            snap_id = split_key_to_id[info["split_key"]]

        if info["mode"] == "promoted_split":
            landmark_node_ids[lname] = snap_id
            continue

        snap_node = internal_nodes[snap_id]
        if math.hypot(info["lx"] - snap_node["x"], info["lz"] - snap_node["z"]) <= 0.1 and not info["waypoints"]:
            snap_node["kind"] = "landmark"
            snap_node["name"] = lname
            snap_node["x"] = round(info["lx"], 3)
            snap_node["z"] = round(info["lz"], 3)
            landmark_node_ids[lname] = snap_id
            continue

        prev_id = snap_id
        for wx, wz in info["waypoints"]:
            wp_id = add_node(wx, wz, "plaza")
            final_edges_raw.append({"from": prev_id, "to": wp_id, "kind": "plaza_connector", "roadName": ""})
            prev_id = wp_id

        lm_id = add_node(info["lx"], info["lz"], "landmark", lname)
        final_edges_raw.append({"from": prev_id, "to": lm_id, "kind": "plaza_connector", "roadName": ""})
        landmark_node_ids[lname] = lm_id

    # Re-number node IDs deterministically n0..nN without gaps (in case a merge removed one)
    ordered_old_ids = list(internal_nodes.keys())
    remap = {old_id: f"n{idx}" for idx, old_id in enumerate(ordered_old_ids)}

    nodes_out: list[dict[str, Any]] = []
    nodes_by_id: dict[str, dict[str, Any]] = {}
    for old_id in ordered_old_ids:
        rec = dict(internal_nodes[old_id])
        rec["id"] = remap[old_id]
        nodes_out.append(rec)
        nodes_by_id[rec["id"]] = rec

    edges_out: list[dict[str, Any]] = []
    seen_undirected: set[tuple[str, str]] = set()
    for e in final_edges_raw:
        u = remap[e["from"]]
        v = remap[e["to"]]
        if u == v:
            continue
        ekey = (min(u, v), max(u, v))
        if ekey in seen_undirected:
            continue
        seen_undirected.add(ekey)
        nu, nv = nodes_by_id[u], nodes_by_id[v]
        weight = round(math.hypot(nv["x"] - nu["x"], nv["z"] - nu["z"]), 3)
        edge_obj: dict[str, Any] = {
            "from": u,
            "to": v,
            "weight": weight,
            "kind": e["kind"],
        }
        if e["roadName"]:
            edge_obj["roadName"] = e["roadName"]
        edges_out.append(edge_obj)

    landmarks_out = {name: remap[nid] for name, nid in landmark_node_ids.items()}
    landmarks_out["start"] = landmarks_out["东门"]
    landmarks_out["globe"] = landmarks_out["东门地球仪"]
    landmarks_out["welcome"] = landmarks_out["迎新演示点"]
    if "迎新演示点" in landmarks_out:
        landmarks_out["迎新报到服务区"] = landmarks_out["迎新演示点"]
    if "竹园" in landmarks_out and "兰园宿舍区" not in landmarks_out:
        landmarks_out["兰园宿舍区"] = landmarks_out["竹园"]

    graph = {
        "version": 1,
        "coordSystem": "threejs-xz",
        "nodes": nodes_out,
        "edges": edges_out,
        "landmarks": landmarks_out,
    }
    return graph, snap_records


def astar_shortest_path(
    nodes_by_id: dict[str, dict[str, Any]],
    adj: dict[str, list[tuple[str, float]]],
    start_id: str,
    goal_id: str,
) -> tuple[list[str], float] | None:
    gx, gz = nodes_by_id[goal_id]["x"], nodes_by_id[goal_id]["z"]

    def h(nid: str) -> float:
        n = nodes_by_id[nid]
        return math.hypot(gx - n["x"], gz - n["z"])

    g_score: dict[str, float] = {start_id: 0.0}
    came_from: dict[str, str] = {}
    pq: list[tuple[float, str]] = [(h(start_id), start_id)]

    while pq:
        _, cur = heapq.heappop(pq)
        if cur == goal_id:
            path = [cur]
            while cur in came_from:
                cur = came_from[cur]
                path.append(cur)
            path.reverse()
            return path, g_score[goal_id]
        for nb, w in adj[cur]:
            tentative = g_score[cur] + w
            if tentative < g_score.get(nb, float("inf")):
                g_score[nb] = tentative
                came_from[nb] = cur
                heapq.heappush(pq, (tentative + h(nb), nb))
    return None


def verify_graph(
    graph: dict[str, Any],
    ctx: CampusOSMContext,
    expected_landmarks: dict[str, tuple[float, float]],
) -> dict[str, Any]:
    assert graph["version"] == 1, f"Expected version 1, got {graph['version']}"
    assert graph["coordSystem"] == "threejs-xz", f"Unexpected coordSystem {graph['coordSystem']}"

    nodes = graph["nodes"]
    edges = graph["edges"]
    landmarks = graph["landmarks"]

    node_ids = [n["id"] for n in nodes]
    assert len(node_ids) == len(set(node_ids)), "Duplicate node IDs detected"
    nodes_by_id = {n["id"]: n for n in nodes}

    for n in nodes:
        assert n["kind"] in {"osm", "plaza", "landmark"}, f"Invalid node kind: {n}"
        assert n["x"] == round(n["x"], 3) and n["z"] == round(n["z"], 3), f"Unrounded node coords: {n}"

    for key in list(expected_landmarks.keys()) + ["start", "globe", "welcome"]:
        assert key in landmarks, f"Missing landmark key `{key}`"
        assert landmarks[key] in nodes_by_id, f"Landmark `{key}` points to unknown node `{landmarks[key]}`"

    assert landmarks["start"] == landmarks["东门"]
    assert landmarks["globe"] == landmarks["东门地球仪"]
    assert landmarks["welcome"] == landmarks["迎新演示点"]

    for lname, (ex, ez) in expected_landmarks.items():
        lnode = nodes_by_id[landmarks[lname]]
        assert lnode["kind"] == "landmark", f"Landmark node `{lname}` has kind `{lnode['kind']}`"
        assert lnode.get("name") == lname, f"Landmark node `{lname}` name mismatch: `{lnode.get('name')}`"
        assert lnode["x"] == round(ex, 3) and lnode["z"] == round(ez, 3), (
            f"Landmark `{lname}` coords {(lnode['x'], lnode['z'])} != {(round(ex, 3), round(ez, 3))}"
        )

    adj: dict[str, list[tuple[str, float]]] = defaultdict(list)
    seen_edges: set[tuple[str, str]] = set()
    bldg_polys = [p for _, _, p in ctx.buildings]
    water_polys = [p for _, _, p in ctx.waters]
    sport_polys = [p for _, _, p in ctx.sports]

    min_osm_bldg = float("inf")
    min_osm_water = float("inf")
    min_osm_globe = float("inf")
    min_plaza_bldg = float("inf")
    min_plaza_water = float("inf")
    min_plaza_globe = float("inf")
    min_plaza_sport = float("inf")

    for e in edges:
        u, v = e["from"], e["to"]
        assert u in nodes_by_id and v in nodes_by_id, f"Edge references missing node: {e}"
        assert u != v, f"Self-loop detected: {e}"
        ekey = (min(u, v), max(u, v))
        assert ekey not in seen_edges, f"Duplicate undirected edge detected: {e}"
        seen_edges.add(ekey)
        assert e["kind"] in {"osm", "plaza_connector"}, f"Invalid edge kind: {e}"

        nu, nv = nodes_by_id[u], nodes_by_id[v]
        expected_w = round(math.hypot(nv["x"] - nu["x"], nv["z"] - nu["z"]), 3)
        assert e["weight"] == expected_w, f"Weight mismatch on {e}: expected {expected_w}"
        assert e["weight"] >= 0.1, f"Micro-edge weight < 0.1 m detected: {e}"

        ls = LineString([(nu["x"], nu["z"]), (nv["x"], nv["z"])])
        for _, _, bp in ctx.buildings:
            assert not ls.intersects(bp), f"Edge {e} intersects building!"
        for _, _, wp in ctx.waters:
            assert not ls.intersects(wp), f"Edge {e} intersects water!"
        assert not ls.intersects(ctx.globe_base), f"Edge {e} intersects globe base!"

        db = min(ls.distance(bp) for bp in bldg_polys)
        dw = min(ls.distance(wp) for wp in water_polys)
        dg = ls.distance(ctx.globe_base)
        if e["kind"] == "osm":
            min_osm_bldg = min(min_osm_bldg, db)
            min_osm_water = min(min_osm_water, dw)
            min_osm_globe = min(min_osm_globe, dg)
        else:
            ds = min(ls.distance(sp) for sp in sport_polys)
            min_plaza_bldg = min(min_plaza_bldg, db)
            min_plaza_water = min(min_plaza_water, dw)
            min_plaza_globe = min(min_plaza_globe, dg)
            min_plaza_sport = min(min_plaza_sport, ds)
            assert min(db, dw, dg) >= 0.2, (
                f"plaza_connector edge {e} intersects obstacle (b={db:.3f}, w={dw:.3f}, g={dg:.3f})"
            )

        adj[u].append((v, e["weight"]))
        adj[v].append((u, e["weight"]))

    # BFS 100% single-component reachability
    start_bfs = nodes[0]["id"]
    visited = {start_bfs}
    q = deque([start_bfs])
    while q:
        cur = q.popleft()
        for nb, _ in adj[cur]:
            if nb not in visited:
                visited.add(nb)
                q.append(nb)
    assert len(visited) == len(nodes), f"Graph not single-component: {len(visited)} / {len(nodes)} reachable"

    # A* all-pairs verification across all parsed landmark nodes
    unique_lm_names = list(expected_landmarks.keys())
    pair_count = 0
    total_path_edges = 0
    for i in range(len(unique_lm_names)):
        for j in range(i + 1, len(unique_lm_names)):
            a_name, b_name = unique_lm_names[i], unique_lm_names[j]
            res = astar_shortest_path(nodes_by_id, adj, landmarks[a_name], landmarks[b_name])
            assert res is not None, f"No A* path between {a_name} and {b_name}"
            path, total_dist = res
            assert len(path) >= 2 and total_dist > 0.0
            for p_u, p_v in zip(path, path[1:]):
                seg = LineString([(nodes_by_id[p_u]["x"], nodes_by_id[p_u]["z"]),
                                  (nodes_by_id[p_v]["x"], nodes_by_id[p_v]["z"])])
                assert not any(seg.intersects(bp) for bp in bldg_polys)
                assert not any(seg.intersects(wp) for wp in water_polys)
                assert not seg.intersects(ctx.globe_base)
            pair_count += 1
            total_path_edges += len(path) - 1

    kind_counts = Counter(n["kind"] for n in nodes)
    edge_kind_counts = Counter(e["kind"] for e in edges)

    return {
        "nodes_total": len(nodes),
        "node_kinds": dict(kind_counts),
        "edges_total": len(edges),
        "edge_kinds": dict(edge_kind_counts),
        "landmarks_total": len(landmarks),
        "bfs_reachable": len(visited),
        "astar_pairs_verified": pair_count,
        "astar_total_hops": total_path_edges,
        "min_osm_bldg_clearance_m": round(min_osm_bldg, 3),
        "min_osm_water_clearance_m": round(min_osm_water, 3),
        "min_osm_globe_clearance_m": round(min_osm_globe, 3),
        "min_plaza_bldg_clearance_m": round(min_plaza_bldg, 3),
        "min_plaza_water_clearance_m": round(min_plaza_water, 3),
        "min_plaza_globe_clearance_m": round(min_plaza_globe, 3),
        "min_plaza_sport_clearance_m": round(min_plaza_sport, 3),
    }


def main() -> int:
    parser = argparse.ArgumentParser(description="Extract and verify Three.js XZ campus road graph from OSM.")
    parser.add_argument("--verify-only", action="store_true", help="Verify existing campus-road-graph.json only.")
    args = parser.parse_args()

    build_cfg = parse_build_campus_config(BUILD_CAMPUS_PATH)
    landmarks_xz = parse_game_js_landmarks(GAME_JS_PATH)
    ctx = CampusOSMContext(OSM_PATH, build_cfg)

    print(
        f"OSM Context: buildings={len(ctx.buildings)} (courtyard_holes={ctx.courtyard_hole_count}), "
        f"waters={len(ctx.waters)}, sports={len(ctx.sports)}, globe_r={ctx.globe_radius:.3f}m"
    )

    if args.verify_only:
        graph = json.loads(OUTPUT_JSON_PATH.read_text(encoding="utf-8"))
        summary = verify_graph(graph, ctx, landmarks_xz)
        print("Verify-only PASSED:", json.dumps(summary, ensure_ascii=False))
        return 0

    osm_coords, osm_edges, comp_stats = extract_clean_osm_comp0(ctx)
    print("Comp0 Extraction:", json.dumps(comp_stats, ensure_ascii=False))

    graph, snap_records = snap_landmarks_and_build_graph(ctx, osm_coords, osm_edges, landmarks_xz)
    OUTPUT_JSON_PATH.parent.mkdir(parents=True, exist_ok=True)
    OUTPUT_JSON_PATH.write_text(json.dumps(graph, indent=2, ensure_ascii=False) + "\n", encoding="utf-8")

    summary = verify_graph(graph, ctx, landmarks_xz)
    print("Landmark Snapping:")
    for rec in snap_records:
        print(
            f"  {rec['landmark']:8s} | mode={rec['mode']:14s} | way={rec['way_id']} "
            f"({rec['roadName'] or '-'}) | snap=({rec['snap_pt'][0]:.2f}, {rec['snap_pt'][1]:.2f}) "
            f"| clr(b/w/g)=({rec['clr_b']:.2f}/{rec['clr_w']:.2f}/{rec['clr_g']:.2f})"
        )
    print("Verification PASSED:", json.dumps(summary, ensure_ascii=False))
    print(f"Wrote {OUTPUT_JSON_PATH}")
    return 0


if __name__ == "__main__":
    sys.exit(main())
