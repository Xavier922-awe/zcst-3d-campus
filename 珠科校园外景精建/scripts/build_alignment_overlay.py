#!/usr/bin/env python3
"""Read-only alignment & visualization overlay for ZCST campus (Phase 1 SSOT)."""

from __future__ import annotations

import json
import math
import re
from pathlib import Path
from typing import Any

from PIL import Image, ImageDraw, ImageFont

ROOT = Path(__file__).resolve().parent.parent  # 珠科校园外景精建
WORKSPACE = ROOT.parent  # 人工智能导论
OSM_PATH = WORKSPACE / "珠科校园3D初版" / "campus-osm.json"
CHECK_PATH = ROOT / "逐栋外景核对.json"
MINIMAP_JSON = WORKSPACE / "珠小科迎新问答" / "game" / "assets" / "campus-minimap.json"
MINIMAP_WEBP = WORKSPACE / "珠小科迎新问答" / "game" / "assets" / "campus-minimap.webp"
GAME_JS_PATH = WORKSPACE / "珠小科迎新问答" / "game" / "game.js"
SSOT_JSON_PATH = ROOT / "全校地图与实拍对齐总表.json"
OUT_PNG = ROOT / "全校楼栋编号与朝向标注图.png"


def load_osm_projection():
    osm_raw = json.loads(OSM_PATH.read_text(encoding="utf-8"))["elements"]
    nodes = {e["id"]: e for e in osm_raw if e["type"] == "node"}
    ways = {e["id"]: e for e in osm_raw if e["type"] == "way"}
    rels = {e["id"]: e for e in osm_raw if e["type"] == "relation"}

    bway = ways[170564706]
    bids = bway["nodes"][:-1] if bway["nodes"][0] == bway["nodes"][-1] else bway["nodes"]
    lon0 = sum(nodes[i]["lon"] for i in bids) / len(bids)
    lat0 = sum(nodes[i]["lat"] for i in bids) / len(bids)
    lon_scale = 111319.49 * math.cos(math.radians(lat0))
    lat_scale = 110747.0

    def node_to_bl(nid: int) -> tuple[float, float]:
        n = nodes[nid]
        return ((n["lon"] - lon0) * lon_scale, (n["lat"] - lat0) * lat_scale)

    def get_polygons_bl(oid: int) -> list[list[tuple[float, float]]]:
        w = ways.get(oid)
        if w:
            pts = [node_to_bl(nid) for nid in w["nodes"] if nid in nodes]
            return [pts] if pts else []
        r = rels.get(oid)
        if r:
            polys = []
            for m in r.get("members", []):
                if m["type"] == "way" and m.get("role", "outer") == "outer" and m["ref"] in ways:
                    pts = [node_to_bl(nid) for nid in ways[m["ref"]]["nodes"] if nid in nodes]
                    if pts:
                        polys.append(pts)
            if not polys:
                for m in r.get("members", []):
                    if m["type"] == "way" and m["ref"] in ways:
                        pts = [node_to_bl(nid) for nid in ways[m["ref"]]["nodes"] if nid in nodes]
                        if pts:
                            polys.append(pts)
            return polys
        return []

    return {
        "lon0": lon0,
        "lat0": lat0,
        "lon_scale": lon_scale,
        "lat_scale": lat_scale,
        "nodes": nodes,
        "ways": ways,
        "rels": rels,
        "get_polygons_bl": get_polygons_bl,
    }


def parse_campus_locations(game_js_text: str) -> list[dict[str, Any]]:
    # Parse const start, globe, welcome
    consts = {
        "start": (326.0, 626.0),
        "globe": (282.0, 610.0),
        "welcome": (242.0, 595.0),
    }
    m_arr = re.search(r"const CAMPUS_LOCATIONS\s*=\s*\[(.*?)\n\];", game_js_text, re.S)
    if not m_arr:
        return []
    body = m_arr.group(1)
    # Split by top-level object blocks
    items = []
    for block in re.split(r"\n\s*\},\s*\n\s*\{", body):
        m_id = re.search(r'id:\s*"([^"]+)"', block)
        m_name = re.search(r'name:\s*"([^"]+)"', block)
        m_cat = re.search(r'category:\s*"([^"]+)"', block)
        if not (m_id and m_name):
            continue
        pos = None
        m_pos_vec = re.search(r"position:\s*new THREE\.Vector3\(\s*([-\d.]+)\s*,\s*([-\d.]+)\s*,\s*([-\d.]+)\s*\)", block)
        m_pos_var = re.search(r"position:\s*(start|globe|welcome)", block)
        if m_pos_vec:
            pos = (float(m_pos_vec.group(1)), float(m_pos_vec.group(3)))
        elif m_pos_var:
            pos = consts[m_pos_var.group(1)]

        anchor = pos
        m_anc = re.search(r"anchor:\s*\{\s*x:\s*([-\d.]+)\s*,\s*z:\s*([-\d.]+)\s*\}", block)
        if m_anc:
            anchor = (float(m_anc.group(1)), float(m_anc.group(2)))

        facing = None
        m_fac = re.search(r"facing:\s*\{\s*x:\s*([-\d.]+)\s*,\s*z:\s*([-\d.]+)\s*\}", block)
        m_fac_var = re.search(r"facing:\s*(start|globe|welcome)", block)
        if m_fac:
            facing = (float(m_fac.group(1)), float(m_fac.group(2)))
        elif m_fac_var:
            facing = consts[m_fac_var.group(1)]

        items.append({
            "id": m_id.group(1),
            "name": m_name.group(1),
            "category": m_cat.group(1) if m_cat else "",
            "pos_xz": pos,
            "anchor_xz": anchor,
            "facing_xz": facing,
        })
    return items


