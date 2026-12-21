"""Batch hero builder for 珠科其余楼栋（宿舍群 / 实验楼 / 雅韵楼 / 体育馆 / 饭堂 / 学术交流中心 / 怀德楼 / 游泳馆）.

Reuses Builder / materials / OSM io / export from build_teach_hero.
Each building's footprint comes from OSM (absolute world coords) and is
aligned to 《全校地图与实拍对齐总表》blender_center.

Run:
    blender -b --python build_extra_hero.py -- [--only key] [--no-ao] [--render]
"""

from __future__ import annotations

import importlib.util
import json
import math
import sys
from pathlib import Path

import bpy
import bmesh
from mathutils import Vector

HERE = Path(__file__).resolve().parent
ROOT = HERE.parent

_spec = importlib.util.spec_from_file_location("teach_hero", HERE / "build_teach_hero.py")
th = importlib.util.module_from_spec(_spec)
_spec.loader.exec_module(th)

Builder = th.Builder
build_pbr_materials = th.build_pbr_materials
load_osm = th.load_osm
polygon_for = th.polygon_for
dedupe = th.dedupe
ccw = th.ccw
ring_centroid = th.ring_centroid
export_glb = th.export_glb
render_preview = th.render_preview
_punched_windows = th._punched_windows
_wall_ribbon = th._wall_ribbon
OUT_DIR = th.OUT_DIR


# --------------------------------------------------------------------- specs
# style keys: dorm / brick_ribbon / orange_bands / hall / glass_canteen /
#             brick_highwin / courtyard / huide / pool /
#             jiufan_portico / gym_wuhuan / library_brick / pool_aux /
#             golf_center / canopy_pitch
def _dorm(osm_id, name, out):
    return dict(osm_id=osm_id, name=name, floors=6, style="dorm", out=out)


def _add_extra_materials(mats: dict) -> dict:
    """补充草坪/橙蓝饰面/绿帆布/泳池砖/锈钢等专色材质。"""

    def flat(name, color, rough=0.8, metal=0.0):
        if name in mats:
            return
        m = bpy.data.materials.new(name)
        m.use_nodes = True
        nt = m.node_tree
        nt.nodes.clear()
        out = nt.nodes.new("ShaderNodeOutputMaterial")
        bsdf = nt.nodes.new("ShaderNodeBsdfPrincipled")
        bsdf.inputs["Roughness"].default_value = rough
        bsdf.inputs["Metallic"].default_value = metal
        nt.links.new(bsdf.outputs["BSDF"], out.inputs["Surface"])
        vc = nt.nodes.new("ShaderNodeVertexColor")
        vc.layer_name = "Col"
        mix = nt.nodes.new("ShaderNodeMix")
        mix.data_type = "RGBA"
        mix.blend_type = "MULTIPLY"
        mix.inputs["Factor"].default_value = 1.0
        rgb = nt.nodes.new("ShaderNodeRGB")
        rgb.outputs["Color"].default_value = (*color, 1.0)
        nt.links.new(rgb.outputs["Color"], mix.inputs[6])
        nt.links.new(vc.outputs["Color"], mix.inputs[7])
        nt.links.new(mix.outputs[2], bsdf.inputs["Base Color"])
        mats[name] = m

    flat("教学_草坪", (0.28, 0.46, 0.20), 0.95)
    flat("教学_人造草", (0.22, 0.42, 0.18), 0.92)
    flat("教学_橙色饰面", (0.78, 0.38, 0.12), 0.72)
    flat("教学_蓝色饰面", (0.16, 0.34, 0.58), 0.62)
    flat("教学_绿色帆布", (0.20, 0.32, 0.22), 0.88)
    flat("教学_泳池砖", (0.12, 0.42, 0.62), 0.30)
    flat("教学_锈色钢", (0.52, 0.26, 0.14), 0.55, 0.35)
    # 街道体系（与 build_street_furniture 同色，供膳香园等引用）
    flat("街道_红砖人行", (0.56, 0.28, 0.24), 0.78)
    flat("街道_灯头白", (0.92, 0.92, 0.90), 0.42, 0.10)
    flat("街道_透水砖", (0.62, 0.60, 0.56), 0.82)
    flat("街道_灯杆蓝", (0.13, 0.38, 0.66), 0.48, 0.35)
    flat("街道_树撑绿", (0.14, 0.42, 0.36), 0.55, 0.25)
    flat("街道_木撑", (0.62, 0.48, 0.30), 0.72)
    flat("街道_草地", (0.24, 0.38, 0.18), 0.92)
    flat("街道_白曲径", (0.84, 0.82, 0.78), 0.68)
    # 宿舍 2F 鲜绿裙带（榕五视频实拍 #2F9E4F 亮绿）
    flat("教学_裙带绿", (0.15, 0.56, 0.25), 0.62)
    return mats


DORM_CLUSTERS = {
    "meiyuan": dict(
        out="meiyuan_dorms.glb", lod0=r"^梅园\d+栋",
        members=[
            _dorm(665161078, "梅园1栋", None), _dorm(665161077, "梅园2栋", None),
            _dorm(665161076, "梅园3栋", None), _dorm(665161075, "梅园4栋", None),
            _dorm(665161074, "梅园5栋", None), _dorm(665161073, "梅园6栋", None),
        ]),
    "guiyuan": dict(
        out="guiyuan_dorms.glb", lod0=r"^桂园\d+栋",
        members=[
            _dorm(665161072, "桂园1栋", None), _dorm(665161071, "桂园2栋", None),
            _dorm(665161066, "桂园3栋", None), _dorm(665161065, "桂园4栋", None),
            _dorm(635574388, "桂园5栋", None), _dorm(665161068, "桂园6栋", None),
            _dorm(665161069, "桂园7栋", None),
        ]),
    "rongyuan_west": dict(
        out="rongyuan_west_dorms.glb", lod0=r"^榕园[1-9]栋|^榕园10栋",
        members=[
            _dorm(665161079, "榕园1栋", None), _dorm(665161080, "榕园2栋", None),
            _dorm(665161081, "榕园3栋", None), _dorm(665161082, "榕园4栋", None),
            _dorm(20125287, "榕园5栋", None), _dorm(20125286, "榕园6栋", None),
            _dorm(20125285, "榕园7栋", None), _dorm(20125284, "榕园8栋", None),
            _dorm(20125283, "榕园9栋", None), _dorm(20125282, "榕园10栋", None),
        ]),
    "rongyuan_east": dict(
        out="rongyuan_east_dorms.glb", lod0=r"^榕园1[1-4]栋",
        members=[
            _dorm(665161086, "榕园13栋", None), _dorm(665161087, "榕园12栋", None),
            _dorm(665161088, "榕园11栋", None), _dorm(665161089, "榕园14栋", None),
        ]),
    "zhuyuan": dict(
        out="zhuyuan_dorms.glb", lod0=r"^(竹园|康园)\d+栋",
        members=[
            _dorm(1015267950, "竹园1栋", None), _dorm(1015267951, "竹园2栋", None),
            _dorm(1469350845, "竹园3栋", None), _dorm(1314976408, "竹园4栋", None),
            _dorm(1314976407, "竹园5栋", None), _dorm(1314976406, "竹园6栋", None),
            _dorm(1314976405, "竹园7栋", None), _dorm(1314976404, "竹园8栋", None),
            _dorm(1314976409, "竹园9栋", None), _dorm(1314976410, "竹园10栋", None),
            _dorm(1015267948, "康园1栋", None), _dorm(1015267949, "康园2栋", None),
        ]),
}

SINGLES = {
    "minxue": dict(
        osm_id=1306620025, name="敏学楼", floors=5, style="brick_ribbon",
        out="minxue_building.glb", center=(232.2, 159.38)),
    "yayun": dict(
        osm_id=1306711849, name="雅韵楼", floors=5, style="orange_bands",
        out="yayun_building.glb", center=(-338.17, -1207.58)),
    "wuhuan": dict(
        osm_id=170277511, name="五环体育馆", floors=1, style="gym_wuhuan",
        out="wuhuan_gym.glb", center=(-204.98, -1010.89), z_gf=11.0, fh=1.0),
    "jiufan": dict(
        osm_id=170640776, name="知味园", floors=3, style="jiufan_portico",
        out="jiufan_canteen.glb", center=(-494.91, -766.54), z_gf=5.6),
    "shanxiang": dict(
        osm_id=1306711848, name="膳香园", floors=2, style="shanxiang_canteen",
        out="shanxiang_canteen.glb", center=(327.6, 563.69), z_gf=4.8, fh=4.2),
    "xueshu": dict(
        osm_id=20125186, name="学术交流中心", floors=3, style="courtyard",
        out="xueshu_center.glb", center=(-459.68, -266.51)),
    "huide_w": dict(
        osm_id=1469350840, name="怀德楼", floors=4, style="huide",
        out="huide_west.glb", center=(7.52, 288.22)),
    "huide_e": dict(
        osm_id=1469350841, name="怀德楼实训", floors=3, style="huide",
        out="huide_east.glb", center=(61.58, 325.77)),
    "youyong": dict(
        osm_id=1469350849, name="游泳馆", floors=3, style="pool_aux",
        out="youyong_guan.glb", center=(-664.38, -887.44), z_gf=4.6, fh=3.4),
    "library": dict(
        osm_id=20125294, name="图书馆", floors=8, floors_wing=4, style="library_brick",
        main_ring="central",
        out="library_building.glb", center=(251.06, -122.86), z_gf=5.2, fh=4.3),
    "fengyu": dict(
        osm_id=156860389, name="风雨足球场", floors=1, style="canopy_pitch",
        out="fengyu_pitch.glb", center=(-723.0, -753.0), z_gf=1.0, fh=1.0),
    "golf": dict(
        name="高尔夫教学中心", floors=1, style="golf_center", manual_ring=True,
        out="golf_center.glb", center=(-60.0, -955.0), z_gf=4.2, fh=1.0,
        ring=[(-28, -982), (8, -962), (2, -938), (-34, -958)]),
}


# ------------------------------------------------------------------ facades
_ROOF_PYRAMID = False   # 梅园端塔绿瓦金字塔顶开关（群集构建时置 True）


def facade_dorm(b, a, u, nrm, L, fz, fh_f, f, floors, wall_t, z_gf):
    """宿舍：米白板楼 + 连续窗带 + 赤陶鲑鱼粉楼梯塔（短边端墙，梅园/榕园实拍色）。"""
    is_end = L < 15.0
    if is_end:
        # 端墙楼梯塔：赤陶鲑鱼粉 + 窄条窗（实墙落地）
        b.box(a + u * (L * 0.5) + nrm * (wall_t * 0.5), u, nrm, L, wall_t, fh_f, fz,
              "教学_赤陶塔PBR")
        mid = a + u * (L * 0.5)
        win_z0 = fz + 1.0
        win_h = min(1.6, fh_f - 1.75)
        if win_h > 0.6:
            b.box(mid + nrm * (wall_t * 0.5 - 0.16), u, nrm, min(1.6, L - 1.2), 0.05,
                  win_h, win_z0, "教学_玻璃")
            b.box(mid + nrm * (wall_t * 0.5 - 0.10), u, nrm, min(1.8, L - 1.0), 0.16,
                  win_h + 0.2, win_z0 - 0.1, "教学_深灰铝框")
        # 绿瓦金字塔顶（梅园实拍标志性中式绿顶，仅顶层一次性生成）
        if _ROOF_PYRAMID and f == floors - 1:
            base_r = max(3.2, L * 0.42)
            res = bmesh.ops.create_cone(b.bm, cap_ends=True, segments=4,
                                        radius1=base_r, radius2=0.02, depth=2.6)
            for v in res["verts"]:
                v.co.x += mid.x + nrm.x * (wall_t * 0.5)
                v.co.y += mid.y + nrm.y * (wall_t * 0.5)
                v.co.z += fz + fh_f + 1.28
            for fc in {fc for v in res["verts"] for fc in v.link_faces}:
                fc.material_index = b.idx["教学_绿瓦"]
        return
    if f == 0:
        # 底层架空柱廊（视频实拍：柱廊停自行车，无实墙）
        col_n = max(3, int(round(L / 4.8)))
        for k in range(col_n + 1):
            p = a + u * (L * k / col_n)
            b.box(p + nrm * (wall_t * 0.5 + 0.55), u, nrm, 0.58, 0.58, fh_f,
                  fz, "教学_赤陶塔PBR", bevel=0.03)
        # 2F 鲜绿裙带（实拍标志性亮绿水平带，位于架空层顶板边）
        mid = a + u * (L * 0.5)
        b.box(mid + nrm * (wall_t * 0.5 + 0.75), u, nrm, L + 0.6, 1.85,
              0.55, fz + fh_f - 0.55, "教学_裙带绿", bevel=0.02)
    else:
        _wall_ribbon(b, a, u, nrm, L, fz, fh_f, wall_t, "教学_米白涂料PBR",
                     win_z_off=1.00, win_h_off=1.75, recess=0.20)
        # 阳台栏板（每层外挑）
        mid = a + u * (L * 0.5)
        b.box(mid + nrm * (wall_t * 0.5 + 0.55), u, nrm, L - 0.20, 1.15,
              1.05, fz + 0.20, "教学_米白涂料PBR", bevel=0.02)


