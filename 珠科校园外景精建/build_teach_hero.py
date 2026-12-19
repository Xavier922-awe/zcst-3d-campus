"""High-detail hero builder for 珠海科技学院 教学楼群（明德 / 博文 / 至善）.

Typology taken from the site photo (2026-12 实拍, 教学楼群视角):
- 5 层，1~2 层红褐色砖砌基座，3 层以上浅米白涂料 + 每层连续横向窗带 + 水平遮阳挑檐
- 底层柱廊、竖向分格柱、屋顶白色楼梯/电梯出屋面小体块 + 不锈钢水箱
- 立面严格沿 OSM 真实轮廓逐边生成，天然不会压路 / 越出地基

Run:
    blender -b --python build_teach_hero.py -- [--only mingde] [--no-ao]
"""

from __future__ import annotations

import json
import math
import sys
from pathlib import Path

import bpy
import bmesh
import numpy as np
from mathutils import Matrix, Vector
from mathutils.bvhtree import BVHTree

HERE = Path(__file__).resolve().parent
ROOT = HERE.parent


def resolve_osm() -> Path:
    cands = [
        HERE / "珠科校园3D初版__campus-osm.json",
        HERE / "campus-osm.json",
        ROOT / "珠科校园3D初版" / "campus-osm.json",
    ]
    for c in cands:
        if c.exists():
            return c
    raise FileNotFoundError("campus-osm.json not found: " + ", ".join(str(c) for c in cands))


def resolve_out_dir() -> Path:
    cands = [
        ROOT / "repo" / "珠小科迎新问答" / "game" / "assets" / "buildings",
        ROOT / "珠小科迎新问答" / "game" / "assets" / "buildings",
        HERE / "out",
    ]
    for c in cands:
        if c.exists():
            return c
    cands[-1].mkdir(parents=True, exist_ok=True)
    return cands[-1]


OSM_PATH = resolve_osm()
OUT_DIR = resolve_out_dir()

ORIGIN_LON = 113.39896452439022
ORIGIN_LAT = 22.055417480487804
SX = 111319.49 * math.cos(math.radians(ORIGIN_LAT))
SY = 110747.0

# center 取自《全校地图与实拍对齐总表》threejs_center（x, z），换回 Blender 平面 (x, y=-z)。
# 与本脚本 xy() 推算存在数米级偏差，以总表为准，建完后整体平移对齐底座模型。
# zones: (name, style, lo, hi) —— zone_mode="axis" 时 lo/hi 为主轴投影归一化区间；
# zone_mode="anchor" 时按距锚点角度最近归属（lo/hi 为锚点角度，单位度）。
BUILDINGS = {
    "mingde": dict(
        osm_id=9241371, name="明德楼", floors=6, out="mingde_building.glb",
        center=(0.03, -357.97), zone_mode="axis",
        zones=[("C", "mingde_orange", 0.00, 0.36), ("B", "mingde_orange", 0.36, 0.66),
               ("A", "mingde_greige", 0.66, 1.01)],
    ),
    "bowen": dict(
        osm_id=633679400, name="博文楼", floors=5, out="bowen_building.glb",
        center=(63.30, -116.33), zone_mode="axis",
        zones=[("D", "bowen", 0.00, 0.50), ("E", "bowen", 0.50, 1.01)],
    ),
    "zhishan": dict(
        osm_id=1306620026, name="至善楼", floors=4, out="zhishan_building.glb",
        center=(147.13, -368.63), zone_mode="anchor",
        anchor_pt=(157.0, -287.0),  # NE 尖端（I区）
        zones=[("F", "fins", -135.0, 0.0), ("G", "stripe", -80.0, 0.0),
               ("H", "brickgrid", 20.0, 0.0), ("I", "stripe", 83.0, 0.0)],
    ),
}

STYLE_FN: dict = {}  # filled after facade functions defined


# ---------------------------------------------------------------- geometry io
def load_osm() -> tuple[list[dict], dict[int, dict], dict[int, dict]]:
    data = json.loads(OSM_PATH.read_text(encoding="utf-8"))["elements"]
    nodes = {r["id"]: r for r in data if r.get("type") == "node"}
    ways = {r["id"]: r for r in data if r.get("type") == "way"}
    return data, nodes, ways


def xy(lon: float, lat: float) -> tuple[float, float]:
    return ((lon - ORIGIN_LON) * SX, (lat - ORIGIN_LAT) * SY)


def polygon_for(osm_id: int, nodes, ways, data) -> list[list[tuple[float, float]]]:
    """Return list of rings (outer rings only), each as [(x,y), ...]."""
    el = next((e for e in data if e["id"] == osm_id), None)
    if el is None:
        raise KeyError(f"osm id {osm_id} not found")

    rings: list[list[tuple[float, float]]] = []
    if el["type"] == "way":
        pts = [xy(nodes[n]["lon"], nodes[n]["lat"]) for n in el.get("nodes", []) if n in nodes]
        if len(pts) >= 3:
            rings.append(pts)
    else:
        for m in el.get("members", []):
            if m.get("type") != "way" or m.get("role") == "inner":
                continue
            w = ways.get(m["ref"])
            if not w:
                continue
            pts = [xy(nodes[n]["lon"], nodes[n]["lat"]) for n in w.get("nodes", []) if n in nodes]
            if len(pts) >= 3:
                rings.append(pts)
    if not rings:
        raise ValueError(f"no outer ring for {osm_id}")
    return rings


def dedupe(pts: list[tuple[float, float]], eps: float = 0.35) -> list[tuple[float, float]]:
    out: list[tuple[float, float]] = []
    for p in pts:
        if not out or (abs(p[0] - out[-1][0]) + abs(p[1] - out[-1][1])) > eps:
            out.append(p)
    if len(out) > 1 and (abs(out[0][0] - out[-1][0]) + abs(out[0][1] - out[-1][1])) < eps:
        out.pop()
    return out


def signed_area(pts: list[tuple[float, float]]) -> float:
    a = 0.0
    for i in range(len(pts)):
        x0, y0 = pts[i]
        x1, y1 = pts[(i + 1) % len(pts)]
        a += x0 * y1 - x1 * y0
    return a * 0.5


def ccw(pts: list[tuple[float, float]]) -> list[tuple[float, float]]:
    return pts if signed_area(pts) > 0 else list(reversed(pts))


# ---------------------------------------------------------------- zone utils
def ring_centroid(pts: list[tuple[float, float]]) -> tuple[float, float]:
    return (sum(p[0] for p in pts) / len(pts), sum(p[1] for p in pts) / len(pts))


def ring_axis(pts: list[tuple[float, float]]) -> tuple[float, float]:
    """主轴单位向量（PCA 第一主成分）。"""
    cx, cy = ring_centroid(pts)
    n = len(pts)
    sxx = sum((p[0] - cx) ** 2 for p in pts) / n
    syy = sum((p[1] - cy) ** 2 for p in pts) / n
    sxy = sum((p[0] - cx) * (p[1] - cy) for p in pts) / n
    theta = 0.5 * math.atan2(2 * sxy, sxx - syy) if (sxx + syy) > 1e-6 else 0.0
    return (math.cos(theta), math.sin(theta))


def zone_by_axis(t: float, zones: list[tuple]) -> tuple[str, str]:
    for name, style, lo, hi in zones:
        if lo <= t < hi:
            return name, style
    return zones[-1][0], zones[-1][1]


