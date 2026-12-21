"""Standalone high-detail architectural builder for 珠海科技学院图书馆 (osm_id: 20125294).

Replaces low-poly procedural massing with true recessed architectural geometry:
- Central 8-floor tower (z=0..31.2m) with 1.8m-deep recessed glass atrium,
  interior floor slabs, mullions, 8th-floor glazed clerestory, deep projecting
  roof cornice, and dense vertical terracotta-red brick pilasters/fins.
- Symmetrical 3-floor embracing side wings (z=0..13.84m) with recessed glass
  bays, vertical brick fins, overhanging flat roof eaves, and rooftop concrete
  pergola/trellis beams.
- Grand terraced granite entrance stairs & projecting 1-story entrance portico.
- Rectified photo-based PBR textures (BaseColor/Normal/Roughness) + baked Vertex AO (COLOR_0).
- Enforces strict OSM road clearance (0 road overlaps).

Run:
    blender -b --python build_library_hero.py
"""

from __future__ import annotations

import json
import math
from pathlib import Path

import numpy as np
import bpy
import bmesh
import sys
from mathutils import Matrix, Vector
from mathutils.bvhtree import BVHTree

ROOT = Path(__file__).parent
OSM_PATH = ROOT.parent / "珠科校园3D初版" / "campus-osm.json"
OUT_DIR = ROOT.parent / "珠小科迎新问答" / "game" / "assets" / "buildings"
OUT_GLB = OUT_DIR / "library_building.glb"
REPORT_JSON = ROOT / "renders_stage4_10d" / "library_hero_report.json"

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


