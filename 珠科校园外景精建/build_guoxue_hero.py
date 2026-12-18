"""Standalone high-detail architectural & bamboo foliage builder for 国学院片区:
- 国学院教学楼（正心楼, osm_id: 20125195）
- 国际交流中心（学术交流中心, osm_id: 20125186）
- 国学院湖畔与院落翠竹林（alpha-cutout 叶片卡高精竹林，替代低模球体竹丛）

Enforces strict 2D clearance from all nearby OSM road edges (丹桂路等) so no
building geometry ever overlaps roads, bakes raycasted vertex AO (COLOR_0) on
buildings, and exports Draco-compressed WebP GLB to:
    珠小科迎新问答/game/assets/buildings/guoxue_building.glb

Run:
    blender -b --python-exit-code 1 --python build_guoxue_hero.py
"""

from __future__ import annotations

import json
import math
import random
from pathlib import Path

import bpy
import bmesh
import numpy as np
from mathutils import Matrix, Vector
from mathutils.bvhtree import BVHTree

ROOT = Path(__file__).parent
OSM_PATH = ROOT.parent / "珠科校园3D初版" / "campus-osm.json"
OUT_DIR = ROOT.parent / "珠小科迎新问答" / "game" / "assets" / "buildings"
OUT_GLB = OUT_DIR / "guoxue_building.glb"
REPORT_JSON = ROOT / "guoxue_hero_report.json"

ORIGIN_LON = 113.39896452439022
ORIGIN_LAT = 22.055417480487804


# ------------------------------------------------------------------------------
# 1. OSM Road Clearance Checker
# ------------------------------------------------------------------------------
def load_nearby_road_segments(origin_lon: float, origin_lat: float) -> list[tuple[int, float, Vector, Vector]]:
    data = json.loads(OSM_PATH.read_text(encoding="utf-8"))["elements"]
    nodes = {r["id"]: r for r in data if r["type"] == "node"}
    sx = 111319.49 * math.cos(math.radians(origin_lat))

    def pos(nid: int) -> Vector:
        n = nodes[nid]
        return Vector(((n["lon"] - origin_lon) * sx, (n["lat"] - origin_lat) * 110747.0))

    segs: list[tuple[int, float, Vector, Vector]] = []
    for r in data:
        hw = r.get("tags", {}).get("highway")
        if r["type"] != "way" or hw not in {"residential", "secondary", "primary", "unclassified"}:
            continue
        half_w = 4.5 if hw in {"primary", "secondary"} else 3.5
        pts = [pos(nid) for nid in r["nodes"] if nid in nodes]
        for a, b in zip(pts, pts[1:]):
            if (-720 <= a.x <= -280 or -720 <= b.x <= -280) and (-600 <= a.y <= -100 or -600 <= b.y <= -100):
                segs.append((r["id"], half_w, a, b))
    return segs


def min_edge_clearance(px: float, py: float, road_segs: list[tuple[int, float, Vector, Vector]]) -> tuple[float, int | None, Vector | None]:
    p = Vector((px, py))
    md = 1e9
    rid = None
    best_closest = None
    best_hw = 3.5
    for id_, hw, a, b in road_segs:
        ab = b - a
        l2 = ab.length_squared
        t = max(0.0, min(1.0, (p - a).dot(ab) / l2)) if l2 > 1e-9 else 0.0
        closest = a + ab * t
        d = (p - closest).length - hw
        if d < md:
            md = d
            rid = id_
            best_closest = closest
            best_hw = hw
    return md, rid, (best_closest, best_hw) if best_closest is not None else None


# ------------------------------------------------------------------------------
# 2. Procedural PBR & Alpha-Cutout Bamboo Leaf Texture Synthesis
# ------------------------------------------------------------------------------
def _make_image(name: str, w: int, h: int, rgba: np.ndarray, colorspace: str = "sRGB") -> bpy.types.Image:
    img = bpy.data.images.new(name, width=w, height=h, alpha=True, float_buffer=False)
    img.colorspace_settings.name = colorspace
    img.pixels.foreach_set(np.clip(rgba, 0.0, 1.0).astype(np.float32).ravel())
    img.pack()
    return img


def _height_to_normal(height: np.ndarray, strength: float = 2.0) -> np.ndarray:
    gy, gx = np.gradient(height)
    nx = -gx * strength
    ny = -gy * strength
    nz = np.ones_like(height)
    norm = np.sqrt(nx * nx + ny * ny + nz * nz) + 1e-8
    h, w = height.shape
    out = np.ones((h, w, 4), dtype=np.float32)
    out[..., 0] = 0.5 + 0.5 * (nx / norm)
    out[..., 1] = 0.5 + 0.5 * (ny / norm)
    out[..., 2] = 0.5 + 0.5 * (nz / norm)
    return out