MANUAL_BUILDINGS = [
    {
        "osm_id": "manual_hongyi_liujiao",
        "official_name": "弘毅楼（第六教学楼）",
        "threejs_center": [562.0, -468.0],
        "blender_center": [562.0, 468.0, 0.0],
        "box_size": [94.0, 46.0],
        "u_vec": [0.72, 0.694],
        "entrance_vec_xz": [0.694, 0.72],  # facing SE toward lawn & basketball court
        "status": "verified",
    },
    {
        "osm_id": "manual_track_grandstand",
        "official_name": "田径场看台（白色张拉膜大棚）",
        "threejs_center": [-772.0, 745.0],
        "blender_center": [-772.0, -745.0, 0.0],
        "box_size": [14.2, 136.0],
        "u_vec": [1.0, 0.0],
        "entrance_vec_xz": [1.0, 0.0],  # facing East toward track pitch
        "status": "needs_fix",
    },
    {
        "osm_id": "manual_east_gate",
        "official_name": "东门门楼",
        "threejs_center": [326.0, 626.0],
        "blender_center": [326.0, -626.0, 0.0],
        "box_size": [8.0, 26.0],
        "u_vec": [0.92, -0.39],
        "entrance_vec_xz": [0.92, 0.39],  # facing ESE toward 金海东路
        "status": "verified",
    },
]


def load_font(size: int) -> ImageFont.FreeTypeFont | ImageFont.ImageFont:
    for p in (
        r"C:\Windows\Fonts\msyhbd.ttc",
        r"C:\Windows\Fonts\msyh.ttc",
        r"C:\Windows\Fonts\simhei.ttf",
    ):
        if Path(p).exists():
            return ImageFont.truetype(p, size)
    return ImageFont.load_default()


def draw_arrow(draw: ImageDraw.ImageDraw, x0: float, y0: float, dx: float, dy: float, length: float, color=(235, 35, 35), width=4):
    norm = math.hypot(dx, dy)
    if norm < 1e-6:
        return
    ux, uy = dx / norm, dy / norm
    x1, y1 = x0 + ux * length, y0 + uy * length
    draw.line([(x0, y0), (x1, y1)], fill=color, width=width)
    # Arrowhead
    ah = 11.0
    aw = 6.0
    px, py = -uy, ux
    p_left = (x1 - ux * ah + px * aw, y1 - uy * ah + py * aw)
    p_right = (x1 - ux * ah - px * aw, y1 - uy * ah - py * aw)
    draw.polygon([(x1, y1), p_left, p_right], fill=color)