def facade_brick_ribbon(b, a, u, nrm, L, fz, fh_f, f, floors, wall_t, z_gf):
    """敏学楼：亮橙陶土主墙（#C87528）+ 白色横带窗 + 薄荷绿入口段。"""
    win_z0 = fz + 1.35
    win_h = fh_f - 2.35
    _wall_ribbon(b, a, u, nrm, L, fz, fh_f, wall_t, "教学_橙陶土PBR",
                 win_z_off=1.35, win_h_off=2.35, recess=0.16)
    if win_h > 0.7:
        mid = a + u * (L * 0.5)
        bays = max(2, int(round(L / 2.8)))
        for k in range(bays + 1):
            p = a + u * (L * k / bays)
            b.box(p + nrm * (wall_t * 0.5 - 0.02), u, nrm, 0.16, 0.18,
                  win_h, win_z0, "教学_白窗框")
        b.box(mid + nrm * (wall_t * 0.5 + 0.02), u, nrm, L - 0.12, 0.26,
              0.30, win_z0 - 0.42, "教学_白窗框", bevel=0.02)
        b.box(mid + nrm * (wall_t * 0.5 + 0.02), u, nrm, L - 0.12, 0.26,
              0.30, win_z0 + win_h + 0.10, "教学_白窗框", bevel=0.02)
    # 薄荷绿入口段（长边中段约 9 m，实拍标志性浅绿）
    if L > 22.0:
        mid = a + u * (L * 0.5)
        bw2 = min(9.0, L * 0.32)
        b.box(mid + nrm * (wall_t * 0.5 + 0.06), u, nrm, bw2, 0.22,
              fh_f - 0.35, fz + 0.18, "教学_薄荷绿", bevel=0.02)
        b.box(mid + nrm * (wall_t * 0.5 - 0.12), u, nrm, bw2 - 0.6, 0.06,
              fh_f - 1.10, fz + 0.55, "教学_玻璃")
    if f == 0:
        col_n = max(2, int(round(L / 5.5)))
        for k in range(col_n + 1):
            p = a + u * (L * k / col_n)
            b.box(p + nrm * (wall_t * 0.5 + 0.30), u, nrm, 0.55, 0.55, fh_f,
                  fz, "教学_白窗框", bevel=0.03)


def facade_orange_bands(b, a, u, nrm, L, fz, fh_f, f, floors, wall_t, z_gf):
    """雅韵楼：暖橙面砖 + 白色层间带 + 大玻璃窗。"""
    win_z0 = fz + 1.00
    win_h = fh_f - 1.85
    mid = a + u * (L * 0.5)
    # 窗台下 / 窗上过梁
    b.box(mid + nrm * (wall_t * 0.5), u, nrm, L, wall_t, 1.00, fz, "教学_红褐面砖")
    b.box(mid + nrm * (wall_t * 0.5), u, nrm, L, wall_t, 0.85, win_z0 + win_h,
          "教学_红褐面砖")
    if win_h > 0.7:
        bay = 3.2
        nw = max(1, int(round(L / bay)))
        step = L / nw
        win_w = min(2.5, step - 0.80)
        for k in range(nw + 1):
            p = a + u * (step * k)
            b.box(p + nrm * (wall_t * 0.5), u, nrm, step - win_w + 0.05, wall_t,
                  win_h, win_z0, "教学_红褐面砖")
        for k in range(nw):
            p = a + u * (step * (k + 0.5))
            b.box(p + nrm * (wall_t * 0.5 - 0.12), u, nrm,
                  win_w - 0.10, 0.05, win_h - 0.10, win_z0 + 0.05, "教学_室内暗影")
            b.box(p + nrm * (wall_t * 0.5 - 0.06), u, nrm,
                  win_w - 0.10, 0.05, win_h - 0.10, win_z0 + 0.05, "教学_玻璃")
            for t in (-0.33, 0.0, 0.33):
                mp = p + u * (t * win_w)
                b.box(mp + nrm * (wall_t * 0.5 - 0.02), u, nrm,
                      0.09, 0.14, win_h - 0.10, win_z0 + 0.05, "教学_白窗框")
    # 白色层间带
    b.box(mid + nrm * (wall_t * 0.5 + 0.04), u, nrm, L + 0.06, 0.34,
          0.36, fz + fh_f - 0.36, "教学_白窗框", bevel=0.02)


def facade_hall(b, a, u, nrm, L, fz, fh_f, f, floors, wall_t, z_gf):
    """五环体育馆：浅米白大墙面 + 橙红斜柱意象 + 高侧窗带。"""
    mid = a + u * (L * 0.5)
    win_z0 = fz + fh_f * 0.55
    win_h = fh_f * 0.30
    # 墙体：窗带以下 / 以上
    b.box(mid + nrm * (wall_t * 0.5), u, nrm, L, wall_t, win_z0 - fz, fz,
          "教学_米白涂料PBR")
    b.box(mid + nrm * (wall_t * 0.5), u, nrm, L, wall_t,
          fz + fh_f - (win_z0 + win_h), win_z0 + win_h, "教学_米白涂料PBR")
    if win_h > 0.8:
        b.box(mid + nrm * (wall_t * 0.5 - 0.16), u, nrm, L - 0.30, 0.05,
              win_h, win_z0, "教学_室内暗影")
        b.box(mid + nrm * (wall_t * 0.5 - 0.10), u, nrm, L - 0.30, 0.05,
              win_h, win_z0, "教学_玻璃")
        bays = max(2, int(round(L / 4.5)))
        for k in range(bays + 1):
            p = a + u * (L * k / bays)
            b.box(p + nrm * (wall_t * 0.5 - 0.02), u, nrm, 0.24, 0.16,
                  win_h, win_z0, "教学_深灰铝框")
    # 橙红斜柱（竖柱+顶部斜撑块）
    cols = max(2, int(round(L / 7.5)))
    for k in range(cols):
        p = a + u * (L * (k + 0.5) / cols)
        b.box(p + nrm * (wall_t * 0.5 + 0.20), u, nrm, 0.85, 0.55,
              fh_f * 0.92, fz, "教学_红褐面砖", bevel=0.03)
        b.box(p + u * 0.9 + nrm * (wall_t * 0.5 + 0.30), u, nrm, 1.55, 0.50,
              0.75, fz + fh_f - 1.35, "教学_红褐面砖", bevel=0.03)
    # 屋面挑檐
    b.box(mid + nrm * (wall_t * 0.5 + 0.55), u, nrm, L + 1.4, 2.1,
          0.55, fz + fh_f - 0.55, "教学_屋面", bevel=0.04)


def facade_glass_canteen(b, a, u, nrm, L, fz, fh_f, f, floors, wall_t, z_gf):
    """旧饭堂：通透蓝玻璃幕墙 + 浅色铝合金窗间带 + 顶层构架。"""
    if f == 0:
        # 底层柱廊 + 全玻幕墙
        b.box(a + u * (L * 0.5) + nrm * (wall_t * 0.5 - 0.55), u, nrm,
              L - 0.20, 0.06, fh_f - 0.35, fz + 0.18, "教学_玻璃")
        b.box(a + u * (L * 0.5) + nrm * (wall_t * 0.5 - 0.62), u, nrm,
              L - 0.20, 0.06, fh_f - 0.35, fz + 0.18, "教学_室内暗影")
        col_n = max(3, int(round(L / 5.5)))
        for k in range(col_n + 1):
            p = a + u * (L * k / col_n)
            b.box(p + nrm * (wall_t * 0.5 + 0.15), u, nrm, 0.72, 0.72,
                  fh_f, fz, "教学_花岗岩PBR", bevel=0.03)
        mid = a + u * (L * 0.5)
        b.box(mid + nrm * (wall_t * 0.5 + 0.35), u, nrm, L + 0.55, 1.85,
              0.42, fz + fh_f - 0.42, "教学_白窗框", bevel=0.02)
    else:
        _wall_ribbon(b, a, u, nrm, L, fz, fh_f, wall_t, "教学_灰白挂板",
                     win_z_off=0.95, win_h_off=1.55, recess=0.18)
        if f == floors - 1:  # 屋顶构架
            mid = a + u * (L * 0.5)
            for k in range(max(3, int(round(L / 3.2)))):
                p = a + u * (L * (k + 0.5) / max(3, int(round(L / 3.2))))
                b.box(p + nrm * (wall_t * 0.5 + 0.25), u, nrm, 0.16, 0.16,
                      2.2, fz + fh_f, "教学_白窗框")


def facade_shanxiang(b, a, u, nrm, L, fz, fh_f, f, floors, wall_t, z_gf):
    """膳香园（新饭堂）：赤陶粉砖 + 黑框竖向高窗 + 红色竖招牌（榕五视频逐帧核对）。"""
    win_z0 = fz + 0.55
    win_h = fh_f - 1.15
    mid = a + u * (L * 0.5)
    b.box(mid + nrm * (wall_t * 0.5), u, nrm, L, wall_t, fh_f, fz,
          "教学_赤陶塔PBR")
    if win_h <= 1.2:
        return
    bay = 3.6
    nw = max(1, int(round(L / bay)))
    step = L / nw
    win_w = min(2.4, step - 0.85)
    for k in range(nw + 1):
        p = a + u * (step * k)
        b.box(p + nrm * (wall_t * 0.5 + 0.02), u, nrm, step - win_w + 0.10, 0.16,
              win_h + 0.20, win_z0 - 0.10, "教学_赤陶塔PBR")
    for k in range(nw):
        p = a + u * (step * (k + 0.5))
        # 落地黑框高窗（凹进 0.12 m）
        b.box(p + nrm * (wall_t * 0.5 - 0.12), u, nrm,
              win_w - 0.10, 0.05, win_h, win_z0, "教学_室内暗影")
        b.box(p + nrm * (wall_t * 0.5 - 0.06), u, nrm,
              win_w - 0.10, 0.05, win_h, win_z0, "教学_玻璃")
        for t in (-0.5, 0.0, 0.5):
            mp = p + u * (t * win_w * 0.5)
            b.box(mp + nrm * (wall_t * 0.5 - 0.02), u, nrm,
                  0.10, 0.12, win_h, win_z0, "教学_深灰铝框")
        for rr in (0.34, 0.68):
            b.box(p + nrm * (wall_t * 0.5 - 0.02), u, nrm,
                  win_w - 0.10, 0.12, 0.09, win_z0 + win_h * rr, "教学_深灰铝框")
    # 红色竖招牌（入口侧，实拍「膳香园 SHANXIANGYUAN」白字红底）
    if f == 0 and L > 16.0:
        p = a + u * (L * 0.22)
        b.box(p + nrm * (wall_t * 0.5 + 0.22), u, nrm,
              2.6, 0.26, 5.2, fz + 0.6, "街道_红砖人行", bevel=0.02)
        # 白字条（招牌底衬）
        b.box(p + nrm * (wall_t * 0.5 + 0.36), u, nrm,
              1.9, 0.10, 0.55, fz + 4.6, "街道_灯头白", bevel=0.01)


def facade_courtyard(b, a, u, nrm, L, fz, fh_f, f, floors, wall_t, z_gf):
    """学术交流中心：米黄/红砖合院 + 檐口出挑。"""
    is_brick = f == 0
    wall_mat = "教学_红褐面砖" if is_brick else "教学_花岗岩PBR"
    _punched_windows(b, a, u, nrm, L, fz, fh_f, wall_t, wall_mat, bay=3.4,
                     win_z_off=1.00, win_h_off=1.70)
    # 中式檐口出挑
    mid = a + u * (L * 0.5)
    b.box(mid + nrm * (wall_t * 0.5 + 0.42), u, nrm, L + 0.70, 1.15,
          0.32, fz + fh_f - 0.32, "教学_深灰铝框", bevel=0.02)


def facade_huide(b, a, u, nrm, L, fz, fh_f, f, floors, wall_t, z_gf):
    """怀德楼：珊瑚赤陶粉墙（#D08868 实拍）+ 白框高窗 + 白色阳台栏板 + 玻璃中庭。"""
    _punched_windows(b, a, u, nrm, L, fz, fh_f, wall_t, "教学_赤陶塔PBR",
                     bay=3.0, win_z_off=1.05, win_h_off=1.80)
    # 白色阳台栏板（实拍左翼白色敞廊栏杆，每层外挑）
    if L > 18.0 and f >= 1:
        mid = a + u * (L * 0.5)
        b.box(mid + nrm * (wall_t * 0.5 + 0.62), u, nrm, L * 0.42, 0.18,
              1.05, fz + 0.18, "教学_白窗框", bevel=0.02)
    if f == 0:  # 玻璃入口 + 白色雨棚
        mid = a + u * (L * 0.5)
        b.box(mid + nrm * (wall_t * 0.5 - 0.30), u, nrm, min(6.8, L - 2.0), 0.06,
              fh_f - 0.75, fz + 0.38, "教学_玻璃")
        b.box(mid + nrm * (wall_t * 0.5 + 0.10), u, nrm, min(7.5, L - 1.0), 1.35,
              0.38, fz + fh_f - 0.55, "教学_白窗框", bevel=0.02)


def facade_pool(b, a, u, nrm, L, fz, fh_f, f, floors, wall_t, z_gf):
    """游泳馆：蓝白大空间 + 高侧窗。"""
    mid = a + u * (L * 0.5)
    win_z0 = fz + fh_f * 0.52
    win_h = fh_f * 0.32
    b.box(mid + nrm * (wall_t * 0.5), u, nrm, L, wall_t, win_z0 - fz, fz,
          "教学_灰白挂板")
    b.box(mid + nrm * (wall_t * 0.5), u, nrm, L, wall_t,
          fz + fh_f - (win_z0 + win_h), win_z0 + win_h, "教学_灰白挂板")
    if win_h > 0.8:
        b.box(mid + nrm * (wall_t * 0.5 - 0.14), u, nrm, L - 0.25, 0.05,
              win_h, win_z0, "教学_室内暗影")
        b.box(mid + nrm * (wall_t * 0.5 - 0.08), u, nrm, L - 0.25, 0.05,
              win_h, win_z0, "教学_玻璃")
        bays = max(2, int(round(L / 4.2)))
        for k in range(bays + 1):
            p = a + u * (L * k / bays)
            b.box(p + nrm * (wall_t * 0.5 - 0.02), u, nrm, 0.20, 0.14,
                  win_h, win_z0, "教学_深灰铝框")
    # 蓝色腰线
    b.box(mid + nrm * (wall_t * 0.5 + 0.02), u, nrm, L + 0.04, 0.22,
          0.42, fz + fh_f * 0.28, "教学_玻璃", bevel=0.02)