def _make_bamboo_leaf_rgba(size: int = 512) -> np.ndarray:
    """Synthesize a crisp alpha-cutout bamboo leaf cluster card texture."""
    rgba = np.zeros((size, size, 4), dtype=np.float32)
    yy, xx = np.mgrid[0:size, 0:size].astype(np.float32) / size
    rng = np.random.default_rng(20125195)

    # Central slender twig + side twigs
    def draw_segment(x0, y0, x1, y1, width, col):
        vx, vy = x1 - x0, y1 - y0
        l2 = vx * vx + vy * vy + 1e-8
        t = np.clip(((xx - x0) * vx + (yy - y0) * vy) / l2, 0.0, 1.0)
        dx = xx - (x0 + t * vx)
        dy = yy - (y0 + t * vy)
        dist = np.sqrt(dx * dx + dy * dy)
        mask = dist < width
        rgba[mask, 0] = col[0]
        rgba[mask, 1] = col[1]
        rgba[mask, 2] = col[2]
        rgba[mask, 3] = 1.0

    draw_segment(0.50, 0.04, 0.50, 0.88, 0.008, (0.20, 0.36, 0.14))
    for sy, tx, ty in ((0.25, 0.24, 0.44), (0.32, 0.76, 0.52), (0.50, 0.22, 0.70), (0.56, 0.78, 0.76), (0.72, 0.34, 0.90), (0.74, 0.66, 0.92)):
        draw_segment(0.50, sy, tx, ty, 0.005, (0.22, 0.40, 0.15))

    # Draw ~28 pointed lanceolate bamboo leaves
    anchors = [
        (0.24, 0.44, -2.55, 0.22), (0.28, 0.41, -2.15, 0.20), (0.22, 0.48, -2.85, 0.19),
        (0.76, 0.52, -0.55, 0.22), (0.72, 0.48, -0.95, 0.20), (0.78, 0.56, -0.25, 0.19),
        (0.22, 0.70, -2.50, 0.21), (0.26, 0.66, -2.05, 0.19), (0.20, 0.74, -2.85, 0.18),
        (0.78, 0.76, -0.60, 0.21), (0.74, 0.72, -1.05, 0.19), (0.80, 0.80, -0.25, 0.18),
        (0.34, 0.90, -2.25, 0.19), (0.40, 0.88, -1.85, 0.18), (0.30, 0.88, -2.65, 0.17),
        (0.66, 0.92, -0.85, 0.19), (0.60, 0.90, -1.25, 0.18), (0.70, 0.89, -0.45, 0.17),
        (0.50, 0.88, -1.57, 0.20), (0.47, 0.82, -1.75, 0.18), (0.53, 0.82, -1.39, 0.18),
        (0.38, 0.34, -2.35, 0.18), (0.62, 0.38, -0.78, 0.18), (0.42, 0.60, -2.10, 0.17),
        (0.58, 0.62, -1.00, 0.17), (0.50, 0.48, -1.45, 0.16),
    ]
    for ax, ay, ang, length in anchors:
        ca, sa = math.cos(ang), math.sin(ang)
        lx = (xx - ax) * ca + (yy - ay) * sa
        ly = -(xx - ax) * sa + (yy - ay) * ca
        u = lx / length
        half_w = 0.028 * np.power(np.maximum(0.0, np.sin(np.clip(u, 0.0, 1.0) * math.pi)), 0.75)
        leaf_mask = (u >= 0.0) & (u <= 1.0) & (np.abs(ly) <= half_w)
        shade = rng.uniform(0.86, 1.12)
        tip_tint = 0.08 * np.clip(u[leaf_mask], 0.0, 1.0)
        r_c = np.clip((0.15 + tip_tint * 0.7) * shade, 0.05, 0.45)
        g_c = np.clip((0.46 + tip_tint) * shade, 0.22, 0.72)
        b_c = np.clip((0.14 + tip_tint * 0.2) * shade, 0.05, 0.32)
        # Subtle midrib highlight
        midrib = np.abs(ly[leaf_mask]) < 0.0025
        rgba[leaf_mask, 0] = np.where(midrib, r_c * 1.18, r_c)
        rgba[leaf_mask, 1] = np.where(midrib, g_c * 1.14, g_c)
        rgba[leaf_mask, 2] = np.where(midrib, b_c * 1.10, b_c)
        rgba[leaf_mask, 3] = 1.0

    return rgba