def main():
    proj = load_osm_projection()
    check_list = json.loads(CHECK_PATH.read_text(encoding="utf-8"))
    mm_meta = json.loads(MINIMAP_JSON.read_text(encoding="utf-8"))
    locations = parse_campus_locations(GAME_JS_PATH.read_text(encoding="utf-8"))

    # Optional SSOT metadata if already generated
    ssot_bmap = {}
    if SSOT_JSON_PATH.exists():
        ssot_data = json.loads(SSOT_JSON_PATH.read_text(encoding="utf-8"))
        for b in ssot_data.get("buildings", []):
            ssot_bmap[str(b["osm_id"])] = b

    SCALE = 2  # 4096 x 4096 crisp overlay
    W = mm_meta["width"] * SCALE
    H = mm_meta["height"] * SCALE
    base_img = Image.open(MINIMAP_WEBP).convert("RGBA").resize((W, H), Image.Resampling.LANCZOS)
    overlay = Image.new("RGBA", (W, H), (0, 0, 0, 0))
    draw = ImageDraw.Draw(overlay)

    def xz_to_px(tx: float, tz: float) -> tuple[float, float]:
        px = (tx - mm_meta["minX"]) / mm_meta["span"] * W
        py = (tz - mm_meta["minZ"]) / mm_meta["span"] * H
        return (px, py)

    font_id = load_font(15)
    font_name = load_font(17)
    font_poi = load_font(18)
    font_title = load_font(34)
    font_legend = load_font(20)

    status_colors = {
        "verified": (46, 204, 113, 255),
        "needs_fix": (255, 159, 26, 255),
        "unverified": (180, 190, 200, 255),
    }

    # 1. Draw all 92 OSM buildings
    for b in check_list:
        oid = b["osm_id"]
        polys_bl = proj["get_polygons_bl"](oid)
        if not polys_bl:
            continue
        rec = ssot_bmap.get(str(oid), {})
        status = rec.get("alignment_status", "unverified")
        col = status_colors.get(status, (180, 190, 200, 255))
        label_name = rec.get("official_name") or b["name"]

        all_pts_xz = []
        for poly in polys_bl:
            pts_xz = [(bx, -by) for bx, by in poly]
            all_pts_xz.extend(pts_xz)
            pts_px = [xz_to_px(tx, tz) for tx, tz in pts_xz]
            if len(pts_px) >= 3:
                draw.polygon(pts_px, outline=col, width=3)

        cx = sum(p[0] for p in all_pts_xz) / len(all_pts_xz)
        cz = sum(p[1] for p in all_pts_xz) / len(all_pts_xz)
        px, py = xz_to_px(cx, cz)

        # Entrance red arrow if available in SSOT
        ent = rec.get("main_entrance_facing", {})
        vec = ent.get("unit_vector_xz") if isinstance(ent, dict) else None
        if vec and len(vec) == 2 and (abs(vec[0]) + abs(vec[1]) > 0.01):
            draw_arrow(draw, px, py, vec[0], vec[1], length=42, color=(240, 30, 30, 255), width=4)

        # Compact label
        short_label = f"{oid}\n{label_name}"
        bbox = draw.multiline_textbbox((px, py), short_label, font=font_id, anchor="mm")
        pad = 3
        draw.rectangle(
            [bbox[0] - pad, bbox[1] - pad, bbox[2] + pad, bbox[3] + pad],
            fill=(15, 22, 34, 175),
            outline=(col[0], col[1], col[2], 190),
            width=1,
        )
        draw.multiline_text((px, py), short_label, font=font_id, fill=(245, 248, 255, 255), anchor="mm", align="center")

    # 2. Draw manual buildings
    for mb in MANUAL_BUILDINGS:
        tx, tz = mb["threejs_center"]
        px, py = xz_to_px(tx, tz)
        col = status_colors.get(mb["status"], (46, 204, 113, 255))
        draw.ellipse([px - 14, py - 14, px + 14, py + 14], outline=(255, 255, 255, 255), fill=(col[0], col[1], col[2], 140), width=3)
        ex, ez = mb["entrance_vec_xz"]
        draw_arrow(draw, px, py, ex, ez, length=48, color=(240, 30, 30, 255), width=4)
        lbl = f"[手工]{mb['official_name']}"
        bbox = draw.textbbox((px, py - 24), lbl, font=font_name, anchor="mm")
        draw.rectangle([bbox[0] - 4, bbox[1] - 3, bbox[2] + 4, bbox[3] + 3], fill=(20, 30, 48, 210), outline=col, width=2)
        draw.text((px, py - 24), lbl, font=font_name, fill=(255, 240, 180, 255), anchor="mm")

    # 3. Draw 26 CAMPUS_LOCATIONS POIs
    for idx, loc in enumerate(locations, 1):
        if not loc["pos_xz"]:
            continue
        tx, tz = loc["pos_xz"]
        px, py = xz_to_px(tx, tz)
        # Cyan diamond marker
        r = 11
        pts = [(px, py - r), (px + r, py), (px, py + r), (px - r, py)]
        draw.polygon(pts, fill=(0, 229, 255, 230), outline=(10, 20, 30, 255), width=2)
        poi_lbl = f"P{idx:02d}:{loc['name']}"
        bbox = draw.textbbox((px, py + 18), poi_lbl, font=font_poi, anchor="mm")
        draw.rectangle([bbox[0] - 4, bbox[1] - 2, bbox[2] + 4, bbox[3] + 2], fill=(0, 45, 75, 215), outline=(0, 229, 255, 230), width=1)
        draw.text((px, py + 18), poi_lbl, font=font_poi, fill=(180, 250, 255, 255), anchor="mm")

    # 4. Title & Legend
    draw.rectangle([30, 30, 1280, 240], fill=(12, 18, 28, 220), outline=(210, 180, 100, 255), width=3)
    draw.text((54, 48), "珠海科技学院（ZCST）全校楼栋编号、正门朝向与 26 POI 对齐标注图", font=font_title, fill=(255, 245, 210, 255))
    draw.text((54, 100), "图例：绿框=已核实(verified)  橙框=需修正/误匹配(needs_fix)  灰框=待核实(unverified)", font=font_legend, fill=(230, 235, 245, 255))
    draw.text((54, 136), "红色箭头=已确认正门朝向  青色菱形 P01-P26=game.js CAMPUs_LOCATIONS 传送点", font=font_legend, fill=(180, 240, 255, 255))
    draw.text((54, 172), f"投影基准: campus-osm.json (lon0={proj['lon0']:.6f}, lat0={proj['lat0']:.6f}) ↔ minimap span={mm_meta['span']}m", font=font_legend, fill=(190, 200, 215, 255))

    out = Image.alpha_composite(base_img, overlay).convert("RGB")
    out.save(OUT_PNG, optimize=True)
    print(f"Saved {OUT_PNG} ({out.size}), OSM={len(check_list)}, Manual={len(MANUAL_BUILDINGS)}, POIs={len(locations)}")


if __name__ == "__main__":
    main()