def facade_jiufan_portico(b, a, u, nrm, L, fz, fh_f, f, floors, wall_t, z_gf):
    """旧饭堂：锈色陶土圆柱外廊 + 玻璃幕墙 + 构架顶棚（含天窗）。"""
    mid = a + u * (L * 0.5)
    if f == 0:
        # 全玻幕墙（退在柱廊后）
        b.box(mid + nrm * (wall_t * 0.5 - 0.85), u, nrm, L - 0.20, 0.06,
              fh_f - 0.35, fz + 0.18, "教学_玻璃")
        b.box(mid + nrm * (wall_t * 0.5 - 0.92), u, nrm, L - 0.20, 0.06,
              fh_f - 0.35, fz + 0.18, "教学_室内暗影")
    else:
        b.box(mid + nrm * (wall_t * 0.5), u, nrm, L, wall_t, fh_f, fz,
              "教学_灰白挂板")
        win_z0 = fz + 0.95
        win_h = fh_f - 1.55
        if win_h > 0.6:
            b.box(mid + nrm * (wall_t * 0.5 - 0.18), u, nrm, L - 0.10, 0.05,
                  win_h, win_z0, "教学_玻璃")
            bays = max(2, int(round(L / 3.0)))
            for k in range(bays + 1):
                p = a + u * (L * k / bays)
                b.box(p + nrm * (wall_t * 0.5 - 0.10), u, nrm, 0.14, 0.18,
                      win_h, win_z0, "教学_深灰铝框")
    # 陶土锈色圆柱（每 5.2 m，外廊全高，仅底层画一次）
    if f == 0:
        col_n = max(2, int(round(L / 5.2)))
        for k in range(col_n + 1):
            p = a + u * (L * k / col_n)
            b.box(p + nrm * (wall_t * 0.5 + 1.05), u, nrm, 0.72, 0.72,
                  z_gf + (floors - 1) * 3.5, 0.0, "教学_锈色钢", bevel=0.12)
            # 柱础
            b.box(p + nrm * (wall_t * 0.5 + 1.05), u, nrm, 1.15, 1.15,
                  0.45, 0.0, "教学_花岗岩PBR", bevel=0.03)
    if f == floors - 1:
        # 构架顶棚（锈色大挑檐 + 浅色天窗板）
        b.box(mid + nrm * (wall_t * 0.5 + 1.55), u, nrm, L + 5.5, 5.2,
              0.55, fz + fh_f - 0.30, "教学_锈色钢", bevel=0.04)
        nsky = max(1, int(round(L / 12.0)))
        for k in range(nsky):
            p = a + u * (L * (k + 0.5) / nsky)
            b.box(p + nrm * (wall_t * 0.5 + 1.55), u, nrm, 4.2, 3.2,
                  0.12, fz + fh_f + 0.28, "教学_玻璃")
        # 深色封边梁
        b.box(mid + nrm * (wall_t * 0.5 + 4.15), u, nrm, L + 5.5, 0.35,
              1.10, fz + fh_f - 0.55, "教学_锈色钢", bevel=0.03)


def facade_gym_wuhuan(b, a, u, nrm, L, fz, fh_f, f, floors, wall_t, z_gf):
    """五环体育馆：米白大墙 + 橙色壁画带 + 蓝色端部饰面 + 檐口桁架。"""
    mid = a + u * (L * 0.5)
    win_z0 = fz + fh_f * 0.60
    win_h = fh_f * 0.24
    b.box(mid + nrm * (wall_t * 0.5), u, nrm, L, wall_t, win_z0 - fz, fz,
          "教学_米白涂料PBR")
    b.box(mid + nrm * (wall_t * 0.5), u, nrm, L, wall_t,
          fz + fh_f - (win_z0 + win_h), win_z0 + win_h, "教学_米白涂料PBR")
    if win_h > 0.8:
        b.box(mid + nrm * (wall_t * 0.5 - 0.16), u, nrm, L - 0.30, 0.05,
              win_h, win_z0, "教学_室内暗影")
        b.box(mid + nrm * (wall_t * 0.5 - 0.10), u, nrm, L - 0.30, 0.05,
              win_h, win_z0, "教学_玻璃")
        bays = max(2, int(round(L / 4.5)))
        for k in range(bays + 1):
            p = a + u * (L * k / bays)
            b.box(p + nrm * (wall_t * 0.5 - 0.02), u, nrm, 0.22, 0.16,
                  win_h, win_z0, "教学_深灰铝框")
    # 橙色壁画带（窗下通长，外凸可见）
    b.box(mid + nrm * (wall_t * 0.5 + 0.28), u, nrm, L - 0.8, 0.16,
          fh_f * 0.34, fz + fh_f * 0.16, "教学_橙色饰面", bevel=0.02)
    # 端部蓝色饰面板（长边两端，外凸）
    if L > 24:
        e1 = a + u * 2.2
        e2 = a + u * (L - 2.2)
        for p in (e1, e2):
            b.box(p + nrm * (wall_t * 0.5 + 0.26), u, nrm, 3.2, 0.18,
                  fh_f * 0.80, fz + fh_f * 0.10, "教学_蓝色饰面", bevel=0.02)
    # 檐口白色桁架杆件（竖向密排）
    n_tr = max(3, int(round(L / 2.6)))
    for k in range(n_tr + 1):
        p = a + u * (L * k / n_tr)
        b.box(p + nrm * (wall_t * 0.5 + 0.30), u, nrm, 0.16, 0.42,
              1.15, fz + fh_f - 1.30, "教学_白色出屋面")
    b.box(mid + nrm * (wall_t * 0.5 + 0.30), u, nrm, L + 0.5, 0.42,
          0.22, fz + fh_f - 0.18, "教学_白色出屋面", bevel=0.02)


def facade_library_brick(b, a, u, nrm, L, fz, fh_f, f, floors, wall_t, z_gf):
    """图书馆：红褐砖 + 竖向深窗洞（标志性竖向韵律）+ 顶部白色飘板。"""
    win_z0 = fz + 0.75
    win_h = fh_f - 1.35
    mid = a + u * (L * 0.5)
    if win_h <= 0.8:
        b.box(mid + nrm * (wall_t * 0.5), u, nrm, L, wall_t, fh_f, fz, "教学_红褐砖PBR")
        return
    # 窗台下 / 窗上过梁通长实墙
    b.box(mid + nrm * (wall_t * 0.5), u, nrm, L, wall_t, 0.75, fz, "教学_红褐砖PBR")
    b.box(mid + nrm * (wall_t * 0.5), u, nrm, L, wall_t, 0.60,
          win_z0 + win_h, "教学_红褐砖PBR")
    bay = 3.3
    nw = max(1, int(round(L / bay)))
    step = L / nw
    win_w = min(1.30, step - 1.85)  # 窄竖窗，宽砖壁柱（实拍竖向韵律）
    # 砖壁柱（窗洞之间）
    for k in range(nw + 1):
        p = a + u * (step * k)
        b.box(p + nrm * (wall_t * 0.5), u, nrm, step - win_w + 0.06, wall_t,
              win_h, win_z0, "教学_红褐砖PBR")
    for k in range(nw):
        p = a + u * (step * (k + 0.5))
        # 竖向深窗洞：玻璃凹进 0.42 m（洞内可见）
        b.box(p + nrm * (wall_t * 0.5 - 0.24), u, nrm,
              win_w - 0.05, 0.05, win_h - 0.05, win_z0 + 0.03, "教学_室内暗影")
        b.box(p + nrm * (wall_t * 0.5 - 0.17), u, nrm,
              win_w - 0.05, 0.05, win_h - 0.05, win_z0 + 0.03, "教学_玻璃")
        # 横挺
        for t in (0.30, 0.64):
            b.box(p + nrm * (wall_t * 0.5 - 0.08), u, nrm,
                  win_w - 0.05, 0.10, 0.08,
                  win_z0 + 0.03 + (win_h - 0.05) * t, "教学_深灰铝框")
        # 洞口两侧砖线脚（强化深窗阴影）
        for s in (-1, 1):
            b.box(p + u * (s * (win_w * 0.5 + 0.13)) + nrm * (wall_t * 0.5 + 0.03),
                  u, nrm, 0.22, 0.50, win_h + 0.28, win_z0 - 0.14,
                  "教学_红褐砖PBR", bevel=0.02)
    # 竖向砖壁柱外凸（强化竖向韵律）
    for k in range(nw + 1):
        p = a + u * (step * k)
        b.box(p + nrm * (wall_t * 0.5 + 0.16), u, nrm, 0.52, 0.30,
              win_h + 0.6, win_z0 - 0.30, "教学_红褐砖PBR", bevel=0.02)
    # 顶部白色飘板（实拍翼顶大幅白色挑檐，非常醒目）
    b.box(mid + nrm * (wall_t * 0.5 + 0.14), u, nrm, L + 0.20, 0.46,
          0.34, fz + fh_f - 0.34, "教学_米白涂料PBR", bevel=0.02)
    if f == floors - 1:
        # 大挑檐飘板（外挑 2.6 m）
        b.box(mid + nrm * (wall_t * 0.5 + 1.35), u, nrm, L + 3.2, 2.70,
              0.58, fz + fh_f, "教学_米白涂料PBR", bevel=0.03)
        b.box(mid + nrm * (wall_t * 0.5 + 1.35), u, nrm, L + 3.2, 2.70,
              0.10, fz + fh_f + 0.58, "教学_深灰铝框", bevel=0.02)


def facade_pool_aux(b, a, u, nrm, L, fz, fh_f, f, floors, wall_t, z_gf):
    """游泳馆辅助楼：红砖 + 白横带 + 窄条窗（露天泳池配套）。"""
    _punched_windows(b, a, u, nrm, L, fz, fh_f, wall_t, "教学_红褐砖PBR",
                     bay=2.8, win_z_off=0.95, win_h_off=1.55)
    mid = a + u * (L * 0.5)
    b.box(mid + nrm * (wall_t * 0.5 + 0.04), u, nrm, L + 0.05, 0.22,
          0.32, fz + fh_f - 0.32, "教学_白窗框", bevel=0.02)


def facade_golf_center(b, a, u, nrm, L, fz, fh_f, f, floors, wall_t, z_gf):
    """高尔夫教学中心：米黄石柱 + 绿色柱裙 + 绿帆布打位 + 廊顶。"""
    b.box(a + u * (L * 0.5) + nrm * (wall_t * 0.5), u, nrm, L, wall_t, fh_f, fz,
          "教学_花岗岩PBR")
    # 开敞柱廊：每 4.2 m 一根米黄石柱（绿裙）
    col_n = max(2, int(round(L / 4.2)))
    for k in range(col_n + 1):
        p = a + u * (L * k / col_n)
        b.box(p + nrm * (wall_t * 0.5 + 0.55), u, nrm, 0.72, 0.72, fh_f,
              fz, "教学_花岗岩PBR", bevel=0.03)
        b.box(p + nrm * (wall_t * 0.5 + 0.55), u, nrm, 0.80, 0.80, 1.05,
              fz, "教学_绿色帆布", bevel=0.02)
    # 廊顶
    mid = a + u * (L * 0.5)
    b.box(mid + nrm * (wall_t * 0.5 + 0.55), u, nrm, L + 1.2, 2.6,
          0.38, fz + fh_f - 0.38, "教学_花岗岩PBR", bevel=0.02)
    # 绿帆布打位隔断（柱间）
    for k in range(col_n):
        p = a + u * (L * (k + 0.5) / col_n)
        b.box(p + nrm * (wall_t * 0.5 + 1.55), u, nrm, 3.4, 0.10,
              2.15, fz + 0.30, "教学_绿色帆布")


def facade_canopy_pitch(b, a, u, nrm, L, fz, fh_f, f, floors, wall_t, z_gf):
    """风雨球场围合：矮墙 + 围网柱意象（主体在 post_extras）。"""
    b.box(a + u * (L * 0.5) + nrm * (wall_t * 0.5), u, nrm, L, wall_t,
          max(fh_f, 1.2), 0.0, "教学_灰白挂板")
    n_p = max(2, int(round(L / 4.0)))
    for k in range(n_p + 1):
        p = a + u * (L * k / n_p)
        b.box(p + nrm * (wall_t * 0.5), u, nrm, 0.12, 0.12,
              4.2, 0.0, "教学_深灰铝框")


FACADES = {
    "dorm": facade_dorm,
    "brick_ribbon": facade_brick_ribbon,
    "orange_bands": facade_orange_bands,
    "hall": facade_hall,
    "glass_canteen": facade_glass_canteen,
    "shanxiang_canteen": facade_shanxiang,
    "courtyard": facade_courtyard,
    "huide": facade_huide,
    "pool": facade_pool,
    "jiufan_portico": facade_jiufan_portico,
    "gym_wuhuan": facade_gym_wuhuan,
    "library_brick": facade_library_brick,
    "pool_aux": facade_pool_aux,
    "golf_center": facade_golf_center,
    "canopy_pitch": facade_canopy_pitch,
}


# ------------------------------------------------------------------ builder
def build_one(spec: dict, b: Builder, rings, z_gf: float = 4.6, fh: float = 3.7):
    """把一栋楼的立面沿 rings 逐边生成（绝对坐标）。返回 (cx, cy, z_total_main)。"""
    wall_t = 0.40
    fn = FACADES[spec["style"]]
    # 主环用 floors，其余用 floors_wing。main_ring="largest"(默认) 或 "central"(最靠近整体中心)
    sized = []
    for ring in rings:
        pts = dedupe(ring, 0.35)
        if len(pts) < 3:
            continue
        aa = 0.0
        for i in range(len(pts)):
            x0, y0 = pts[i]
            x1, y1 = pts[(i + 1) % len(pts)]
            aa += x0 * y1 - x1 * y0
        area = abs(aa) * 0.5
        if area < 50.0:          # 退化环（共线/自交）跳过
            continue
        sized.append((area, pts))
    if not sized:
        return 0.0, 0.0, 0.0
    # 选定主楼环
    if spec.get("main_ring") == "central" and len(sized) >= 2:
        allc = []
        for _, pts in sized:
            n = len(pts)
            allc.append((sum(p[0] for p in pts) / n, sum(p[1] for p in pts) / n))
        gcx = sum(c[0] for c in allc) / len(allc)
        gcy = sum(c[1] for c in allc) / len(allc)
        main_idx = min(range(len(sized)),
                       key=lambda i: (allc[i][0] - gcx) ** 2 + (allc[i][1] - gcy) ** 2)
    else:
        main_idx = 0
        sized.sort(key=lambda t: -t[0])
    outer = None
    cx = cy = 0.0
    z_total_main = 0.0
    for idx, (area, pts) in enumerate(sized):
        pts = ccw(pts)
        n = len(pts)
        cx = sum(p[0] for p in pts) / n
        cy = sum(p[1] for p in pts) / n
        floors = spec["floors"] if idx == main_idx else spec.get("floors_wing", spec["floors"])
        z_base = 0.90
        z_total = z_base + z_gf + max(0, floors - 1) * fh
        if idx == main_idx:
            outer = pts
            z_total_main = z_total
        for i in range(n):
            a = Vector((*pts[i], 0.0))
            bb = Vector((*pts[(i + 1) % n], 0.0))
            d = bb - a
            L = d.length
            if L < 1.2:
                continue
            u = d.normalized()
            nrm = Vector((u.y, -u.x, 0.0))
            mid = (a + bb) * 0.5
            # 台基
            b.box(mid + nrm * (wall_t * 0.5), u, nrm, L + 0.30, wall_t + 1.10,
                  0.90, 0.0, "教学_花岗岩PBR", bevel=0.03)
            z = z_base
            for f in range(floors):
                fz = z
                fh_f = z_gf if f == 0 else fh
                fn(b, a, u, nrm, L, fz, fh_f, f, floors, wall_t, z_gf)
                z = fz + fh_f
            # 女儿墙
            b.box(mid + nrm * (wall_t * 0.5), u, nrm, L + 0.10, wall_t + 0.10,
                  1.10, z_total, "教学_米白涂料PBR", bevel=0.02)
            b.box(mid + nrm * (wall_t * 0.5), u, nrm, L + 0.30, wall_t + 0.40,
                  0.12, z_total + 1.10, "教学_深灰铝框", bevel=0.02)
        # 每个环的屋面板
        verts = [b.bm.verts.new((p[0], p[1], z_total + 0.02)) for p in pts]
        try:
            face = b.bm.faces.new(verts)
            face.material_index = b.idx["教学_屋面"]
            bmesh.ops.triangulate(b.bm, faces=[face])
        except ValueError:
            pass
    return cx, cy, z_total_main


