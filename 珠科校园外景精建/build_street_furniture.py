# -*- coding: utf-8 -*-
"""校园街道家具 hero：绿色钢管树撑 + 蓝色灯杆 + 透水砖人行道。
沿 OSM 吉林大路/丹桂路布设，东门地球仪广场补铺装。
坐标：Blender (x, y) = OSM xy()；导出 glTF 后 game z = -y。
"""
from __future__ import annotations
import importlib.util, json, math, sys
from pathlib import Path

import bpy, bmesh
from mathutils import Vector

HERE = Path(__file__).resolve().parent
_spec = importlib.util.spec_from_file_location("teach_hero", HERE / "build_teach_hero.py")
th = importlib.util.module_from_spec(_spec)
_spec.loader.exec_module(th)

Builder = th.Builder
build_pbr_materials = th.build_pbr_materials
load_osm = th.load_osm
export_glb = th.export_glb
render_preview = th.render_preview
OUT_DIR = th.OUT_DIR
xy = th.xy
dedupe = th.dedupe


# ------------------------------------------------------------------ materials
def build_street_materials():
    mats = build_pbr_materials(3)

    def wire(name, base_color, roughness=0.6, metallic=0.0):
        m = bpy.data.materials.new(name)
        m.use_nodes = True
        bsdf = next((n for n in m.node_tree.nodes if n.type == "BSDF_PRINCIPLED"), None)
        bsdf.inputs["Base Color"].default_value = base_color
        bsdf.inputs["Roughness"].default_value = roughness
        bsdf.inputs["Metallic"].default_value = metallic
        mats[name] = m
        return m

    # 树撑钢管绿（实拍 #2E7D6E 青绿，东门/南二门）
    wire("街道_树撑绿", (0.14, 0.42, 0.36, 1.0), 0.55, 0.25)
    # 木撑（珠科大道实拍浅木色三脚撑）
    wire("街道_木撑", (0.62, 0.48, 0.30, 1.0), 0.72, 0.0)
    # 灯杆蓝（实拍 #2870B8）
    wire("街道_灯杆蓝", (0.13, 0.38, 0.66, 1.0), 0.48, 0.35)
    # 灯头白
    wire("街道_灯头白", (0.92, 0.92, 0.90, 1.0), 0.42, 0.10)
    # 红砖人行（珠科大道实拍砖红 #A05248 透水砖）
    wire("街道_红砖人行", (0.56, 0.28, 0.24, 1.0), 0.78, 0.0)
    # 草地
    wire("街道_草地", (0.24, 0.38, 0.18, 1.0), 0.92, 0.0)
    # 白色曲径（德园广场）
    wire("街道_白曲径", (0.84, 0.82, 0.78, 1.0), 0.68, 0.0)
    # 景观水
    wire("街道_景观水", (0.16, 0.38, 0.46, 1.0), 0.12, 0.30)
    # 透水砖（灰米 #A8A098，带分格缝）
    import numpy as np
    rng = np.random.default_rng(5)
    S = 256
    yy, xx = np.mgrid[0:S, 0:S]
    joint = (yy % 64 < 3) | (xx % 64 < 3)
    noise = rng.normal(0, 0.015, (S, S))
    v = np.clip(0.62 + noise - np.where(joint, 0.10, 0.0), 0.42, 0.72)
    img = np.ones((S, S, 4), dtype=np.float32)
    img[..., 0] = v
    img[..., 1] = v * 0.965
    img[..., 2] = v * 0.905
    c = th._make_image("street_paver_c", S, S, img, "sRGB")
    n = th._make_image("street_paver_n", S, S, th._height_to_normal(0.88 - np.where(joint, 0.30, 0) + noise * 0.6, 1.1), "Non-Color")

    def wire_img(name, c, n, uv_scale):
        m = bpy.data.materials.new(name)
        m.use_nodes = True
        nt = m.node_tree
        bsdf = next((n for n in nt.nodes if n.type == "BSDF_PRINCIPLED"), None)
        tc = nt.nodes.new("ShaderNodeTexCoord")
        mp = nt.nodes.new("ShaderNodeMapping")
        mp.inputs["Scale"].default_value = (uv_scale, uv_scale, uv_scale)
        ci = nt.nodes.new("ShaderNodeTexImage")
        ci.image = c
        ni = nt.nodes.new("ShaderNodeTexImage")
        ni.image = n
        nt.links.new(tc.outputs["Object"], mp.inputs["Vector"])
        nt.links.new(mp.outputs["Vector"], ci.inputs["Vector"])
        nt.links.new(mp.outputs["Vector"], ni.inputs["Vector"])
        nt.links.new(ci.outputs["Color"], bsdf.inputs["Base Color"])
        nt.links.new(ni.outputs["Color"], bsdf.inputs["Normal"])
        bsdf.inputs["Roughness"].default_value = 0.82
        mats[name] = m
        return m

    wire_img("街道_透水砖", c, n, 0.35)
    return mats