sys.path.insert(0, str(ROOT))
import prepare_hero_facades as facade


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
        if xform.to_3x3().determinant() < 0:
            for face in faces:
                face.normal_flip()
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

        # Model the sill, lintel, jambs and transoms as solids around recessed panes.
        brick = "图馆_红砖PBR"
        light = "图馆_清水混凝土PBR"
        frame = "图馆_银灰幕墙框"
        glass = "暗窗"
        span = (z_top-z_bot)/n_floors
        bays = max(2, round(w_len/1.46))
        pitch = w_len/bays
        for fl in range(n_floors):
            z = z_bot + fl*span
            upper = include_clerestory and fl == n_floors-1
            sill = .13 if upper else .78
            self.add_box(mid,uu,n_out,w_len,.44,sill,z,light if upper else "陶灰层带")
            self.add_box(mid-n_out*.018,uu,n_out,w_len,.14,.036,z+sill,light if upper else "陶灰层带")
            self.add_box(mid-n_out*.065,uu,n_out,w_len,.18,.095,z+span-.16,light if upper else "陶灰层带")
            # Recess is open up to the glazing; no brick wall across the pane.
            self.add_box(mid-n_out*.20,uu,n_out,w_len,.045,span-sill-.16,z+sill,"蓝灰点幕" if upper else glass)
            self.add_box(mid-n_out*.155,uu,n_out,w_len,.07,.052,z+span*.72,"图馆_深灰铝框")
            for i in range(bays):
                p = sa + uu*((i+.5)*pitch)
                self.add_box(p-n_out*.12,uu,n_out,.058,.12,span-sill-.14,z+sill,"图馆_深灰铝框")
        cap = z_top-span if include_clerestory else z_top
        for i in range(bays+1):
            p = sa + uu*(i*pitch)
            width = .37 if include_clerestory else .43
            self.add_box(p+n_out*.23,uu,n_out,width,1.04,cap-z_bot,z_bot,brick)
            if n_floors==3:
                self.add_box(p+n_out*.766,uu,n_out,width,.032,cap-z_bot,z_bot,'pier')
            corner=include_clerestory and (i<5 or i>bays-5)
            if corner:
                self.add_box(p+n_out*.02,uu,n_out,.105,.22,span,cap,frame)
            if include_clerestory and not corner and i%2==0:
                self.add_box(p+n_out*.22,uu,n_out,.52,1.12,span,cap,light)
            for side in (-1,1):
                self.add_box(p+uu*(side*width/2)-n_out*.09,uu,n_out,.075,.25,cap-z_bot,z_bot,"图馆_深灰铝框")

    def apply_box_uvs(self) -> None:
        self.bm.normal_update()
        layer = self.bm.loops.layers.uv.verify()
        for f in self.bm.faces:
            n=f.normal
            name=self.mat_list[f.material_index].name
            planar=abs(n.z)>.707
            across=Vector((-n.y,n.x,0)).normalized()
            for loop in f.loops:
                p=loop.vert.co
                x,y=(p.x,p.y) if planar else (p.dot(across),p.z)
                loop[layer].uv=(x/2.4,y/1.6)
            if name in {'sign','pier','fascia'} and not planar:
                # Fit glyphs once to the outward board face, independent of world yaw.
                for axis in (0,1):
                    values=[l[layer].uv[axis] for l in f.loops]
                    for loop,value in zip(f.loops,values):
                        loop[layer].uv[axis]=(value-min(values))/max(max(values)-min(values),1e-6)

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
    mats = facade.materials()
    # Work on private image copies in linear space, preserving the mortar maps.
    for key in ('图馆_红砖PBR','pier'):
        tree=mats[key].node_tree
        bs=next(node for node in tree.nodes if node.type=='BSDF_PRINCIPLED')
        tex=bs.inputs['Base Color'].links[0].from_node
        img=tex.image.copy()
        rgba=np.empty(len(img.pixels),dtype=np.float32)
        img.pixels.foreach_get(rgba)
        rgba.reshape(-1,4)[:,:3]*=(.98,.77,.66)
        img.pixels.foreach_set(rgba)
        img.update()
        img.pack()
        tex.image=img
    for key,rgb in [('陶灰层带',(.24,.215,.197)),('蓝灰点幕',(.135,.228,.291)),('天空釉',(.32,.52,.626)),('湖蓝釉',(.062,.236,.44)),('暗窗',(.053,.102,.134))]:
        m=bpy.data.materials.new(key)
        m.use_nodes=True
        bs=next(n for n in m.node_tree.nodes if n.type=='BSDF_PRINCIPLED')
        bs.inputs['Base Color'].default_value=(*rgb,1)
        bs.inputs['Roughness'].default_value=.55 if key=='陶灰层带' else .21
        bs.inputs['Metallic'].default_value=.24
        mats[key]=m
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
        arch.add_box(c + u * sc_u + s_dir * s_mid, u, s_dir, side_core_w - .6, d_main - 1.2, z_main - 1.0, 1.0, "图馆_红砖PBR")
    # Keep both reveals open, with continuous intermediate floors.
    for k in range(1,8):
        arch.add_box(c+u*u_mid+s_dir*s_mid,u,s_dir,21.96,d_main-4.7,.23,1+3.65*k,"图馆_清水混凝土PBR")
    # Roof slab & monumental overhanging cornice
    arch.add_box(c + u * u_mid + s_dir * s_mid, u, s_dir, w_main + 0.2, d_main + 0.2, 0.4, z_main - 0.4, "图馆_退台屋面")
    arch.add_box(c + u * u_mid + s_dir * s_mid, u, s_dir, w_main + 1.4, d_main + 1.4, 0.95, z_main, "图馆_红砖PBR", bevel=0.03)
    arch.add_box(c + u * u_mid + s_dir * s_mid, u, s_dir, w_main + 2.2, d_main + 2.2, 0.28, z_main + 0.95, "图馆_清水混凝土PBR", bevel=0.02)

    # Front Monumental Recessed Glass Atrium (22m wide, 1.8m deep open pocket!)
    atr_c = c + u * u_mid + s_dir * s_front
    arch.add_box(atr_c - s_dir * 2.84, u, s_dir, atr_w, 0.12, z_main - 1.5, 1.0, "图馆_室内暗影")
    arch.add_box(atr_c - s_dir * 1.80, u, s_dir, atr_w, 0.06, z_main - 1.5, 1.0, "外景 · 通透蓝幕墙窗_Emissive_Window")
    # Visible interior floor slabs & atrium structural mullions
    for fl in range(1, 8):
        fz = 1.0 + fl * 3.65
        arch.add_box(atr_c - s_dir * 2.25, u, s_dir, atr_w - 0.4, 0.85, 0.26, fz, "图馆_清水混凝土PBR")
        arch.add_box(atr_c - s_dir * 1.68, u, s_dir, atr_w, 0.24, 0.16, fz, "图馆_银灰幕墙框")
    for m_i in range(17):
        mx = (-0.5 + m_i / 16.0) * atr_w
        arch.add_box(atr_c + u * mx - s_dir * 1.68, u, s_dir, 0.10, 0.25, z_main - 1.5, 1.0, "图馆_深灰铝框")
    for row in range(8):
        for dz in (1.20,2.42):
            arch.add_box(atr_c-s_dir*1.73,u,s_dir,atr_w,.06,.052,1+row*3.65+dz,"图馆_银灰幕墙框")
    for side in (-1,1):
        arch.add_box(atr_c+u*side*10.8-s_dir*.87,u,s_dir,.32,1.86,29.65,1,"图馆_深灰铝框")
    # Atrium brick portal jambs
    for sx in (-atr_w * 0.5 - 0.55, atr_w * 0.5 + 0.55):
        arch.add_box(atr_c + u * sx + s_dir * 0.15, u, s_dir, 1.1, 1.2, z_main - 0.9, 1.0, "图馆_红砖PBR", bevel=0.03)

    # Flanking Front Fin-Curtain Bays
    arch.add_fin_curtain_wall(
        c + u * (u0 + 0.5) + s_dir * s_front,
        c + u * (u_mid - atr_w * 0.5 - 1.1) + s_dir * s_front,
        s_dir, 1.0, z_main - 0.2, n_floors=8, fin_spacing=1.96, include_clerestory=True
    )
    arch.add_fin_curtain_wall(
        c + u * (u_mid + atr_w * 0.5 + 1.1) + s_dir * s_front,
        c + u * (u1 - 0.5) + s_dir * s_front,
        s_dir, 1.0, z_main - 0.2, n_floors=8, fin_spacing=1.96, include_clerestory=True
    )

    # Rear Facade (facing Bowen / 2nd Teaching Bldg, matching 图书馆面向二教.jpg)
    rear_c = c + u * u_mid + s_dir * s_back
    def rear(x,y,w,d,h,z,m):
        arch.add_box(rear_c+u*x+n_dir*y,u,n_dir,w,d,h,z,m)
    concrete="图馆_清水混凝土PBR"
    dark="图馆_深灰铝框"
    glass="外景 · 通透蓝幕墙窗_Emissive_Window"
    rear(0,-1.80,22,.078,29.72,1,glass)
    rear(0,-6.3,21.8,.16,29.6,1,"图馆_室内暗影")
    for ix in range(12):
        x=(ix-5.5)*1.8
        for iz in range(18):
            accent={(2,15),(3,14),(8,13),(9,4),(1,7),(6,16)}
            tint=('湖蓝釉' if (ix+iz)%2 else '天空釉') if (ix,iz) in accent else ('暗窗' if iz<2 else '蓝灰点幕')
            rear(x,-1.728,1.784,.044,1.61,1.04+iz*1.63,tint)
    for j in range(13):
        rear((j-6)*1.8,-1.65,.046,.115,29.55,1,dark)
        for k in range(1,18):rear((j-6)*1.8,-1.564,.09,.064,.09,1+k*1.63,"图馆_银灰幕墙框")
    for j in range(19):
        rear(0,-1.646,21.66,.126,.052,1+j*1.63,dark)
    for side in (-1,1):rear(side*10.67,-.49,.49,1.96,29.8,1,dark)
    rear(0,-.54,21.74,1.98,.77,29.94,dark)
    for k in range(1,8):
        rear(0,-2.12,21.94,.54,.23,1+k*3.65,concrete)
    for side in (-1,1):
        rear(side*11.37,-.52,.93,2.65,30,1,"图馆_红砖PBR")
        rear(side*10.84,-.83,.17,1.96,29.81,1,dark)
    rear(0,-.74,22,2.58,.34,30.59,dark)
    rear(0,-.46,11,2.74,.22,4.21,concrete)
    for j in range(-4,5):rear(j*1.23,-1.51,.092,.18,3.2,1,concrete)
    facade.entry_flight(arch,rear_c,u,n_dir,12,6,.45,1,.145)
    arch.add_fin_curtain_wall(
        c + u * (u1 - 0.5) + s_dir * s_back,
        c + u * (u_mid + 11.86) + s_dir * s_back,
        n_dir, 1.0, z_main - 0.2, n_floors=8, fin_spacing=2.8, include_clerestory=True
    )
    arch.add_fin_curtain_wall(
        c + u * (u_mid - 11.86) + s_dir * s_back,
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
    for index,(wu0, wu1, ws0, ws1) in enumerate(wing_blocks):
        wuc = 0.5 * (wu0 + wu1)
        wsc = 0.5 * (ws0 + ws1)
        ww = wu1 - wu0
        wd = ws1 - ws0
        arch.add_box(c + u * wuc + s_dir * wsc, u, s_dir, ww + 0.4, wd + 0.4, 0.90, 0.0, "图馆_花岗岩台基PBR", bevel=0.03)
        arch.add_box(c + u * wuc + s_dir * wsc, u, s_dir, ww - 1.1, wd - 1.1, z_wing - 0.9, 0.9, "图馆_红砖PBR")
        # Stagger joint caps by millimetres to avoid coplanar overlaps at the corners.
        cap_z = z_wing + (index % 3)*.008
        # Projecting flat roof overhang
        arch.add_box(c + u * wuc + s_dir * wsc, u, s_dir, ww + 1.6, wd + 1.6, 0.36, cap_z, "图馆_清水混凝土PBR", bevel=0.02)
        arch.add_box(c + u * wuc + s_dir * wsc, u, s_dir, ww + 0.2, wd + 0.2, 0.12, cap_z + 0.36, "图馆_退台屋面")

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

    for x,sgn in [(-93,-1),(91.59,1)]:
        entry=c+u*x+s_dir*6
        arch.add_box(entry+u*sgn*1.2,s_dir,u,9,2.9,.24,4.35,concrete)
        arch.add_box(entry+u*sgn*.86,s_dir,u,7,.12,3.4,.9,glass)
        for j in range(-3,4):
            arch.add_box(entry+u*sgn*.96+s_dir*j,s_dir,u,.09,.1,3.4,.9,dark)
        for j in range(5):
            arch.add_box(entry+u*sgn*(.92+.38*j),s_dir,u,8,.38,.89-.16*j,0,"图馆_花岗岩台基PBR")
    port=c+u*65+n_dir*40.91
    arch.add_box(port+n_dir*1.92,u,n_dir,14.5,5.23,.43,4.41,concrete)
    arch.add_box(port,u,n_dir,11.8,.18,3.6,.88,'暗窗')
    for x in range(-5,6):arch.add_box(port+u*x+n_dir*.13,u,n_dir,.078,.14,3.54,.9,dark)
    for x in (-6,6):arch.add_box(port+u*x+n_dir*3.2,u,n_dir,.47,.47,4.26,.15,concrete)
    facade.entry_flight(arch,port+n_dir*.22,u,n_dir,10.6,6,.52,.93,.145,carpet=True)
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

    for i in range(-5,6):
        arch.add_box(port_c+u*i*1.38-s_dir*.50,u,s_dir,.085,.14,3.34,1,"图馆_深灰铝框")
    arch.add_box(port_c-s_dir*.50,u,s_dir,14,.14,.12,3.52,"图馆_银灰幕墙框")
    arch.add_box(c+u*u_mid+s_dir*16.6,u,s_dir,55,32.8,.94,0,"图馆_花岗岩台基PBR")
    # Red carpet runner across upper terrace from portico (s=s_front+3.8) to top of outer grand steps (s=33.5)
    s_terrace_start = s_front + 3.8
    s_terrace_end = 33.0
    terrace_len = s_terrace_end - s_terrace_start
    arch.add_box(
        c + u * u_mid + s_dir * (0.5 * (s_terrace_start + s_terrace_end)),
        u, s_dir, 6.2, terrace_len + 0.4, 0.035, 0.945, "图馆_迎新红毯",
    )

    facade.entry_flight(arch,c+u*u_mid+s_dir*32.5,u,s_dir,55,16,.6,.966,.16,True)
    arch.add_box(c+u*u_mid+s_dir*43.9,u,s_dir,6.2,3.6,.018,.162,"图馆_迎新红毯")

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

    OUT_DIR.mkdir(parents=True, exist_ok=True)
    facade.export_glb(OUT_GLB)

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
