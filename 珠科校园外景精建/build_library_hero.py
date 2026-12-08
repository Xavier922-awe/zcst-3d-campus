"""Standalone high-detail architectural builder for 珠海科技学院图书馆 (osm_id: 20125294).

Replaces low-poly procedural massing with true recessed architectural geometry:
- Central 8-floor tower (z=0..31.2m) with 1.6m-deep recessed glass atrium,
  interior floor slabs, mullions, 8th-floor glazed clerestory, deep projecting
  roof cornice, and dense vertical terracotta-red brick pilasters/fins.
- Symmetrical 3-floor embracing side wings (z=0..13.84m) with recessed glass
  bays, vertical brick fins, overhanging flat roof eaves, and rooftop concrete
  pergola/trellis beams.
- Grand terraced granite entrance stairs & projecting 1-story entrance portico.
- Synthesized PBR textures (BaseColor/Normal/Roughness) + baked Vertex AO (COLOR_0).
- Enforces strict OSM road clearance (0 road overlaps).

Run:
    blender -b --python build_library_hero.py
"""

from __future__ import annotations

import json
import math
from pathlib import Path

import bpy
import bmesh
import numpy as np
from mathutils import Matrix, Vector
from mathutils.bvhtree import BVHTree

ROOT = Path(__file__).parent
OSM_PATH = ROOT.parent / "珠科校园3D初版" / "campus-osm.json"
OUT_DIR = ROOT.parent / "珠小科迎新问答" / "game" / "assets" / "buildings"
OUT_GLB = OUT_DIR / "library_building.glb"
REPORT_JSON = ROOT / "library_hero_report.json"

ORIGIN_LON = 113.39896452439022
ORIGIN_LAT = 22.055417480487804
LIB_LOC = Vector((255.77371215820312, -125.56586456298828, 0.0))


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
            if (80 <= a.x <= 460 or 80 <= b.x <= 460) and (-320 <= a.y <= 60 or -320 <= b.y <= 60):
                segs.append((r["id"], half_w, a, b))
    return segs


def min_edge_clearance(px: float, py: float, road_segs: list[tuple[int, float, Vector, Vector]]) -> tuple[float, int | None]:
    p = Vector((px, py))
    md = 1e9
    rid = None
    for id_, hw, a, b in road_segs:
        ab = b - a
        l2 = ab.length_squared
        t = max(0.0, min(1.0, (p - a).dot(ab) / l2)) if l2 > 1e-9 else 0.0
        d = (p - (a + ab * t)).length - hw
        if d < md:
            md = d
            rid = id_
    return md, rid


def _make_image(name: str, w: int, h: int, rgba: np.ndarray, colorspace: str = "sRGB") -> bpy.types.Image:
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