def build_pbr_materials() -> dict[str, bpy.types.Material]:
    rng = np.random.default_rng(20125186)
    mats: dict[str, bpy.types.Material] = {}

    def wire_pbr(
        name: str,
        size: int,
        base_rgba: np.ndarray | None,
        height: np.ndarray | None,
        rough_val: np.ndarray | float,
        base_color=(0.8, 0.8, 0.8, 1.0),
        metallic: float = 0.0,
        normal_strength: float = 1.8,
        emissive: tuple[float, float, float] | None = None,
        emissive_strength: float = 0.0,
        alpha_clip: bool = False,
    ) -> bpy.types.Material:
        m = bpy.data.materials.new(name)
        m.use_nodes = True
        nt = m.node_tree
        nt.nodes.clear()
        out = nt.nodes.new("ShaderNodeOutputMaterial")
        bsdf = nt.nodes.new("ShaderNodeBsdfPrincipled")
        bsdf.inputs["Metallic"].default_value = metallic
        nt.links.new(bsdf.outputs["BSDF"], out.inputs["Surface"])

        if base_rgba is not None:
            img_b = _make_image(f"{name}_BaseColor", size, size, base_rgba, "sRGB")
            tex_b = nt.nodes.new("ShaderNodeTexImage")
            tex_b.image = img_b
            nt.links.new(tex_b.outputs["Color"], bsdf.inputs["Base Color"])
            if alpha_clip:
                nt.links.new(tex_b.outputs["Alpha"], bsdf.inputs["Alpha"])
                m.blend_method = "CLIP"
                if hasattr(m, "alpha_threshold"):
                    m.alpha_threshold = 0.35
                m.use_backface_culling = False
        else:
            bsdf.inputs["Base Color"].default_value = base_color

        if height is not None:
            norm_rgba = _height_to_normal(height, strength=normal_strength)
            img_n = _make_image(f"{name}_Normal", size, size, norm_rgba, "Non-Color")
            tex_n = nt.nodes.new("ShaderNodeTexImage")
            tex_n.image = img_n
            nmap = nt.nodes.new("ShaderNodeNormalMap")
            nmap.inputs["Strength"].default_value = 0.85
            nt.links.new(tex_n.outputs["Color"], nmap.inputs["Color"])
            nt.links.new(nmap.outputs["Normal"], bsdf.inputs["Normal"])

        if isinstance(rough_val, np.ndarray):
            rh, rw = rough_val.shape
            r_rgba = np.ones((rh, rw, 4), dtype=np.float32)
            r_rgba[..., 0] = rough_val
            r_rgba[..., 1] = rough_val
            r_rgba[..., 2] = rough_val
            img_r = _make_image(f"{name}_Roughness", rw, rh, r_rgba, "Non-Color")
            tex_r = nt.nodes.new("ShaderNodeTexImage")
            tex_r.image = img_r
            nt.links.new(tex_r.outputs["Color"], bsdf.inputs["Roughness"])
        else:
            bsdf.inputs["Roughness"].default_value = float(rough_val)

        if emissive is not None and "Emission Color" in bsdf.inputs:
            bsdf.inputs["Emission Color"].default_value = (*emissive, 1.0)
            bsdf.inputs["Emission Strength"].default_value = emissive_strength

        mats[name] = m
        return m

    # A. Chinese Jade-Green Glazed Roof Tiles (中式青瓦PBR, 256x256)
    sz = 256
    yy, xx = np.mgrid[0:sz, 0:sz]
    rib_phase = (xx % 16) / 16.0
    course_phase = (yy % 24) / 24.0
    tile_h = 0.55 * np.sin(rib_phase * math.pi) + 0.35 * (1.0 - course_phase)
    tile_h += rng.normal(0.0, 0.03, (sz, sz)).astype(np.float32)
    tile_col = np.ones((sz, sz, 4), dtype=np.float32)
    glaze_var = 0.90 + 0.14 * np.sin(rib_phase * math.pi) + rng.normal(0.0, 0.025, (sz, sz))
    tile_col[..., 0] = np.clip(0.075 * glaze_var, 0.04, 0.15)
    tile_col[..., 1] = np.clip(0.365 * glaze_var, 0.22, 0.52)
    tile_col[..., 2] = np.clip(0.245 * glaze_var, 0.15, 0.36)
    tile_rough = np.clip(0.28 + 0.10 * (1.0 - np.sin(rib_phase * math.pi)), 0.18, 0.46).astype(np.float32)
    wire_pbr("国学_中式青瓦PBR", sz, tile_col, tile_h, tile_rough, normal_strength=2.4)

    # B. Warm Terracotta Red Brick (红砖PBR, 256x256)
    row_h, col_w = 16, 32
    row_idx = yy // row_h
    x_shift = (xx + (row_idx % 2) * (col_w // 2)) % sz
    mortar = (yy % row_h < 2) | (x_shift % col_w < 2)
    brick_id = row_idx * 17 + (x_shift // col_w)
    var = 0.88 + 0.22 * ((brick_id * 37 % 100) / 100.0) + rng.normal(0.0, 0.03, (sz, sz))
    brick_col = np.ones((sz, sz, 4), dtype=np.float32)
    brick_col[..., 0] = np.where(mortar, 0.58, np.clip(0.56 * var, 0.32, 0.72))
    brick_col[..., 1] = np.where(mortar, 0.54, np.clip(0.25 * var, 0.14, 0.38))
    brick_col[..., 2] = np.where(mortar, 0.49, np.clip(0.18 * var, 0.10, 0.29))
    brick_h = np.where(mortar, 0.15, 0.82 + rng.normal(0.0, 0.04, (sz, sz))).astype(np.float32)
    brick_rough = np.where(mortar, 0.92, 0.74).astype(np.float32)
    wire_pbr("国学_红砖PBR", sz, brick_col, brick_h, brick_rough, normal_strength=2.2)

    # C. Warm Cream Stucco & Timber Colonnade (米白PBR / 暖木橙PBR, 256x256)
    stucco_n = rng.normal(0.0, 0.018, (sz, sz)).astype(np.float32)
    stucco_col = np.ones((sz, sz, 4), dtype=np.float32)
    stucco_col[..., 0] = np.clip(0.90 + stucco_n, 0.80, 0.96)
    stucco_col[..., 1] = np.clip(0.86 + stucco_n, 0.76, 0.92)
    stucco_col[..., 2] = np.clip(0.79 + stucco_n, 0.68, 0.86)
    wire_pbr("国学_米白PBR", sz, stucco_col, 0.5 + stucco_n * 2.0, 0.68, normal_strength=1.0)

    grain = 0.04 * np.sin(yy * 0.35 + rng.normal(0.0, 0.08, (sz, sz)))
    wood_col = np.ones((sz, sz, 4), dtype=np.float32)
    wood_col[..., 0] = np.clip(0.76 + grain, 0.58, 0.88)
    wood_col[..., 1] = np.clip(0.32 + grain * 0.6, 0.22, 0.44)
    wood_col[..., 2] = np.clip(0.14 + grain * 0.3, 0.08, 0.24)
    wire_pbr("国学_暖木橙PBR", sz, wood_col, 0.5 + grain * 3.0, 0.42, normal_strength=1.4)

    # D. Granite Plinth & Paving (花岗岩台基PBR, 256x256)
    gran_n = rng.normal(0.0, 0.03, (sz, sz)).astype(np.float32)
    seam = (yy % 64 < 2) | (xx % 64 < 2)
    gran_col = np.ones((sz, sz, 4), dtype=np.float32)
    gran_col[..., 0] = np.where(seam, 0.42, np.clip(0.64 + gran_n, 0.50, 0.76))
    gran_col[..., 1] = np.where(seam, 0.41, np.clip(0.62 + gran_n, 0.48, 0.74))
    gran_col[..., 2] = np.where(seam, 0.39, np.clip(0.59 + gran_n, 0.46, 0.71))
    wire_pbr("国学_花岗岩台基PBR", sz, gran_col, np.where(seam, 0.25, 0.75 + gran_n), 0.76, normal_strength=1.6)

    # E. Glass, Mullions, Backing, Bamboo Leaf Cards & Culms
    wire_pbr("外景 · 通透蓝幕墙窗_Emissive_Window", 64, None, None, 0.08, base_color=(0.14, 0.34, 0.48, 1.0), metallic=0.18, emissive=(0.18, 0.36, 0.52), emissive_strength=0.22)
    wire_pbr("国学_深灰铝框", 64, None, None, 0.34, base_color=(0.18, 0.20, 0.23, 1.0), metallic=0.68)
    wire_pbr("国学_室内暗影", 64, None, None, 0.90, base_color=(0.06, 0.08, 0.11, 1.0), metallic=0.0)
    wire_pbr("国学_竹竿绿", 64, None, None, 0.52, base_color=(0.24, 0.48, 0.18, 1.0), metallic=0.0)

    leaf_rgba = _make_bamboo_leaf_rgba(512)
    wire_pbr("国学_翠竹叶卡", 512, leaf_rgba, None, 0.58, metallic=0.0, alpha_clip=True)

    return mats


# ------------------------------------------------------------------------------
# 3. Solid Architectural BMesh Builder
# ------------------------------------------------------------------------------
class ArchMeshBuilder:
    def __init__(self, mats: dict[str, bpy.types.Material]):
        self.bm = bmesh.new()
        self.mat_list = list(mats.values())
        self.mat_idx = {k: i for i, k in enumerate(mats.keys())}
        self.uv_layer = self.bm.loops.layers.uv.new("UVMap")

    def add_box(
        self,
        center_xy: Vector,
        u: Vector,
        v: Vector,
        w_u: float,
        d_v: float,
        h: float,
        z0: float,
        mat_name: str,
        bevel: float = 0.0,
    ) -> None:
        hw, hd = w_u * 0.5, d_v * 0.5
        c = Vector((center_xy.x, center_xy.y, 0.0))
        u3 = Vector((u.x, u.y, 0.0)).normalized()
        v3 = Vector((v.x, v.y, 0.0)).normalized()
        pts = [
            c - u3 * hw - v3 * hd + Vector((0, 0, z0)),
            c + u3 * hw - v3 * hd + Vector((0, 0, z0)),
            c + u3 * hw + v3 * hd + Vector((0, 0, z0)),
            c - u3 * hw + v3 * hd + Vector((0, 0, z0)),
            c - u3 * hw - v3 * hd + Vector((0, 0, z0 + h)),
            c + u3 * hw - v3 * hd + Vector((0, 0, z0 + h)),
            c + u3 * hw + v3 * hd + Vector((0, 0, z0 + h)),
            c - u3 * hw + v3 * hd + Vector((0, 0, z0 + h)),
        ]
        vs = [self.bm.verts.new(p) for p in pts]
        mi = self.mat_idx[mat_name]
        faces = []
        for idx_tuple in [(0, 3, 2, 1), (4, 5, 6, 7), (0, 1, 5, 4), (1, 2, 6, 5), (2, 3, 7, 6), (3, 0, 4, 7)]:
            f = self.bm.faces.new([vs[i] for i in idx_tuple])
            f.material_index = mi
            faces.append(f)
        if bevel > 0.0:
            edges = list({e for f in faces for e in f.edges})
            bmesh.ops.bevel(self.bm, geom=edges, offset=bevel, segments=1, affect="EDGES", clamp_overlap=True)

    def add_gable_roof(
        self,
        center_xy: Vector,
        ridge_u: Vector,
        span_u: float,
        span_v: float,
        z_eave: float,
        ridge_h: float,
        eave_overhang: float = 0.85,
        tile_mat: str = "国学_中式青瓦PBR",
        eave_mat: str = "国学_米白PBR",
        gable_mat: str = "国学_米白PBR",
    ) -> None:
        """Build a solid Chinese pitched gable roof with overhanging eaves & ridge cap."""
        u3 = Vector((ridge_u.x, ridge_u.y, 0.0)).normalized()
        v3 = Vector((-u3.y, u3.x, 0.0))
        c = Vector((center_xy.x, center_xy.y, 0.0))
        hu = span_u * 0.5 + eave_overhang
        hv = span_v * 0.5 + eave_overhang

        # Overhanging cornice slab
        self.add_box(center_xy, u3.xy, v3.xy, span_u + eave_overhang * 2.0, span_v + eave_overhang * 2.0, 0.28, z_eave - 0.14, eave_mat, bevel=0.02)

        # Pitched roof prism (6 verts)
        z0 = z_eave + 0.14
        zr = z0 + ridge_h
        pts = [
            c - u3 * hu - v3 * hv + Vector((0, 0, z0)),
            c + u3 * hu - v3 * hv + Vector((0, 0, z0)),
            c + u3 * hu + v3 * hv + Vector((0, 0, z0)),
            c - u3 * hu + v3 * hv + Vector((0, 0, z0)),
            c - u3 * hu + Vector((0, 0, zr)),
            c + u3 * hu + Vector((0, 0, zr)),
        ]
        vs = [self.bm.verts.new(p) for p in pts]
        mi_tile = self.mat_idx[tile_mat]
        mi_gable = self.mat_idx[gable_mat]

        for idx_t, mi in [
            ((0, 3, 2, 1), mi_gable),
            ((0, 1, 5, 4), mi_tile),
            ((2, 3, 4, 5), mi_tile),
            ((0, 4, 3), mi_gable),
            ((1, 2, 5), mi_gable),
        ]:
            f = self.bm.faces.new([vs[i] for i in idx_t])
            f.material_index = mi

        # Ridge beam cap
        self.add_box(center_xy, u3.xy, v3.xy, span_u + eave_overhang * 2.05, 0.42, 0.26, zr - 0.04, eave_mat, bevel=0.02)

    def add_recessed_facade(
        self,
        p0: Vector,
        p1: Vector,
        out_n: Vector,
        z_bot: float,
        z_top: float,
        n_floors: int = 4,
        bay_w: float = 3.6,
        pier_mat: str = "国学_红砖PBR",
        spandrel_mat: str = "国学_米白PBR",
        timber_ground: bool = True,
    ) -> None:
        seg = p1 - p0
        length = seg.length
        if length < 2.2:
            return
        u = seg.normalized()
        out_n = out_n.normalized()
        fl_h = (z_top - z_bot) / n_floors
        n_bays = max(2, round(length / bay_w))
        step = length / n_bays

        # Horizontal red-brick spandrel bands + recessed 1.55m strip windows + 1F jade-tile eaves gallery (matching 21.jpg)
        mid = (p0 + p1) * 0.5
        for fl in range(n_floors):
            fz0 = z_bot + fl * fl_h
            win_z0 = fz0 + 1.05
            win_z1 = fz0 + fl_h - 0.65
            win_h = max(1.1, win_z1 - win_z0)
            # Lower red-brick apron + cream sill
            self.add_box(mid + out_n * 0.04, u, out_n, length + 0.08, 0.34, 0.95, fz0, pier_mat)
            self.add_box(mid + out_n * 0.08, u, out_n, length + 0.14, 0.38, 0.12, fz0 + 0.95, spandrel_mat)
            # Upper red-brick lintel
            self.add_box(mid + out_n * 0.04, u, out_n, length + 0.08, 0.34, 0.65, win_z1, pier_mat)
            # Recessed dark backing + glass strip
            self.add_box(mid - out_n * 0.24, u, out_n, length - 0.5, 0.08, win_h, win_z0, "国学_室内暗影")
            self.add_box(mid - out_n * 0.12, u, out_n, length - 0.5, 0.05, win_h, win_z0, "外景 · 通透蓝幕墙窗_Emissive_Window")
            if fl == 0 and timber_ground:
                self.add_box(mid + out_n * 0.95, u, out_n, length + 0.2, 0.34, 0.30, fz0 + fl_h - 0.28, "国学_暖木橙PBR")
                # 1-story jade-green glazed tile eaves gallery (21.jpg)
                self.add_box(mid + out_n * 1.15, u, out_n, length + 0.6, 2.2, 0.16, fz0 + fl_h - 0.04, "国学_中式青瓦PBR", bevel=0.02)

        # Vertical piers + fine window mullions
        for i in range(n_bays + 1):
            px = p0 + u * (i * step)
            pw = 0.56 if (i == 0 or i == n_bays) else 0.42
            self.add_box(px + out_n * 0.08, u, out_n, pw, 0.42, z_top - z_bot, z_bot, pier_mat, bevel=0.02)
            if timber_ground and i < n_bays:
                col_p = p0 + u * ((i + 0.5) * step) + out_n * 0.95
                self.add_box(col_p, u, out_n, 0.32, 0.32, fl_h - 0.25, z_bot, "国学_暖木橙PBR", bevel=0.02)
            if i < n_bays:
                for sub_m in (0.33, 0.67):
                    mc = p0 + u * ((i + sub_m) * step) - out_n * 0.09
                    self.add_box(mc, u, out_n, 0.07, 0.10, z_top - z_bot, z_bot, "国学_深灰铝框")

    def apply_box_uvs(self, scale: float = 0.25) -> None:
        self.bm.normal_update()
        for f in self.bm.faces:
            n = f.normal
            ax, ay, az = abs(n.x), abs(n.y), abs(n.z)
            for lp in f.loops:
                co = lp.vert.co
                if az >= ax and az >= ay:
                    lp[self.uv_layer].uv = (co.x * scale, co.y * scale)
                elif ax >= ay:
                    lp[self.uv_layer].uv = (co.y * scale, co.z * scale)
                else:
                    lp[self.uv_layer].uv = (co.x * scale, co.z * scale)

    def bake_vertex_ao(self, samples: int = 8, max_dist: float = 4.5) -> None:
        self.bm.normal_update()
        bvh = BVHTree.FromBMesh(self.bm)
        col_layer = self.bm.loops.layers.color.new("Col")
        dirs = []
        for s in range(samples):
            phi = 2.0 * math.pi * s / samples
            elev = 0.45 + 0.45 * ((s % 2) * 0.5)
            dirs.append(Vector((math.cos(phi) * math.cos(elev), math.sin(phi) * math.cos(elev), math.sin(elev))).normalized())

        z_up = Vector((0.0, 0.0, 1.0))
        vert_ao = {}
        for v in self.bm.verts:
            vn = v.normal
            if vn.length_squared < 1e-6:
                vert_ao[v.index] = 1.0
                continue
            rot = z_up.rotation_difference(vn.normalized())
            occ = 0.0
            origin = v.co + vn.normalized() * 0.04
            for d in dirs:
                rd = rot @ d
                hit_loc, _, _, dist = bvh.ray_cast(origin, rd, max_dist)
                if hit_loc is not None:
                    occ += max(0.0, 1.0 - dist / max_dist)
            vert_ao[v.index] = max(0.56, 1.0 - 0.42 * (occ / samples))

        for f in self.bm.faces:
            for lp in f.loops:
                a = vert_ao[lp.vert.index]
                lp[col_layer] = (a, a, a, 1.0)

    def clamp_off_roads(self, road_segs: list[tuple[int, float, Vector, Vector]], min_clear: float = 0.55) -> int:
        clamped = 0
        for v in self.bm.verts:
            p2 = Vector((v.co.x, v.co.y))
            for _ in range(10):
                worst_pen = 0.0
                worst_closest = None
                worst_req = 0.0
                for _, hw, a, b in road_segs:
                    ab = b - a
                    l2 = ab.length_squared
                    t = max(0.0, min(1.0, (p2 - a).dot(ab) / l2)) if l2 > 1e-9 else 0.0
                    closest = a + ab * t
                    req = hw + min_clear
                    pen = req - (p2 - closest).length
                    if pen > worst_pen:
                        worst_pen = pen
                        worst_closest = closest
                        worst_req = req
                if worst_pen <= 0.0:
                    break
                diff = p2 - worst_closest
                nrm = diff.normalized() if diff.length > 1e-6 else Vector((1.0, 0.0))
                p2 = worst_closest + nrm * worst_req
            if abs(p2.x - v.co.x) > 1e-5 or abs(p2.y - v.co.y) > 1e-5:
                v.co.x = p2.x
                v.co.y = p2.y
                clamped += 1
        return clamped

    def to_object(self, name: str, road_segs: list[tuple[int, float, Vector, Vector]]) -> bpy.types.Object:
        clamped = self.clamp_off_roads(road_segs, min_clear=0.55)
        if clamped:
            print(f"[GuoxueHero] {name}: clamped {clamped} edge verts off OSM roads")
        self.apply_box_uvs()
        self.bake_vertex_ao(samples=8, max_dist=4.5)
        mesh = bpy.data.meshes.new(name)
        self.bm.to_mesh(mesh)
        self.bm.free()
        for m in self.mat_list:
            mesh.materials.append(m)
        ob = bpy.data.objects.new(name, mesh)
        bpy.context.scene.collection.objects.link(ob)
        return ob


# ------------------------------------------------------------------------------
# 4. Bamboo Leaf-Card Grove Builder (Alpha-Cutout Cards, Zero Low-Poly Balls)
# ------------------------------------------------------------------------------
def build_bamboo_grove(mats: dict[str, bpy.types.Material], road_segs: list[tuple[int, float, Vector, Vector]]) -> bpy.types.Object:
    bm = bmesh.new()
    uv_layer = bm.loops.layers.uv.new("UVMap")
    mat_list = [mats["国学_竹竿绿"], mats["国学_翠竹叶卡"]]

    pond_c = Vector((-403.7, -198.9))
    b_rng = random.Random(711)
    candidates: list[tuple[float, float]] = []
    for ai in range(38):
        ang = math.radians(128.0 + (ai / 38.0) * 165.0)
        r_b = b_rng.uniform(47.0, 56.5)
        candidates.append((pond_c.x + math.cos(ang) * r_b, pond_c.y + math.sin(ang) * r_b))
    for _ in range(280):
        bx = b_rng.uniform(-675.0, -395.0)
        by = b_rng.uniform(-425.0, -145.0)
        if (bx - pond_c.x) ** 2 + (by - pond_c.y) ** 2 < 46.0 ** 2:
            continue
        candidates.append((bx, by))

    def inside_buildings(x: float, y: float) -> bool:
        # Exclude 20125195 (正心楼) & 20125186 (国际交流中心) footprints + 2.5m margin
        if -581.0 <= x <= -487.0 and -506.0 <= y <= -380.0:
            return True
        if -507.0 <= x <= -431.0 and -291.0 <= y <= -218.0:
            return True
        return False

    spawned = 0
    for bx, by in candidates:
        if spawned >= 125:
            break
        if inside_buildings(bx, by):
            continue
        d_road, _, _ = min_edge_clearance(bx, by, road_segs)
        if d_road < 2.2:
            continue
        spawned += 1
        sc = b_rng.uniform(0.85, 1.25)
        yaw = b_rng.uniform(0.0, 2.0 * math.pi)
        cy, sy = math.cos(yaw), math.sin(yaw)

        # 5 slender segmented bamboo culms + 12 angled alpha-cutout leaf cards per clump
        for ox, oy, h_c in ((-0.36, -0.22, 7.6), (0.34, -0.16, 8.2), (-0.14, 0.35, 6.9), (0.28, 0.30, 7.4), (0.0, 0.0, 8.6)):
            wx = bx + (ox * cy - oy * sy) * sc
            wy = by + (ox * sy + oy * cy) * sc
            hc = h_c * sc * b_rng.uniform(0.92, 1.12)
            # Slender hexagonal culm
            res = bmesh.ops.create_cone(
                bm, cap_ends=False, cap_tris=False, segments=5,
                radius1=0.055 * sc, radius2=0.025 * sc, depth=hc,
                matrix=Matrix.Translation((wx, wy, hc * 0.5)),
            )
            for v in res["verts"]:
                for f in v.link_faces:
                    f.material_index = 0
                    for lp in f.loops:
                        lp[uv_layer].uv = (0.5, lp.vert.co.z * 0.15)

            # 3 crossed/tilted leaf cards on upper 55% of each culm
            for cz_frac, card_w, card_h in ((0.58, 1.55, 1.45), (0.78, 1.75, 1.65), (0.96, 1.45, 1.40)):
                cz = hc * cz_frac
                c_ang = b_rng.uniform(0.0, math.pi)
                tilt = b_rng.uniform(0.22, 0.45)
                u_c = Vector((math.cos(c_ang), math.sin(c_ang), 0.0))
                n_c = Vector((-u_c.y, u_c.x, tilt)).normalized()
                v_c = n_c.cross(u_c).normalized()
                hw = card_w * 0.5 * sc
                hh = card_h * 0.5 * sc
                ctr = Vector((wx, wy, cz))
                pts = [
                    ctr - u_c * hw - v_c * hh,
                    ctr + u_c * hw - v_c * hh,
                    ctr + u_c * hw + v_c * hh,
                    ctr - u_c * hw + v_c * hh,
                ]
                qvs = [bm.verts.new(p) for p in pts]
                f = bm.faces.new(qvs)
                f.material_index = 1
                uvs = [(0.0, 0.0), (1.0, 0.0), (1.0, 1.0), (0.0, 1.0)]
                for lp, uv_val in zip(f.loops, uvs):
                    lp[uv_layer].uv = uv_val

    bm.normal_update()
    mesh = bpy.data.meshes.new("国学院翠竹 · 叶片卡高精竹林")
    bm.to_mesh(mesh)
    bm.free()
    for m in mat_list:
        mesh.materials.append(m)
    ob = bpy.data.objects.new("国学院翠竹 · 叶片卡高精竹林", mesh)
    bpy.context.scene.collection.objects.link(ob)
    print(f"[GuoxueHero] Built {spawned} fine leaf-card bamboo clumps")
    return ob


# ------------------------------------------------------------------------------
# 5. Build 国学院教学楼 (20125195) & 国际交流中心 (20125186)
# ------------------------------------------------------------------------------
def build_guoxue_hero() -> None:
    bpy.ops.wm.read_factory_settings(use_empty=True)
    road_segs = load_nearby_road_segments(ORIGIN_LON, ORIGIN_LAT)
    assert len(road_segs) > 0, "No nearby OSM road segments found!"
    mats = build_pbr_materials()

    # ------------------------------------------------------------------
    # Building 1: 国学院教学楼（正心楼, 20125195）
    # ------------------------------------------------------------------
    b1 = ArchMeshBuilder(mats)
    # Exact OSM axis along West wing (-538.53, -396.88) -> (-568.38, -459.04)
    u_gx = Vector((-568.38 - (-538.53), -459.04 - (-396.88))).normalized()  # SSW (-0.433, -0.902)
    v_gx = Vector((-u_gx.y, u_gx.x))  # ESE (0.902, -0.433)
    c_gx = Vector((-534.31, -443.00))

    def gx_pt(lu: float, lv: float) -> Vector:
        return c_gx + u_gx * lu + v_gx * lv

    z_gx = 15.8
    # Wings in (lu0, lu1, lv0, lv1, ridge_along_u)
    gx_wings = [
        (-52.5, 42.5, -20.8, -6.6, True),   # West long wing
        (-52.5, 42.5, 6.6, 20.8, True),     # East long wing (facing lake boardwalk)
        (-28.5, -20.5, -6.6, 6.6, False),  # North courtyard cross-bridge
        (23.5, 45.5, -14.5, 14.5, False),  # South main hall linking both wings
    ]
    for lu0, lu1, lv0, lv1, ridge_u in gx_wings:
        uc = 0.5 * (lu0 + lu1)
        vc = 0.5 * (lv0 + lv1)
        wu = lu1 - lu0
        dv = lv1 - lv0
        ctr = gx_pt(uc, vc)
        b1.add_box(ctr, u_gx, v_gx, wu + 0.5, dv + 0.5, 0.90, 0.0, "国学_花岗岩台基PBR", bevel=0.03)
        b1.add_box(ctr, u_gx, v_gx, wu - 0.5, dv - 0.5, z_gx - 0.9, 0.9, "国学_红砖PBR")
        b1.add_gable_roof(ctr, u_gx if ridge_u else v_gx, wu if ridge_u else dv, dv if ridge_u else wu, z_gx, 3.8, eave_overhang=0.95)

    # Recessed fenestration & timber colonnades on key perimeter walls of 20125195
    gx_facades = [
        (gx_pt(-52.5, -20.8), gx_pt(42.5, -20.8), -v_gx, True),   # West outer
        (gx_pt(42.5, 20.8), gx_pt(-52.5, 20.8), v_gx, True),     # East outer (lakeside)
        (gx_pt(-52.5, 20.8), gx_pt(-52.5, 6.6), -u_gx, False),   # North-east gable end
        (gx_pt(-52.5, -6.6), gx_pt(-52.5, -20.8), -u_gx, False), # North-west gable end
        (gx_pt(45.5, -14.5), gx_pt(45.5, 14.5), u_gx, True),     # South main entrance face
        (gx_pt(-18.0, -6.6), gx_pt(22.0, -6.6), v_gx, True),     # Inner courtyard west wall
        (gx_pt(22.0, 6.6), gx_pt(-18.0, 6.6), -v_gx, True),      # Inner courtyard east wall
    ]
    for p0, p1, fn, tg in gx_facades:
        b1.add_recessed_facade(p0, p1, fn, 0.90, z_gx - 0.25, n_floors=4, bay_w=3.8, timber_ground=tg)

    ob_gx = b1.to_object("国学院教学楼（正心楼）· 高精独立建筑", road_segs)

    # ------------------------------------------------------------------
    # Building 2: 国际交流中心（学术交流中心, 20125186）
    # ------------------------------------------------------------------
    b2 = ArchMeshBuilder(mats)
    # Back NW edge: (-455.32, -221.7) -> (-504.17, -254.44)
    u_ic = Vector((-504.17 - (-455.32), -254.44 - (-221.7))).normalized()  # (-0.831, -0.557)
    v_ic = Vector((-u_ic.y, u_ic.x))  # SE toward lake & plaza (0.557, -0.831)
    c_ic = Vector((-471.5, -251.5))

    def ic_pt(lu: float, lv: float) -> Vector:
        return c_ic + u_ic * lu + v_ic * lv

    z_ic = 12.6
    # Main 3-story courtyard hall
    b2.add_box(ic_pt(0.0, 0.0), u_ic, v_ic, 56.0, 26.0, 0.85, 0.0, "国学_花岗岩台基PBR", bevel=0.03)
    b2.add_box(ic_pt(0.0, 0.0), u_ic, v_ic, 54.8, 24.8, z_ic - 0.85, 0.85, "国学_红砖PBR")
    b2.add_gable_roof(ic_pt(0.0, 0.0), u_ic, 55.2, 25.2, z_ic, 3.6, eave_overhang=0.90)

    # Symmetrical flanking gable wings facing SE plaza
    for sx in (-17.5, 17.5):
        wp = ic_pt(sx, 12.0)
        b2.add_box(wp, u_ic, v_ic, 13.6, 8.4, 0.85, 0.0, "国学_花岗岩台基PBR", bevel=0.02)
        b2.add_box(wp, u_ic, v_ic, 13.0, 7.8, z_ic - 0.85, 0.85, "国学_米白PBR")
        b2.add_gable_roof(wp, v_ic, 8.2, 13.4, z_ic, 3.4, eave_overhang=0.75)
        b2.add_recessed_facade(ic_pt(sx - 6.2, 15.9), ic_pt(sx + 6.2, 15.9), v_ic, 0.85, z_ic - 0.2, n_floors=3, bay_w=3.2, pier_mat="国学_红砖PBR", timber_ground=True)

    # Central orange-red timber Chinese gatehouse portico facing SE plaza
    port_p = ic_pt(0.0, 15.5)
    b2.add_box(port_p, u_ic, v_ic, 16.2, 9.5, 0.55, 0.0, "国学_花岗岩台基PBR", bevel=0.02)
    b2.add_box(port_p - v_ic * 0.6, u_ic, v_ic, 14.8, 7.2, 5.4, 0.55, "国学_暖木橙PBR")
    b2.add_box(port_p - v_ic * 0.5, u_ic, v_ic, 10.0, 0.12, 4.2, 0.9, "外景 · 通透蓝幕墙窗_Emissive_Window")
    for cx_p in (-6.2, -2.6, 2.6, 6.2):
        b2.add_box(ic_pt(cx_p, 19.2), u_ic, v_ic, 0.68, 0.68, 5.4, 0.55, "国学_暖木橙PBR", bevel=0.02)
        b2.add_box(ic_pt(cx_p, 19.2), u_ic, v_ic, 1.05, 1.05, 0.55, 0.0, "国学_花岗岩台基PBR", bevel=0.02)
    b2.add_gable_roof(port_p, u_ic, 15.8, 10.6, 6.0, 3.3, eave_overhang=0.85, eave_mat="国学_暖木橙PBR", gable_mat="国学_暖木橙PBR")

    # Back & side recessed facades of 20125186
    b2.add_recessed_facade(ic_pt(-27.4, -12.4), ic_pt(27.4, -12.4), -v_ic, 0.85, z_ic - 0.2, n_floors=3, bay_w=3.8, timber_ground=False)
    b2.add_recessed_facade(ic_pt(-27.4, 12.4), ic_pt(-27.4, -12.4), -u_ic, 0.85, z_ic - 0.2, n_floors=3, bay_w=3.8, timber_ground=False)
    b2.add_recessed_facade(ic_pt(27.4, -12.4), ic_pt(27.4, 12.4), u_ic, 0.85, z_ic - 0.2, n_floors=3, bay_w=3.8, timber_ground=False)

    ob_ic = b2.to_object("国际交流中心（学术交流中心）· 高精独立建筑", road_segs)

    # ------------------------------------------------------------------
    # Bamboo Leaf-Card Grove
    # ------------------------------------------------------------------
    ob_bamboo = build_bamboo_grove(mats, road_segs)

    # ------------------------------------------------------------------
    # Strict Road Clearance Verification on Buildings
    # ------------------------------------------------------------------
    min_c = 1e9
    worst_pt = None
    worst_rid = None
    violations = 0
    for ob in (ob_gx, ob_ic):
        mw = ob.matrix_world
        for v in ob.data.vertices:
            p = mw @ v.co
            d, rid, _ = min_edge_clearance(p.x, p.y, road_segs)
            if d < min_c:
                min_c = d
                worst_pt = (round(p.x, 2), round(p.y, 2))
                worst_rid = rid
            if d < 0.3:
                violations += 1

    print(f"[RoadClearance] Guoxue min_edge_clearance={min_c:.2f}m at {worst_pt} (road {worst_rid}), violations(<0.3m)={violations}")
    assert violations == 0, f"Guoxue road clearance violation: min={min_c:.2f}m at road {worst_rid}"

    # ------------------------------------------------------------------
    # Export Standalone Draco WebP GLB
    # ------------------------------------------------------------------
    OUT_DIR.mkdir(parents=True, exist_ok=True)
    export_set = {ob_gx, ob_ic, ob_bamboo}
    for o in bpy.context.scene.objects:
        o.select_set(o in export_set)

    params = bpy.ops.export_scene.gltf.get_rna_type().properties
    options = dict(
        filepath=str(OUT_GLB),
        export_format="GLB",
        export_extras=True,
        export_cameras=False,
        export_lights=False,
        export_animations=False,
        export_apply=True,
        use_selection=True,
    )
    if "export_image_format" in params:
        options["export_image_format"] = "WEBP"
    if "export_image_quality" in params:
        options["export_image_quality"] = 85
    if "export_draco_mesh_compression_enable" in params:
        options["export_draco_mesh_compression_enable"] = True
    if "export_draco_mesh_compression_level" in params:
        options["export_draco_mesh_compression_level"] = 6
    if "export_draco_position_quantization" in params:
        options["export_draco_position_quantization"] = 14
    if "export_draco_normal_quantization" in params:
        options["export_draco_normal_quantization"] = 10
    if "export_draco_texcoord_quantization" in params:
        options["export_draco_texcoord_quantization"] = 12

    assert bpy.ops.export_scene.gltf(**options) == {"FINISHED"}

    glb_bytes = OUT_GLB.stat().st_size
    report = {
        "building": "国学院片区（正心楼 + 国际交流中心 + 叶片卡翠竹林）",
        "glb_path": str(OUT_GLB),
        "glb_mb": round(glb_bytes / (1024 * 1024), 3),
        "vertices": sum(len(o.data.vertices) for o in export_set),
        "faces": sum(len(o.data.polygons) for o in export_set),
        "min_road_edge_clearance_m": round(min_c, 2),
        "nearest_road_id": worst_rid,
        "road_violations_under_0_3m": violations,
    }
    REPORT_JSON.write_text(json.dumps(report, ensure_ascii=False, indent=2), encoding="utf-8")
    print("[GuoxueHero] Exported:", json.dumps(report, ensure_ascii=False))


def build_cultural_stage3():
    """Run after prepare_hero_facades.py --stage3. Preserve the existing site vegetation."""
    import sys
    sys.path.insert(0,str(ROOT))
    import prepare_hero_facades as photo
    from build_extra_hero import new_builder,edge_frames,GLASS,FRAME,BASE,X,Y,Z
    bpy.ops.wm.read_factory_settings(use_empty=True)
    plans=json.loads((photo.S3/'plans.json').read_text('utf8'))
    names={'zhengxin':'正心楼','exchange':'国际交流中心','health':'健康学院','pavilion':'国学院景观阁'}
    for key in photo.CULTURE:
        arch=new_builder(key,['brick','stone','tile'],'tile')
        box=arch.add_box
        if key=='pavilion':
            c=Vector((-330,-144.5,0))
            # Seven open galleries. Each roof sector pitches down and rises at its corners.
            for floor in range(7):
                z=.38+floor*3.26
                radius=4.18-.12*floor
                box(c,X,Y,2*radius,2*radius,.32,z,'stone')
                box(c,X,Y,2*radius-2.15,2*radius-2.15,2.78,z+.31,'brick')
                for side in range(4):
                    u=[X,Y,-X,-Y][side]
                    n=u.cross(Z)
                    for j in range(-2,3):
                        box(c+n*(radius-.28)+u*j*(radius-.38)/2,u,n,.22,.22,2.68,z+.31,'oak')
                    box(c+n*(radius-1.02),u,n,2*radius-2.65,.16,1.84,z+.7,GLASS)
                    for j in range(19):
                        box(c+n*(radius-.09)+u*((j-9)*(radius-.13)/9),u,n,.065,.075,.91,z+.32,'timber')
                    box(c+n*(radius-.09),u,n,2*radius,.12,.11,z+1.19,'oak')
                    for j in range(13):
                        box(c+n*(radius-.97)+u*((j-6)*(radius-1.37)/6),u,n,.075,.08,1.94,z+.67,'timber')
                    box(c+n*(radius-.26),u,n,2*radius+.48,.58,.27,z+2.69,'oak')
                    eave=5 if floor==6 else radius+.76
                    for j in range(16):
                        def point(t):
                            p=c+n*eave+u*(eave*t)
                            return (p.x,p.y,.07+.52*abs(t)**4)
                        p,q=point(j/8-1),point((j+1)/8-1)
                        arch.prism([p,q,(c.x,c.y,3.58 if floor==6 else 1.48)],z+2.91,.14,'tile',
                                   'cap' if floor==6 else 'tile')
                        arch.beam(Vector(p)+Z*(z+2.91),Vector(q)+Z*(z+2.91),.095,.115,'jade')
                    tip=c+(n+u)*eave+Z*(z+3.56)
                    arch.beam(tip,tip+(u+n)*.29+Z*.39,.145,.145,'jade')
            box(c,X,Y,.22,.22,1.27,26.34,'gold')
        else:
            plan=plans[key]
            floors={'zhengxin':4,'health':5,'exchange':2}[key]
            top=.53+floors*3.86
            for tri in plan['triangles']:
                arch.prism([(x,y,0.) for x,y,_ in tri],.53,.49,BASE)
                arch.prism(tri,top,.23,'tile','cap')
                # Raised seams along opposing roof crests.
                for p,q in zip(tri,tri[1:]+tri[:1]):
                    if min(p[2],q[2])>3.19 and p<q and (Vector(p)-Vector(q)).length>.15:
                        arch.beam(Vector(p)+Z*top,Vector(q)+Z*top,.23,.22,'jade')
            for ring,i,a,u,n,L in edge_frames(plan):
                def put(t,y,w,d,h,z,m):
                    box(a+u*t+n*y,u,n,w,d,h,z,m)
                put(L/2,0,L,.39,.42,top-.54,'timber')
                put(L/2,.25,L+.19,.91,.12,top-.15,'jade')
                if L<5.5:
                    put(L/2,0,L,.35,top-.74,.53,'brick')
                    continue
                for side in (-1,1):
                    corner=a+u*(0 if side==-1 else L)+n*.64+Z*top
                    arch.beam(corner-u*side*1.75,corner+u*side*.32+Z*.4,.16,.19,'jade')
                count=max(1,round(L/4.75))
                w=L/count
                for f in range(floors):
                    z=.53+f*3.86
                    put(L/2,0,L,.52,.83,z,'brick' if f else 'stone')
                    put(L/2,0,L,.42,.66,z+3.2,'stone')
                    put(L/2,.28,L,.42,.14,z+3.24,'timber')
                    for j in range(count):
                        t=(j+.5)*w
                        if j%5==0 and count>3:
                            put(t,0,w,.49,2.37,z+.83,'brick')
                            continue
                        put(t,-.21,w,.14,2.37,z+.83,GLASS)
                        for k in range(1,7):
                            put(t+w*(k/7-.5),-.095,.064,.11,2.37,z+.83,'timber')
                        for h in (1.28,2.69,2.98):
                            put(t,-.08,w,.12,.061,z+h,'oak')
                for j in range(count+1):
                    put(j*w,.12,.45,.72,top-.77,.53,'brick' if j%3==0 else 'stone')
                    if not ring and L>19:
                        put(j*w,.86,.24,.23,top-.29,.02,'oak')
                        put(j*w,.86,.37,.36,.61,.04,BASE)
                        put(j*w,.81,.61,.7,.29,top-.72,'timber')
                if L>19 and not ring:
                    for f in range(1,floors):
                        z=.53+3.86*f
                        put(L/2,.58,L,1.17,.15,z,'stone')
                        put(L/2,1.06,L,.11,.14,z+1.16,'oak')
                        for j in range(count*7):
                            put((j+.5)*w/7,1.06,.054,.07,1.14,z+.07,'timber')
                # Two gable returns and the projecting orange timber gatehouse.
                if key=='exchange' and i==25:
                    for centre,span,rise in [(L*.25,13.,3.7),(L*.75,13.,3.7),(L*.5,16.,4.2)]:
                        portal=centre==L*.5
                        z=6.32 if portal else top
                        for side in (-1,1):
                            put(centre+side*span*.39,.95,.67,.68,z,.05,'stone')
                            p=a+u*centre+n*.86+Z*(z+rise)
                            q=a+u*(centre+side*span*.5)+n*.86+Z*z
                            arch.beam(p,q,.28,.98,'oak' if portal else 'jade')
                            arch.beam(p-Z*.43,q-Z*.43,.19,.77,'timber')
                            for j in range(18):
                                put(centre+side*span*(j+.5)/36,.46,span/36,.52,
                                    rise*(1-(j+.5)/18),z,'oak' if portal else 'stone')
                        put(centre,.87,span,.67,.4,z-.24,'timber')
                        if portal:
                            put(centre,.59,8.5,.22,5.5,.53,GLASS)
                            for j in range(9):put(centre+(j-4)*1.03,.76,.12,.12,5.4,.53,'oak')
        ob=arch.finish(names[key]+' · 湖畔精建')
        ob['osm_id']=photo.S3_IDS[key]
    photo.export_glb(OUT_GLB)

if __name__ == "__main__":
    build_cultural_stage3()
