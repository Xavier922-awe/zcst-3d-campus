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
#             brick_highwin / courtyard / huide / pool
def _dorm(osm_id, name, out):
    return dict(osm_id=osm_id, name=name, floors=6, style="dorm", out=out)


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
        osm_id=170277511, name="五环体育馆", floors=1, style="hall",
        out="wuhuan_gym.glb", center=(-204.98, -1010.89), z_gf=12.5, fh=1.0),
    "jiufan": dict(
        osm_id=170640776, name="知味园", floors=3, style="glass_canteen",
        out="jiufan_canteen.glb", center=(-494.91, -766.54), z_gf=5.6),
    "shanxiang": dict(
        osm_id=1306711848, name="膳香园", floors=1, style="brick_highwin",
        out="shanxiang_canteen.glb", center=(327.6, 563.69), z_gf=8.5, fh=1.0),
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
        osm_id=1469350849, name="游泳馆", floors=2, style="pool",
        out="youyong_guan.glb", center=(-664.38, -887.44), z_gf=7.2),
}


# ------------------------------------------------------------------ facades
def facade_dorm(b, a, u, nrm, L, fz, fh_f, f, floors, wall_t, z_gf):
    """宿舍：米白板楼 + 连续窗带 + 红褐楼梯塔（短边端墙）。"""
    is_end = L < 15.0
    if is_end:
        # 端墙楼梯塔：红砖 + 窄条窗
        b.box(a + u * (L * 0.5) + nrm * (wall_t * 0.5), u, nrm, L, wall_t, fh_f, fz,
              "教学_红褐砖PBR")
        mid = a + u * (L * 0.5)
        win_z0 = fz + 1.0
        win_h = min(1.6, fh_f - 1.75)
        if win_h > 0.6:
            b.box(mid + nrm * (wall_t * 0.5 - 0.16), u, nrm, min(1.6, L - 1.2), 0.05,
                  win_h, win_z0, "教学_玻璃")
            b.box(mid + nrm * (wall_t * 0.5 - 0.10), u, nrm, min(1.8, L - 1.0), 0.16,
                  win_h + 0.2, win_z0 - 0.1, "教学_深灰铝框")
        return
    _wall_ribbon(b, a, u, nrm, L, fz, fh_f, wall_t, "教学_米白涂料PBR",
                 win_z_off=1.00, win_h_off=1.75, recess=0.20)
    # 阳台栏板（每层外挑）
    mid = a + u * (L * 0.5)
    b.box(mid + nrm * (wall_t * 0.5 + 0.55), u, nrm, L - 0.20, 1.15,
          1.05, fz + 0.20, "教学_米白涂料PBR", bevel=0.02)


def facade_brick_ribbon(b, a, u, nrm, L, fz, fh_f, f, floors, wall_t, z_gf):
    """敏学楼：红褐砖墙 + 白色横带窗（白窗套凹进）。"""
    win_z0 = fz + 1.05
    win_h = fh_f - 1.80
    _wall_ribbon(b, a, u, nrm, L, fz, fh_f, wall_t, "教学_红褐砖PBR",
                 win_z_off=1.05, win_h_off=1.80, recess=0.16)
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


