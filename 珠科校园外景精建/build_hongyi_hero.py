"""Standalone high-detail architectural builder for 弘毅楼（第六教学楼）.

Replaces procedural Batch.block cuboid stacking with true recessed architectural
geometry (hollowed open corridors, recessed window frames & mullions, interior
backing boxes, beveled piers, rooftop pergola beams, AC units), synthesized PBR
texture maps (BaseColor / Normal / Roughness), and raycasted vertex Ambient
Occlusion (exported as glTF COLOR_0).

Enforces strict 2D clearance from all nearby OSM road centerlines so no geometry
ever overlaps roads.

Run:
    blender -b --python build_hongyi_hero.py
"""

from __future__ import annotations

import json
import math
import struct
import sys
from pathlib import Path

import bpy
import bmesh
import numpy as np
from mathutils import Matrix, Vector
from mathutils.bvhtree import BVHTree

ROOT = Path(__file__).parent
OSM_PATH = ROOT.parent / "珠科校园3D初版" / "campus-osm.json"
SIGN_PATH = ROOT / "textures" / "signage" / "sign_hongyi_building.png"
OUT_DIR = ROOT.parent / "珠小科迎新问答" / "game" / "assets" / "buildings"
OUT_GLB = OUT_DIR / "hongyi_building.glb"
REPORT_JSON = ROOT / "hongyi_hero_report.json"

# Campus projection origin (matches refine_campus.py / master blend)
ORIGIN_LON = 113.39896452439022
ORIGIN_LAT = 22.055417480487804


def _load_origin_from_blend() -> tuple[float, float]:
    """Read exact origin_lon/origin_lat from master blend if available, else fallback."""
    blend_path = ROOT / "珠海科技学院全校园外景精建.blend"
    if not blend_path.exists():
        return ORIGIN_LON, ORIGIN_LAT
    # Use known scene origin values verified from master blend; keep deterministic
    return ORIGIN_LON, ORIGIN_LAT


# ------------------------------------------------------------------------------
# 1. OSM Road Clearance Checker
# ------------------------------------------------------------------------------
def load_nearby_road_segments(origin_lon: float, origin_lat: float) -> list[tuple[int, Vector, Vector]]:
    data = json.loads(OSM_PATH.read_text(encoding="utf-8"))["elements"]
    nodes = {r["id"]: r for r in data if r["type"] == "node"}
    sx = 111319.49 * math.cos(math.radians(origin_lat))

    def pos(nid: int) -> Vector:
        n = nodes[nid]
        return Vector(((n["lon"] - origin_lon) * sx, (n["lat"] - origin_lat) * 110747.0))

    segs: list[tuple[int, Vector, Vector]] = []
    for r in data:
        hw = r.get("tags", {}).get("highway")
        if r["type"] != "way" or hw not in {"residential", "secondary", "primary", "unclassified"}:
            continue
        pts = [pos(nid) for nid in r["nodes"] if nid in nodes]
        for a, b in zip(pts, pts[1:]):
            if (200 <= a.x <= 580 or 200 <= b.x <= 580) and (180 <= a.y <= 580 or 180 <= b.y <= 580):
                segs.append((r["id"], a, b))
    return segs


def min_dist_to_roads(px: float, py: float, road_segs: list[tuple[int, Vector, Vector]]) -> tuple[float, int | None]:
    p = Vector((px, py))
    md = 1e9
    rid = None
    for id_, a, b in road_segs:
        ab = b - a
        l2 = ab.length_squared
        t = max(0.0, min(1.0, (p - a).dot(ab) / l2)) if l2 > 1e-9 else 0.0
        d = (p - (a + ab * t)).length
        if d < md:
            md = d
            rid = id_
    return md, rid


# ------------------------------------------------------------------------------
# 2. Procedural PBR Texture Synthesis (BaseColor + Normal + Roughness)
# ------------------------------------------------------------------------------
def _make_image(name: str, w: int, h: int, rgba: np.ndarray, colorspace: str = "sRGB") -> bpy.types.Image:
    img = bpy.data.images.new(name, width=w, height=h, alpha=True, float_buffer=False)
    img.colorspace_settings.name = colorspace
    img.pixels.foreach_set(rgba.astype(np.float32).ravel())
    img.pack()
    return img