# ------------------------------------------------------------------ pieces
def slope_pipe(b: Builder, base_xy, top_xy, thickness: float, mat: str):
    """从 base 到 top 的倾斜圆管近似（细长盒沿斜向）。"""
    import mathutils
    bx, by = base_xy
    tx, ty = top_xy
    dz = 2.35 - 0.0          # 竖直高度差由调用方保证 top 高 2.35
    d = Vector((tx - bx, ty - by, 2.35))
    L = d.length
    if L < 0.1:
        return
    zax = d.normalized()
    # 取任一不平行向量做叉积
    ref = Vector((0, 0, 1)) if abs(zax.z) < 0.9 else Vector((1, 0, 0))
    xax = zax.cross(ref).normalized()
    yax = zax.cross(xax).normalized()
    m = mathutils.Matrix((
        (xax.x, yax.x, zax.x, (bx + tx) / 2),
        (xax.y, yax.y, zax.y, (by + ty) / 2),
        (xax.z, yax.z, zax.z, 2.35 * 0.5),
        (0, 0, 0, 1),
    )) @ mathutils.Matrix.Diagonal((thickness, thickness, L, 1.0))
    res = bmesh.ops.create_cube(b.bm, size=1.0)
    for v in res["verts"]:
        v.co = m @ v.co
    for fc in {fc for v in res["verts"] for fc in v.link_faces}:
        fc.material_index = b.idx[mat]


def tree_support(b: Builder, cx: float, cy: float, ang: float):
    """绿色钢管三脚树撑：3 根斜撑 + 顶部抱箍环（实拍青绿钢管）。"""
    # 抱箍环（4 短柱近似）
    for k in range(4):
        a = ang + k * math.pi / 2
        px, py = cx + 0.42 * math.cos(a), cy + 0.42 * math.sin(a)
        b.box(Vector((px, py, 0)), Vector((math.cos(a), math.sin(a), 0)),
              Vector((-math.sin(a), math.cos(a), 0)),
              0.30, 0.10, 0.10, 2.35, "街道_树撑绿")
    # 3 根斜撑（地面锚固点 → 抱箍）
    for k in range(3):
        a = ang + k * (2 * math.pi / 3)
        gx, gy = cx + 1.55 * math.cos(a), cy + 1.55 * math.sin(a)
        tx, ty = cx + 0.38 * math.cos(a), cy + 0.38 * math.sin(a)
        slope_pipe(b, (gx, gy), (tx, ty), 0.055, "街道_树撑绿")
        # 地面锚固板
        b.box(Vector((gx, gy, 0)), Vector((1, 0, 0)), Vector((0, 1, 0)),
              0.16, 0.16, 0.12, 0.0, "街道_树撑绿")


def wood_support(b: Builder, cx: float, cy: float, ang: float):
    """浅木色三脚树撑（珠科大道实拍木撑）。"""
    for k in range(3):
        a = ang + k * (2 * math.pi / 3)
        gx, gy = cx + 1.35 * math.cos(a), cy + 1.35 * math.sin(a)
        tx, ty = cx + 0.30 * math.cos(a), cy + 0.30 * math.sin(a)
        slope_pipe(b, (gx, gy), (tx, ty), 0.075, "街道_木撑")


def lamp_post(b: Builder, cx: float, cy: float):
    """蓝色灯杆 + 白色灯头（高 8 m）。"""
    b.box(Vector((cx, cy, 0)), Vector((1, 0, 0)), Vector((0, 1, 0)),
          0.20, 0.20, 0.35, 0.0, "街道_灯杆蓝")
    b.box(Vector((cx, cy, 0)), Vector((1, 0, 0)), Vector((0, 1, 0)),
          0.13, 0.13, 7.6, 0.30, "街道_灯杆蓝", bevel=0.015)
    # 悬臂 + 灯头
    b.box(Vector((cx + 0.85, cy, 0)), Vector((1, 0, 0)), Vector((0, 1, 0)),
          1.85, 0.10, 0.10, 7.75, "街道_灯杆蓝")
    b.box(Vector((cx + 1.65, cy, 0)), Vector((1, 0, 0)), Vector((0, 1, 0)),
          0.55, 0.26, 0.18, 7.62, "街道_灯头白")