def build_pbr_materials() -> dict[str, bpy.types.Material]:
    rng = np.random.default_rng(20125294)
    mats: dict[str, bpy.types.Material] = {}

    def wire_pbr(
        name: str,
        albedo_img: bpy.types.Image | None,
        normal_img: bpy.types.Image | None = None,
        rough_img: bpy.types.Image | None = None,
        base_color: tuple[float, float, float, float] = (1, 1, 1, 1),
        roughness: float = 0.8,
        metallic: float = 0.0,
        uv_scale: float = 1.0,
        use_vertex_ao: bool = True,
        emissive_window: bool = False,
    ) -> bpy.types.Material:
        mat = bpy.data.materials.new(name)
        mat.use_nodes = True
        nt = mat.node_tree
        nt.nodes.clear()

        out = nt.nodes.new("ShaderNodeOutputMaterial")
        bsdf = nt.nodes.new("ShaderNodeBsdfPrincipled")
        bsdf.inputs["Metallic"].default_value = metallic
        bsdf.inputs["Roughness"].default_value = roughness
        nt.links.new(bsdf.outputs["BSDF"], out.inputs["Surface"])

        tex_coord = nt.nodes.new("ShaderNodeTexCoord")
        mapping = nt.nodes.new("ShaderNodeMapping")
        mapping.inputs["Scale"].default_value = (uv_scale, uv_scale, 1.0)
        nt.links.new(tex_coord.outputs["UV"], mapping.inputs["Vector"])

        if albedo_img is not None:
            tex_c = nt.nodes.new("ShaderNodeTexImage")
            tex_c.image = albedo_img
            nt.links.new(mapping.outputs["Vector"], tex_c.inputs["Vector"])
            color_out = tex_c.outputs["Color"]
        else:
            rgb = nt.nodes.new("ShaderNodeRGB")
            rgb.outputs["Color"].default_value = base_color
            color_out = rgb.outputs["Color"]

        if use_vertex_ao:
            vcol = nt.nodes.new("ShaderNodeVertexColor")
            vcol.layer_name = "Col"
            mix = nt.nodes.new("ShaderNodeMix")
            mix.data_type = "RGBA"
            mix.blend_type = "MULTIPLY"
            mix.inputs["Factor"].default_value = 1.0
            nt.links.new(color_out, mix.inputs[6])
            nt.links.new(vcol.outputs["Color"], mix.inputs[7])
            nt.links.new(mix.outputs[2], bsdf.inputs["Base Color"])
        else:
            nt.links.new(color_out, bsdf.inputs["Base Color"])

        if normal_img is not None:
            tex_n = nt.nodes.new("ShaderNodeTexImage")
            tex_n.image = normal_img
            nt.links.new(mapping.outputs["Vector"], tex_n.inputs["Vector"])
            nmap = nt.nodes.new("ShaderNodeNormalMap")
            nmap.inputs["Strength"].default_value = 0.80
            nt.links.new(tex_n.outputs["Color"], nmap.inputs["Color"])
            nt.links.new(nmap.outputs["Normal"], bsdf.inputs["Normal"])

        if rough_img is not None:
            tex_r = nt.nodes.new("ShaderNodeTexImage")
            tex_r.image = rough_img
            nt.links.new(mapping.outputs["Vector"], tex_r.inputs["Vector"])
            nt.links.new(tex_r.outputs["Color"], bsdf.inputs["Roughness"])

        if emissive_window:
            bsdf.inputs["Roughness"].default_value = 0.06
            bsdf.inputs["Metallic"].default_value = 0.22
            if "Alpha" in bsdf.inputs:
                bsdf.inputs["Alpha"].default_value = 0.76
                mat.blend_method = "BLEND"

        mats[name] = mat
        return mat

    # A. Warm Terracotta Brick (512x512)
    W, H = 512, 512
    rows, cols = 16, 8
    bh, bw = H // rows, W // cols
    y_idx, x_idx = np.mgrid[0:H, 0:W]
    row_i = y_idx // bh
    shift_x = (x_idx + (row_i % 2) * (bw // 2)) % W
    col_i = shift_x // bw
    is_mortar = (y_idx % bh < 2) | (shift_x % bw < 2)
    brick_var = (((row_i * 73 + col_i * 151) % 97) / 97.0 - 0.5) * 0.09
    fine_noise = rng.normal(0.0, 0.015, (H, W))

    alb_brick = np.ones((H, W, 4), dtype=np.float32)
    alb_brick[..., 0] = np.where(is_mortar, 0.73, np.clip(0.71 + brick_var + fine_noise, 0.48, 0.86))
    alb_brick[..., 1] = np.where(is_mortar, 0.70, np.clip(0.39 + brick_var * 0.65 + fine_noise * 0.7, 0.25, 0.56))
    alb_brick[..., 2] = np.where(is_mortar, 0.66, np.clip(0.29 + brick_var * 0.45 + fine_noise * 0.5, 0.18, 0.43))

    h_brick = np.where(is_mortar, 0.25, 0.82 + fine_noise * 1.5)
    norm_brick = _height_to_normal(h_brick, strength=2.4)
    rough_brick = np.ones((H, W, 4), dtype=np.float32)
    rv = np.where(is_mortar, 0.94, np.clip(0.78 + fine_noise * 1.4, 0.66, 0.88))
    rough_brick[..., 0] = rv
    rough_brick[..., 1] = rv
    rough_brick[..., 2] = rv

    wire_pbr(
        "图馆_红砖PBR",
        _make_image("lib_brick_c", W, H, alb_brick, "sRGB"),
        _make_image("lib_brick_n", W, H, norm_brick, "Non-Color"),
        _make_image("lib_brick_r", W, H, rough_brick, "Non-Color"),
        uv_scale=0.35,
    )

    # B. Architectural Warm-Grey / Off-White Concrete (256x256)
    WC = 256
    c_noise = rng.normal(0.0, 0.014, (WC, WC))
    cy, cx = np.mgrid[0:WC, 0:WC]
    seam = (cy % 128 < 2) | (cx % 128 < 2)
    alb_conc = np.ones((WC, WC, 4), dtype=np.float32)
    bc = np.clip(0.84 + c_noise - np.where(seam, 0.06, 0.0), 0.68, 0.94)
    alb_conc[..., 0] = bc
    alb_conc[..., 1] = bc * 0.985
    alb_conc[..., 2] = bc * 0.955
    norm_conc = _height_to_normal(0.8 + c_noise * 1.2 - np.where(seam, 0.25, 0.0), strength=1.5)
    wire_pbr(
        "图馆_清水混凝土PBR",
        _make_image("lib_conc_c", WC, WC, alb_conc, "sRGB"),
        _make_image("lib_conc_n", WC, WC, norm_conc, "Non-Color"),
        roughness=0.72,
        uv_scale=0.25,
    )

    # C. Granite Plinth & Steps (256x256)
    g_noise = rng.normal(0.0, 0.045, (WC, WC))
    alb_gran = np.ones((WC, WC, 4), dtype=np.float32)
    gv = np.clip(0.57 + g_noise, 0.36, 0.75)
    alb_gran[..., 0] = gv * 1.02
    alb_gran[..., 1] = gv * 1.00
    alb_gran[..., 2] = gv * 0.97
    norm_gran = _height_to_normal(0.5 + g_noise * 1.8, strength=1.8)
    wire_pbr(
        "图馆_花岗岩台基PBR",
        _make_image("lib_gran_c", WC, WC, alb_gran, "sRGB"),
        _make_image("lib_gran_n", WC, WC, norm_gran, "Non-Color"),
        roughness=0.66,
        uv_scale=0.5,
    )

    # D. Dark Anodized Mullions
    wire_pbr("图馆_深灰铝框", None, base_color=(0.15, 0.17, 0.19, 1.0), roughness=0.35, metallic=0.70)
    # E. Light Silver-Grey Curtain Wall Mullions
    wire_pbr("图馆_银灰幕墙框", None, base_color=(0.76, 0.78, 0.80, 1.0), roughness=0.32, metallic=0.60)
    # F. Interior Shadow Backing
    wire_pbr("图馆_室内暗影", None, base_color=(0.08, 0.10, 0.14, 1.0), roughness=0.90, metallic=0.0, use_vertex_ao=False)
    # G. Emissive Reflective Curtain Wall Glass (matches game.js windowPattern)
    wire_pbr(
        "外景 · 通透蓝幕墙窗_Emissive_Window",
        None,
        base_color=(0.18, 0.31, 0.42, 0.76),
        roughness=0.06,
        metallic=0.22,
        use_vertex_ao=False,
        emissive_window=True,
    )
    # H. Roof Gravel / Waterproof Membrane
    wire_pbr("图馆_退台屋面", None, base_color=(0.44, 0.45, 0.46, 1.0), roughness=0.88, metallic=0.0)
    # I. Ceremonial Red Carpet Stair Runner
    wire_pbr("图馆_迎新红毯", None, base_color=(0.74, 0.14, 0.16, 1.0), roughness=0.86, metallic=0.0)

    return mats


class ArchMeshBuilder:
    def __init__(self, mats: dict[str, bpy.types.Material]):
        self.mats = mats
        self.mat_list = list(mats.values())
        self.mat_idx = {name: i for i, name in enumerate(mats.keys())}
        self.bm = bmesh.new()

    def add_box(
        self,
        center: Vector,
        u: Vector,
        n: Vector,
        w_u: float,
        d_n: float,
        h_z: float,
        z0: float,
        mat_name: str,
        bevel: float = 0.0,
    ) -> None:
        u2 = Vector((u.x, u.y, 0.0)).normalized()
        n2 = Vector((n.x, n.y, 0.0)).normalized()
        rot = Matrix((
            (u2.x, n2.x, 0.0, center.x),
            (u2.y, n2.y, 0.0, center.y),
            (0.0, 0.0, 1.0, z0 + h_z * 0.5),
            (0.0, 0.0, 0.0, 1.0),
        ))
        res = bmesh.ops.create_cube(self.bm, size=1.0)
        verts = res["verts"]
        xform = rot @ Matrix.Diagonal((w_u, d_n, h_z, 1.0))
        for v in verts:
            v.co = xform @ v.co
        faces = list({f for v in verts for f in v.link_faces})
        mi = self.mat_idx[mat_name]
        for f in faces:
            f.material_index = mi
        if bevel > 0.005 and min(w_u, d_n, h_z) > bevel * 3.0:
            edges = list({e for f in faces for e in f.edges})
            b_res = bmesh.ops.bevel(self.bm, geom=edges, offset=bevel, segments=1, profile=0.5, affect="EDGES")
            for f in b_res.get("faces", []):
                f.material_index = mi

    def add_fin_curtain_wall(
        self,
        sa: Vector,
        sb: Vector,
        n_out: Vector,
        z_bot: float,
        z_top: float,
        n_floors: int,
        fin_spacing: float = 2.8,
        include_clerestory: bool = False,
    ) -> None:
        """Build rhythmic vertical brick pilasters over recessed glass & spandrel wall."""
        uu = (sb - sa).normalized()
        w_len = (sb - sa).length
        mid = (sa + sb) * 0.5

        # 1. Recessed continuous dark backing + glass curtain plane (inset 0.25m behind outer fin line)
        glass_h = z_top - z_bot
        self.add_box(mid - n_out * 0.16, uu, n_out, w_len - 0.10, 0.06, glass_h, z_bot, "图馆_室内暗影")
        self.add_box(mid - n_out * 0.08, uu, n_out, w_len - 0.10, 0.04, glass_h, z_bot, "外景 · 通透蓝幕墙窗_Emissive_Window")

        # 2. Horizontal spandrel bands between floors
        fl_h = glass_h / n_floors
        for fl in range(n_floors):
            fz = z_bot + fl * fl_h
            # Spandrel band at bottom of floor
            if not (include_clerestory and fl == n_floors - 1):
                self.add_box(mid + n_out * 0.02, uu, n_out, w_len, 0.18, 0.85, fz, "图馆_红砖PBR")
            else:
                # 8th-floor clerestory horizontal transom
                self.add_box(mid + n_out * 0.04, uu, n_out, w_len, 0.16, 0.22, fz, "图馆_清水混凝土PBR")

        # 3. Dense projecting vertical terracotta brick pilasters/fins (real depth!)
        n_fins = max(3, int(round(w_len / fin_spacing)) + 1)
        for i in range(n_fins):
            t = i / (n_fins - 1)
            fp = sa + uu * (w_len * t)
            self.add_box(fp + n_out * 0.22, uu, n_out, 0.44, 0.56, glass_h, z_bot, "图馆_红砖PBR", bevel=0.02)

    def apply_box_uvs(self) -> None:
        uv_layer = self.bm.loops.layers.uv.verify()
        for f in self.bm.faces:
            n = f.normal
            ax, ay, az = abs(n.x), abs(n.y), abs(n.z)
            for loop in f.loops:
                co = loop.vert.co
                if az >= ax and az >= ay:
                    loop[uv_layer].uv = (co.x * 0.25, co.y * 0.25)
                elif ax >= ay:
                    loop[uv_layer].uv = (co.y * 0.25, co.z * 0.25)
                else:
                    loop[uv_layer].uv = (co.x * 0.25, co.z * 0.25)

    def bake_vertex_ao(self, samples: int = 8, max_dist: float = 4.5) -> None:
        self.bm.verts.ensure_lookup_table()
        self.bm.faces.ensure_lookup_table()
        self.bm.normal_update()
        bvh = BVHTree.FromBMesh(self.bm)
        dirs = []
        golden = math.pi * (3.0 - math.sqrt(5.0))
        for i in range(samples):
            z = (i + 0.5) / samples
            r = math.sqrt(max(0.0, 1.0 - z * z))
            theta = golden * i
            dirs.append(Vector((math.cos(theta) * r, math.sin(theta) * r, z)).normalized())

        col_layer = self.bm.loops.layers.color.verify()
        vert_ao: dict[int, float] = {}
        z_up = Vector((0.0, 0.0, 1.0))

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
            for loop in f.loops:
                a = vert_ao[loop.vert.index]
                loop[col_layer] = (a, a, a, 1.0)

    def to_object(self, name: str) -> bpy.types.Object:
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


def build_library_hero() -> None:
    bpy.ops.wm.read_factory_settings(use_empty=True)
    road_segs = load_nearby_road_segments(ORIGIN_LON, ORIGIN_LAT)
    assert len(road_segs) > 0, "No nearby OSM road segments found!"
    mats = build_pbr_materials()
    arch = ArchMeshBuilder(mats)

    c = LIB_LOC.copy()
    u = Vector((0.5, 0.8660254, 0.0)).normalized()
    s_dir = Vector((0.8660254, -0.5, 0.0)).normalized()  # Front (towards Lotus Pond)
    n_dir = -s_dir                                       # Rear (towards Bowen Bldg)

    # 1. Central 8-Floor Tower (u in [-42.0, +41.73], s in [-40.0, -4.55], z = 0..31.04)
    u0, u1 = -42.0, 41.73
    s_back, s_front = -40.0, -4.55
    u_mid = 0.5 * (u0 + u1)
    s_mid = 0.5 * (s_back + s_front)
    w_main = u1 - u0
    d_main = s_front - s_back
    z_main = 31.04

    # Granite plinth & inset structural core split around central 22m-wide atrium pocket (1.8m deep recess!)
    arch.add_box(c + u * u_mid + s_dir * s_mid, u, s_dir, w_main + 0.6, d_main + 0.6, 1.0, 0.0, "图馆_花岗岩台基PBR", bevel=0.04)
    atr_w = 22.0
    side_core_w = (w_main - 0.5 - atr_w) * 0.5
    for side_s in (-1.0, 1.0):
        sc_u = u_mid + side_s * (atr_w * 0.5 + side_core_w * 0.5)
        arch.add_box(c + u * sc_u + s_dir * s_mid, u, s_dir, side_core_w, d_main - 0.5, z_main - 1.0, 1.0, "图馆_红砖PBR")
    # Rear core behind the 1.8m-deep central atrium pocket
    arch.add_box(c + u * u_mid + s_dir * (s_mid - 0.9), u, s_dir, atr_w + 0.4, d_main - 2.3, z_main - 1.0, 1.0, "图馆_红砖PBR")
    # Roof slab & monumental overhanging cornice
    arch.add_box(c + u * u_mid + s_dir * s_mid, u, s_dir, w_main + 0.2, d_main + 0.2, 0.4, z_main - 0.4, "图馆_退台屋面")
    arch.add_box(c + u * u_mid + s_dir * s_mid, u, s_dir, w_main + 1.4, d_main + 1.4, 0.95, z_main, "图馆_红砖PBR", bevel=0.03)
    arch.add_box(c + u * u_mid + s_dir * s_mid, u, s_dir, w_main + 2.2, d_main + 2.2, 0.28, z_main + 0.95, "图馆_清水混凝土PBR", bevel=0.02)

    # Front Monumental Recessed Glass Atrium (22m wide, 1.8m deep open pocket!)
    atr_c = c + u * u_mid + s_dir * s_front
    arch.add_box(atr_c - s_dir * 1.45, u, s_dir, atr_w, 0.12, z_main - 1.5, 1.0, "图馆_室内暗影")
    arch.add_box(atr_c - s_dir * 0.70, u, s_dir, atr_w, 0.06, z_main - 1.5, 1.0, "外景 · 通透蓝幕墙窗_Emissive_Window")
    # Visible interior floor slabs & atrium structural mullions
    for fl in range(1, 8):
        fz = 1.0 + fl * 3.65
        arch.add_box(atr_c - s_dir * 1.05, u, s_dir, atr_w - 0.4, 0.85, 0.26, fz, "图馆_清水混凝土PBR")
        arch.add_box(atr_c - s_dir * 0.55, u, s_dir, atr_w, 0.24, 0.16, fz, "图馆_银灰幕墙框")
    for m_i in range(7):
        mx = (-0.5 + m_i / 6.0) * atr_w
        arch.add_box(atr_c + u * mx - s_dir * 0.55, u, s_dir, 0.18, 0.34, z_main - 1.5, 1.0, "图馆_深灰铝框")
    # Atrium brick portal jambs
    for sx in (-atr_w * 0.5 - 0.55, atr_w * 0.5 + 0.55):
        arch.add_box(atr_c + u * sx + s_dir * 0.15, u, s_dir, 1.1, 1.2, z_main - 0.9, 1.0, "图馆_红砖PBR", bevel=0.03)

    # Flanking Front Fin-Curtain Bays
    arch.add_fin_curtain_wall(
        c + u * (u0 + 0.5) + s_dir * s_front,
        c + u * (u_mid - atr_w * 0.5 - 1.1) + s_dir * s_front,
        s_dir, 1.0, z_main - 0.2, n_floors=8, fin_spacing=2.7, include_clerestory=True
    )
    arch.add_fin_curtain_wall(
        c + u * (u_mid + atr_w * 0.5 + 1.1) + s_dir * s_front,
        c + u * (u1 - 0.5) + s_dir * s_front,
        s_dir, 1.0, z_main - 0.2, n_floors=8, fin_spacing=2.7, include_clerestory=True
    )

    # Rear Facade (facing Bowen / 2nd Teaching Bldg, matching 图书馆面向二教.jpg)
    rear_c = c + u * u_mid + s_dir * s_back
    arch.add_box(rear_c - n_dir * 0.10, u, n_dir, 10.4, 0.85, z_main - 0.9, 1.0, "图馆_红砖PBR", bevel=0.03)
    arch.add_fin_curtain_wall(
        c + u * (u1 - 0.5) + s_dir * s_back,
        c + u * (u_mid + 5.2) + s_dir * s_back,
        n_dir, 1.0, z_main - 0.2, n_floors=8, fin_spacing=2.8, include_clerestory=True
    )
    arch.add_fin_curtain_wall(
        c + u * (u_mid - 5.2) + s_dir * s_back,
        c + u * (u0 + 0.5) + s_dir * s_back,
        n_dir, 1.0, z_main - 0.2, n_floors=8, fin_spacing=2.8, include_clerestory=True
    )

    # Upper Side Return Walls of Tower (z = 13.84..31.04)
    arch.add_fin_curtain_wall(
        c + u * u0 + s_dir * s_back, c + u * u0 + s_dir * s_front,
        -u, 13.84, z_main - 0.2, n_floors=5, fin_spacing=3.4, include_clerestory=True
    )
    arch.add_fin_curtain_wall(
        c + u * u1 + s_dir * s_front, c + u * u1 + s_dir * s_back,
        u, 13.84, z_main - 0.2, n_floors=5, fin_spacing=3.4, include_clerestory=True
    )

    # 2. Left & Right 3-Floor Embracing Side Wings (z = 0..13.84) + Rooftop Pergolas
    z_wing = 13.84
    wing_blocks = [
        # Left wing blocks (u, s ranges)
        (-93.0, -42.0, -40.0, -19.8),
        (-93.0, -69.05, -19.8, 39.3),
        (-69.05, -47.8, 22.8, 39.3),
        # Right wing blocks
        (41.73, 91.59, -40.0, -19.9),
        (69.98, 91.59, -19.9, 39.0),
        (48.6, 69.98, 23.1, 39.0),
    ]
    for wu0, wu1, ws0, ws1 in wing_blocks:
        wuc = 0.5 * (wu0 + wu1)
        wsc = 0.5 * (ws0 + ws1)
        ww = wu1 - wu0
        wd = ws1 - ws0
        arch.add_box(c + u * wuc + s_dir * wsc, u, s_dir, ww + 0.4, wd + 0.4, 0.90, 0.0, "图馆_花岗岩台基PBR", bevel=0.03)
        arch.add_box(c + u * wuc + s_dir * wsc, u, s_dir, ww - 0.4, wd - 0.4, z_wing - 0.9, 0.9, "图馆_红砖PBR")
        # Projecting flat roof overhang
        arch.add_box(c + u * wuc + s_dir * wsc, u, s_dir, ww + 1.6, wd + 1.6, 0.36, z_wing, "图馆_清水混凝土PBR", bevel=0.02)
        arch.add_box(c + u * wuc + s_dir * wsc, u, s_dir, ww + 0.2, wd + 0.2, 0.12, z_wing + 0.36, "图馆_退台屋面")

    # Wing outer fin-curtain facades
    wing_outer_segments = [
        (u0, s_back, -93.0, s_back, n_dir),
        (-93.0, s_back, -93.0, 39.3, -u),
        (-93.0, 39.3, -47.8, 39.3, s_dir),
        (-47.8, 39.3, -47.8, 22.8, u),
        (-47.8, 22.8, -69.05, 22.8, n_dir),
        (-69.05, 22.8, -69.05, -19.8, u),
        (-69.05, -19.8, -42.0, -19.8, s_dir),
        (41.73, -19.9, 69.98, -19.9, s_dir),
        (69.98, -19.9, 69.98, 23.1, -u),
        (69.98, 23.1, 48.6, 23.1, n_dir),
        (48.6, 23.1, 48.6, 39.0, -u),
        (48.6, 39.0, 91.59, 39.0, s_dir),
        (91.59, 39.0, 91.59, -40.0, u),
        (91.59, -40.0, 41.73, -40.0, n_dir),
    ]
    for su0, ss0, su1, ss1, fn in wing_outer_segments:
        pa = c + u * su0 + s_dir * ss0
        pb = c + u * su1 + s_dir * ss1
        arch.add_fin_curtain_wall(pa, pb, fn, 0.90, z_wing - 0.10, n_floors=3, fin_spacing=2.8, include_clerestory=False)

    # Rooftop Pergola/Trellis Beams on Left & Right Wings (matching photo)
    for wing_u_c in (-81.0, 80.5):
        perg_c = c + u * wing_u_c + s_dir * 8.0
        for px in (-8.5, 0.0, 8.5):
            arch.add_box(perg_c + u * px, s_dir, u, 58.0, 0.36, 1.45, z_wing + 0.36, "图馆_清水混凝土PBR", bevel=0.02)
        for py in range(-24, 25, 8):
            arch.add_box(perg_c + s_dir * float(py), u, s_dir, 20.0, 0.32, 0.32, z_wing + 1.80, "图馆_清水混凝土PBR", bevel=0.02)

    # 3. Grand Entrance Portico & Ceremonial Red Carpet (aligned cleanly above campus plaza terrace & outer grand steps)
    port_c = c + u * u_mid + s_dir * (s_front + 3.8)
    arch.add_box(port_c, u, s_dir, 18.0, 5.6, 0.36, 4.35, "图馆_清水混凝土PBR", bevel=0.03)
    arch.add_box(port_c - s_dir * 0.6, u, s_dir, 14.0, 0.08, 3.4, 1.0, "外景 · 通透蓝幕墙窗_Emissive_Window")
    # Granite threshold landing under portico (z=0.93..1.00, flush with plaza terrace without buried stairs)
    arch.add_box(port_c, u, s_dir, 20.0, 6.4, 0.10, 0.90, "图馆_花岗岩台基PBR")
    for px in (-8.2, -4.1, 4.1, 8.2):
        arch.add_box(port_c + u * px + s_dir * 2.4, u, s_dir, 0.55, 0.55, 3.45, 0.95, "图馆_花岗岩台基PBR", bevel=0.02)

    # Red carpet runner across upper terrace from portico (s=s_front+3.8) to top of outer grand steps (s=33.5)
    s_terrace_start = s_front + 3.8
    s_terrace_end = 33.0
    terrace_len = s_terrace_end - s_terrace_start
    arch.add_box(
        c + u * u_mid + s_dir * (0.5 * (s_terrace_start + s_terrace_end)),
        u, s_dir, 6.2, terrace_len + 0.4, 0.035, 0.945, "图馆_迎新红毯",
    )

    # Outermost 7-step grand staircase carpet runner (s=33.5..41.9, matching plaza outer steps)
    for st_i in range(7):
        st_top_z = 0.06 + (6 - st_i) * 0.13
        sc = c + u * u_mid + s_dir * (33.5 + st_i * 1.4)
        arch.add_box(sc, u, s_dir, 6.2, 1.54, 0.045, st_top_z + 0.012, "图馆_迎新红毯")
    # Lower plaza welcome carpet apron at foot of grand steps
    arch.add_box(c + u * u_mid + s_dir * 44.0, u, s_dir, 6.2, 3.6, 0.035, 0.15, "图馆_迎新红毯")

    ob = arch.to_object("珠海科技学院图书馆 · 高精独立建筑")

    # 4. Strict Road Clearance Gate
    mw = ob.matrix_world
    min_c = 1e9
    worst_pt = None
    worst_rid = None
    violations = 0
    for v in ob.data.vertices:
        p = mw @ v.co
        d, rid = min_edge_clearance(p.x, p.y, road_segs)
        if d < min_c:
            min_c = d
            worst_pt = (round(p.x, 2), round(p.y, 2))
            worst_rid = rid
        if d < 1.0:
            violations += 1

    print(f"[RoadClearance] Library min_edge_clearance={min_c:.2f}m at {worst_pt} (road {worst_rid}), violations(<1.0m)={violations}")
    assert violations == 0, f"Library road clearance violation: min={min_c:.2f}m at road {worst_rid}"

    # 5. Export Standalone Draco GLB
    OUT_DIR.mkdir(parents=True, exist_ok=True)
    for o in bpy.context.scene.objects:
        o.select_set(o == ob)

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
        options["export_image_quality"] = 82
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

    report = {
        "building": "珠海科技学院图书馆",
        "glb_path": str(OUT_GLB),
        "glb_mb": round(OUT_GLB.stat().st_size / (1024 * 1024), 3),
        "vertices": len(ob.data.vertices),
        "faces": len(ob.data.polygons),
        "materials": len(ob.data.materials),
        "min_road_edge_clearance_m": round(min_c, 2),
        "nearest_road_id": worst_rid,
        "road_violations_under_1_0m": violations,
    }
    REPORT_JSON.write_text(json.dumps(report, ensure_ascii=False, indent=2), encoding="utf-8")
    print("[LibraryHero] Exported:", json.dumps(report, ensure_ascii=False))


if __name__ == "__main__":
    build_library_hero()