def gable_roof(b: Builder, pts, z0: float, rise: float):
    """沿多边形生成四坡/坡屋顶意象（抬升中心脊线）。"""
    cx, cy = ring_centroid(pts)
    n = len(pts)
    low = [b.bm.verts.new((p[0], p[1], z0)) for p in pts]
    peak = b.bm.verts.new((cx, cy, z0 + rise))
    for i in range(n):
        try:
            f = b.bm.faces.new((low[i], low[(i + 1) % n], peak))
            f.material_index = b.idx["教学_屋面"]
        except ValueError:
            pass


def disc(b: Builder, center, radius: float, height: float, mat: str, z0: float,
         nx: float = 0.0, ny: float = -1.0):
    """立式圆盘/徽标：圆面法向 (nx,ny)，z0 为圆心高度，贴挂墙面。"""
    ux, uy = -ny, nx  # 圆面内水平方向
    res = bmesh.ops.create_cone(b.bm, cap_ends=True, segments=20,
                                radius1=radius, radius2=radius, depth=height)
    for v in res["verts"]:
        x, y, z = v.co.x, v.co.y, v.co.z
        # 原: x,y = 圆面内; z = 厚度轴 → 映射到 世界: u*(x) + n*(z) + Z*(y)
        v.co.x = x * ux + z * nx + center[0]
        v.co.y = x * uy + z * ny + center[1]
        v.co.z = y + z0
    for f in {f for v in res["verts"] for f in v.link_faces}:
        f.material_index = b.idx[mat]