def paver_strip(b: Builder, pts, width: float, z: float = 0.07, mat: str = "街道_透水砖"):
    """沿折线铺设人行砖带（分段梯形近似）。"""
    for i in range(len(pts) - 1):
        x0, y0 = pts[i]
        x1, y1 = pts[i + 1]
        dx, dy = x1 - x0, y1 - y0
        L = math.hypot(dx, dy)
        if L < 0.5:
            continue
        ux, uy = dx / L, dy / L
        mx, my = (x0 + x1) / 2, (y0 + y1) / 2
        b.box(Vector((mx, my, 0)), Vector((ux, uy, 0)), Vector((-uy, ux, 0)),
              L + 0.3, width, 0.10, z, mat)


# ------------------------------------------------------------------ main
ROADS = [
    # (名称, 偏移m, 树撑间距m, 灯杆间距m)
    ("吉林大路", 6.2, 13.0, 32.0),
    ("丹桂路", 5.0, 14.0, 36.0),
    ("翠榕路", 4.6, 14.0, 36.0),
    ("紫荊路", 4.2, 15.0, 38.0),
]


def road_polylines(nodes, data):
    out = []
    for e in data:
        t = e.get("tags", {})
        if e.get("type") != "way":
            continue
        if t.get("highway") not in ("primary", "secondary", "tertiary", "residential", "unclassified"):
            continue
        pts = [xy(nodes[n]["lon"], nodes[n]["lat"]) for n in e.get("nodes", []) if n in nodes]
        if len(pts) < 2:
            continue
        # 双向重复 way 去重（同路反向）
        s, t2 = pts[0], pts[-1]
        dup = False
        for _, q in out:
            a, b2 = q[0], q[-1]
            if (math.hypot(s[0] - a[0], s[1] - a[1]) < 15 and math.hypot(t2[0] - b2[0], t2[1] - b2[1]) < 15) or \
               (math.hypot(s[0] - b2[0], s[1] - b2[1]) < 15 and math.hypot(t2[0] - a[0], t2[1] - a[1]) < 15):
                dup = True
                break
        if not dup:
            out.append((t.get("name") or "", pts))
    return out