def zone_by_anchor(mid: tuple[float, float], anchor: tuple[float, float],
                   zones: list[tuple]) -> tuple[str, str]:
    """按距锚点角度最近归属（zones 第三项为锚点角度，单位度）。"""
    ang = math.degrees(math.atan2(mid[1] - anchor[1], mid[0] - anchor[0]))
    best, bd = zones[0], 1e9
    for z in zones:
        da = abs((ang - z[2] + 180.0) % 360.0 - 180.0)
        if da < bd:
            best, bd = z, da
    return best[0], best[1]


# ---------------------------------------------------------------- materials
def _make_image(name: str, w: int, h: int, rgba: np.ndarray, colorspace: str = "sRGB"):
    img = bpy.data.images.new(name, width=w, height=h, alpha=True, float_buffer=False)
    img.colorspace_settings.name = colorspace
    img.pixels.foreach_set(rgba.astype(np.float32).ravel())
    img.pack()
    return img


def _height_to_normal(height: np.ndarray, strength: float = 2.2) -> np.ndarray:
    gx = np.roll(height, -1, axis=1) - np.roll(height, 1, axis=1)
    gy = np.roll(height, -1, axis=0) - np.roll(height, 1, axis=0)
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


def build_pbr_materials(floors: int) -> dict[str, bpy.types.Material]:
    rng = np.random.default_rng(9241371)
    mats: dict[str, bpy.types.Material] = {}

    def wire(name, albedo=None, normal=None, rough=None,
             base_color=(1, 1, 1, 1), roughness=0.8, metallic=0.0,
             uv_scale=1.0, vertex_ao=True, glass=False):
        mat = bpy.data.materials.new(name)
        mat.use_nodes = True
        nt = mat.node_tree
        nt.nodes.clear()
        out = nt.nodes.new("ShaderNodeOutputMaterial")
        bsdf = nt.nodes.new("ShaderNodeBsdfPrincipled")
        bsdf.inputs["Metallic"].default_value = metallic
        bsdf.inputs["Roughness"].default_value = roughness
        nt.links.new(bsdf.outputs["BSDF"], out.inputs["Surface"])

        tc = nt.nodes.new("ShaderNodeTexCoord")
        mp = nt.nodes.new("ShaderNodeMapping")
        mp.inputs["Scale"].default_value = (uv_scale, uv_scale, 1.0)
        nt.links.new(tc.outputs["UV"], mp.inputs["Vector"])

        if albedo is not None:
            t = nt.nodes.new("ShaderNodeTexImage")
            t.image = albedo
            nt.links.new(mp.outputs["Vector"], t.inputs["Vector"])
            col = t.outputs["Color"]
        else:
            rgb = nt.nodes.new("ShaderNodeRGB")
            rgb.outputs["Color"].default_value = base_color
            col = rgb.outputs["Color"]

        if vertex_ao:
            vc = nt.nodes.new("ShaderNodeVertexColor")
            vc.layer_name = "Col"
            mix = nt.nodes.new("ShaderNodeMix")
            mix.data_type = "RGBA"
            mix.blend_type = "MULTIPLY"
            mix.inputs["Factor"].default_value = 1.0
            nt.links.new(col, mix.inputs[6])
            nt.links.new(vc.outputs["Color"], mix.inputs[7])
            nt.links.new(mix.outputs[2], bsdf.inputs["Base Color"])
        else:
            nt.links.new(col, bsdf.inputs["Base Color"])

        if normal is not None:
            tn = nt.nodes.new("ShaderNodeTexImage")
            tn.image = normal
            nt.links.new(mp.outputs["Vector"], tn.inputs["Vector"])
            nm = nt.nodes.new("ShaderNodeNormalMap")
            nm.inputs["Strength"].default_value = 0.75
            nt.links.new(tn.outputs["Color"], nm.inputs["Color"])
            nt.links.new(nm.outputs["Normal"], bsdf.inputs["Normal"])

        if rough is not None:
            tr = nt.nodes.new("ShaderNodeTexImage")
            tr.image = rough
            nt.links.new(mp.outputs["Vector"], tr.inputs["Vector"])
            nt.links.new(tr.outputs["Color"], bsdf.inputs["Roughness"])

        if glass:
            bsdf.inputs["Roughness"].default_value = 0.08
            bsdf.inputs["Metallic"].default_value = 0.30
            if "Alpha" in bsdf.inputs:
                bsdf.inputs["Alpha"].default_value = 0.62
                mat.blend_method = "BLEND"
        mats[name] = mat
        return mat

    # 1) 橙红清水砖（明德基座/博文主墙，色值取自官方海报 #C57A49 系）
    W = H = 512
    rows, cols = 22, 8
    bh, bw = H // rows, W // cols
    yi, xi = np.mgrid[0:H, 0:W]
    row_i = yi // bh
    shift = (xi + (row_i % 2) * (bw // 2)) % W
    col_i = shift // bw
    mortar = (yi % bh < 2) | (shift % bw < 2)
    var = (((row_i * 61 + col_i * 131) % 89) / 89.0 - 0.5) * 0.07
    noise = rng.normal(0.0, 0.012, (H, W))
    alb = np.ones((H, W, 4), dtype=np.float32)
    alb[..., 0] = np.where(mortar, 0.80, np.clip(0.74 + var + noise, 0.62, 0.86))
    alb[..., 1] = np.where(mortar, 0.76, np.clip(0.46 + var * 0.6 + noise, 0.34, 0.58))
    alb[..., 2] = np.where(mortar, 0.70, np.clip(0.28 + var * 0.4 + noise, 0.18, 0.40))
    hn = np.where(mortar, 0.28, 0.84 + noise * 1.4)
    wire("教学_红褐砖PBR",
         _make_image("teach_brick_c", W, H, alb, "sRGB"),
         _make_image("teach_brick_n", W, H, _height_to_normal(hn, 2.3), "Non-Color"),
         uv_scale=0.30)

    # 1b) 明德楼橙陶土横带（实拍 #B8701F 暖橙，左翼 C/B 区主色）
    a0 = np.ones((256, 256, 4), dtype=np.float32)
    on = rng.normal(0.0, 0.012, (256, 256))
    ov = np.clip(0.72 + on, 0.60, 0.82)
    a0[..., 0] = ov
    a0[..., 1] = ov * 0.615          # → 约 (0.72, 0.44, 0.13) #B87021
    a0[..., 2] = ov * 0.185
    wire("教学_橙陶土PBR",
         _make_image("teach_orange_c", 256, 256, a0, "sRGB"),
         _make_image("teach_orange_n", 256, 256, _height_to_normal(0.86 + on * 0.6, 0.8), "Non-Color"),
         uv_scale=0.55)

    # 1c) 明德楼右翼浅灰米（实拍 #ADAA99 暖灰米，A 区主色）
    a0g = np.ones((256, 256, 4), dtype=np.float32)
    gn0 = rng.normal(0.0, 0.010, (256, 256))
    gv0 = np.clip(0.70 + gn0, 0.58, 0.80)
    a0g[..., 0] = gv0
    a0g[..., 1] = gv0 * 0.975
    a0g[..., 2] = gv0 * 0.905
    wire("教学_浅灰米PBR",
         _make_image("teach_greige_c", 256, 256, a0g, "sRGB"),
         _make_image("teach_greige_n", 256, 256, _height_to_normal(0.86 + gn0 * 0.6, 0.8), "Non-Color"),
         uv_scale=0.55)

    # 1d) 宿舍端塔赤陶鲑鱼粉（梅园/榕园实拍 #C4846A 赤陶粉橙）
    a0s = np.ones((256, 256, 4), dtype=np.float32)
    sn = rng.normal(0.0, 0.014, (256, 256))
    sv = np.clip(0.74 + sn, 0.62, 0.84)
    a0s[..., 0] = sv
    a0s[..., 1] = sv * 0.665          # → 约 (0.74, 0.49, 0.40) #BD7D66
    a0s[..., 2] = sv * 0.535
    wire("教学_赤陶塔PBR",
         _make_image("teach_salmon_c", 256, 256, a0s, "sRGB"),
         _make_image("teach_salmon_n", 256, 256, _height_to_normal(0.84 + sn * 0.7, 1.3), "Non-Color"),
         uv_scale=0.5)

    # 1e) 中式绿瓦（梅园楼梯塔金字塔绿顶）
    wire("教学_绿瓦", base_color=(0.17, 0.31, 0.17, 1.0), roughness=0.62)

    # 1f) 薄荷绿弹性涂料（敏学楼入口段 #AAE3BE 实拍）
    wire("教学_薄荷绿", base_color=(0.62, 0.86, 0.70, 1.0), roughness=0.72)

    # 2) 浅米白弹性涂料（3 层以上）
    WC = 256
    cn = rng.normal(0.0, 0.010, (WC, WC))
    yy, xx = np.mgrid[0:WC, 0:WC]
    seam = (yy % 128 < 1) | (xx % 128 < 1)
    a2 = np.ones((WC, WC, 4), dtype=np.float32)
    v = np.clip(0.86 + cn - np.where(seam, 0.03, 0.0), 0.74, 0.93)
    a2[..., 0] = v
    a2[..., 1] = v * 0.988
    a2[..., 2] = v * 0.962
    wire("教学_米白涂料PBR",
         _make_image("teach_plaster_c", WC, WC, a2, "sRGB"),
         _make_image("teach_plaster_n", WC, WC, _height_to_normal(0.85 + cn * 0.8, 1.2), "Non-Color"),
         uv_scale=0.55)

    # 3) 花岗岩台基 / 台阶
    a3 = np.ones((256, 256, 4), dtype=np.float32)
    g = np.clip(0.74 + rng.normal(0.0, 0.03, (256, 256)), 0.60, 0.88)
    a3[..., 0] = g
    a3[..., 1] = g * 0.985
    a3[..., 2] = g * 0.955
    wire("教学_花岗岩PBR",
         _make_image("teach_granite_c", 256, 256, a3, "sRGB"),
         _make_image("teach_granite_n", 256, 256, _height_to_normal(0.8 + rng.normal(0, 0.05, (256, 256)), 1.6), "Non-Color"),
         uv_scale=0.9)

    # 4) 玻璃 / 铝框 / 屋面 / 室内暗影 / 不锈钢水箱 / 白色出屋面
    wire("教学_玻璃", base_color=(0.42, 0.55, 0.62, 1.0), roughness=0.08, metallic=0.30, glass=True, vertex_ao=False)
    wire("教学_室内暗影", base_color=(0.14, 0.16, 0.18, 1.0), roughness=0.9, vertex_ao=False)
    wire("教学_深灰铝框", base_color=(0.30, 0.32, 0.34, 1.0), roughness=0.45, metallic=0.55)
    wire("教学_白色出屋面", base_color=(0.88, 0.88, 0.86, 1.0), roughness=0.72)
    wire("教学_不锈钢水箱", base_color=(0.72, 0.74, 0.76, 1.0), roughness=0.28, metallic=0.85)
    wire("教学_屋面", base_color=(0.55, 0.55, 0.53, 1.0), roughness=0.92)

    # 5) 至善楼体系：赭红褐面砖（实拍 #A5705C 赭褐）+ 暖灰挂板（#C4BFB4）+ 白窗框
    WT = 256
    tvar = np.clip(0.60 + rng.normal(0.0, 0.022, (WT, WT)), 0.48, 0.72)
    at = np.ones((WT, WT, 4), dtype=np.float32)
    at[..., 0] = tvar
    at[..., 1] = tvar * 0.68
    at[..., 2] = tvar * 0.57
    wire("教学_红褐面砖",
         _make_image("teach_terracotta_c", WT, WT, at, "sRGB"),
         _make_image("teach_terracotta_n", WT, WT,
                     _height_to_normal(0.82 + rng.normal(0, 0.05, (WT, WT)), 1.4), "Non-Color"),
         uv_scale=0.7)

    WG = 256
    gn = rng.normal(0.0, 0.008, (WG, WG))
    ag = np.ones((WG, WG, 4), dtype=np.float32)
    gv = np.clip(0.74 + gn, 0.62, 0.83)
    ag[..., 0] = gv
    ag[..., 1] = gv * 0.972          # → 约 (0.74, 0.72, 0.68) 暖灰米
    ag[..., 2] = gv * 0.918
    wire("教学_灰白挂板",
         _make_image("teach_panel_c", WG, WG, ag, "sRGB"),
         _make_image("teach_panel_n", WG, WG, _height_to_normal(0.86 + gn * 0.7, 0.9), "Non-Color"),
         uv_scale=0.8)

    wire("教学_白窗框", base_color=(0.90, 0.90, 0.88, 1.0), roughness=0.42, metallic=0.18)
    wire("教学_空调外机", base_color=(0.82, 0.83, 0.84, 1.0), roughness=0.55, metallic=0.22)
    return mats


# ---------------------------------------------------------------- mesh build
class Builder:
    def __init__(self, mats: dict[str, bpy.types.Material]):
        self.mats = mats
        self.mat_list = list(mats.values())
        self.idx = {n: i for i, n in enumerate(mats.keys())}
        self.bm = bmesh.new()

    def box(self, center: Vector, u: Vector, n: Vector, w_u: float, d_n: float,
            h_z: float, z0: float, mat: str, bevel: float = 0.0) -> None:
        u2 = Vector((u.x, u.y, 0.0)).normalized()
        n2 = Vector((n.x, n.y, 0.0)).normalized()
        m = Matrix((
            (u2.x, n2.x, 0.0, center.x),
            (u2.y, n2.y, 0.0, center.y),
            (0.0, 0.0, 1.0, z0 + h_z * 0.5),
            (0.0, 0.0, 0.0, 1.0),
        ))
        res = bmesh.ops.create_cube(self.bm, size=1.0)
        xf = m @ Matrix.Diagonal((w_u, d_n, h_z, 1.0))
        for v in res["verts"]:
            v.co = xf @ v.co
        faces = list({f for v in res["verts"] for f in v.link_faces})
        mi = self.idx[mat]
        for f in faces:
            f.material_index = mi
        if bevel > 0.004 and min(w_u, d_n, h_z) > bevel * 3.0:
            edges = list({e for f in faces for e in f.edges})
            br = bmesh.ops.bevel(self.bm, geom=edges, offset=bevel, segments=1,
                                 profile=0.5, affect="EDGES")
            for f in br.get("faces", []):
                f.material_index = mi

    def uv(self) -> None:
        layer = self.bm.loops.layers.uv.verify()
        for f in self.bm.faces:
            n = f.normal
            ax, ay, az = abs(n.x), abs(n.y), abs(n.z)
            for lp in f.loops:
                co = lp.vert.co
                if az >= ax and az >= ay:
                    lp[layer].uv = (co.x * 0.25, co.y * 0.25)
                elif ax >= ay:
                    lp[layer].uv = (co.y * 0.25, co.z * 0.25)
                else:
                    lp[layer].uv = (co.x * 0.25, co.z * 0.25)

    def bake_ao(self, samples: int = 6, max_dist: float = 4.0) -> None:
        self.bm.verts.ensure_lookup_table()
        self.bm.faces.ensure_lookup_table()
        self.bm.normal_update()
        bvh = BVHTree.FromBMesh(self.bm)
        golden = math.pi * (3.0 - math.sqrt(5.0))
        dirs = []
        for i in range(samples):
            z = (i + 0.5) / samples
            r = math.sqrt(max(0.0, 1.0 - z * z))
            th = golden * i
            dirs.append(Vector((math.cos(th) * r, math.sin(th) * r, z)).normalized())
        col = self.bm.loops.layers.color.verify()
        z_up = Vector((0.0, 0.0, 1.0))
        ao = {}
        for v in self.bm.verts:
            vn = v.normal
            if vn.length_squared < 1e-6:
                ao[v.index] = 1.0
                continue
            rot = z_up.rotation_difference(vn.normalized())
            occ = 0.0
            origin = v.co + vn.normalized() * 0.04
            for d in dirs:
                hit, _, _, dist = bvh.ray_cast(origin, rot @ d, max_dist)
                if hit is not None:
                    occ += max(0.0, 1.0 - dist / max_dist)
            ao[v.index] = max(0.58, 1.0 - 0.40 * (occ / samples))
        for f in self.bm.faces:
            for lp in f.loops:
                a = ao[lp.vert.index]
                lp[col] = (a, a, a, 1.0)

    def to_object(self, name: str, do_ao: bool = True) -> bpy.types.Object:
        self.uv()
        if do_ao:
            self.bake_ao()
        else:
            col = self.bm.loops.layers.color.verify()
            for f in self.bm.faces:
                for lp in f.loops:
                    lp[col] = (1.0, 1.0, 1.0, 1.0)
        me = bpy.data.meshes.new(name)
        self.bm.to_mesh(me)
        self.bm.free()
        for m in self.mat_list:
            me.materials.append(m)
        ob = bpy.data.objects.new(name, me)
        bpy.context.scene.collection.objects.link(ob)
        return ob


# ---------------------------------------------------------------- facade
def _punched_windows(b, a, u, nrm, L, fz, fh_f, wall_t, wall_mat, bay=2.55,
                     win_z_off=0.95, win_h_off=1.50):
    """实墙开洞窗：窗台/过梁通长 + 窗间墙分块 + 玻璃凹进窗洞内（可见凹进深度）。"""
    win_z0 = fz + win_z_off
    win_h = fh_f - win_h_off
    if win_h <= 0.8:
        b.box(a + u * (L * 0.5) + nrm * (wall_t * 0.5), u, nrm, L, wall_t, fh_f, fz, wall_mat)
        return
    mid = a + u * (L * 0.5)
    # 窗台下 / 窗上过梁（通长实墙）
    b.box(mid + nrm * (wall_t * 0.5), u, nrm, L, wall_t, win_z_off, fz, wall_mat)
    b.box(mid + nrm * (wall_t * 0.5), u, nrm, L, wall_t, win_h_off - win_h, win_z0 + win_h, wall_mat)
    nw = max(1, int(round(L / bay)))
    step = L / nw
    win_w = min(1.75, step - 0.85)
    # 窗间墙（每条边界一根，含两端）
    for k in range(nw + 1):
        p = a + u * (step * k)
        b.box(p + nrm * (wall_t * 0.5), u, nrm, step - win_w + 0.04, wall_t,
              win_h, win_z0, wall_mat)
    # 洞内玻璃 + 框（凹进 0.12 m，位于墙厚内部，洞口可见）
    for k in range(nw):
        p = a + u * (step * (k + 0.5))
        b.box(p + nrm * (wall_t * 0.5 - 0.14), u, nrm,
              win_w - 0.16, 0.05, win_h - 0.16, win_z0 + 0.08, "教学_室内暗影")
        b.box(p + nrm * (wall_t * 0.5 - 0.08), u, nrm,
              win_w - 0.16, 0.05, win_h - 0.16, win_z0 + 0.08, "教学_玻璃")
        # 砖窗台 + 砖过梁（外挑，做出窗套厚度）
        b.box(p + nrm * (wall_t * 0.5 + 0.10), u, nrm,
              win_w + 0.22, 0.42, 0.16, win_z0 - 0.06, wall_mat, bevel=0.02)
        b.box(p + nrm * (wall_t * 0.5 + 0.10), u, nrm,
              win_w + 0.22, 0.42, 0.20, win_z0 + win_h - 0.02, wall_mat, bevel=0.02)
        # 竖向铝框分格
        for t in (-0.28, 0.0, 0.28):
            mp = p + u * (t * win_w)
            b.box(mp + nrm * (wall_t * 0.5 - 0.04), u, nrm,
                  0.09, 0.14, win_h - 0.16, win_z0 + 0.08, "教学_深灰铝框")
        b.box(p + nrm * (wall_t * 0.5 - 0.04), u, nrm,
              win_w - 0.16, 0.14, 0.08,
              win_z0 + 0.08 + (win_h - 0.16) * 0.52, "教学_深灰铝框")


def _wall_ribbon(b, a, u, nrm, L, fz, fh_f, wall_t, wall_mat,
                 win_z_off=0.95, win_h_off=1.50, recess=0.28):
    """连续横带窗墙：窗台裙墙 + 窗上过梁 + 凹进玻璃带（洞口通透可见）。"""
    mid = a + u * (L * 0.5)
    win_z0 = fz + win_z_off
    win_h = fh_f - win_h_off
    b.box(mid + nrm * (wall_t * 0.5), u, nrm, L, wall_t, win_z_off, fz, wall_mat)
    b.box(mid + nrm * (wall_t * 0.5), u, nrm, L, wall_t, win_h_off - win_h,
          win_z0 + win_h, wall_mat)
    if win_h > 0.8:
        b.box(mid + nrm * (wall_t * 0.5 - recess - 0.06), u, nrm, L - 0.10, 0.05,
              win_h, win_z0, "教学_室内暗影")
        b.box(mid + nrm * (wall_t * 0.5 - recess), u, nrm, L - 0.10, 0.05,
              win_h, win_z0, "教学_玻璃")
        bays = max(2, int(round(L / 2.45)))
        for k in range(bays + 1):
            p = a + u * (L * k / bays)
            b.box(p + nrm * (wall_t * 0.5 - recess + 0.10), u, nrm, 0.11, 0.26,
                  win_h, win_z0, "教学_深灰铝框")
        b.box(mid + nrm * (wall_t * 0.5 - recess + 0.10), u, nrm, L - 0.10, 0.26,
              0.09, win_z0 + win_h * 0.52, "教学_深灰铝框")
        # 水平遮阳挑檐（窗顶外挑）
        b.box(mid + nrm * (wall_t * 0.5 + 0.34), u, nrm, L + 0.12, 0.78,
              0.16, win_z0 + win_h + 0.18, wall_mat, bevel=0.02)


def _facade_mingde(b, a, u, nrm, L, fz, fh_f, f, floors, wall_t, z_gf, wall_mat):
    """明德楼真实立面：整层连续水平窗带 + 色块墙裙（左翼橙陶土 / 右翼浅灰米），
    白色层间线脚，底层柱廊。全部楼层均为横带窗（无开洞砖窗）。"""
    win_z0 = fz + 1.08
    win_h = fh_f - 1.82
    mid = a + u * (L * 0.5)
    # 墙裙（窗下） + 窗上过梁（色块墙，实拍橙/灰米墙裙占比较高）
    b.box(mid + nrm * (wall_t * 0.5), u, nrm, L, wall_t, 1.08, fz, wall_mat)
    b.box(mid + nrm * (wall_t * 0.5), u, nrm, L, wall_t, 0.74, fz + fh_f - 0.74, wall_mat)
    if win_h > 0.7:
        # 凹进连续窗带（0.28 m，侧壁可见）
        b.box(mid + nrm * (wall_t * 0.5 - 0.34), u, nrm, L - 0.10, 0.05,
              win_h, win_z0, "教学_室内暗影")
        b.box(mid + nrm * (wall_t * 0.5 - 0.28), u, nrm, L - 0.10, 0.05,
              win_h, win_z0, "教学_玻璃")
        # 白色竖向分格（退到玻璃面，明德窗框为白色/浅铝）
        bays = max(2, int(round(L / 2.35)))
        for k in range(bays + 1):
            p = a + u * (L * k / bays)
            b.box(p + nrm * (wall_t * 0.5 - 0.18), u, nrm, 0.10, 0.24,
                  win_h, win_z0, "教学_白窗框")
        # 横向中挺
        b.box(mid + nrm * (wall_t * 0.5 - 0.18), u, nrm, L - 0.10, 0.24,
              0.08, win_z0 + win_h * 0.52, "教学_白窗框")
    # 白色层间线脚（每层窗顶外挑，明德标志性水平白线）
    b.box(mid + nrm * (wall_t * 0.5 + 0.16), u, nrm, L + 0.14, 0.50,
          0.16, fz + fh_f - 0.66, "教学_白窗框", bevel=0.02)
    # 底层柱廊（方柱用同色块，柱间玻璃退后）
    if f == 0:
        col_n = max(2, int(round(L / 4.8)))
        for k in range(col_n + 1):
            p = a + u * (L * k / col_n)
            b.box(p + nrm * (wall_t * 0.5 + 0.30), u, nrm, 0.60, 0.60, fh_f,
                  fz, wall_mat, bevel=0.03)
        b.box(mid + nrm * (wall_t * 0.5 + 0.02), u, nrm, L, 0.48, 0.34,
              fz + fh_f - 0.34, "教学_白窗框", bevel=0.02)


def facade_mingde_orange(b, a, u, nrm, L, fz, fh_f, f, floors, wall_t, z_gf):
    _facade_mingde(b, a, u, nrm, L, fz, fh_f, f, floors, wall_t, z_gf, "教学_橙陶土PBR")


def facade_mingde_greige(b, a, u, nrm, L, fz, fh_f, f, floors, wall_t, z_gf):
    _facade_mingde(b, a, u, nrm, L, fz, fh_f, f, floors, wall_t, z_gf, "教学_浅灰米PBR")


def facade_teach(b, a, u, nrm, L, fz, fh_f, f, floors, wall_t, z_gf):
    """明德/通用教学楼：砖基座开洞窗 + 上部连续窗带 + 底层柱廊。"""
    is_brick = f < 2
    wall_mat = "教学_红褐砖PBR" if is_brick else "教学_米白涂料PBR"
    if is_brick:
        _punched_windows(b, a, u, nrm, L, fz, fh_f, wall_t, wall_mat)
    else:
        _wall_ribbon(b, a, u, nrm, L, fz, fh_f, wall_t, wall_mat)
        cols = max(2, int(round(L / 5.6)))
        for k in range(cols):
            p = a + u * (L * (k + 0.5) / cols)
            b.box(p + nrm * (wall_t * 0.5 + 0.12), u, nrm, 0.42, 0.30, fh_f,
                  fz, "教学_米白涂料PBR", bevel=0.02)
    if f == 0:
        col_n = max(2, int(round(L / 4.6)))
        for k in range(col_n + 1):
            p = a + u * (L * k / col_n)
            b.box(p + nrm * (wall_t * 0.5 + 0.32), u, nrm, 0.64, 0.64, fh_f,
                  fz, "教学_米白涂料PBR", bevel=0.03)
        mid = a + u * (L * 0.5)
        b.box(mid + nrm * (wall_t * 0.5 + 0.02), u, nrm, L, 0.52, 0.36,
              fz + fh_f - 0.36, "教学_米白涂料PBR", bevel=0.02)


def facade_bowen(b, a, u, nrm, L, fz, fh_f, f, floors, wall_t, z_gf):
    """博文楼：全砖开洞窗立面，短边端墙用浅色挂板（红砖外墙+浅色端墙）。"""
    is_end = L < 14.0
    wall_mat = "教学_灰白挂板" if is_end else "教学_红褐砖PBR"
    _punched_windows(b, a, u, nrm, L, fz, fh_f, wall_t,
                     wall_mat, bay=2.6 if not is_end else 2.2)
    if f == 0 and not is_end:
        col_n = max(2, int(round(L / 5.2)))
        for k in range(col_n + 1):
            p = a + u * (L * k / col_n)
            b.box(p + nrm * (wall_t * 0.5 + 0.30), u, nrm, 0.58, 0.58, fh_f,
                  fz, "教学_灰白挂板", bevel=0.03)


def facade_fins(b, a, u, nrm, L, fz, fh_f, f, floors, wall_t, z_gf):
    """至善左翼：灰白挂板 + 竖向遮阳鳍片 + 横带窗（凹进窗洞可见）。"""
    win_z0 = fz + 1.05
    win_h = fh_f - 1.85
    _wall_ribbon(b, a, u, nrm, L, fz, fh_f, wall_t, "教学_灰白挂板",
                 win_z_off=1.05, win_h_off=1.85, recess=0.30)
    if win_h > 0.7:
        # 竖向遮阳鳍片（每 0.85 m 一根，外挑 0.34 m）
        nf = max(2, int(round(L / 0.85)))
        for k in range(nf + 1):
            p = a + u * (L * k / nf)
            b.box(p + nrm * (wall_t * 0.5 + 0.20), u, nrm, 0.15, 0.44,
                  win_h + 0.50, win_z0 - 0.25, "教学_灰白挂板", bevel=0.015)
        mid = a + u * (L * 0.5)
        b.box(mid + nrm * (wall_t * 0.5 + 0.10), u, nrm, L + 0.10, 0.52,
              0.22, fz + fh_f - 0.30, "教学_白窗框", bevel=0.02)


def facade_brickgrid(b, a, u, nrm, L, fz, fh_f, f, floors, wall_t, z_gf):
    """至善右翼：红褐面砖框架 + 大方格窗（4×3 分格）+ 菱形装饰点。"""
    win_z0 = fz + 1.00
    win_h = fh_f - 1.70
    if win_h <= 0.7:
        b.box(a + u * (L * 0.5) + nrm * (wall_t * 0.5), u, nrm, L, wall_t, fh_f, fz,
              "教学_红褐面砖")
        return
    mid = a + u * (L * 0.5)
    # 窗台下 / 窗上过梁
    b.box(mid + nrm * (wall_t * 0.5), u, nrm, L, wall_t, 1.00, fz, "教学_红褐面砖")
    b.box(mid + nrm * (wall_t * 0.5), u, nrm, L, wall_t, 0.70, win_z0 + win_h,
          "教学_红褐面砖")
    bay = 3.6
    nw = max(1, int(round(L / bay)))
    step = L / nw
    win_w = min(2.9, step - 0.75)
    # 窗间墙
    for k in range(nw + 1):
        p = a + u * (step * k)
        b.box(p + nrm * (wall_t * 0.5), u, nrm, step - win_w + 0.06, wall_t,
              win_h, win_z0, "教学_红褐面砖")
    for k in range(nw):
        p = a + u * (step * (k + 0.5))
        b.box(p + nrm * (wall_t * 0.5 - 0.14), u, nrm,
              win_w - 0.10, 0.05, win_h - 0.10, win_z0 + 0.05, "教学_室内暗影")
        b.box(p + nrm * (wall_t * 0.5 - 0.08), u, nrm,
              win_w - 0.10, 0.05, win_h - 0.10, win_z0 + 0.05, "教学_玻璃")
        # 4×3 白窗框分格
        for c in range(1, 4):
            mp = p + u * (win_w * (c / 4.0 - 0.5))
            b.box(mp + nrm * (wall_t * 0.5 - 0.02), u, nrm,
                  0.08, 0.14, win_h - 0.10, win_z0 + 0.05, "教学_白窗框")
        for r in range(1, 3):
            b.box(p + nrm * (wall_t * 0.5 - 0.02), u, nrm,
                  win_w - 0.10, 0.14, 0.08,
                  win_z0 + 0.05 + (win_h - 0.10) * r / 3.0, "教学_白窗框")
        # 面砖窗套
        b.box(p + nrm * (wall_t * 0.5 + 0.08), u, nrm,
              win_w + 0.26, 0.36, 0.15, win_z0 - 0.08, "教学_红褐面砖", bevel=0.02)
        b.box(p + nrm * (wall_t * 0.5 + 0.08), u, nrm,
              win_w + 0.26, 0.36, 0.18, win_z0 + win_h - 0.02, "教学_红褐面砖", bevel=0.02)
        # 菱形装饰（窗间墙，海报中段为橙陶土菱形）
        if k < nw - 1:
            dp = a + u * (step * (k + 1))
            b.box(dp + nrm * (wall_t * 0.5 + 0.06), u, nrm,
                  0.52, 0.14, 0.52, win_z0 + win_h * 0.45,
                  "教学_橙陶土PBR", bevel=0.04)


def facade_stripe(b, a, u, nrm, L, fz, fh_f, f, floors, wall_t, z_gf):
    """至善中段：竖条纹塔楼——灰白板条与竖向玻璃条交替。"""
    win_z0 = fz + 0.85
    win_h = fh_f - 1.35
    if win_h <= 0.7:
        b.box(a + u * (L * 0.5) + nrm * (wall_t * 0.5), u, nrm, L, wall_t, fh_f, fz,
              "教学_灰白挂板")
        return
    mid = a + u * (L * 0.5)
    # 窗台下 / 窗上过梁（通长）
    b.box(mid + nrm * (wall_t * 0.5), u, nrm, L, wall_t, 0.85, fz, "教学_灰白挂板")
    b.box(mid + nrm * (wall_t * 0.5), u, nrm, L, wall_t, 0.50, win_z0 + win_h,
          "教学_灰白挂板")
    # 交替竖条：玻璃条 0.95 m（凹进）/ 板条 0.75 m
    n_st = max(2, int(round(L / 1.70)))
    step = L / n_st
    for k in range(n_st):
        p = a + u * (step * (k + 0.30))
        b.box(p + nrm * (wall_t * 0.5 - 0.24), u, nrm,
              min(0.95, step * 0.55), 0.05, win_h, win_z0, "教学_室内暗影")
        b.box(p + nrm * (wall_t * 0.5 - 0.18), u, nrm,
              min(0.95, step * 0.55), 0.05, win_h, win_z0, "教学_玻璃")
        b.box(p + u * (step * 0.5) + nrm * (wall_t * 0.5 + 0.08), u, nrm,
              min(0.75, step * 0.45), 0.18, win_h + 1.35, fz, "教学_白窗框", bevel=0.015)
    b.box(mid + nrm * (wall_t * 0.5 + 0.02), u, nrm,
          L, 0.36, 0.20, fz + fh_f - 0.24, "教学_白窗框", bevel=0.015)
    # 橙陶土菱形装饰点（海报中段标志性橙菱形，竖条之间交错布置）
    if f >= 1:
        for k in range(n_st):
            p = a + u * (step * (k + 0.72))
            b.box(p + nrm * (wall_t * 0.5 + 0.16), u, nrm,
                  0.42, 0.12, 0.42, win_z0 + win_h * (0.30 if k % 2 == 0 else 0.62),
                  "教学_橙陶土PBR", bevel=0.05)


STYLE_FN.update({
    "mingde_orange": facade_mingde_orange,
    "mingde_greige": facade_mingde_greige,
    "teach": facade_teach,
    "bowen": facade_bowen,
    "fins": facade_fins,
    "brickgrid": facade_brickgrid,
    "stripe": facade_stripe,
})


def build_teach(key, spec, mats, do_ao):
    """Keep every surveyed notch and inner loop. Closed slabs share directed boundary edges."""
    from build_library_hero import ArchMeshBuilder
    from prepare_hero_facades import TEACH_DIR
    plan=json.loads((TEACH_DIR/(key+'.json')).read_text('utf8'))
    b=ArchMeshBuilder(mats)
    box=b.add_box
    pale, light, metal = 'ivory','porcelain','balustrade'
    dark, roof, stone = '图馆_深灰铝框','图馆_退台屋面','图馆_花岗岩台基PBR'
    glass='外景 · 通透蓝幕墙窗_Emissive_Window'
    floors=spec['floors']
    top=5.5+3.7*(floors-1)

    def slab(z,depth,mat):
        points={}
        def point(p,high):
            tag=(*p,high)
            if tag not in points:
                points[tag]=b.bm.verts.new((*p,z if high else z-depth))
            return points[tag]
        def face(vs):
            b.bm.faces.new(vs).material_index=b.mat_idx[mat]
        for tri in plan['triangles']:
            for high in (True,False):
                face([point(p,high) for p in (tri if high else tri[::-1])])
        for ring in plan['rings']:
            for p,q in zip(ring,ring[1:]+ring[:1]):
                face([point(p,False),point(q,False),point(q,True),point(p,True)])
    slab(.89,.85,stone)
    slab(top,.32,roof)

    def tower(p,u,n,width,extra,wall,glazed=True):
        h=top+extra
        box(p-n*3.12,u,n,width,7.4,h,.02,wall)
        box(p-n*3.12,u,n,width+.26,7.68,.22,h,light)
        if glazed:
            box(p+n*.64,u,n,width*.62,.23,h-6,1.2,'stairwell')
            for j in range(7):
                box(p+n*.79+u*((j-3)*width*.1),u,n,.085,.12,h-6,1.2,light)
            for j in range(floors+1):
                box(p+n*.79,u,n,width*.63,.15,.15,1.5+j*3.55,light)
        else:
            for j in range(floors):
                box(p+n*.62+u*(width*.29),u,n,1.18,.16,1.23,2.2+j*3.7,dark)

    for ring_i,ring in enumerate(plan['rings']):
        for edge,(start,end) in enumerate(zip(ring,ring[1:]+ring[:1])):
            a,q=Vector((*start,0)),Vector((*end,0))
            L=(q-a).length
            u=(q-a).normalized()
            n=Vector((u.y,-u.x,0))
            mid=(q+a)/2
            def block(t,out,w,d,h,z,mat):
                box(a+u*t+n*out,u,n,w,d,h,z,mat)
            court=ring_i>0
            endwall=L<13 or (key=='mingde' and L<25) or (key=='zhishan' and edge==10)
            gallery=not court and L>36 and key in ('mingde','bowen')
            fins=key=='zhishan' and edge==12
            connector=key=='minxue' and edge in (3,5)
            wall=pale if key in ('mingde','bowen') else key
            block(L/2,0,L+.04,.55,.87,.03,stone)
            block(L/2,0,L+.02,.34,.86,top-.015,light if key!='minxue' else key)
            block(L/2,0,L+.07,.51,.10,top+.845,metal)
            bays=max(1,round(L/(4.35 if gallery else 3.45)))
            pitch=L/bays
            if key=='mingde' and not court and edge in (0,3,8):
                # The orange loggia ends before the pale return along the lakeside.
                split=L*(.74 if edge==0 else .54 if edge==8 else 0)
                for f in range(floors):
                    z=.9 if f==0 else 5.5+(f-1)*3.7
                    height=4.6 if not f else 3.7
                    block(L/2,-.53,L,.17,height,z,glass)
                    block(L/2,-.12,L,.68,1.21,z,pale)
                    block(L/2,-.12,L,.64,height-2.85,z+2.85,pale)
                    block(L/2,-.22,L,.14,.073,z+2.1,metal)
                    if split and f<5:
                        block(split/2,1.62,split,3.68,.21,z,light)
                        block(split/2,3.33,split,.56,.86,z,key)
                        block(split/2,3.30,split,.11,.091,z+1.17,dark)
                        for j in range(round(split/1.12)):
                            block(.52+1.12*j,3.31,.058,.09,.37,z+.82,metal)
                for j in range(1,round(L/1.83)):
                    block(L*j/round(L/1.83),-.25,.105,.48,top-1,.9,light)
                for t in [split+2.55,L-3.05]:
                    block(t,.08,5.1,.95,top+.01,.89,pale)
                for fraction in (.32,.71):
                    block(split+(L-split)*fraction,.02,1.21,.73,top-.9,.89,pale)
                if split:
                    count=round(split/6.35)
                    for j in range(count+1):
                        block(.38+j*(split-.76)/count,3.27,.75,.76,19.47,.89,key)
                    block(split/2,1.65,split,3.91,.3,20.02,light)
                    block(split/2,3.34,split,.7,.89,19.62,key)
                    for d in (.32,split-.32):
                        block(d,1.58,.68,3.55,19.48,.89,key)
                continue
            if not court and key=='mingde' and edge==12:
                block(L*.46,.28,8.9,.09,7.55,top-8.2,'sign')
            if not court and key=='zhishan' and edge==10:
                block(L*.66,.30,6.1,.13,3.84,top-4.6,'sign')
            if endwall:
                block(L/2,0,L,.42,top-.9,.9,wall)
                for f in range(floors):
                    block(.34*L,.22,min(1.4,L*.3),.08,1.48,2.24+f*3.7,dark)
                continue
            # Shadowed wall returns, true recessed window openings, lintels and aluminium reveals.
            for f in range(floors):
                z=.9 if f==0 else 5.5+(f-1)*3.7
                h=4.6 if not f else 3.7
                sill=.22 if connector else .94
                head=.24 if connector else .58
                band=light if fins or connector else wall
                block(L/2,0,L,.52,sill,z,band)
                block(L/2,.10,L,.65,head,z+h-head,band)
                block(L/2,-.42,L,.09,h-sill-head,z+sill,glass)
                block(L/2,-.32,L,.10,.085,z+h-.98,metal)
                block(L/2,.18,L,.39,.075,z+sill,light)
                for j in range(bays):
                    t=(j+.5)*pitch
                    block(t,-.29,.078,.15,h-sill-head,z+sill,dark)
                    if connector or j%2==0:
                        for side in (-1,1):
                            block(t+side*pitch*.20,-.31,.053,.12,h-sill-head,z+sill,metal)
                if gallery:
                    block(L/2,1.23,L,2.64,.21,z-.08,light)
                    block(L/2,2.50,L,.20,.63,z-.12,key if f<floors-1 else pale)
                    if f:
                        block(L/2,2.47,L,.09,.079,z+1.13,metal)
                        block(L/2,2.47,L,.07,.042,z+.81,metal)
                        for j in range(bays*3):
                            block((j+.5)*pitch/3,2.47,.047,.068,.71,z+.43,metal)
                if key=='minxue' and not connector:
                    block(L/2,.32,L,.55,.15,z+sill,light)
                    block(L/2,.27,L,.42,.12,z+h-head,light)
            for j in range(bays+1):
                t=j*pitch
                block(t,-.04,.16 if connector else .52,.83,top-.86,.89,
                      metal if connector else wall)
                if gallery:
                    block(t,2.35,.39,.46,top-.92,.9,key if j%5 else pale)
                elif fins:
                    block(t,.97,.39,2.15,top-.14,.92,light)
                elif key=='minxue' and not connector and j%4==0:
                    block(t,.49,1.17,1.14,top+.04,.89,'tower')
                elif key=='zhishan':
                    block(t,.36,.24,.64,top-1.04,1.0,light)
            if gallery:
                block(L/2,1.25,L,2.75,.20,top-.18,light)
            if key=='bowen' and edge==8:
                # Campus road side, 70bfd2 / 3_10. Offset stair void, split
                # landings, four columns of square openings and bilingual name.
                t=L*.50
                h=top+6.25
                block(t,2.84,15.6,.36,h,.03,key)
                block(t,4.04,15.6,2.12,3.89,h-3.86,key)
                block(t,5.135,14.32,.06,2.58,h-3.18,'sign')
                block(t-6.31,4.02,2.98,2.14,h-3.86,.03,key)
                block(t+3.89,4.02,7.82,2.14,h-3.86,.03,key)
                block(t-2.42,3.08,4.8,.09,h-4.6,.77,'stairwell')
                for level in range(6):
                    z=.59+level*3.65
                    block(t-2.42,4.12,4.80,2.12,.42,z,light)
                    if level:
                        block(t-2.42,5.03,4.80,.09,.086,z+1.49,metal)
                        for j in range(20):
                            block(t-4.70+j*.24,5.03,.035,.043,1.09,z+.42,metal)
                for group in range(3):
                    for row in range(3):
                        for col in range(4):
                            block(t+1.77+col*1.24,5.10,.42,.095,.46,2.04+group*6.82+row*1.72,dark)
            if key=='bowen' and edge==16:
                tower(a+u*(L*.68)+n*2.45,u,n,10.5,8.1,key)
                tower(a+u*(L*.94)+n*2.58,u,n,13.1,7.35,light,False)
                for j in range(3):
                    block(L*.68-3.8,3.09,2.2,.1,.13,top+4.9+j*.54,light)
            if key=='minxue' and connector:
                for j in (1.9,L-1.9):
                    tower(a+u*j+n*.56,u,n,5.5,2.74,'tower')
                block(L/2,.84,L,1.9,.34,top+1,light)
            if key=='zhishan' and edge==13:
                # Corner loggia and four inclined terracotta blades, leaning in elevation.
                center=14
                block(center,1.16,22,3.42,1.18,5.23,key)
                block(center,1.1,19,.13,4.17,.92,'stairwell')
                for j in range(14):
                    block(center-8.7+j*1.34,1.26,.12,.22,4.26,.94,light)
                for j in range(4):
                    first=len(b.bm.verts)
                    block(center-6+j*3.55,1.3,1.05,1.90,top-6.42,6.42,key)
                    b.bm.verts.ensure_lookup_table()
                    for k in range(first,len(b.bm.verts)):
                        v=b.bm.verts[k]
                        v.co+=u*((v.co.z-6.42)*.29)
                for j in range(6):
                    block(center,1.54+j*.54,21,.55,.147*(6-j),0,stone)
            if L>60 and not court:
                # Access enclosures set back from the parapet.
                block(.44*L,-4.1,5.6,4.6,2.58,top,wall)
                block(.44*L,-4.1,5.88,4.87,.16,top+2.58,light)
    b.bm.normal_update()
    if not do_ao:
        b.bake_vertex_ao=lambda **kw:None
    ob=b.to_object(spec["name"]+" · 临湖实拍精建")
    return dict(osm_id=spec["osm_id"],name=spec["name"],rings=len(plan['rings']),
                roof_height=top,roof_triangles=len(plan['triangles'])),ob


def export_glb(ob: bpy.types.Object, path: Path) -> None:
    for o in bpy.context.scene.objects:
        o.select_set(o == ob)
    bpy.context.view_layer.objects.active = ob
    props = bpy.ops.export_scene.gltf.get_rna_type().properties
    opts = dict(
        filepath=str(path),
        export_format="GLB",
        use_selection=True,
        export_extras=True,
        export_cameras=False,
        export_lights=False,
        export_animations=False,
        export_apply=True,
        export_yup=True,
    )
    if "export_image_format" in props:
        opts["export_image_format"] = "WEBP"
    if "export_image_quality" in props:
        opts["export_image_quality"] = 82
    if "export_draco_mesh_compression_enable" in props:
        opts["export_draco_mesh_compression_enable"] = True
    if "export_draco_mesh_compression_level" in props:
        opts["export_draco_mesh_compression_level"] = 6
    if "export_draco_position_quantization" in props:
        opts["export_draco_position_quantization"] = 14
    if "export_draco_normal_quantization" in props:
        opts["export_draco_normal_quantization"] = 10
    if "export_draco_texcoord_quantization" in props:
        opts["export_draco_texcoord_quantization"] = 12
    assert bpy.ops.export_scene.gltf(**opts) == {"FINISHED"}
    print(f"[export] {path}  {path.stat().st_size} bytes")


def render_preview(ob: bpy.types.Object, tag: str, out_dir: Path) -> None:
    sc = bpy.context.scene
    sc.render.engine = "BLENDER_EEVEE_NEXT" if "BLENDER_EEVEE_NEXT" in {
        e.identifier for e in bpy.types.RenderSettings.bl_rna.properties["engine"].enum_items
    } else "BLENDER_EEVEE"
    sc.render.resolution_x = 1400
    sc.render.resolution_y = 900
    sc.render.film_transparent = False

    world = bpy.data.worlds.new("W")
    sc.world = world
    world.use_nodes = True
    bg = world.node_tree.nodes["Background"]
    bg.inputs[0].default_value = (0.62, 0.68, 0.74, 1.0)
    bg.inputs[1].default_value = 1.1

    sun_data = bpy.data.lights.new("Sun", "SUN")
    sun_data.energy = 3.0
    sun_data.angle = math.radians(6)
    sun = bpy.data.objects.new("Sun", sun_data)
    sun.rotation_euler = (math.radians(52), 0.0, math.radians(38))
    sc.collection.objects.link(sun)

    bb = [ob.matrix_world @ Vector(c) for c in ob.bound_box]
    xs = [v.x for v in bb]; ys = [v.y for v in bb]; zs = [v.z for v in bb]
    cx = (min(xs) + max(xs)) / 2.0
    cy = (min(ys) + max(ys)) / 2.0
    z_hi = max(zs)
    # 用包围球半径定机位，保证整栋入画
    r = math.sqrt((max(xs) - min(xs)) ** 2 + (max(ys) - min(ys)) ** 2) * 0.5

    cam_data = bpy.data.cameras.new("Cam")
    cam_data.lens = 32
    cam = bpy.data.objects.new("Cam", cam_data)
    sc.collection.objects.link(cam)
    sc.camera = cam

    # (name, 水平方向(x,y), 目标高度比, 相机高度比, 距离倍数)
    views = [
        ("34", Vector((0.80, -0.62)), 0.45, 0.72, 1.75),
        ("street", Vector((0.22, -1.00)), 0.17, 0.045, 1.62),
    ]
    out_dir.mkdir(parents=True, exist_ok=True)
    for name, d, tz, cz, k in views:
        target = Vector((cx, cy, z_hi * tz))
        pos = Vector((cx, cy, z_hi * cz)) + Vector((d.x, d.y, 0.0)).normalized() * (r * k)
        cam.location = pos
        cam.rotation_euler = (target - pos).to_track_quat("-Z", "Y").to_euler()
        sc.render.filepath = str(out_dir / f"{tag}_{name}.png")
        bpy.ops.render.render(write_still=True)
        print(f"[render] {sc.render.filepath}")


def main() -> None:
    argv = sys.argv
    only = None
    do_ao = True
    do_render = False
    if "--" in argv:
        rest = argv[argv.index("--") + 1:]
        if "--only" in rest:
            only = rest[rest.index("--only") + 1]
        if "--no-ao" in rest:
            do_ao = False
        if "--render" in rest:
            do_render = True

    sys.path.insert(0,str(HERE))
    import prepare_hero_facades as photo
    BUILDINGS['minxue']=dict(osm_id=1306620025,name='敏学楼',floors=5,out='minxue_building.glb')
    keys = [only] if only else list(BUILDINGS)
    reports = []
    for k in keys:
        spec = BUILDINGS[k]
        bpy.ops.wm.read_factory_settings(use_empty=True)
        mats = photo.materials(k)
        info, ob = build_teach(k, spec, mats, do_ao)
        out = OUT_DIR / spec["out"]
        out.parent.mkdir(parents=True, exist_ok=True)
        photo.export_glb(out)
        if do_render:
            render_preview(ob, k, HERE / "renders_stage2")
        me = ob.data
        info.update({
            "out": str(out),
            "glb_mb": round(out.stat().st_size / 1e6, 3),
            "verts": len(me.vertices),
            "faces": len(me.polygons),
        })
        reports.append(info)
        print("[report]", json.dumps(info, ensure_ascii=False))

    (HERE / ("renders_stage4_7" if only=="mingde" else "renders_stage2") / "teach_hero_report.json").write_text(
        json.dumps(reports, ensure_ascii=False, indent=1), encoding="utf-8")


if __name__ == "__main__":
    main()