def facade_brick_highwin(b, a, u, nrm, L, fz, fh_f, f, floors, wall_t, z_gf):
    """膳香园：红砖外墙 + 黑框竖向高窗。"""
    win_z0 = fz + 1.20
    win_h = fh_f - 2.40
    mid = a + u * (L * 0.5)
    if win_h <= 1.2:
        b.box(mid + nrm * (wall_t * 0.5), u, nrm, L, wall_t, fh_f, fz,
              "教学_红褐砖PBR")
        return
    b.box(mid + nrm * (wall_t * 0.5), u, nrm, L, wall_t, 1.20, fz, "教学_红褐砖PBR")
    b.box(mid + nrm * (wall_t * 0.5), u, nrm, L, wall_t, fh_f - 1.20 - win_h,
          win_z0 + win_h, "教学_红褐砖PBR")
    bay = 3.8
    nw = max(1, int(round(L / bay)))
    step = L / nw
    win_w = min(2.2, step - 1.0)
    for k in range(nw + 1):
        p = a + u * (step * k)
        b.box(p + nrm * (wall_t * 0.5), u, nrm, step - win_w + 0.05, wall_t,
              win_h, win_z0, "教学_红褐砖PBR")
    for k in range(nw):
        p = a + u * (step * (k + 0.5))
        b.box(p + nrm * (wall_t * 0.5 - 0.12), u, nrm,
              win_w - 0.10, 0.05, win_h, win_z0, "教学_室内暗影")
        b.box(p + nrm * (wall_t * 0.5 - 0.06), u, nrm,
              win_w - 0.10, 0.05, win_h, win_z0, "教学_玻璃")
        for t in (-0.5, 0.0, 0.5):
            mp = p + u * (t * win_w * 0.5)
            b.box(mp + nrm * (wall_t * 0.5 - 0.02), u, nrm,
                  0.10, 0.12, win_h, win_z0, "教学_深灰铝框")
        b.box(p + nrm * (wall_t * 0.5 - 0.02), u, nrm,
              win_w - 0.10, 0.12, 0.10, win_z0 + win_h * 0.5, "教学_深灰铝框")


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
    """怀德楼：橙红砖 + 白框高窗 + 薄荷绿入口带。"""
    _punched_windows(b, a, u, nrm, L, fz, fh_f, wall_t, "教学_红褐面砖",
                     bay=3.0, win_z_off=1.05, win_h_off=1.80)
    if f == 0:  # 薄荷绿入口幕墙带
        mid = a + u * (L * 0.5)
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


FACADES = {
    "dorm": facade_dorm,
    "brick_ribbon": facade_brick_ribbon,
    "orange_bands": facade_orange_bands,
    "hall": facade_hall,
    "glass_canteen": facade_glass_canteen,
    "brick_highwin": facade_brick_highwin,
    "courtyard": facade_courtyard,
    "huide": facade_huide,
    "pool": facade_pool,
}


# ------------------------------------------------------------------ builder
def build_one(spec: dict, b: Builder, rings, z_gf: float = 4.6, fh: float = 3.7):
    """把一栋楼的立面沿 rings 逐边生成（绝对坐标）。返回 (cx, cy)。"""
    floors = spec["floors"]
    z_base = 0.90
    z_total = z_base + z_gf + max(0, floors - 1) * fh
    wall_t = 0.40
    fn = FACADES[spec["style"]]
    outer = None
    cx = cy = 0.0
    for ring in rings:
        pts = ccw(dedupe(ring, 0.35))
        if len(pts) < 3:
            continue
        n = len(pts)
        cx = sum(p[0] for p in pts) / n
        cy = sum(p[1] for p in pts) / n
        xs = [p[0] for p in pts]
        ys = [p[1] for p in pts]
        outer = pts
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
    if outer:
        verts = [b.bm.verts.new((p[0], p[1], z_total + 0.02)) for p in outer]
        try:
            face = b.bm.faces.new(verts)
            face.material_index = b.idx["教学_屋面"]
            bmesh.ops.triangulate(b.bm, faces=[face])
        except ValueError:
            pass
    return cx, cy, z_total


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


# ---------------------------------------------------------------------- main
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

    data, nodes, ways = load_osm()
    reports = []
    mats = build_pbr_materials(6)

    # ---- singles ----
    keys = [only] if only else list(SINGLES)
    for k in keys:
        if k not in SINGLES:
            continue
        spec = SINGLES[k]
        bpy.ops.wm.read_factory_settings(use_empty=True)
        mats = build_pbr_materials(spec["floors"])
        b = Builder(mats)
        rings = polygon_for(spec["osm_id"], nodes, ways, data)
        z_gf = spec.get("z_gf", 4.6)
        fh = spec.get("fh", 3.7)
        cx, cy, z_total = build_one(spec, b, rings, z_gf, fh)
        if spec["style"] == "courtyard":
            for ring in rings:
                pts = ccw(dedupe(ring, 0.35))
                gable_roof(b, pts, z_total + 0.05, 2.8)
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
    if only and only in DORM_CLUSTERS:
        cluster_keys = [only]
    elif only:
        cluster_keys = []
    else:
        cluster_keys = list(DORM_CLUSTERS)
    for ck in cluster_keys:
        cl = DORM_CLUSTERS[ck]
        bpy.ops.wm.read_factory_settings(use_empty=True)
        mats = build_pbr_materials(6)
        b = Builder(mats)
        cxs, cys = [], []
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