def main():
    only = None
    rest = sys.argv[sys.argv.index("--") + 1:] if "--" in sys.argv else []
    do_render = "--render" in rest
    do_ao = "--no-ao" not in rest

    data, nodes, ways = load_osm()
    bpy.ops.wm.read_factory_settings(use_empty=True)
    mats = build_street_materials()
    b = Builder(mats)

    roads = road_polylines(nodes, data)
    n_tree = n_lamp = 0

    # Load actual tree positions exported by refine_campus.py so stakes never spawn without a tree
    tree_pos_path = HERE / "tree_positions.json"
    tree_pts = json.loads(tree_pos_path.read_text(encoding="utf-8")) if tree_pos_path.exists() else None

    def find_matching_tree(qx: float, qy: float, max_dist: float = 3.2):
        if tree_pts is None:
            return (qx, qy)
        best_p, best_d2 = None, max_dist * max_dist
        for tx, ty in tree_pts:
            d2 = (tx - qx) ** 2 + (ty - qy) ** 2
            if d2 < best_d2:
                best_d2 = d2
                best_p = (tx, ty)
        return best_p

    for name, pts in roads:
        pts = dedupe(pts, 1.2)
        if len(pts) < 2:
            continue
        # 沿线步进
        segs = []
        total = 0.0
        for i in range(len(pts) - 1):
            x0, y0 = pts[i]
            x1, y1 = pts[i + 1]
            L = math.hypot(x1 - x0, y1 - y0)
            if L > 1.0:
                segs.append((total, total + L, (x0, y0), (x1, y1), L))
                total += L
        if total < 40:
            continue
        if name not in ("吉林大路", "丹桂路", "翠榕路", "紫荊路", "椰林大道"):
            continue
        is_main = name in ("吉林大路", "丹桂路")
        off = 6.2 if name == "吉林大路" else (5.0 if is_main else 4.2)
        tree_step = 22.0 if name == "吉林大路" else 24.0
        lamp_step = 48.0 if name == "吉林大路" else 54.0
        # 珠科大道（吉林大路）：红砖人行 + 木撑；其余：透水砖 + 绿钢管撑
        pave_mat = "街道_红砖人行" if name == "吉林大路" else "街道_透水砖"
        support_fn = wood_support if name == "吉林大路" else tree_support

        # 透水砖人行道（两侧）
        left, right = [], []
        for s in range(0, int(total) + 1, 8):
            for arr, sgn in ((left, 1), (right, -1)):
                for a0, a1, p0, p1, L in segs:
                    if a0 <= s <= a1:
                        t = (s - a0) / max(L, 1e-6)
                        x = p0[0] + (p1[0] - p0[0]) * t
                        y = p0[1] + (p1[1] - p0[1]) * t
                        ux, uy = (p1[0] - p0[0]) / L, (p1[1] - p0[1]) / L
                        nx, ny = -uy * sgn, ux * sgn
                        arr.append((x + nx * (off + 1.6), y + ny * (off + 1.6)))
                        break
        if len(left) >= 2:
            paver_strip(b, left, 2.6, mat=pave_mat)
        if len(right) >= 2:
            paver_strip(b, right, 2.6, mat=pave_mat)

        # 树撑（两侧）
        s = 2.0
        while s < total - 2:
            for sgn in (1, -1):
                for a0, a1, p0, p1, L in segs:
                    if a0 <= s <= a1:
                        t = (s - a0) / max(L, 1e-6)
                        x = p0[0] + (p1[0] - p0[0]) * t
                        y = p0[1] + (p1[1] - p0[1]) * t
                        ux, uy = (p1[0] - p0[0]) / L, (p1[1] - p0[1]) / L
                        nx, ny = -uy * sgn, ux * sgn
                        sx, sy = x + nx * off, y + ny * off
                        matched = find_matching_tree(sx, sy)
                        if matched is not None:
                            support_fn(b, matched[0], matched[1],
                                       math.atan2(ny, nx))
                            n_tree += 1
                        break
            s += tree_step

        # 灯杆（两侧交替）
        s = 8.0
        side = 1
        while s < total - 4:
            for a0, a1, p0, p1, L in segs:
                if a0 <= s <= a1:
                    t = (s - a0) / max(L, 1e-6)
                    x = p0[0] + (p1[0] - p0[0]) * t
                    y = p0[1] + (p1[1] - p0[1]) * t
                    ux, uy = (p1[0] - p0[0]) / L, (p1[1] - p0[1]) / L
                    nx, ny = -uy * side, ux * side
                    lamp_post(b, x + nx * (off - 0.8), y + ny * (off - 0.8))
                    n_lamp += 1
                    break
            side = -side
            s += lamp_step

    # 德园广场：三面临路绿地公园——圆形铺装 + 白色曲径 + 廊架亭 + 跌水 + 浓荫乔木
    dcx, dcy = 30.0, 60.0
    # 绿地基底（圆形）
    ring_lawn = [(dcx + 52.0 * math.cos(2 * math.pi * k / 28),
                  dcy + 46.0 * math.sin(2 * math.pi * k / 28)) for k in range(29)]
    paver_strip(b, ring_lawn, 26.0, z=0.05, mat="街道_草地")
    # 圆形铺装广场（砾石/水磨石，半径 11 m）
    ring_court = [(dcx - 12 + 11.0 * math.cos(2 * math.pi * k / 22),
                   dcy + 6.0 + 11.0 * math.sin(2 * math.pi * k / 22)) for k in range(23)]
    paver_strip(b, ring_court, 10.5, z=0.12, mat="街道_白曲径")
    # 自由曲径（两条 S 形白径）
    for sgn, yoff in ((1, -20.0), (-1, 18.0)):
        path = []
        for k in range(22):
            t = k / 21.0
            px = dcx - 42 + 84 * t
            py = dcy + yoff + sgn * 14.0 * math.sin(t * math.pi * 1.8 + 0.6)
            path.append((px, py))
        paver_strip(b, path, 2.4, z=0.11, mat="街道_白曲径")
    # 廊架亭（白色构架 + 平顶）
    gx, gy = dcx + 22.0, dcy - 12.0
    for k in range(4):
        a = k * math.pi / 2 + math.pi / 4
        b.box(Vector((gx + 3.4 * math.cos(a), gy + 3.4 * math.sin(a), 0)),
              Vector((1, 0, 0)), Vector((0, 1, 0)), 0.30, 0.30, 3.6, 0.12,
              "街道_白曲径")
    b.box(Vector((gx, gy, 0)), Vector((1, 0, 0)), Vector((0, 1, 0)),
          8.2, 8.2, 0.26, 3.72, "街道_白曲径")
    for k in range(6):
        b.box(Vector((gx, gy - 3.5 + k * 1.4, 0)), Vector((1, 0, 0)), Vector((0, 1, 0)),
              8.4, 0.12, 0.18, 3.98, "街道_白曲径")
    # 跌水（白色跌水台 + 水面）
    wx, wy = dcx - 18.0, dcy - 16.0
    for k in range(3):
        b.box(Vector((wx, wy - k * 1.9, 0)), Vector((1, 0, 0)), Vector((0, 1, 0)),
              7.0 - k * 1.2, 2.2, 0.34, 0.12 + k * 0.34, "街道_白曲径")
    b.box(Vector((wx, wy + 2.6, 0)), Vector((1, 0, 0)), Vector((0, 1, 0)),
          7.6, 3.0, 0.14, 0.10, "街道_景观水")
    # 浓荫乔木（绿球树冠）
    import random as _rnd
    _rnd.seed(21)
    for k in range(12):
        a = _rnd.uniform(0, 2 * math.pi)
        r = _rnd.uniform(14.0, 48.0)
        tx, ty = dcx + r * math.cos(a) * 1.05, dcy + r * math.sin(a) * 0.92
        if (tx - dcx + 12) ** 2 + (ty - dcy - 6) ** 2 < 13 ** 2:
            continue  # 避开圆广场
        trunk_h = _rnd.uniform(3.2, 5.0)
        b.box(Vector((tx, ty, 0)), Vector((1, 0, 0)), Vector((0, 1, 0)),
              0.42, 0.42, trunk_h, 0.0, "街道_木撑")
        cr = _rnd.uniform(2.6, 4.2)
        res = bmesh.ops.create_uvsphere(b.bm, u_segments=8, v_segments=5, radius=cr)
        for v in res["verts"]:
            v.co.x += tx
            v.co.y += ty
            v.co.z += trunk_h + cr * 0.72
        for fc in {fc for v in res["verts"] for fc in v.link_faces}:
            fc.material_index = b.idx["街道_草地"]
    print("[street] deyuan plaza built")

    # 东门地球仪广场：环形透水砖铺装
    gcx, gcy = 287.0, -601.0
    ring = []
    for k in range(25):
        a = 2 * math.pi * k / 24
        ring.append((gcx + 17.0 * math.cos(a), gcy + 17.0 * math.sin(a)))
    ring.append(ring[0])
    paver_strip(b, ring, 7.0)
    for k in range(6):
        a = k * math.pi / 3 + 0.26
        sx, sy = gcx + 22.0 * math.cos(a), gcy + 22.0 * math.sin(a)
        matched = find_matching_tree(sx, sy)
        if matched is not None:
            tree_support(b, matched[0], matched[1], a)
            n_tree += 1

    # 南二门：绿色钢管树撑 + 透水砖（吉林大路南端，实拍特写）
    sx, sy = -281.0, -918.0
    for k in range(8):
        t = k / 7.0
        px, py = sx + 26.0 * t, sy + 30.0 * t
        for sgn in (1, -1):
            qx, qy = px + sgn * 6.5, py - sgn * 1.2
            matched = find_matching_tree(qx, qy)
            if matched is not None:
                tree_support(b, matched[0], matched[1], math.atan2(1.2, -6.5 * sgn))
                n_tree += 1
    paver_strip(b, [(sx + 26 * k / 6, sy + 30 * k / 6 + 8.0) for k in range(7)], 2.8)

    print(f"[street] trees={n_tree} lamps={n_lamp}")
    ob = b.to_object("street_furniture", do_ao=do_ao)
    out = OUT_DIR / "street_furniture.glb"
    export_glb(ob, out)
    print(f"[export] {out} {out.stat().st_size/1e6:.2f}MB")
    if do_render:
        render_preview(ob, "street", HERE / "renders")
    print("[street] DONE")


if __name__ == "__main__":
    main()