def post_extras(spec: dict, b: Builder, rings, z_total: float):
    """按风格补屋顶/入口/标识/场地等体量。"""
    style = spec["style"]
    if not rings:
        return
    pts = ccw(dedupe(max(rings, key=lambda r: abs(signed_area_poly(r))), 0.35))
    if len(pts) < 3:
        return
    xs = [p[0] for p in pts]
    ys = [p[1] for p in pts]
    cx = (min(xs) + max(xs)) / 2
    cy = (min(ys) + max(ys)) / 2

    if style == "gym_wuhuan":
        gable_roof(b, pts, z_total + 1.15, 2.8)
        # 檐口白色封檐板沿周边
        n = len(pts)
        for i in range(n):
            a = Vector((*pts[i], 0.0))
            bb = Vector((*pts[(i + 1) % n], 0.0))
            L = (bb - a).length
            if L < 2:
                continue
            u = (bb - a).normalized()
            nrm = Vector((u.y, -u.x, 0.0))
            mid = (a + bb) * 0.5
            b.box(mid + nrm * 1.15, u, nrm, L + 0.6, 1.9, 0.42, z_total + 0.95,
                  "教学_白色出屋面", bevel=0.03)
        # 五环标志：挂最长边外侧（法向对准墙面）
        # 主立面 = 面向东南（道路/广场）的边，徽标挂其外侧
        cand = []
        for i in range(n):
            a = pts[i]
            bpt = pts[(i + 1) % n]
            L = math.hypot(bpt[0] - a[0], bpt[1] - a[1])
            ux, uy = (bpt[0] - a[0]) / max(L, 1e-6), (bpt[1] - a[1]) / max(L, 1e-6)
            nx, ny = uy, -ux
            face = nx * 0.5 + ny * -0.87  # 东南朝向得分
            cand.append((face, L, i))
        best_L2 = max(c[1] for c in cand)
        sel = [c for c in cand if c[1] >= best_L2 * 0.45]
        best_i = max(sel, key=lambda c: c[0])[2]
        a = pts[best_i]
        bpt = pts[(best_i + 1) % n]
        eL = math.hypot(bpt[0] - a[0], bpt[1] - a[1])
        ux, uy = (bpt[0] - a[0]) / eL, (bpt[1] - a[1]) / eL
        nx, ny = uy, -ux  # 外法向（CCW 环）
        mx, my = (a[0] + bpt[0]) / 2, (a[1] + bpt[1]) / 2
        ring_cols = ["教学_蓝色饰面", "教学_深灰铝框", "教学_橙色饰面",
                     "教学_绿色帆布", "教学_红褐面砖"]
        for k in range(5):
            t = (k - 2) * 3.3
            px = mx + ux * t + nx * 0.58
            py = my + uy * t + ny * 0.58
            disc(b, (px, py), 1.25, 0.30, ring_cols[k], 4.6, nx, ny)
        # 橙色斜板（短边转角处，沿边法向贴挂）
        i2 = (best_i + 2) % n
        a2 = pts[i2]
        b2 = pts[(i2 + 1) % n]
        L2 = math.hypot(b2[0] - a2[0], b2[1] - a2[1])
        if L2 > 4:
            u2x, u2y = (b2[0] - a2[0]) / L2, (b2[1] - a2[1]) / L2
            n2x, n2y = u2y, -u2x
            m2x, m2y = (a2[0] + b2[0]) / 2, (a2[1] + b2[1]) / 2
            b.box(Vector((m2x + n2x * 0.42, m2y + n2y * 0.42, 0.0)),
                  Vector((u2x, u2y, 0.0)), Vector((n2x, n2y, 0.0)),
                  min(6.2, L2 * 0.8), 0.18, 0.95, z_total * 0.42,
                  "教学_橙色饰面", bevel=0.02)
    elif style == "shanxiang_canteen":
        # 白色大跨斜面悬挑屋盖 + 白色 V 形斜柱廊（榕五→新饭堂视频逐帧核对）
        import mathutils
        # 取最长边作为停车场侧（悬挑方向 = 外法向）
        best_L, best_i = -1.0, 0
        n = len(pts)
        for i in range(n):
            a0 = pts[i]; b0 = pts[(i + 1) % n]
            L = math.hypot(b0[0] - a0[0], b0[1] - a0[1])
            if L > best_L:
                best_L, best_i = L, i
        a0 = pts[best_i]; b0 = pts[(best_i + 1) % n]
        ux, uy = (b0[0] - a0[0]) / best_L, (b0[1] - a0[1]) / best_L
        nx, ny = uy, -ux          # outward for CCW
        mx, my = (a0[0] + b0[0]) / 2, (a0[1] + b0[1]) / 2
        # 楔形悬挑屋盖：根部高 9.6、端部高 7.9，外挑 15 m（直接建在主 bmesh）
        ext = 15.0
        t0, t1 = 0.95, 0.70
        z_root, z_tip = 10.2, 8.3
        vw = []
        for (dd, ztop, zbot) in ((-1.2, z_root, z_root - t0), (ext, z_tip, z_tip - t1)):
            for s in (-1, 1):
                vw.append(b.bm.verts.new((mx + ux * s * (best_L * 0.5 + 1.2) + nx * dd,
                                          my + uy * s * (best_L * 0.5 + 1.2) + ny * dd, zbot)))
            for s in (1, -1):
                vw.append(b.bm.verts.new((mx + ux * s * (best_L * 0.5 + 1.2) + nx * dd,
                                          my + uy * s * (best_L * 0.5 + 1.2) + ny * dd, ztop)))
        faces = [(0, 1, 5, 4), (2, 3, 7, 6), (0, 3, 7, 4), (1, 2, 6, 5),
                 (0, 1, 2, 3), (4, 5, 6, 7)]
        for fidx in faces:
            try:
                fc = b.bm.faces.new([vw[i] for i in fidx])
                fc.material_index = b.idx["街道_灯头白"]
            except ValueError:
                pass
        # 白色 V 形斜柱（每 11 m 一对，上端靠拢下端分开）
        ncol = max(3, int(round(best_L / 11.0)))
        for k in range(ncol):
            px = mx + ux * (best_L * (k + 0.5) / ncol - best_L * 0.5)
            py = my + uy * (best_L * (k + 0.5) / ncol - best_L * 0.5)
            for s in (-1, 1):
                # 斜柱：从地面 (外挑 11.5 m, 分开 1.6) 到顶 (外挑 3.0, 分开 0.4)
                gx2 = px + nx * 11.5 + ux * s * 1.6
                gy2 = py + ny * 11.5 + uy * s * 1.6
                tx2 = px + nx * 3.0 + ux * s * 0.4
                ty2 = py + ny * 3.0 + uy * s * 0.4
                d = Vector((tx2 - gx2, ty2 - gy2, 8.0))
                Ln = d.length
                zax = d.normalized()
                ref = Vector((0, 0, 1)) if abs(zax.z) < 0.9 else Vector((1, 0, 0))
                xax = zax.cross(ref).normalized()
                yax = zax.cross(xax).normalized()
                m = mathutils.Matrix((
                    (xax.x, yax.x, zax.x, (gx2 + tx2) / 2),
                    (xax.y, yax.y, zax.y, (gy2 + ty2) / 2),
                    (xax.z, yax.z, zax.z, 4.0),
                    (0, 0, 0, 1),
                )) @ mathutils.Matrix.Diagonal((0.78, 0.78, Ln, 1.0))
                res = bmesh.ops.create_cube(b.bm, size=1.0)
                for v in res["verts"]:
                    v.co = m @ v.co
                for fc in {fc for v in res["verts"] for fc in v.link_faces}:
                    fc.material_index = b.idx["街道_灯头白"]
        # 柱廊地面（灰石板）
        b.box(Vector((mx + nx * 7.0, my + ny * 7.0, 0)), Vector((ux, uy, 0)), Vector((nx, ny, 0)),
              best_L * 0.5 + 10.0, 14.0, 0.12, 0.05, "街道_透水砖")
    elif style == "library_brick":
        # 主楼竖向深色玻璃中庭条（实拍塔楼侧面标志性深玻璃带）
        b.box(Vector((cx - 6.0, cy + 2.0, 0.0)), Vector((0, 1, 0)), Vector((1, 0, 0)),
              5.2, 0.30, z_total - 1.2, 1.2, "教学_室内暗影")
        b.box(Vector((cx - 6.0, cy + 2.3, 0.0)), Vector((0, 1, 0)), Vector((1, 0, 0)),
              4.6, 0.10, z_total - 2.2, 2.0, "教学_玻璃")
        for k in range(8):
            b.box(Vector((cx - 6.0, cy + 2.42, 0.0)), Vector((1, 0, 0)), Vector((0, 1, 0)),
                  0.14, 0.10, z_total - 2.2, 2.0 + k * (z_total - 2.2) / 8.0,
                  "教学_深灰铝框")
        # 入口玻璃雨棚 + 大台阶（南侧主入口）
        ent = Vector((cx, min(ys) - 2.0, 0.0))
        b.box(ent + Vector((0, -2.6, 0)), Vector((1, 0, 0)), Vector((0, 1, 0)),
              16.0, 5.2, 0.42, 5.2, "教学_玻璃", bevel=0.02)
        for k in range(4):
            p = ent + Vector(((-7.5 + k * 5.0), -2.6, 0))
            b.box(p, Vector((1, 0, 0)), Vector((0, 1, 0)),
                  0.42, 0.42, 5.2, 0.0, "教学_深灰铝框", bevel=0.02)
        for k in range(4):
            b.box(ent + Vector((0, -4.2 - k * 0.9, 0)), Vector((1, 0, 0)),
                  Vector((0, 1, 0)), 18.0 - k * 1.2, 1.05,
                  0.24, 0.10 + k * 0.22, "教学_花岗岩PBR", bevel=0.02)
    elif style == "pool_aux":
        # 白色 A 形跳水台（北端）
        tw = Vector((cx + 22.0, cy + 18.0, 0.0))
        b.box(tw + Vector((-1.6, 0, 0)), Vector((0.24, 1, 0)), Vector((1, -0.24, 0)),
              0.85, 0.85, 7.5, 0.0, "教学_白色出屋面", bevel=0.03)
        b.box(tw + Vector((1.6, 0, 0)), Vector((-0.24, 1, 0)), Vector((1, 0.24, 0)),
              0.85, 0.85, 7.5, 0.0, "教学_白色出屋面", bevel=0.03)
        b.box(tw, Vector((1, 0, 0)), Vector((0, 1, 0)),
              4.2, 1.35, 0.32, 7.5, "教学_白色出屋面", bevel=0.02)
        b.box(tw + Vector((0, 0, 0)), Vector((1, 0, 0)), Vector((0, 1, 0)),
              3.6, 1.15, 0.22, 5.2, "教学_白色出屋面", bevel=0.02)
        # 泳池边蓝砖台
        b.box(Vector((cx + 8.0, cy + 4.0, 0.0)), Vector((1, 0, 0)),
              Vector((0, 1, 0)), 46.0, 22.0, 0.35, 0.30,
              "教学_泳池砖", bevel=0.02)
    elif style == "golf_center":
        # 入口景墙（米黄墙 + 校徽圆牌 + 匾额）
        gw = Vector((min(xs) - 4.0, max(ys) + 2.0, 0.0))
        b.box(gw, Vector((1, 0, 0)), Vector((0, 1, 0)),
              10.5, 0.85, 3.6, 0.0, "教学_花岗岩PBR", bevel=0.04)
        b.box(gw + Vector((0, 0, 0)), Vector((1, 0, 0)), Vector((0, 1, 0)),
              11.2, 1.15, 0.34, 3.6, "教学_深灰铝框", bevel=0.03)
        disc(b, (gw.x - 3.2, gw.y - 0.55), 1.15, 0.22, "教学_橙色饰面", 1.35)
        b.box(gw + Vector((2.2, -0.55, 0)), Vector((1, 0, 0)), Vector((0, 1, 0)),
              4.8, 0.18, 1.35, 1.15, "教学_深灰铝框", bevel=0.02)
        # 泛光灯柱
        for k in range(4):
            p = Vector((min(xs) + 6 + k * 14.0, min(ys) - 6.0, 0.0))
            b.box(p, Vector((1, 0, 0)), Vector((0, 1, 0)),
                  0.30, 0.30, 11.5, 0.0, "教学_白色出屋面")
            b.box(p + Vector((0, 0, 0)), Vector((1, 0, 0)), Vector((0, 1, 0)),
                  1.9, 0.55, 0.72, 11.5, "教学_白色出屋面", bevel=0.02)
    elif style == "canopy_pitch":
        # 人造草场心 + 白线
        b.box(Vector((cx, cy, 0.0)), Vector((1, 0, 0)), Vector((0, 1, 0)),
              62.0, 94.0, 0.18, 0.05, "教学_人造草")
        b.box(Vector((cx, cy, 0.0)), Vector((1, 0, 0)), Vector((0, 1, 0)),
              0.35, 94.0, 0.06, 0.26, "教学_白色出屋面")
        b.box(Vector((cx, cy, 0.0)), Vector((1, 0, 0)), Vector((0, 1, 0)),
              62.0, 0.35, 0.06, 0.26, "教学_白色出屋面")
        # 球门
        for sy in (-1, 1):
            g = Vector((cx, cy + sy * 44.5, 0.0))
            for dx in (-3.66, 3.66):
                b.box(g + Vector((dx, 0, 0)), Vector((1, 0, 0)), Vector((0, 1, 0)),
                      0.12, 0.12, 2.44, 0.20, "教学_白色出屋面")
            b.box(g + Vector((0, 0, 0)), Vector((1, 0, 0)), Vector((0, 1, 0)),
                  7.32, 0.12, 0.12, 2.64, "教学_白色出屋面")
        # 白色大跨雨棚（四角柱 + 平顶）
        for dx in (-33.0, 33.0):
            for dy in (-49.0, 49.0):
                b.box(Vector((cx + dx, cy + dy, 0.0)), Vector((1, 0, 0)),
                      Vector((0, 1, 0)), 0.75, 0.75, 13.5, 0.0,
                      "教学_白色出屋面", bevel=0.03)
        b.box(Vector((cx, cy, 0.0)), Vector((1, 0, 0)), Vector((0, 1, 0)),
              74.0, 106.0, 0.85, 13.5, "教学_白色出屋面", bevel=0.05)
        b.box(Vector((cx, cy, 0.0)), Vector((1, 0, 0)), Vector((0, 1, 0)),
              74.5, 106.5, 0.22, 14.35, "教学_深灰铝框", bevel=0.03)
        # 灯柱
        for k in range(4):
            p = Vector((cx - 40.0 + (k % 2) * 80.0,
                        cy - 56.0 + (k // 2) * 112.0, 0.0))
            b.box(p, Vector((1, 0, 0)), Vector((0, 1, 0)),
                  0.32, 0.32, 15.0, 0.0, "教学_深灰铝框")
            b.box(p + Vector((0, 0, 0)), Vector((1, 0, 0)), Vector((0, 1, 0)),
                  1.6, 0.5, 0.6, 15.0, "教学_白色出屋面", bevel=0.02)


def signed_area_poly(pts):
    a = 0.0
    for i in range(len(pts)):
        x0, y0 = pts[i]
        x1, y1 = pts[(i + 1) % len(pts)]
        a += x0 * y1 - x1 * y0
    return a * 0.5


# ---------------------------------------------------------------------- main
def build_shanxiang_photo():
    """Recess the hall behind the surveyed SE edge. Do not translate the lot or roads."""
    import sys
    sys.path.insert(0, str(HERE))
    import build_library_hero as lib
    import prepare_hero_facades as facade
    bpy.ops.wm.read_factory_settings(use_empty=True)
    data,nodes,ways = load_osm()
    ring = [Vector((x,y,0)) for x,y in polygon_for(1306711848,nodes,ways,data)[0]]
    if (ring[0]-ring[-1]).length < .01:
        ring.pop()
    start = min(range(len(ring)),key=lambda i:ring[i].y)
    ring = ring[start:]+ring[:start]
    a,b = ring[:2]
    u = (b-a).normalized()
    n = Vector((u.y,-u.x,0))
    length = (b-a).length
    assert 105 < length < 110 and n.x > .8
    arch = lib.ArchMeshBuilder(facade.materials())
    box = arch.add_box
    frame,glass = '图馆_深灰铝框','外景 · 通透蓝幕墙窗_Emissive_Window'
    stone,shadow = '图馆_花岗岩台基PBR','图馆_室内暗影'
    # Trim both side edges at the recessed facade without moving rear OSM corners.
    def trim(p,q):
        return p+(q-p)*(-8.4/(q-p).dot(n))
    hall = [trim(a,ring[-1]),trim(b,ring[2]),*ring[2:]]
    def slab(poly,z,h,material):
        # Ear clipping keeps roof triangles inside the notches of the surveyed outline.
        bm = arch.bm
        rows = [[bm.verts.new((p.x,p.y,height)) for p in poly] for height in (z,z+h)]
        lo,hi=rows
        faces=[bm.faces.new(lo[::-1]),bm.faces.new(hi)]
        for i in range(len(poly)):
            faces.append(bm.faces.new((lo[i-1],lo[i],hi[i],hi[i-1])))
        for face in faces:
            face.material_index=arch.mat_idx[material]
        bm.normal_update()
        bmesh.ops.triangulate(bm,faces=faces[:2],ngon_method='EAR_CLIP')
        for face in bm.faces:
            if all(abs(v.co.z-z-h) < 1e-4 for v in face.verts):
                assert face.normal.z > .99, "Roof triangulation folded across a notch"
    slab(hall,0,.51,stone)
    slab(hall,6.32,.46,'图馆_退台屋面')
    # One continuous shaded porch. The roof edge stays inside the original parcel.
    mid=(a+b)*.5
    box(mid-n*4.13,u,n,length+.6,9.35,.42,6.00,'图馆_清水混凝土PBR')
    box(mid+n*.39,u,n,length+.6,.39,1.18,5.98,'tile')
    for i in range(12):
        box(a+u*((i+.5)*length/12)+n*.596,u,n,length/12,.025,1.18,5.98,'fascia')
    box(mid-n*4.65,u,n,length,8.2,.51,0,stone)
    facade.entry_flight(arch,mid-n*.55,u,n,length,4,.32,.51,.07,ramp=-length*.34)
    box(mid-n*4.20,u,n,length,6.95,.022,.51,'图馆_清水混凝土PBR')
    for i in range(12):
        p=a+u*(1.2+i*(length-2.4)/11)
        # Shift the head back along the facade, leaving a broad tiled reveal.
        first=len(arch.bm.verts)
        box(p-n*1.62,u,n,.96,1.48,5.5,.52,'tile')
        arch.bm.verts.ensure_lookup_table()
        for j in range(first,len(arch.bm.verts)):
            v=arch.bm.verts[j]
            v.co += (n*.47-u*.63)*((v.co.z-.52)/5.5)
        box(p-n*1.62,u,n,1.02,1.54,.18,.52,stone)
        box(p-n*4.63-u*.63,u,n,.98,7.58,.28,5.74,'图馆_清水混凝土PBR')
    for edge,p in enumerate(hall):
        q=hall[(edge+1)%len(hall)]
        axis=(q-p).normalized()
        normal=Vector((axis.y,-axis.x,0))
        size=(q-p).length
        bays=max(1,round(size/2.65))
        pitch=size/bays
        box((p+q)/2-normal*.95,axis,normal,size,.16,5.82,.51,shadow)
        box((p+q)/2,axis,normal,size,.46,1.57,4.86,'brick')
        box((p+q)/2,axis,normal,size,.56,.20,6.43,'tile')
        for j in range(bays):
            center=p+axis*((j+.5)*pitch)
            door=edge==0 and any(abs((j+.5)/bays-frac)<.034 for frac in (.22,.5,.78))
            width=pitch*(.95 if door else .58)
            sill=.53 if door else 1.42
            if not door:
                box(center,axis,normal,pitch,.46,.91,.51,'brick')
                box(center+normal*.09,axis,normal,pitch,.48,.08,1.37,'brick')
            for side in (-1,1):
                box(center+axis*side*(width+pitch)/4,axis,normal,(pitch-width)/2,.46,4.86-sill,sill,'brick')
                box(center+axis*side*width/2,axis,normal,.086,.15,4.86-sill,sill,frame)
            box(center-normal*.09,axis,normal,width,.046,4.86-sill,sill,glass)
            box(center,axis,normal,.065,.11,3.96-sill,sill,frame)
            for h in (sill,3.02,3.96,4.78):
                box(center,axis,normal,width,.14,.087,h,frame)
            if door:
                for side in (-1,1):
                    box(center+axis*side*.13+normal*.155,axis,normal,.048,.08,.78,1.35,'bronze')
    box(mid-n*7.73,u,n,7.24,.28,1.41,4.02,'bronze')
    box(mid-n*7.54,u,n,7.10,.13,1.29,4.08,'sign')
    arch.to_object('膳香园 · 实拍外廊')
    facade.export_glb(OUT_DIR/'shanxiang_canteen.glb')


# Stage 3. Keep the previous batch and its accepted canteen/dorm assets isolated.
sys.path.insert(0,str(HERE))
import prepare_hero_facades as photo3
from build_library_hero import ArchMeshBuilder as MetricBuilder
from mathutils import Matrix

STAGE3={
    'wuhuan_gym': ('五环体育馆',14.8,['gym','orange']),
    'jiufan_canteen': ('知味园',14.4,['sand']),
    'yayun_building': ('雅韵楼',16.2,['red']),
    'huide_west': ('怀德西翼',14.8,['clay']),
    'huide_east': ('怀德东翼',13.6,['clay']),
    'golf_center': ('高尔夫教学中心',4.6,['cream']),
    'youyong_guan': ('游泳馆北附楼',8.6,['blue'])}
X=Vector((1,0,0));Y=Vector((0,1,0));Z=Vector((0,0,1))
GLASS='外景 · 通透蓝幕墙窗_Emissive_Window'
FRAME='图馆_深灰铝框'
BASE='图馆_花岗岩台基PBR'
ROOF='图馆_退台屋面'

class Architecture(MetricBuilder):
    def beam(self,a,b,w,d,mat):
        axis=(b-a).normalized()
        side=axis.cross(Z if abs(axis.z)<.95 else X).normalized()
        rot=Matrix((side,axis.cross(side),axis)).transposed()
        cube=bmesh.ops.create_cube(self.bm,size=1.)['verts']
        for v in cube:
            v.co=(a+b)*.5+rot@Vector((v.co.x*w,v.co.y*d,v.co.z*(b-a).length))
            for face in v.link_faces:face.material_index=self.mat_idx[mat]

    def prism(self,tri,z,thick,material,cap=None):
        # Directed triangle prism, with separate cap material for independent readback.
        high=[self.bm.verts.new((x,y,z+h)) for x,y,h in tri]
        low=[self.bm.verts.new((x,y,z-thick)) for x,y,h in tri]
        def face(verts,mat):
            self.bm.faces.new(verts).material_index=self.mat_idx[mat]
        face(high,cap or material)
        face(low[::-1],material)
        for i in range(3):
            j=(i+1)%3
            face([low[i],low[j],high[j],high[i]],material)

    def ring(self,c,u,n,r,mat):
        # Continuous tube with a real hole, facing along n.
        circles=[]
        for i in range(64):
            a=math.tau*i/64
            radial=u*math.cos(a)+Z*math.sin(a)
            circles.append([self.bm.verts.new(c+radial*(r+.107*math.cos(t))+n*.107*math.sin(t))
                            for t in (math.tau*j/12 for j in range(12))])
        for i,row in enumerate(circles):
            prev=circles[i-1]
            for j in range(12):
                face=self.bm.faces.new([prev[j-1],row[j-1],row[j],prev[j]])
                face.material_index=self.mat_idx[mat]

    def finish(self,name):
        self.bm.normal_update()
        self.bake_vertex_ao=lambda **kwargs:None
        return self.to_object(name)

def edge_frames(plan):
    for ringno,r in enumerate(plan['rings']):
        for i,(s,t) in enumerate(zip(r,r[1:]+r[:1])):
            a=Vector((*s,0))
            diff=Vector((*t,0))-a
            u=diff.normalized()
            yield ringno,i,a,u,Vector((u.y,-u.x,0)),diff.length

def new_builder(key,samples,cap=ROOF):
    mats=photo3.materials(stage3=(key,samples))
    mats['cap']=mats[cap].copy()
    mats['cap'].name='S3_Cap_'+key
    return Architecture(mats)

def build_sports(key,plan):
    title,h,samples=STAGE3[key]
    arch=new_builder(key,samples)
    box=arch.add_box
    if key=='wuhuan_gym':
        for material,color,metal in [('grey',(.49,.53,.57,1),.65),('orange',(1,.119,.006,1),.04),('gym',(.73,.455,.195,1),.01),('black',(.046,.054,.063,1),.23)]:
            m=arch.mat_list[arch.mat_idx[material]]
            tree=m.node_tree
            bs=next(n for n in tree.nodes if n.type=='BSDF_PRINCIPLED')
            for attr,value in [('Base Color',color),('Metallic',metal)]:
                for link in list(bs.inputs[attr].links):tree.links.remove(link)
                bs.inputs[attr].default_value=value
        corners=[Vector((*pt,0)) for pt in plan['rings'][0]]
        def roof(t,v):
            p=corners[0].lerp(corners[1],t).lerp(corners[3].lerp(corners[2],t),v)
            return p+Z*(h+1.25*(1-(2*t-1)**2)+.86*(1-abs(2*v-1)))
        def shell(pts,thickness,top,under,edge):
            verts=[arch.bm.verts.new(p) for p in pts]+[arch.bm.verts.new(p-Z*thickness) for p in pts]
            def face(ids,m):
                arch.bm.faces.new([verts[k] for k in ids]).material_index=arch.mat_idx[m]
            face((0,1,2),top)
            face((5,4,3),under)
            for i in range(3):
                j=(i+1)%3
                face((i,i+3,j+3,j),edge)
        for j in range(80):
            t=j/80
            for v in (0,.5):
                p,q,r,s=roof(t,v),roof(t+1/80,v),roof(t+1/80,v+.5),roof(t,v+.5)
                shell((p,q,r),.61,'cap','black','grey')
                shell((p,r,s),.61,'cap','black','grey')
                arch.beam(p+Z*.036,s+Z*.036,.052,.084,'white')
        for i in range(4):
            count=80 if i%2==0 else 40
            def edge(t):
                return (roof(t,0),roof(1,t),roof(1-t,1),roof(0,1-t))[i]
            for j in range(count):
                p,q=edge(j/count),edge((j+1)/count)
                normal=(q-p).cross(Z).normalized()
                for dz,offset,w,d,m in ((.06,.18,.48,.11,'white'),(-.72,.06,.36,.12,'black')):
                    arch.beam(p+Z*dz+normal*offset,q+Z*dz+normal*offset,w,d,m)
                for f in range(5):
                    point=p.lerp(q,f/5)
                    arch.beam(point+normal*.25,point-normal*.015-Z*.69,.066,.057,'white')
                arch.beam(p-Z*.35+normal*.08,q-Z*.35+normal*.08,.17,.72,'grey')
        # Recess the wall line without extending the surveyed roof perimeter.
    for tri in plan['triangles']:
        if key!='wuhuan_gym':arch.prism(tri,h,.31,'white','cap')
        if key!='golf_center':arch.prism(tri,.42,.39,BASE)
    for ringno,i,a,u,n,L in edge_frames(plan):
        def put(x,y,w,d,height,z,mat):
            box(a+u*x+n*y,u,n,w,d,height,z,mat)
        def wallgrid(x,w,z,H,cols,rows,depth=-.27,frame=FRAME):
            put(x,depth,w,.16,H,z,GLASS)
            for j in range(cols+1):
                put(x-w/2+w*j/cols,depth+.12,.086,.105,H,z,frame)
            for f in range(rows+1):
                put(x,depth+.13,w,.12,.095,z+H*f/rows,frame)
        if key=='golf_center':
            if i==0:
                for j in range(10):
                    for offset in (-.23,-6.92):
                        put(.22+j*(L-.44)/9,offset,.36,.4,4.2,.17,'cream')
                        put(.22+j*(L-.44)/9,offset,.39,.43,1.22,.17,'green')
                    put(.22+j*(L-.44)/9,-3.91,.26,7.76,.37,3.91,'cream')
                for y in (-.24,-6.92):
                    put(L/2,y,L,.32,.4,3.9,'cream')
                for j in range(9):
                    put((j+.5)*L/9,-3.65,2.32,.21,.088,4.11,'white')
                    # Deck and pads register with the 4.2 m tee grid of the base.
                    t=(j+.5)*L/9
                    put(t,-3.04,1.76,1.56,.024,.232,'green')
                    for end in (-1,1):
                        put(t+end*.82,-3.04,.043,1.54,.009,.256,'ivory')
                    put(t+1.37,-3.36,.54,.98,.09,.185,'grey')
                    for m in range(5):
                        put(t+1.37,-3.74+m*.19,.49,.035,.03,.28,'white')
                    put(t,-5.8,1.91,.16,.085,3.84,'grey')
                for j in range(1,9):
                    put(j*L/9,-4.81,.08,2.36,.96,.19,'green')
                    put(j*L/9,-4.81,.095,2.39,.048,1.14,'ivory')
                put(L/2,-6.98,L,1.55,.15,.035,BASE)
            if i==2:
                put(4,-.64,7.95,.55,3.95,.17,'cream')
                put(4,-.35,7.27,.055,1.94,1.78,'sign')
                put(4,-.34,7.9,.10,.43,.15,BASE)
            continue
        if key=='wuhuan_gym':
            setback=2.03
            a=a+u*setback-n*setback
            L-=2*setback
            count=round(L/5.6)
            put(L/2,0,L,.57,h-.56,.42,'gym')
            for j in range(count):
                x=(j+.5)*L/count
                rise=1.25*(1-(2*x/L-1)**2) if i%2==0 else .86*(1-abs(2*x/L-1))
                put(x,-.065,L/count,.38,.4+rise,h-.53,'black')
                put(x,.34,L/count-.12,.12,2.26,7.29,GLASS)
                for k in (-1,0,1):put(x+k*1.14,.43,.074,.09,2.27,7.29,FRAME)
                put(x,.38,.22,.28,13.26,.42,'ivory')
            put(L/2,.37,L,.18,.47,11.73,'orange')
            for side in (-1,1):
                def loc(d,y,z):return a+u*(L/2+side*(L/2-d))+n*y+Z*z
                # Extruded battered buttress, continuous sloping inside edge.
                pts=[loc(d,y,z) for y in (.31,1.16) for d,z in [(-.27,.42),(3.18,.42),(7.36,11.74),(-.27,11.74)]]
                verts=[arch.bm.verts.new(p) for p in pts]
                for indices in [(0,3,2,1),(4,5,6,7),(0,1,5,4),(1,2,6,5),(2,3,7,6),(3,0,4,7)]:
                    face=arch.bm.faces.new([verts[k] for k in indices])
                    if side>0:face.normal_flip()
                    face.material_index=arch.mat_idx['orange']
                arch.beam(loc(3.17,1.19,.43),loc(7.35,1.19,11.75),.13,.17,'white')
                for x1,z1,x2,z2 in [(1,9.8,2.3,8.9),(2.3,8.9,3.9,9.4),(2.3,8.9,1.75,7.61),(1.75,7.61,.8,6.65),(1.75,7.61,3.16,7.02)]:
                    arch.beam(loc(x1,1.21,z1),loc(x2,1.21,z2),.14,.18,'white')
                arch.ring(loc(2.5,1.23,9.6),u,n,.195,'white')
                if i%2==0:
                    put(L/2+side*(L/2-8.6),.32,2,.06,6.31,.63,GLASS)
            if i in (0,1,2):
                span=30 if i!=1 else 31
                wallgrid(L/2,span,.43,6.2,20,3,.56)
                put(L/2,.86,span+.62,1.29,.23,6.69,'grey')
                if i==0:continue
                put(L*.5,.76,12,.24,4.65,7.08,'gym')
                for j,(x,z,col) in enumerate([(-2.53,10,'cobalt'),(0,10,'black'),(2.53,10,'scarlet'),(-1.27,8.77,'gold'),(1.27,8.77,'leaf')]):
                    arch.ring(a+u*(L/2+x)+n*(1.13+.24*(j>=3))+Z*z,u,n,1.15,col)
        elif key=='jiufan_canteen':
            wallgrid(L/2,L,.45,h-.86,max(2,round(L/2.42)),9,-.24)
            for z in (4.74,9.32,13.76):
                put(L/2,.014,L,.43,.41,z,FRAME)
            bays=max(1,round(L/5))
            for j in range(bays+1):
                put(j*L/bays,.04,.29,.49,h-.66,.4,'sand')
            if i in (0,4):
                photo3.entry_flight(arch,a+u*(L/2)+n*.35,u,n,L-.4,3,.41,.42,.115,ramp=-L*.23 if i==4 else 0)
                # Seven uprights per wing with a 5.8 m projection from the glazing.
                for j in range(7):
                    t=1.96+(L-3.92)*j/6
                    put(t,4.62,1.14,1.12,13.37,.12,'mahogany')
                    put(t,4.62,1.35,1.32,.53,.02,BASE)
                    put(t,4.62,1.49,1.46,.63,12.74,'mahogany')
                    put(t,2.51,.57,6.26,.84,13.05,'mahogany')
                for j in range(21):
                    put(.23+j*(L-.46)/20,2.62,.24,5.91,.52,13.48,'mahogany')
                for y in (.24,1.51,2.78,4.05,5.42):
                    put(L/2,y,L+.2,.31,.64,13.32,'mahogany')
                put(L/2,2.71,L+.54,5.79,.24,13.97,'soffit')
                put(L/2,5.6,L+.56,.23,.46,13.79,'ivory')
                for j in range(1,15):
                    put(j*L/15,.11,.077,.17,11.5,.44,FRAME)
                for j in range(1,9):
                    put(L/2,.17,L,.11,.079,4.1+j*1.09,'ivory')
                if i==0:
                    put(L*.59,.32,12.4,.18,3.34,3.02,'sign')
                    # Barrel vault follows the clear span between the surveyed returns.
                    left=a+u*L
                    right=Vector((*plan['rings'][0][4],0))
                    axis=(right-left).normalized()
                    length=(right-left).length
                    def arc(t,y):
                        return left+axis*(t*length)+n*y+Z*(12.75+3.2*math.sin(math.pi*t))
                    for j in range(36):
                        t=j/36
                        p=arc(t,-11)
                        q=arc(t+1/36,-11)
                        arch.beam(p,q,31.7,.079,'mint_glass')
                        for y in (-26.8,-21.5,-16.2,-10.9,-5.6,-.3,4.8):
                            arch.beam(arc(t,y)+Z*.095,arc(t+1/36,y)+Z*.095,.146,.15,'ivory')
                        if j%4==0:arch.beam(arc(t,-26.8),arc(t,4.8),.13,.17,'ivory')
                else:
                    put(L-10,.24,19.8,.21,4.19,.42,'black')
                    put(L-10,.41,19,.09,2.86,.52,GLASS)
                    for j in range(9):put(L-19+j*2.3,.49,.094,.1,2.92,.49,FRAME)
                    put(L-7.3,.43,6.95,.09,1.24,3.43,'shop')
                    def arches(x,z,scale):
                        for side in (-1,1):
                            def pt(t):
                                return a+u*(x+scale*(side*.44+.44*math.cos(t)))+n*.63+Z*(z+scale*1.34*math.sin(t))
                            for j in range(16):
                                arch.beam(pt(j*math.pi/16),pt((j+1)*math.pi/16),.145*scale,.15*scale,'gold')
                    arches(L-1.39,3.48,.87)
                    arches(L-5.8,.64,1.56)
            elif i in (5,13):
                for row in range(3):
                    for j in range(6):
                        t=2.1+2*j if i==5 else L-2.1-2*j
                        z=1.3+row*4.24
                        put(t,.42,1.16,.52,.77,z,'ivory')
                        for k in range(6):put(t,.7,.85,.045,.045,z+.12+k*.102,FRAME)
        elif key=='yayun_building':
            if L<6:
                put(L/2,0,L,.61,h-.72,.42,'red')
                continue
            for f in range(4):
                z=.42+f*3.86
                put(L/2,0,L,.58,1.24,z,'red')
                put(L/2,.24,L,.32,.135,z+1.22,'white')
                wallgrid(L/2,L,z+1.24,2.63,round(L/1.6),2)
            bays=max(2,round(L/3.9))
            for j in range(bays+1):
                put(j*L/bays,.02,.59,.67,h-.64,.4,'red')
            if i in (2,3,5):
                wallgrid(4,7.8,.57,h-1.14,5,8,.54)
                put(10,.47,3.88,.5,h-.72,.42,'red')
            if i==3:
                put(10,.76,2.06,.092,12.86,1.84,'sign')
        elif key=='huide_east' and i==0:
            put(L/2,-.17,L,.48,h-.45,.42,'clay')
            put(L/2,.16,L+.33,.52,.43,h-.36,'white')
            tower=L*.371
            put(tower,.27,13.7,1.65,h+3.34,.36,'clay')
            put(tower,.25,13.94,1.85,.22,h+3.69,'ivory')
            wallgrid(tower+.35,2.44,.73,h+2.34,3,9,1.16)
            for j in range(4):
                for k in range(3):
                    put(tower+2.91+k*1.11,1.15,.48,.11,.48,6.22+j*3.05,'white')
                    put(tower+2.91+k*1.11,1.24,.29,.09,.29,6.31+j*3.05,FRAME)
            put(L*.724,.21,L*.436,.58,8.31,.39,'ivory')
            for j in range(8):
                wallgrid(L*.614+j*3.03,2.65,5.48,2.31,4,2,.56)
            t=L*.537
            put(t,.52,9.53,.76,9.43,.38,'sage')
            wallgrid(t,7.91,5.22,3.24,10,3,.96,'white')
            for j in range(4):put(t+(j-1.5)*2.14,1.12,.21,.28,3.47,5.14,'sage')
            wallgrid(t,6.9,.43,3.96,6,2,.95)
            put(t,1.2,8.62,1.28,.32,4.21,'sage')
            for j in range(3):put(t,1.14+j*.51,8.2,.53,.41-.12*j,.02,BASE)
        elif key.startswith('huide'):
            put(L/2,-.08,L,.47,h-.67,.4,'clay')
            put(L/2,.12,L,.26,.27,h-1.23,'white')
            if L>24:
                put(L*.3,-1.44,6.6,4.24,h+3.2,.41,'clay')
                put(L*.3,-1.44,6.85,4.38,.14,h+3.61,'ivory')
                for f in range(4):
                    for side in (-1,1):
                        put(L*.3+side*2.35,.715,.35,.17,.43,2.84+f*3.7,FRAME)
                wallgrid(L*.3,2.46,1,h+1.2,2,7,.73)
                wallgrid(L*.67,L*.37,.42,h*.68,round(L*.18),5,.29)
                put(L*.67,.55,L*.4,.95,.28,h*.68+.49,'ivory')
                for side in (-1,1):
                    put(L*.67+side*2.2,.51,.19,.22,3.56,.42,'ivory')
                put(L*.67,.69,5.7,.85,.17,3.96,'ivory')
                for j in range(4):
                    put(L*.67+(j-1.5)*1.04,.51,.066,.105,3.47,.42,FRAME)
                # Shallow bowed brick return, inside the verified eave envelope.
                for j in range(12):
                    x=L*(.02+.19*j/12)
                    y=.19+.51*math.sin(math.pi*j/12)
                    q=a+u*x+n*y
                    t=(u*(.19*L/12)+n*(.51*math.sin(math.pi*(j+1)/12)+.19-y))
                    box(q+t*.5,t,t.cross(Z),t.length+.016,.17,h-2,.46,'clay')
        elif key=='youyong_guan':
            bays=round(L/3.9)
            for floor in (0,4.3):
                put(L/2,-.45,L,.52,4.3,floor,'pool_clay')
                put(L/2,.015,L,.32,.18,floor+4.09,'white')
                for j in range(bays):
                    x=L*(j+.5)/bays
                    sill=.12 if 1<=i<=3 and abs(x-L/2)<4.5 else 1.09
                    wallgrid(x,L/bays-.52,floor+sill,3.62-sill,3,2,-.12)
                    put(x,.035,L/bays-.22,.48,.14,floor+3.63,'white')
                    put(x-L/bays*.5,0,.32,.48,4.12,floor,'pool_clay')
            if i==1:
                put(L/2,1.4,15,3,.24,4.17,'white')
                for x in (-6,-2,2,6):put(L/2+x,2.5,.34,.34,4.14,.04,'white')
    if key=='youyong_guan':
        for j in range(10):
            p=Vector((-678+j*3.5,-870,8.64))
            for dy in (-1,1):arch.beam(p+Y*dy,p+Y*dy+Z*(.48+.19*dy),.12,.12,'grey')
            arch.beam(p-Y*1.38+Z*.22,p+Y*1.38+Z*.74,3.16,.095,'图馆_深灰铝框')
        # Two flights of thirteen rises outside the coping. The inner landing
        # meets the opening in the brick parapet; four towers stay off water.
        for sx,x in [(-1,-701.6),(1,-623.2)]:
            for sy,y in [(-1,-939.8),(1,-879.4)]:
                along=-sy*Y
                out=sx*X
                def point(t,d,z):return Vector((x,y,z))+along*t+out*d
                for d in (.25,3.55):
                    for a,b in ((.08,3.06),(6.2,3.22)):
                        arch.beam(point(a,d,.035),point(b,d,12.06),.36,.44,'white')
                    for z in (4.3,8.15,11.85):
                        w=3.1*(1-z/12)+.13
                        arch.beam(point(3.14-w,d,z),point(3.14+w,d,z),.22,.25,'white')
                for z in (4.18,11.96,12.44):
                    arch.beam(point(3.14,0,z),point(3.14,3.8,z),.27,.18,'white')
                for j in range(5):
                    box(point(3.14,.42+j*.73,0),X,Y,.54,.46,.39,12,'grey')
                    box(point(3.14,.42+j*.73,0)-out*.28,X,Y,.04,.39,.31,12.04,'white')
                for flight in range(2):
                    d=2.7-flight*1.55
                    direction=1-2*flight
                    start=.92 if not flight else 5.08
                    for j in range(13):
                        z=(flight*13+j+1)*4.3/26
                        q=point(start+direction*(j+.5)*.32,d,0)
                        box(q,along,out,.32,1.47,.185,z-.22,FRAME)
                        box(q,along,out,.325,1.49,.035,z-.035,'white')
                    for edge in (-.7,.7):
                        def rail(t):return point(start+direction*4.16*t,d+edge,.98+2.15*(flight+t))
                        arch.beam(rail(0),rail(1),.065,.065,'grey')
                        for j in range(5):arch.beam(rail(j/4)-Z*.97,rail(j/4),.046,.046,'grey')
                box(point(5.71,1.92,0),along,out,1.28,3.24,.17,1.98,'white')
                box(point(.46,.91,0),along,out,.94,1.98,.17,4.13,'white')
    ob=arch.finish(title+' · 实拍精建')
    if key=='jiufan_canteen':
        uv=ob.data.uv_layers.active.data
        for face in ob.data.polygons:
            if face.material_index!=arch.mat_idx['shop'] or abs(face.normal.z)>.5:continue
            for d in (0,1):
                values=[uv[j].uv[d] for j in face.loop_indices]
                for j,v in zip(face.loop_indices,values):
                    uv[j].uv[d]=(v-min(values))/max(1e-7,max(values)-min(values))

def run_stage3(keys):
    plans=json.loads((photo3.S3/'plans.json').read_text('utf8'))
    for key in keys:
        assert key in STAGE3
        bpy.ops.wm.read_factory_settings(use_empty=True)
        build_sports(key,plans[key])
        photo3.export_glb(OUT_DIR/(key+'.glb'))

def build_dorm(oid,plan,mats):
    title=plan['title']
    garden=title[0]
    kang=garden=='康'
    rose=20125282<=int(oid)<=20125287
    early=665161079<=int(oid)<=665161082
    clinic=oid=='665161069'
    band={'梅':'apricot','桂':'ivory','榕':'rose','竹':'limewash','康':'white'}[garden]
    tower='apricot' if garden in '梅桂' else 'rose' if garden in '竹榕' else 'limewash'
    if early:tower=band='terrace'
    mats=dict(mats)
    mats['cap']=mats[ROOF].copy()
    mats['cap'].name='S3_Cap_'+oid
    def plate(key):
        m=bpy.data.materials.new('sign')
        m.use_nodes=True
        tree=m.node_tree
        bs=next(n for n in tree.nodes if n.type=='BSDF_PRINCIPLED')
        t=tree.nodes.new('ShaderNodeTexImage')
        t.image=bpy.data.images.load(str(photo3.S4/'facades'/(key+'_sign.png')))
        tree.links.new(t.outputs[0],bs.inputs['Base Color'])
        mats[key]=m
    plate(oid)
    if clinic:plate('clinic')
    if garden in '梅榕':plate(oid+'_tower')
    arch=Architecture(mats)
    H=19.92
    for t in plan['triangles']:
        arch.prism(t,H,.25,'white','cap')
        arch.prism(t,.22,.2,BASE)
    edges=list(edge_frames(plan))
    front=max((e for e in edges if not e[0]),key=lambda e:e[-1])
    end=max((e for e in edges if not e[0] and abs(e[3].dot(front[3]))<.35),key=lambda e:e[-1])
    for edge in edges:
        ring,i,a,u,n,L=edge
        def put(x,y,w,d,h,z,mat):
            arch.add_box(a+u*x+n*y,u,n,w,d,h,z,mat)
        mid=L/2
        put(mid,-.105,L,.21,.43,H,'white')
        if L<37 or ring:
            put(mid,-.18,L,.34,H-.48,.22,'limewash')
            if L>=7:
                count=max(1,int(L/(4 if ring else 8)))
                for k in range(count):
                    x=(k+.5)*L/count
                    for floor in range(6):
                        z=1.18+floor*3.26
                        put(x,.04,1.42,.15,1.54,z,FRAME)
                        put(x,.13,1.26,.05,1.37,z+.09,GLASS)
                        put(x,.17,.06,.05,1.41,z+.07,'white')
                        put(x,.17,1.43,.06,.075,z+1.13,'white')
            if edge is end:
                x=min(L-.5,max(2.35,L*.25))
                put(x,-.79,4.26,2.23,H+1.76,.22,tower)
                put(x,-.79,4.34,2.33,.18,H+1.98,'white')
                if garden in '梅榕':
                    put(x,.38,3.84,.09,2.56,H-1.24,oid+'_tower')
                else:
                    put(x,.38,3.72,.09,1.08,H-.55,oid)
                if early:
                    step=x+4.02 if x+6<L else x-4.02
                    put(step,-1.22,3.82,2.06,H+1.48,.22,'terrace')
                    put(step,-1.22,3.89,2.14,.16,H+1.7,'ivory')
                    put(step,-.10,1.18,.17,16.2,.93,GLASS)
                    for level in range(6):
                        put(step,.014,1.3,.12,.15,.92+level*3.21,'white')
                for f in range(5):
                    put(x,.36,1.38,.12,2.43,1.4+3.28*f,GLASS)
                    put(x,.44,.09,.09,2.43,1.4+3.28*f,FRAME)
            continue
        depth={'梅':1.67,'桂':1.56,'竹':1.43,'康':1.9,'榕':1.42}[garden]
        count=round(L/(3.96 if kang else 3.58))
        pitch=L/count
        if kang and edge is front:
            for j in range(2,count-2):
                x=(j+.5)*pitch
                arch.beam(a+u*(x-1.25)-n*3+Z*(H+.35),a+u*(x+1.25)-n*3+Z*(H+1.1),1.62,.11,GLASS)
                for sign in (-1,1):
                    put(x+sign,-3,.085,1.56,.46+sign*.29,H+.25,FRAME)
        put(mid,-depth-.14,L,.23,H-.5,.22,'ivory')
        for j in range(count+1):
            x=min(L-.16,max(.16,j*pitch))
            put(x,-.14,.31,.46,H-.25,.22,'white')
            if j in (0,count):put(x,-depth/2,.29,depth,H-.5,.22,'limewash')
        for f in range(6):
            z=.22 if not f else 3.72+3.2*(f-1)
            put(mid,-depth/2,L,depth+.19,.18,z,'white')
            if f:
                put(mid,.02,L,.16,.81,z+.18,band)
                for h in (1.08,1.29):put(mid,.025,L,.094,.064,z+h,'white')
            for j in range(count):
                x=(j+.5)*pitch
                if kang and f:
                    for k in range(-4,5):
                        put(x+k*.38,-.08,.046,.06,.54,z+.84,FRAME)
                    put(x+1.38,-depth+.33,.83,.48,.62,z+2.45,'white')
                    for k in range(5):
                        put(x+1.38,-depth+.59,.73,.06,.048,z+2.53+k*.105,FRAME)
                put(x,-depth+.04,pitch-.46,.16,1.52 if f else 2.71,z+(.98 if f else .19),GLASS)
                put(x,-depth+.14,.085,.09,2.45,z+.18,FRAME)
                if f:
                    put(x-.82,-depth+.12,.81,.14,2.3,z+.19,FRAME)
                    put(x,.026,.065,.075,.33,z+.97,'white')
                    put(x+.94,-.39,.74,.44,.49,z+2.45,'grey')
                    put(x+.94,-.15,.61,.055,.36,z+2.51,FRAME)
        if edge is front:
            # Recessed lobby; keep cantilevers away from service road setbacks.
            width=9 if clinic else 6 if kang else 5
            put(mid,.21,width,.55,.25,3.34,BASE)
            put(mid,.51,width-.35,.08,.91,2.55,'clinic' if clinic else oid)
            for s in (-1,1):put(mid+s*(width/2-.21),.11,.34,.51,3.13,.22,tower)
            if garden=='竹' and int(title[2:-1])>3:
                # Wider blocks have paired lobby piers, on a two-bay module.
                for side in (-1,1):
                    put(mid+side*pitch,.12,.48,.48,3.14,.22,'rose')
                put(mid,.18,pitch*2+.54,.52,.16,3.61,'ivory')
            if garden=='榕' and not early and not rose:
                for j in range(-3,4):
                    put(mid+j*.95,.20,.10,.65,.16,3.61,FRAME)
            if oid=='20125287':
                put(mid,.17,L-.3,.29,1.03,2.63,'green')
            if kang:
                put(mid,.17,width+.29,.38,.23,3.59,'jade')
    ob=arch.finish(title+' · '+oid)
    all_plates=[oid]+(['clinic'] if clinic else [])+([oid+'_tower'] if garden in '梅榕' else [])
    for label in all_plates[1:]:
        uv=ob.data.uv_layers.active.data
        for face in ob.data.polygons:
            if face.material_index==arch.mat_idx[label] and abs(face.normal.z)<.5:
                for axis in (0,1):
                    vals=[uv[j].uv[axis] for j in face.loop_indices]
                    for j,v in zip(face.loop_indices,vals):
                        uv[j].uv[axis]=(v-min(vals))/(max(vals)-min(vals))
    ob['osm_id']=int(oid)
    for k in all_plates:
        mats[k].name='楼号_'+k


def run_dorms(only):
    plans=json.loads((photo3.S4/'plans.json').read_text('utf8'))
    for key,group in plans.items():
        if 'stage4' not in only and key not in only and key[:-6] not in only:continue
        bpy.ops.wm.read_factory_settings(use_empty=True)
        mats=photo3.materials(stage3=(key,['apricot','limewash','rose','terrace']),dorm=True)
        for oid,plan in group.items():build_dorm(oid,plan,mats)
        photo3.export_glb(OUT_DIR/(key+'.glb'))


def build_courtyard_asset(key):
    '''Independent wings keep the walkable courts outside the collision boxes.'''
    bpy.ops.wm.read_factory_settings(use_empty=True)
    mats=photo3.materials('minxue')
    for label,rgb in [('tile',(.037,.156,.125)),('ridge',(.08,.23,.19)),('terracotta',(.34,.092,.052)),('jade',(.06,.30,.32))]:
        m=bpy.data.materials.new(label)
        m.use_nodes=True
        node=next(q for q in m.node_tree.nodes if q.type=='BSDF_PRINCIPLED')
        node.inputs[0].default_value=(*rgb,1)
        mats[label]=m
    pale='ivory'
    def tower(p,u,n,width,height):
        b=Architecture(mats)
        box=lambda x,y,w,d,h,z,k:b.add_box(p+x*u+y*n,u,n,w,d,h,z,k)
        box(0,-2.45,width,4.8,height,.2,pale)
        box(0,.03,width-1,.28,height-.82,.4,'jade')
        for j in range(9):
            box((j-4)*(width-1)/8,.21,.12,.23,height-.6,.35,pale if j%4==0 else FRAME)
        for j in range(1,15):
            box(0,.22,width-1,.09,.08,j*height/15,FRAME)
        for j in (-1,1):
            box(j*(width/2-.28),.16,.58,.65,height,.2,pale)
            box(j*(width/2+.02),-2.46,.13,3.5,height-2,1,GLASS)
        for j in range(6):
            box(0,-j+.1,width+.48,.23,.33,height+.21,pale)
        b.finish(key+' · 通高玻璃梯塔')
    def wing(origin,u,n,L,D,floors,name,hotel=False,lift=0):
        b=Architecture(mats)
        box=lambda x,y,w,d,h,z,k:b.add_box(origin+x*u+y*n,u,n,w,d,h,z,k)
        top=floors*3.8+.2
        base=.2+lift*3.8
        box(0,0,L,D-1.04,top-base,base,pale if hotel else 'terracotta')
        for side in (-1,1):
            count=max(2,round(L/3.65))
            pitch=L/count
            for floor in range(lift,floors):
                z=.2+floor*3.8
                y=side*(D/2-.42)
                box(0,y,L,.72,.22,z,'terracotta' if hotel and floor==0 else pale)
                box(0,y,L,.53,.67,z+.21,'terracotta' if not floor or not hotel else pale)
                for j in range(count):
                    x=(j+.5)*pitch-L/2
                    box(x,y,pitch-.38,.12,2.37,z+.89,GLASS)
                    for s in (-1,0,1):
                        box(x+s*pitch*.26,y+side*.1,.072,.1,2.37,z+.89,FRAME)
                    box(x,y+side*.1,pitch-.36,.1,.09,z+2.65,FRAME)
                    box(x,y+side*.2,pitch-.15,.65,.14,z+3.28,pale)
                    box(x-pitch*.5+.2,y,.44,.88,3.8,z,pale if hotel and floor else 'minxue')
        if hotel:
            rise=D*.19
            for side in (-1,1):
                a=origin+Z*(top+rise)
                end=origin+n*side*(D/2+.56)+Z*top
                b.beam(a,end,L+.98,.26,'tile')
                for i in range(round(L/.67)+1):
                    off=u*L*(i/round(L/.67)-.5)+Z*.14
                    b.beam(a+off,end+off,.067,.085,'ridge')
                box(0,side*(D/2+.49),L+1,.23,.37,top-.25,'ridge')
            box(0,0,L+1.26,.44,.43,top+rise,'ridge')
            for s in (-1,1):
                if D>=8:
                    for f in range(floors):
                        z=.2+3.8*f
                        box(s*(L/2+.028),0,.14,D*.51,3.77,z,'terracotta')
                        box(s*(L/2+.12),0,.09,D*.41,2.31,z+.88,GLASS)
                        for j in range(-2,3):
                            box(s*(L/2+.18),D*j*.08,.12,.085,2.35,z+.87,pale)
                        box(s*(L/2+.21),0,.59,D*.52,.19,z+3.22,pale)
                for i in range(22):
                    box(s*(L/2-.1),0,.21,D*(1-i/22),rise/22+.02,top+i*rise/22,pale)
        else:
            box(0,0,L+.28,D+.45,.28,top,pale)
            for side in (-1,1):
                box(0,side*D/2,L,.18,.88,top+.22,pale)
        b.finish(name)
    if key=='minxue_building':
        import build_teach_hero as teach
        _,ob=teach.build_teach('minxue',dict(osm_id=1306620025,name='敏学楼',floors=5,out='minxue_building.glb'),mats,False)
        # Surveyed footprint has two inset courts absent from the OSM outer loop.
        # Split the cap into opaque wings and glazed daylight spans with purlins.
        from mathutils.geometry import tessellate_polygon
        outer=json.loads((photo3.TEACH_DIR/'minxue.json').read_text('utf8'))['rings'][0]
        origin=Vector((*outer[1],0))
        u=(Vector((*outer[0],0))-origin).normalized()
        n=Vector((u.y,-u.x,0))
        def at(i,j):return origin+u*i+n*j
        cuts=[(59,22,93,55),(116,22,177,73)]
        bm=bmesh.new()
        bm.from_mesh(ob.data)
        roof_faces=[f for f in bm.faces if ob.data.materials[f.material_index]==mats[ROOF]
                    and all(19.95<v.co.z<20.31 for v in f.verts)]
        assert roof_faces
        bmesh.ops.delete(bm,geom=roof_faces,context='FACES')
        bm.to_mesh(ob.data)
        bm.free()
        sky=bpy.data.materials.new('敏学楼 · 退台屋面采光玻璃')
        sky.use_nodes=True
        node=next(q for q in sky.node_tree.nodes if q.type=='BSDF_PRINCIPLED')
        node.inputs[0].default_value=(.25,.46,.51,1)
        node.inputs['Alpha'].default_value=.19
        sky.surface_render_method='BLENDED'
        mats['skylight']=sky
        b=Architecture(mats)
        loops=[[Vector((*p,0)) for p in outer]]
        for x,y,r,t in cuts:
            loops.append([at(x,y),at(r,y),at(r,t),at(x,t)])
        points=sum(loops,[])
        for tri in tessellate_polygon(loops):
            p,q,r=[points[i] for i in tri]
            if (q-p).cross(r-p).z<0:q,r=r,q
            b.prism([(v.x,v.y,0) for v in (p,q,r)],20.3,.32,ROOF)
        for x,y,r,t in cuts:
            w,d=r-x,t-y
            c=at((x+r)/2,(y+t)/2)
            def box(i,j,l,h,depth,z,m):
                b.add_box(at(i,j),u,n,l,h,depth,z,m)
            pane=[at(x,y),at(x,t),at(r,t),at(r,y)]
            for i in [1,2]:
                b.prism([(v.x,v.y,0) for v in (pane[0],pane[i],pane[i+1])],20.3,.09,'skylight')
            b.add_box(c,u,n,w-4,d-4,.22,.9,'ridge')
            for axis,length,side,span in [(u,w,n,d),(n,d,-u,w)]:
                for sign in (-1,1):
                    a=c+side*(sign*span/2)
                    def put(p,L,D,H,z,m):b.add_box(p,axis,side,L,D,H,z,m)
                    put(a,length,.46,.69,20.3,pale)
                    for f in range(4):
                        z=5.5+3.7*f
                        put(a+side*sign*1.08,length,2.34,.23,z-.24,pale)
                        put(a+side*sign*2,length,.22,3.46,z,GLASS)
                        put(a,length,.18,.73,z,pale)
                        put(a,length,.09,.09,z+1.07,FRAME)
                    for j in range(round(length/4)+1):
                        p=a+axis*length*(j/round(length/4)-.5)
                        put(p,.48,.55,19.4,.9,'minxue')
                        if sign==1 and j>0 and j<round(length/4):
                            put(p-side*span/2,.105,span,.23,19.98,FRAME)
            for j in range(4):
                box(x+w*.37,(y+t)/2,3.6,d,.26,5.22+3.7*j,pale)
                for s in (-1,1):
                    box(x+w*.37+s*1.75,(y+t)/2,.12,d,1.12,5.48+3.7*j,'jade')
            for j in range(1,5):
                box(x+w*.37,y+d*j/5,.15,.15,14.9,5.32,FRAME)
        b.finish('敏学楼 · 双院采光顶与架空连廊')

        n=Vector((u.y,-u.x,0))
        for x,y in [(164.48,88.59),(221.82,103.67)]:
            tower(Vector((x,y,0))+u*6+n*.54,u,n,10.7,26.4)
    elif key=='grad_school':
        u=Vector((.474,.881,0)).normalized()
        n=Z.cross(u)
        c=Vector((515.4,270.3,0))
        for s in (-1,1):
            wing(c+n*s*23,u,n,83,16,5 if s<0 else 4,'研究生院 · 教学翼')
        wing(c+u*34,n,-u,30,14,4,'研究生院 · 北楼')
        wing(c-u*25,n,-u,30,8,4,'研究生院 · 架空连廊',lift=1)
        tower(c-u*41.7+n*17,-n,-u,10,21.4)
        b=Architecture(mats)
        center=c-u*39-n*23
        for i in range(24):
            t=math.pi*(i+.5)/24
            r=-u*math.sin(t)+n*math.cos(t)
            v=Z.cross(r)
            def arc(rad,w,d,h,z,k):
                b.add_box(center+rad*r,v,r,w,d,h,z,k)
            arc(3.8,1.04,7.6,18.9,.2,'terracotta')
            arc(7.7,1.03,.18,18.75,.28,GLASS)
            arc(7.88,.09,.14,18.8,.28,FRAME)
            for f in range(5):
                z=.2+3.8*f
                arc(8.6,1.32,2.28,.27,z,pale)
                arc(9.62,.055,.07,1.05,z+.22,FRAME)
                for h in (.56,.84,1.26):arc(9.62,1.28,.08,.066,z+h,pale)
            arc(4,1.12,8,.32,19.1,pale)
            arc(8.92,.16,4.65,.29,20.86,pale)
            arc(10,1.36,.26,.36,20.64,pale)
            if i%4==1:arc(8.2,.23,.23,2,19,pale)
        b.finish('研究生院 · 弧廊与放射花架')
    else:
        for i,(x,y,l,d,f) in enumerate([
            (-665,-526,133,10,4),(-665,-550.5,133,10.5,5),
            (-720.5,-538,25,14,4),(-689.6,-538,3,14,3),(-658.5,-538,3,14,3),
            (-611,-538,25,14,4),(-712,-508.5,8.4,24,3),(-699.5,-503,17,8,3),
            (-695.5,-510,8,6,3),(-640.5,-517,16,8,3),(-596,-538,5,9,2)]):
            vertical=d>l
            wing(Vector((x,y,0)),Y if vertical else X,-X if vertical else Y,
                 max(l,d),min(l,d),f,'酒店 · 瓦院%02d'%i,True)
        b=Architecture(mats)
        b.add_box(Vector((-733.68,-538,0)),X,Y,1.36,9,.37,4.3,'tile')
        for i in range(4):
            b.add_box(Vector((-733.69,-538,0)),X,Y,1.39-i*.28,9,.14,.13+i*.14,pale)
        b.finish('酒店 · 西入口')
    photo3.export_glb(OUT_DIR/(key+'.glb'))


def main() -> None:
    argv = sys.argv
    only = None
    do_ao = True
    do_render = False
    if "--" in argv:
        rest = argv[argv.index("--") + 1:]
        if "--only" in rest:
            only = [s.strip() for s in rest[rest.index("--only") + 1].split(",")]
        if "--no-ao" in rest:
            do_ao = False
        if "--render" in rest:
            do_render = True

    if only and all(k in ('minxue_building','grad_school','intl_hotel') for k in only):
        for key in only:
            build_courtyard_asset(key)
        return
    if only and all(k.removesuffix('_dorms') in ('stage4','meiyuan','guiyuan','rongyuan_west','rongyuan_east','zhuyuan') for k in only):
        return run_dorms(only)
    if not only or only==['stage3']:
        return run_stage3(STAGE3)
    lookup={spec['out'][:-4]:k for k,spec in SINGLES.items()}
    selected=[key for key in STAGE3 if key in only or lookup[key] in only]
    if selected:
        if len(selected)!=len(only):
            raise ValueError('Run Stage 3 assets separately from legacy batches')
        return run_stage3(selected)
    if only == ["shanxiang"]:
        build_shanxiang_photo()
        return
    data, nodes, ways = load_osm()
    reports = []
    mats = _add_extra_materials(build_pbr_materials(6))

    # ---- singles ----
    keys = [k for k in (only or list(SINGLES)) if k in SINGLES]
    for k in keys:
        if k == "shanxiang":
            build_shanxiang_photo()
            continue
        spec = SINGLES[k]
        bpy.ops.wm.read_factory_settings(use_empty=True)
        mats = _add_extra_materials(build_pbr_materials(spec["floors"]))
        b = Builder(mats)
        if spec.get("manual_ring"):
            rings = [spec["ring"]]
        else:
            rings = polygon_for(spec["osm_id"], nodes, ways, data)
        z_gf = spec.get("z_gf", 4.6)
        fh = spec.get("fh", 3.7)
        cx, cy, z_total = build_one(spec, b, rings, z_gf, fh)
        if spec["style"] == "courtyard":
            for ring in rings:
                pts = ccw(dedupe(ring, 0.35))
                gable_roof(b, pts, z_total + 0.05, 2.8)
        post_extras(spec, b, rings, z_total)
        ob = b.to_object(f"hero_{k}", do_ao=do_ao)
        # 对齐总表
        dx = spec["center"][0] - cx
        dy = spec["center"][1] - cy
        for v in ob.data.vertices:
            v.co.x += dx
            v.co.y += dy
        out = OUT_DIR / spec["out"]
        export_glb(ob, out)
        if do_render:
            render_preview(ob, k, HERE / "renders")
        rep = {"key": k, "name": spec["name"], "out": str(out),
               "mb": round(out.stat().st_size / 1e6, 3),
               "verts": len(ob.data.vertices), "offset": (round(dx, 2), round(dy, 2))}
        reports.append(rep)
        print("[report]", json.dumps(rep, ensure_ascii=False))

    # ---- dorm clusters ----
    if only:
        cluster_keys = [c for c in only if c in DORM_CLUSTERS]
    else:
        cluster_keys = list(DORM_CLUSTERS)
    for ck in cluster_keys:
        cl = DORM_CLUSTERS[ck]
        bpy.ops.wm.read_factory_settings(use_empty=True)
        mats = _add_extra_materials(build_pbr_materials(6))
        b = Builder(mats)
        cxs, cys = [], []
        globals()["_ROOF_PYRAMID"] = (ck == "meiyuan")   # 梅园端塔绿瓦金字塔顶
        for m in cl["members"]:
            rings = polygon_for(m["osm_id"], nodes, ways, data)
            cx, cy, _ = build_one(m, b, rings, z_gf=4.2, fh=3.4)
            cxs.append(cx)
            cys.append(cy)
        ob = b.to_object(f"dorms_{ck}", do_ao=do_ao)
        out = OUT_DIR / cl["out"]
        export_glb(ob, out)
        if do_render:
            render_preview(ob, ck, HERE / "renders")
        rep = {"key": ck, "members": len(cl["members"]), "out": str(out),
               "mb": round(out.stat().st_size / 1e6, 3),
               "verts": len(ob.data.vertices),
               "center": (round(sum(cxs) / len(cxs), 1), round(sum(cys) / len(cys), 1)),
               "lod0": cl["lod0"]}
        reports.append(rep)
        print("[report]", json.dumps(rep, ensure_ascii=False))

    (HERE / "extra_hero_report.json").write_text(
        json.dumps(reports, ensure_ascii=False, indent=1), encoding="utf-8")


if __name__ == "__main__":
    main()