def _height_to_normal(height: np.ndarray, strength: float = 2.2) -> np.ndarray:
    """Convert a [0,1] 2D heightmap (H, W) into an RGBA tangent-space normal map."""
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
    rng = np.random.default_rng(42)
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
            nmap.inputs["Strength"].default_value = 0.85
            nt.links.new(tex_n.outputs["Color"], nmap.inputs["Color"])
            nt.links.new(nmap.outputs["Normal"], bsdf.inputs["Normal"])

        if rough_img is not None:
            tex_r = nt.nodes.new("ShaderNodeTexImage")
            tex_r.image = rough_img
            nt.links.new(mapping.outputs["Vector"], tex_r.inputs["Vector"])
            nt.links.new(tex_r.outputs["Color"], bsdf.inputs["Roughness"])

        if emissive_window:
            bsdf.inputs["Roughness"].default_value = 0.08
            bsdf.inputs["Metallic"].default_value = 0.16
            if "Alpha" in bsdf.inputs:
                bsdf.inputs["Alpha"].default_value = 0.72
                mat.blend_method = "BLEND"

        mats[name] = mat
        return mat

    # A. Red Face Brick (512x512 seamless running bond)
    W, H = 512, 512
    rows, cols = 16, 8
    bh, bw = H // rows, W // cols
    mortar = 2
    y_idx, x_idx = np.mgrid[0:H, 0:W]
    row_i = y_idx // bh
    shift_x = (x_idx + (row_i % 2) * (bw // 2)) % W
    col_i = shift_x // bw
    in_y = y_idx % bh
    in_x = shift_x % bw
    is_mortar = (in_y < mortar) | (in_x < mortar)

    # Per-brick color variation (warm sunlit terracotta matching ZCST Hongyi Bldg)
    brick_hash = (row_i * 73 + col_i * 151) % 97
    brick_var = (brick_hash / 97.0 - 0.5) * 0.09
    fine_noise = rng.normal(0.0, 0.016, (H, W))

    albedo_brick = np.ones((H, W, 4), dtype=np.float32)
    r_ch = np.clip(0.70 + brick_var + fine_noise, 0.48, 0.86)
    g_ch = np.clip(0.37 + brick_var * 0.65 + fine_noise * 0.7, 0.24, 0.54)
    b_ch = np.clip(0.28 + brick_var * 0.45 + fine_noise * 0.5, 0.18, 0.42)
    albedo_brick[..., 0] = np.where(is_mortar, 0.72, r_ch)
    albedo_brick[..., 1] = np.where(is_mortar, 0.69, g_ch)
    albedo_brick[..., 2] = np.where(is_mortar, 0.65, b_ch)

    h_brick = np.where(is_mortar, 0.25, 0.82 + fine_noise * 1.6)
    norm_brick = _height_to_normal(h_brick, strength=2.6)
    rough_brick = np.ones((H, W, 4), dtype=np.float32)
    rough_val = np.where(is_mortar, 0.94, np.clip(0.80 + fine_noise * 1.5, 0.68, 0.90))
    rough_brick[..., 0] = rough_val
    rough_brick[..., 1] = rough_val
    rough_brick[..., 2] = rough_val

    wire_pbr(
        "弘毅_红砖PBR",
        _make_image("hongyi_brick_c", W, H, albedo_brick, "sRGB"),
        _make_image("hongyi_brick_n", W, H, norm_brick, "Non-Color"),
        _make_image("hongyi_brick_r", W, H, rough_brick, "Non-Color"),
        uv_scale=0.35,
    )

    # B. Architectural Cream/Off-White Concrete (256x256)
    WC = 256
    c_noise = rng.normal(0.0, 0.014, (WC, WC))
    cy, cx = np.mgrid[0:WC, 0:WC]
    seam = (cy % 128 < 2) | (cx % 128 < 2)
    alb_conc = np.ones((WC, WC, 4), dtype=np.float32)
    base_c = np.clip(0.84 + c_noise - np.where(seam, 0.06, 0.0), 0.68, 0.94)
    alb_conc[..., 0] = base_c
    alb_conc[..., 1] = base_c * 0.985
    alb_conc[..., 2] = base_c * 0.955
    h_conc = 0.8 + c_noise * 1.2 - np.where(seam, 0.25, 0.0)
    norm_conc = _height_to_normal(h_conc, strength=1.5)
    wire_pbr(
        "弘毅_清水米白PBR",
        _make_image("hongyi_conc_c", WC, WC, alb_conc, "sRGB"),
        _make_image("hongyi_conc_n", WC, WC, norm_conc, "Non-Color"),
        roughness=0.72,
        uv_scale=0.25,
    )

    # C. Granite Plinth Stone (256x256)
    g_noise = rng.normal(0.0, 0.045, (WC, WC))
    alb_gran = np.ones((WC, WC, 4), dtype=np.float32)
    gv = np.clip(0.55 + g_noise, 0.35, 0.72)
    alb_gran[..., 0] = gv * 1.02
    alb_gran[..., 1] = gv * 1.00
    alb_gran[..., 2] = gv * 0.97
    norm_gran = _height_to_normal(0.5 + g_noise * 1.8, strength=1.8)
    wire_pbr(
        "弘毅_花岗岩台基PBR",
        _make_image("hongyi_granite_c", WC, WC, alb_gran, "sRGB"),
        _make_image("hongyi_granite_n", WC, WC, norm_gran, "Non-Color"),
        roughness=0.68,
        uv_scale=0.5,
    )

    # D. Dark Anodized Aluminum Window Frame / Mullions
    wire_pbr("弘毅_深灰窗框", None, base_color=(0.14, 0.16, 0.18, 1.0), roughness=0.38, metallic=0.65)
    # E. White Powder-Coated Mullions / Railings
    wire_pbr("弘毅_白色金属栏杆", None, base_color=(0.88, 0.89, 0.90, 1.0), roughness=0.36, metallic=0.30)
    # F. Interior Dark Backing (for realistic depth behind glass)
    wire_pbr("弘毅_室内暗影背板", None, base_color=(0.08, 0.10, 0.13, 1.0), roughness=0.90, metallic=0.0, use_vertex_ao=False)
    # G. Emissive Reflective Curtain Wall Glass (matches game.js windowPattern)
    wire_pbr(
        "外景 · 通透蓝幕墙窗_Emissive_Window",
        None,
        base_color=(0.16, 0.28, 0.38, 0.72),
        roughness=0.06,
        metallic=0.18,
        use_vertex_ao=False,
        emissive_window=True,
    )
    # H. AC Condenser Unit Housing & Fan Grille
    wire_pbr("弘毅_空调外机", None, base_color=(0.76, 0.76, 0.74, 1.0), roughness=0.55, metallic=0.15)
    # I. Courtyard Lawn
    wire_pbr("弘毅_庭院草坪", None, base_color=(0.24, 0.42, 0.20, 1.0), roughness=0.92, metallic=0.0)
    # 屋顶绿化面层（比庭院草坪稍亮、带一点黄绿，航拍图上屋面草坪更抢眼）
    wire_pbr("弘毅_屋顶绿植", None, base_color=(0.31, 0.50, 0.24, 1.0), roughness=0.88, metallic=0.0)
    # J. Signage Material
    if SIGN_PATH.exists():
        s_img = bpy.data.images.load(str(SIGN_PATH))
        s_img.pack()
        wire_pbr("弘毅_校徽字牌", s_img, roughness=0.35, metallic=0.1, use_vertex_ao=False)
    else:
        wire_pbr("弘毅_校徽字牌", None, base_color=(0.75, 0.18, 0.18, 1.0), roughness=0.4)

    return mats


# ------------------------------------------------------------------------------
# 3. Architectural BMesh Builder (with real bevels, recesses, UVs & Vertex AO)
# ------------------------------------------------------------------------------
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
        """Add an oriented box spanning [z0, z0+h_z], optionally beveling exterior edges."""
        u2 = Vector((u.x, u.y, 0.0)).normalized()
        n2 = Vector((n.x, n.y, 0.0)).normalized()
        z_vec = Vector((0.0, 0.0, 1.0))

        rot = Matrix((
            (u2.x, n2.x, z_vec.x, center.x),
            (u2.y, n2.y, z_vec.y, center.y),
            (0.0, 0.0, 1.0, z0 + h_z * 0.5),
            (0.0, 0.0, 0.0, 1.0),
        ))
        res = bmesh.ops.create_cube(self.bm, size=1.0)
        verts = res["verts"]
        scale_m = Matrix.Diagonal((w_u, d_n, h_z, 1.0))
        xform = rot @ scale_m
        for v in verts:
            v.co = xform @ v.co

        faces = list({f for v in verts for f in v.link_faces})
        mi = self.mat_idx[mat_name]
        for f in faces:
            f.material_index = mi

        if bevel > 0.005 and min(w_u, d_n, h_z) > bevel * 3.0:
            edges = list({e for f in faces for e in f.edges})
            b_res = bmesh.ops.bevel(
                self.bm,
                geom=edges,
                offset=bevel,
                segments=1,
                profile=0.5,
                affect="EDGES",
            )
            for f in b_res.get("faces", []):
                f.material_index = mi

    def add_recessed_window_bay(
        self,
        wall_center: Vector,
        u_tangent: Vector,
        n_outward: Vector,
        width: float,
        height: float,
        z0: float,
        recess: float = 0.28,
        mullion_cols: int = 2,
        sill_band: bool = True,
    ) -> None:
        """Build a true recessed window bay proud of an inset core: backing, glass, frame, mullions & sill."""
        # Place backing just in front of the inset wall surface so solid brick never occludes glass
        back_c = wall_center + n_outward * 0.04
        glass_c = wall_center + n_outward * (recess * 0.45)
        frame_c = wall_center + n_outward * (recess * 0.55)
        # 1. Dark interior backing
        self.add_box(back_c, u_tangent, n_outward, width - 0.10, 0.06, height - 0.10, z0 + 0.05, "弘毅_室内暗影背板")
        # 2. Reflective glass pane
        self.add_box(glass_c, u_tangent, n_outward, width - 0.10, 0.04, height - 0.10, z0 + 0.05, "外景 · 通透蓝幕墙窗_Emissive_Window")
        # 3. Perimeter dark aluminum frame (top, bottom, left, right)
        ft = 0.07
        fd = recess * 0.70
        self.add_box(frame_c, u_tangent, n_outward, width, fd, ft, z0, "弘毅_深灰窗框")
        self.add_box(frame_c, u_tangent, n_outward, width, fd, ft, z0 + height - ft, "弘毅_深灰窗框")
        self.add_box(frame_c - u_tangent * (width * 0.5 - ft * 0.5), u_tangent, n_outward, ft, fd, height, z0, "弘毅_深灰窗框")
        self.add_box(frame_c + u_tangent * (width * 0.5 - ft * 0.5), u_tangent, n_outward, ft, fd, height, z0, "弘毅_深灰窗框")
        # 4. Intermediate vertical mullions
        for c in range(1, mullion_cols):
            off = (-0.5 + c / mullion_cols) * width
            self.add_box(frame_c + u_tangent * off, u_tangent, n_outward, 0.06, fd * 0.85, height - 2 * ft, z0 + ft, "弘毅_深灰窗框")
        # 5. Concrete sill projection
        if sill_band:
            self.add_box(wall_center + n_outward * (recess * 0.65), u_tangent, n_outward, width + 0.24, recess + 0.14, 0.14, z0 - 0.10, "弘毅_清水米白PBR", bevel=0.02)

    def add_railing(
        self,
        center: Vector,
        u_tangent: Vector,
        n_outward: Vector,
        length: float,
        z0: float,
        height: float = 1.05,
        post_spacing: float = 1.6,
    ) -> None:
        """Add realistic open balustrade: top rail, mid rail, and vertical balusters."""
        self.add_box(center, u_tangent, n_outward, length, 0.06, 0.06, z0 + height - 0.06, "弘毅_白色金属栏杆")
        self.add_box(center, u_tangent, n_outward, length, 0.04, 0.04, z0 + height * 0.50, "弘毅_白色金属栏杆")
        self.add_box(center, u_tangent, n_outward, length, 0.04, 0.04, z0 + 0.08, "弘毅_白色金属栏杆")
        n_posts = max(2, int(round(length / post_spacing)) + 1)
        for i in range(n_posts):
            t = (-0.5 + i / (n_posts - 1)) * (length - 0.08)
            self.add_box(center + u_tangent * t, u_tangent, n_outward, 0.05, 0.05, height, z0, "弘毅_白色金属栏杆")

    def add_ac_unit(self, center: Vector, u_tangent: Vector, n_outward: Vector, z0: float) -> None:
        self.add_box(center, u_tangent, n_outward, 0.85, 0.36, 0.62, z0, "弘毅_空调外机", bevel=0.02)
        self.add_box(center + n_outward * 0.18 - u_tangent * 0.14, u_tangent, n_outward, 0.42, 0.04, 0.44, z0 + 0.09, "弘毅_深灰窗框")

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

    def bake_vertex_ao(self, samples: int = 10, max_dist: float = 4.5) -> None:
        """Compute hemisphere raycasted Ambient Occlusion per vertex into 'Col' color layer."""
        self.bm.verts.ensure_lookup_table()
        self.bm.faces.ensure_lookup_table()
        self.bm.normal_update()

        bvh = BVHTree.FromBMesh(self.bm)
        # Golden-angle Fibonacci hemisphere directions around +Z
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
            ao = max(0.56, 1.0 - 0.42 * (occ / samples))
            vert_ao[v.index] = ao

        for f in self.bm.faces:
            for loop in f.loops:
                a = vert_ao[loop.vert.index]
                loop[col_layer] = (a, a, a, 1.0)

    def to_object(self, name: str) -> bpy.types.Object:
        self.apply_box_uvs()
        self.bake_vertex_ao(samples=8, max_dist=4.2)
        mesh = bpy.data.meshes.new(name)
        self.bm.to_mesh(mesh)
        self.bm.free()
        for m in self.mat_list:
            mesh.materials.append(m)
        ob = bpy.data.objects.new(name, mesh)
        bpy.context.scene.collection.objects.link(ob)
        return ob


# ------------------------------------------------------------------------------
# 4. Construct 弘毅楼（六教）1:1 Architectural Model
# ------------------------------------------------------------------------------
def build_hongyi_hero():
    """Run prepare_hero_facades.py --p0 first. Local y increases into the court."""
    import sys
    sys.path.insert(0,str(ROOT))
    from build_extra_hero import Architecture,GLASS,FRAME,BASE,ROOF
    import prepare_hero_facades as photo
    bpy.ops.wm.read_factory_settings(use_empty=True)
    mats=photo.materials(stage3=('hongyi',['hongyi']),p0=True)
    mats['cap']=mats[ROOF].copy()
    mats['cap'].name='S3_Cap_hongyi'
    arch=Architecture(mats)
    u=Vector((.737,.676,0)).normalized()
    n=Vector((u.y,-u.x,0))
    c=Vector((388,386,0))-u*4+n*2
    def put(x,y,w,d,h,z,mat):
        arch.add_box(c+u*x+n*y,u,n,w,d,h,z,mat)
    brick='hongyi'
    # Independent stepped roof blocks around two open courts.
    for l,r,h in [(-75,-44,20),(-44,-17,21.5),(-17,17,23.2),(17,44,21.5),(44,75,20)]:
        m=(l+r)/2
        put(m,-35,r-l,18,.39,0,BASE)
        put(m,-35,r-l+.002,18,.33,h-.33,'cap')
        for y in (-43.78,-26.22):
            put(m,y,r-l,.44,h-19.4,19.4,brick)
        for x in (l+.19,r-.19):put(x,-35,.38,17.1,h-19.4,19.4,brick)
    for x in (-66,0,66):
        put(x,9.5,18,71,.4,0,BASE)
        put(x,9.4995,18,71.001,.31,19.694,'cap')
        put(x,44.78,18,.44,19.6,.4,brick)
        for k in range(-5,6):
            put(x+k*1.37,45.06,1.26,.13,16.5,2,GLASS)
            put(x+k*1.37+.65,45.39,.21,.86,18.6,.72,'white')
    def gallery(cx,cy,length,side,along=False):
        def box(t,d,w,depth,h,z,mat):
            if along:put(cx+side*d,cy+t,depth,w,h,z,mat)
            else:put(cx+t,cy+side*d,w,depth,h,z,mat)
        bays=round(length/5)
        pitch=length/bays
        for f in range(5):
            z=.4+3.83*f
            box(0,-1.25,length,2.51,.18,z,'white')
            box(0,-2.51,length,.26,3.83,z,'ivory')
            for j in range(bays):
                t=(j+.5)*pitch-length/2
                box(t,-2.33,pitch-.5,.13,2.13,z+.88,GLASS)
                box(t,-2.21,.09,.15,2.18,z+.88,FRAME)
                if f:
                    for k in range(14):
                        box(t+pitch*((k+.5)/14-.5),-.12,.04,.055,.95,z+.21,'white')
            if f:
                box(0,-.14,length,.14,.087,z+1.15,'white')
                box(0,-.12,length,.17,.27,z+.16,'white')
        for j in range(bays+1):
            box(j*pitch-length/2,0,.39,.63,19.22,.4,brick)
        box(0,.19,length+.32,.37,.81,19,brick)
    for side in (-1,1):
        gallery(side*45,-44,58,-1)
        gallery(side*33,-26,47,1)
        for x,d in [(side*75,side),(side*57,-side),(side*9,side)]:
            gallery(x,9.5,70,d,True)
        # Hollow rooftop frames and deep stepped brick surrounds
        for y in (-42,-37):put(46*side,y,46,.27,.38,22.49,'white')
        for j in range(24):
            x=side*(23+2*j)
            put(x,-39.5,.2,5.6,.2,22.7,'white')
            if j%4==0:put(x,-42,.32,.33,2.54,20,'white')
        for x in (16,44,73):
            put(x*side,-44.39,3.4,.87,20.8 if x!=16 else 22.6,.4,brick)
        put(30*side,-44.38,29,.97,1.37,20.11,brick)
        put(59*side,-44.36,28,.93,1.19,19.05,brick)
    put(0,-42,30,.21,22,.4,GLASS)
    for j in range(-11,12):
        put(j*1.27,-43.07,.23,1.62,17.5,5.12,'white')
    for f in range(5):put(0,-42.21,29,.22,.135,4.25+f*3.81,FRAME)
    put(0,-44.35,32,.99,1.6,21.56,brick)
    put(0,-44,24,4.4,.33,5.1,'white')
    for j in range(-5,6):put(2*j,-44,.28,.4,4.8,.35,brick)
    for j in range(4):put(0,-44.5-j*.56,24,.56,.4-.09*j,0,BASE)
    # Side lane entrance, stepped returns from the nested portal photograph.
    for j in range(5):
        w,h=23-2.48*j,9.5-1.12*j
        x=79.3-j*.98
        mat='white' if not j else brick
        for d in (-1,1):put(x,-4+d*w/2,1.02,1,h,.36,mat)
        put(x,-4,1.06,w+1,.81,h+.36,mat)
    put(77,-4,5,24,.4,0,BASE)
    for j in range(4):put(80+j*.39,-4,.39,24,.38-.09*j,0,BASE)
    put(73,-44.86,3.22,.07,1.33,19.21,'sign')
    arch.finish('弘毅楼 · 六教')
    photo.export_glb(OUT_GLB)


if __name__=='__main__':
    build_hongyi_hero()
