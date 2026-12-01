from pathlib import Path
from collections import Counter, defaultdict
from math import atan2, cos, sin, hypot, pi, radians
import json
import random

import bpy
import bmesh
from mathutils import Vector, Matrix

ROOT = Path(__file__).parent
BASE = ROOT.parent / "珠科校园3D初版" / "珠海科技学院全校园初版.blend"
OUT = ROOT / "珠海科技学院全校园外景精建.blend"
TEX = ROOT / "textures"

scene = bpy.context.scene
if not scene.get("campus_stats"):
    if bpy.data.filepath or any(obj.name not in {"Cube", "Camera", "Light"} for obj in scene.objects):
        raise RuntimeError("Expected the dedicated empty Blender session.")
    blank = scene
    with bpy.data.libraries.load(str(BASE), link=False) as (source, target):
        target.scenes = source.scenes[:1]
    scene = target.scenes[0]
    bpy.context.window.scene = scene
    bpy.data.scenes.remove(blank)
elif bpy.data.filepath not in (str(OUT), str(BASE), ""):
    raise RuntimeError("The attached Blender session is using a different project.")

campus = next(c for c in scene.collection.children if c.name.startswith("ZCST"))
for col in list(campus.children):
    if col.name.startswith(("07 ·", "08 ·", "09 ·", "10 ·")):
        for obj in list(col.objects):
            bpy.data.objects.remove(obj, do_unlink=True)
        bpy.data.collections.remove(col)
bpy.context.view_layer.update()


def group(name):
    coll = bpy.data.collections.new(name)
    campus.children.link(coll)
    return coll


facades = group("07 · 外墙与屋面精建")
entrances = group("08 · 入口与地标细节")
grounds = group("09 · 校园室外细节")
welcome_col = group("10 · 迎新报到场景")

# Legacy palette fallback colors (also stored as diffuse_color for viewport)
palette = {
    "红砖": (.39, .115, .052), "深砖": (.24, .064, .037), "浅赭砖": (.53, .22, .101),
    "米白": (.83, .744, .591), "石灰白": (.75, .745, .667), "浅灰": (.577, .598, .572),
    "玻璃": (.077, .161, .207), "通透蓝玻璃": (.044, .25, .379), "窗框": (.264, .29, .283),
    "墙板": (.66, .38, .223), "灰屋面": (.385, .397, .373), "暖屋面": (.44, .303, .214),
    "檐口": (.246, .185, .137), "青灰瓦": (.122, .199, .178), "陶瓦": (.33, .127, .078),
    "石板路": (.49, .479, .424), "水磨石": (.708, .657, .525), "混凝土路缘": (.707, .716, .663),
    "冷灰金属": (.49, .54, .535), "黑灰立柱": (.137, .163, .169),
    "标线白": (.91, .88, .76), "标线黄": (.83, .59, .138), "水岸石": (.36, .40, .382),
    "球场绿": (.095, .352, .228), "场道红": (.48, .114, .073),
    "华南草坪": (.205, .375, .109), "花坛草": (.20, .338, .12), "草坪底": (.30, .418, .192),
    "栀子叶": (.074, .27, .091), "榕树叶": (.105, .35, .109), "篱冠": (.176, .333, .112),
    "粉花": (.72, .14, .269), "香槟黄": (.86, .47, .14), "莲花粉": (.74, .19, .48),
    "水泥台基": (.48, .486, .44), "退台屋面": (.313, .34, .341),
}

# Phase 4 Contract: window glass materials contain "Emissive_Window" & "窗",
# while window mullions/frames ("外景 · 金属格栅") deliberately omit "窗" so night mode lights only panes.
MAT_NAMES = {
    "玻璃": "外景 · 玻璃窗_Emissive_Window",
    "通透蓝玻璃": "外景 · 通透蓝幕墙窗_Emissive_Window",
    "窗框": "外景 · 金属格栅",
}

PBR_RECIPES = {
    "红砖": ("brick/red_brick_diff.jpg", "brick/red_brick_nor_gl.jpg", "brick/red_brick_rough.jpg", (1.0, 0.86, 0.78), 0.82, 0.0, 0.85),
    "深砖": ("brick/red_brick_diff.jpg", "brick/red_brick_nor_gl.jpg", "brick/red_brick_rough.jpg", (0.64, 0.50, 0.44), 0.85, 0.0, 0.85),
    "浅赭砖": ("brick/red_brick_diff.jpg", "brick/red_brick_nor_gl.jpg", "brick/red_brick_rough.jpg", (1.0, 0.96, 0.84), 0.80, 0.0, 0.80),
    "米白": ("plaster/white_plaster_bright_diff.jpg", "plaster/white_plaster_02_nor_gl.jpg", "plaster/white_plaster_02_rough.jpg", (0.95, 0.89, 0.76), 0.82, 0.0, 0.35),
    "石灰白": ("plaster/white_plaster_bright_diff.jpg", "plaster/white_plaster_02_nor_gl.jpg", "plaster/white_plaster_02_rough.jpg", (0.94, 0.94, 0.90), 0.80, 0.0, 0.30),
    "浅灰": ("plaster/painted_plaster_bright_diff.jpg", "plaster/painted_plaster_wall_nor_gl.jpg", "plaster/painted_plaster_wall_rough.jpg", (0.76, 0.78, 0.76), 0.78, 0.0, 0.35),
    "墙板": ("plaster/painted_plaster_bright_diff.jpg", "plaster/painted_plaster_wall_nor_gl.jpg", "plaster/painted_plaster_wall_rough.jpg", (0.94, 0.74, 0.54), 0.75, 0.0, 0.40),
    "水泥台基": ("stone/concrete_floor_worn_001_diff.jpg", "stone/concrete_floor_worn_001_nor_gl.jpg", "stone/concrete_floor_worn_001_rough.jpg", (0.86, 0.86, 0.82), 0.84, 0.0, 0.65),
    "石板路": ("paving/Terrazzo013_diff.jpg", "paving/Terrazzo013_nor_gl.jpg", "paving/Terrazzo013_rough.jpg", (0.86, 0.83, 0.78), 0.78, 0.0, 0.65),
    "水磨石": ("paving/Terrazzo013_diff.jpg", "paving/Terrazzo013_nor_gl.jpg", "paving/Terrazzo013_rough.jpg", (0.94, 0.90, 0.82), 0.65, 0.0, 0.50),
    "混凝土路缘": ("plaster/painted_plaster_bright_diff.jpg", "stone/granite_tile_nor_gl.jpg", "stone/granite_tile_rough.jpg", (0.88, 0.88, 0.84), 0.78, 0.0, 0.45),
    "水岸石": ("stone/granite_tile_diff.jpg", "stone/granite_tile_nor_gl.jpg", "stone/granite_tile_rough.jpg", (0.76, 0.80, 0.76), 0.82, 0.0, 0.70),
    "青灰瓦": ("roof/RoofingTiles013A_bright_diff.jpg", "roof/RoofingTiles013A_nor_gl.jpg", "roof/RoofingTiles013A_rough.jpg", (0.36, 0.68, 0.56), 0.62, 0.0, 0.85),
    "陶瓦": ("roof/RoofingTiles013A_bright_diff.jpg", "roof/RoofingTiles013A_nor_gl.jpg", "roof/RoofingTiles013A_rough.jpg", (0.92, 0.48, 0.34), 0.65, 0.0, 0.85),
    "暖屋面": ("roof/roof_09_diff.jpg", "roof/roof_09_nor_gl.jpg", "roof/roof_09_rough.jpg", (0.86, 0.68, 0.54), 0.78, 0.0, 0.65),
    "灰屋面": ("roof/roof_09_diff.jpg", "roof/roof_09_nor_gl.jpg", "roof/roof_09_rough.jpg", (0.72, 0.74, 0.72), 0.78, 0.0, 0.65),
    "退台屋面": ("stone/concrete_floor_worn_001_diff.jpg", "stone/concrete_floor_worn_001_nor_gl.jpg", "stone/concrete_floor_worn_001_rough.jpg", (0.74, 0.76, 0.76), 0.82, 0.0, 0.60),
    "檐口": ("plaster/painted_plaster_bright_diff.jpg", "plaster/painted_plaster_wall_nor_gl.jpg", "plaster/painted_plaster_wall_rough.jpg", (0.36, 0.28, 0.22), 0.78, 0.0, 0.45),
    "冷灰金属": ("plaster/painted_plaster_bright_diff.jpg", "stone/granite_tile_nor_gl.jpg", "stone/granite_tile_rough.jpg", (0.82, 0.85, 0.87), 0.34, 0.55, 0.35),
    "黑灰立柱": ("stone/concrete_floor_worn_001_diff.jpg", "stone/concrete_floor_worn_001_nor_gl.jpg", "stone/concrete_floor_worn_001_rough.jpg", (0.30, 0.33, 0.35), 0.48, 0.25, 0.40),
    "窗框": ("stone/concrete_floor_worn_001_diff.jpg", "stone/concrete_floor_worn_001_nor_gl.jpg", "stone/concrete_floor_worn_001_rough.jpg", (0.42, 0.45, 0.46), 0.45, 0.32, 0.40),
    "玻璃": ("glass/Facade005_diff.jpg", "glass/Facade005_nor_gl.jpg", "glass/Facade005_rough.jpg", (0.58, 0.82, 0.98), 0.14, 0.16, 0.45),
    "通透蓝玻璃": ("glass/Facade005_diff.jpg", "glass/Facade005_nor_gl.jpg", "glass/Facade005_rough.jpg", (0.44, 0.86, 1.0), 0.10, 0.20, 0.40),
    "标线白": ("plaster/painted_plaster_bright_diff.jpg", "plaster/painted_plaster_wall_nor_gl.jpg", "plaster/painted_plaster_wall_rough.jpg", (0.96, 0.94, 0.86), 0.78, 0.0, 0.25),
    "标线黄": ("plaster/painted_plaster_bright_diff.jpg", "plaster/painted_plaster_wall_nor_gl.jpg", "plaster/painted_plaster_wall_rough.jpg", (0.96, 0.74, 0.22), 0.78, 0.0, 0.25),
    "球场绿": ("plaster/painted_plaster_bright_diff.jpg", "plaster/painted_plaster_wall_nor_gl.jpg", "plaster/painted_plaster_wall_rough.jpg", (0.14, 0.50, 0.32), 0.74, 0.0, 0.35),
    "场道红": ("plaster/painted_plaster_bright_diff.jpg", "plaster/painted_plaster_wall_nor_gl.jpg", "plaster/painted_plaster_wall_rough.jpg", (0.68, 0.18, 0.12), 0.74, 0.0, 0.35),
    "华南草坪": ("grass/Grass004_diff.jpg", "grass/Grass004_nor_gl.jpg", "grass/Grass004_rough.jpg", (0.68, 0.90, 0.48), 0.90, 0.0, 0.55),
    "花坛草": ("grass/Grass004_diff.jpg", "grass/Grass004_nor_gl.jpg", "grass/Grass004_rough.jpg", (0.64, 0.86, 0.44), 0.90, 0.0, 0.55),
    "草坪底": ("grass/Grass004_diff.jpg", "grass/Grass004_nor_gl.jpg", "grass/Grass004_rough.jpg", (0.74, 0.92, 0.56), 0.92, 0.0, 0.50),
    "栀子叶": ("grass/Grass004_diff.jpg", "grass/Grass004_nor_gl.jpg", "grass/Grass004_rough.jpg", (0.44, 0.76, 0.34), 0.75, 0.0, 0.50),
    "榕树叶": ("grass/Grass004_diff.jpg", "grass/Grass004_nor_gl.jpg", "grass/Grass004_rough.jpg", (0.48, 0.80, 0.36), 0.75, 0.0, 0.50),
    "篱冠": ("grass/Grass004_diff.jpg", "grass/Grass004_nor_gl.jpg", "grass/Grass004_rough.jpg", (0.56, 0.84, 0.40), 0.78, 0.0, 0.50),
    "粉花": ("plaster/painted_plaster_bright_diff.jpg", None, None, (0.86, 0.22, 0.36), 0.72, 0.0, 0.0),
    "香槟黄": ("plaster/painted_plaster_bright_diff.jpg", None, None, (0.94, 0.58, 0.20), 0.72, 0.0, 0.0),
    "莲花粉": ("plaster/painted_plaster_bright_diff.jpg", None, None, (0.92, 0.34, 0.62), 0.65, 0.0, 0.0),
    "低地绿": ("grass/Grass004_diff.jpg", "grass/Grass004_nor_gl.jpg", "grass/Grass004_rough.jpg", (0.72, 0.88, 0.54), 0.95, 0.0, 0.45),
    "远山浅色": ("grass/Grass004_diff.jpg", "grass/Grass004_nor_gl.jpg", "grass/Grass004_rough.jpg", (0.60, 0.80, 0.46), 0.96, 0.0, 0.45),
    "远山深色": ("grass/Grass004_diff.jpg", "grass/Grass004_nor_gl.jpg", "grass/Grass004_rough.jpg", (0.48, 0.68, 0.36), 0.96, 0.0, 0.45),
}

IMG_CACHE = {}


def load_img(rel_path: str, colorspace: str):
    key = (rel_path, colorspace)
    if key in IMG_CACHE:
        return IMG_CACHE[key]
    p = TEX / rel_path
    if not p.is_file():
        raise FileNotFoundError(f"Missing texture file: {p}")
    existing = next((im for im in bpy.data.images if Path(bpy.path.abspath(im.filepath)) == p and im.colorspace_settings.name == colorspace), None)
    if existing is None:
        existing = bpy.data.images.load(str(p), check_existing=False)
        existing.colorspace_settings.name = colorspace
    IMG_CACHE[key] = existing
    return existing


def wire_pbr(mat, diff_rel, nor_rel=None, rough_rel=None, tint=(1.0, 1.0, 1.0), rough_val=0.78, metal_val=0.0, norm_strength=0.7, alpha_clip=False):
    mat.use_nodes = True
    nt = mat.node_tree
    nt.nodes.clear()

    out = nt.nodes.new("ShaderNodeOutputMaterial")
    out.location = (520, 0)
    bsdf = nt.nodes.new("ShaderNodeBsdfPrincipled")
    bsdf.location = (220, 0)
    bsdf.inputs["Metallic"].default_value = metal_val
    bsdf.inputs["Roughness"].default_value = rough_val
    if rough_val >= 0.92 and "Specular IOR Level" in bsdf.inputs:
        bsdf.inputs["Specular IOR Level"].default_value = 0.15
    nt.links.new(bsdf.outputs["BSDF"], out.inputs["Surface"])

    tex_coord = nt.nodes.new("ShaderNodeTexCoord")
    tex_coord.location = (-680, 0)

    if diff_rel:
        diff_node = nt.nodes.new("ShaderNodeTexImage")
        diff_node.location = (-400, 260)
        diff_node.image = load_img(diff_rel, "sRGB")
        nt.links.new(tex_coord.outputs["UV"], diff_node.inputs["Vector"])

        if any(abs(c - 1.0) > 1e-3 for c in tint):
            mix = nt.nodes.new("ShaderNodeMix")
            mix.data_type = "RGBA"
            mix.blend_type = "MULTIPLY"
            mix.location = (-80, 260)
            mix.inputs["Factor"].default_value = 1.0
            mix.inputs["B"].default_value = (*tint, 1.0)
            nt.links.new(diff_node.outputs["Color"], mix.inputs["A"])
            nt.links.new(mix.outputs["Result"], bsdf.inputs["Base Color"])
        else:
            nt.links.new(diff_node.outputs["Color"], bsdf.inputs["Base Color"])

        if alpha_clip:
            mat.use_backface_culling = False
            math_round = nt.nodes.new("ShaderNodeMath")
            math_round.operation = "ROUND"
            math_round.location = (-60, -260)
            nt.links.new(diff_node.outputs["Alpha"], math_round.inputs[0])
            nt.links.new(math_round.outputs["Value"], bsdf.inputs["Alpha"])
    else:
        bsdf.inputs["Base Color"].default_value = (*tint, 1.0)

    if rough_rel and rough_val < 0.90:
        rough_node = nt.nodes.new("ShaderNodeTexImage")
        rough_node.location = (-400, -40)
        rough_node.image = load_img(rough_rel, "Non-Color")
        nt.links.new(tex_coord.outputs["UV"], rough_node.inputs["Vector"])
        if rough_val < 0.25:
            mul_r = nt.nodes.new("ShaderNodeMath")
            mul_r.operation = "MULTIPLY"
            mul_r.location = (-80, -40)
            mul_r.inputs[1].default_value = max(0.25, rough_val * 2.5)
            nt.links.new(rough_node.outputs["Color"], mul_r.inputs[0])
            nt.links.new(mul_r.outputs["Value"], bsdf.inputs["Roughness"])
        else:
            nt.links.new(rough_node.outputs["Color"], bsdf.inputs["Roughness"])

    if nor_rel and norm_strength > 0:
        nor_node = nt.nodes.new("ShaderNodeTexImage")
        nor_node.location = (-400, -340)
        nor_node.image = load_img(nor_rel, "Non-Color")
        nt.links.new(tex_coord.outputs["UV"], nor_node.inputs["Vector"])
        nmap = nt.nodes.new("ShaderNodeNormalMap")
        nmap.location = (-80, -340)
        nmap.inputs["Strength"].default_value = norm_strength
        nt.links.new(nor_node.outputs["Color"], nmap.inputs["Color"])
        nt.links.new(nmap.outputs["Normal"], bsdf.inputs["Normal"])


def wire_signage(bname: str, rel_path: str, rough_val: float = 0.35, metal_val: float = 0.05):
    mat = bpy.data.materials.get(bname) or bpy.data.materials.new(bname)
    wire_pbr(mat, rel_path, rough_val=rough_val, metal_val=metal_val, norm_strength=0.0)
    return mat


M = {}
for key, color in palette.items():
    bname = MAT_NAMES.get(key, "外景 · " + key)
    m = bpy.data.materials.get(bname) or bpy.data.materials.new(bname)
    m.diffuse_color = (*color, 1.0)
    if key in PBR_RECIPES:
        d, n, r, tint, rv, mv, ns = PBR_RECIPES[key]
        wire_pbr(m, d, n, r, tint=tint, rough_val=rv, metal_val=mv, norm_strength=ns)
    else:
        wire_pbr(m, None, tint=color, rough_val=0.78)
    M[key] = m

# Extra terrain & Phase 2 architectural/prop materials
for key, color, rv, mv in (
    ("远山深色", (.105, .222, .104), 0.96, 0.0),
    ("远山浅色", (.15, .272, .123), 0.96, 0.0),
    ("滨海水面", (.092, .248, .35), 0.18, 0.05),
    ("低地绿", (.27, .337, .176), 0.95, 0.0),
    ("镜面不锈钢", (.90, .93, .96), 0.14, 0.88),
    ("立体金字", (1.0, .78, .20), 0.22, 0.88),
    ("荷叶绿", (.14, .42, .14), 0.62, 0.0),
    ("荷花池水体", (.07, .25, .30), 0.10, 0.05),
    ("绿篱青", (.06, .34, .24), 0.55, 0.05),
    ("铁艺深灰", (.16, .18, .21), 0.42, 0.72),
    ("迎新棚蓝", (.07, .35, .74), 0.58, 0.0),
    ("迎新棚白", (.95, .96, .98), 0.58, 0.0),
    ("木栈道", (.46, .31, .19), 0.78, 0.0),
    ("翠竹绿", (.20, .48, .18), 0.64, 0.0),
    ("奥运蓝", (.02, .42, .76), 0.25, 0.65),
    ("奥运黄", (.94, .68, .05), 0.25, 0.65),
    ("奥运黑", (.06, .07, .08), 0.25, 0.65),
    ("奥运绿", (.04, .56, .24), 0.25, 0.65),
    ("奥运红", (.86, .12, .16), 0.25, 0.65),
):
    bname = "外景 · " + key
    m = bpy.data.materials.get(bname) or bpy.data.materials.new(bname)
    m.diffuse_color = (*color, 1.0)
    if key in PBR_RECIPES:
        d, n, r, tint, r_v, m_v, ns = PBR_RECIPES[key]
        wire_pbr(m, d, n, r, tint=tint, rough_val=r_v, metal_val=m_v, norm_strength=ns)
    else:
        wire_pbr(m, None, tint=color, rough_val=rv, metal_val=mv, norm_strength=0.0)
    M[key] = m

# Smooth vertex-colored terrain material (multiplies Grass004 with smooth TerrainTint color attribute)
terrain_mat = bpy.data.materials.get("外景 · 周边山体平滑地形") or bpy.data.materials.new("外景 · 周边山体平滑地形")
terrain_mat.use_nodes = True
t_nt = terrain_mat.node_tree
t_nt.nodes.clear()
t_out = t_nt.nodes.new("ShaderNodeOutputMaterial")
t_out.location = (520, 0)
t_bsdf = t_nt.nodes.new("ShaderNodeBsdfPrincipled")
t_bsdf.location = (220, 0)
t_bsdf.inputs["Roughness"].default_value = 0.95
if "Specular IOR Level" in t_bsdf.inputs:
    t_bsdf.inputs["Specular IOR Level"].default_value = 0.12
t_nt.links.new(t_bsdf.outputs["BSDF"], t_out.inputs["Surface"])
t_uv = t_nt.nodes.new("ShaderNodeTexCoord")
t_uv.location = (-680, 120)
t_diff = t_nt.nodes.new("ShaderNodeTexImage")
t_diff.location = (-400, 220)
t_diff.image = load_img("grass/Grass004_diff.jpg", "sRGB")
t_nt.links.new(t_uv.outputs["UV"], t_diff.inputs["Vector"])
t_attr = t_nt.nodes.new("ShaderNodeAttribute")
t_attr.attribute_name = "TerrainTint"
t_attr.location = (-400, -40)
t_mix = t_nt.nodes.new("ShaderNodeMix")
t_mix.data_type = "RGBA"
t_mix.blend_type = "MULTIPLY"
t_mix.location = (-80, 140)
t_mix.inputs["Factor"].default_value = 1.0
t_nt.links.new(t_diff.outputs["Color"], t_mix.inputs["A"])
t_nt.links.new(t_attr.outputs["Color"], t_mix.inputs["B"])
t_nt.links.new(t_mix.outputs["Result"], t_bsdf.inputs["Base Color"])
t_nor = t_nt.nodes.new("ShaderNodeTexImage")
t_nor.location = (-400, -320)
t_nor.image = load_img("grass/Grass004_nor_gl.jpg", "Non-Color")
t_nt.links.new(t_uv.outputs["UV"], t_nor.inputs["Vector"])
t_nmap = t_nt.nodes.new("ShaderNodeNormalMap")
t_nmap.location = (-80, -320)
t_nmap.inputs["Strength"].default_value = 0.40
t_nt.links.new(t_nor.outputs["Color"], t_nmap.inputs["Color"])
t_nt.links.new(t_nmap.outputs["Normal"], t_bsdf.inputs["Normal"])
M["平滑地形"] = terrain_mat

# Signage materials
SIGN_MATS = {
    "plaque_east": wire_signage("外景 · 东门校名铭牌", "signage/east_gate_plaque.png", rough_val=0.30, metal_val=0.28),
    "globe_ring": wire_signage("外景 · 地球仪标语环", "signage/globe_ring_slogan.png", rough_val=0.28, metal_val=0.22),
    "gate_channel": wire_signage("外景 · 东门通道门楣", "signage/east_gate_channel.png", rough_val=0.40, metal_val=0.05),
    "clock_face": wire_signage("外景 · 博文楼钟表盘", "signage/clock_face.png", rough_val=0.35, metal_val=0.05),
    "wayfinding": wire_signage("外景 · 校园方向路牌", "signage/campus_wayfinding.png", rough_val=0.35, metal_val=0.10),
    "welcome_banner": wire_signage("外景 · 迎新拱门横幅", "signage/welcome_banner.png", rough_val=0.45, metal_val=0.0),
    "welcome_board": wire_signage("外景 · 迎新报到展板", "signage/welcome_board.png", rough_val=0.40, metal_val=0.0),
    "nameplate_library": wire_signage("外景 · 铭牌_图书馆", "signage/nameplate_library.png"),
    "nameplate_mingde": wire_signage("外景 · 铭牌_明德楼", "signage/nameplate_mingde.png"),
    "nameplate_bowen": wire_signage("外景 · 铭牌_博文楼", "signage/nameplate_bowen.png"),
    "nameplate_zhishan": wire_signage("外景 · 铭牌_至善楼", "signage/nameplate_zhishan.png"),
    "nameplate_guoxue": wire_signage("外景 · 铭牌_国学院", "signage/nameplate_guoxue.png"),
    "nameplate_canteen1": wire_signage("外景 · 铭牌_第一饭堂", "signage/nameplate_canteen1.png"),
    "nameplate_meiyuan": wire_signage("外景 · 铭牌_梅园", "signage/nameplate_meiyuan.png"),
    "nameplate_lanyuan": wire_signage("外景 · 铭牌_兰园", "signage/nameplate_lanyuan.png"),
}
for i in range(1, 6):
    SIGN_MATS[f"nameplate_mei{i}"] = wire_signage(f"外景 · 铭牌_梅{i}", f"signage/nameplate_mei{i}.png")
    SIGN_MATS[f"nameplate_lan{i}"] = wire_signage(f"外景 · 铭牌_兰园{i}栋", f"signage/nameplate_lan{i}.png")

# Dedicated foliage alpha-card & bark materials
FOLIAGE_MATS = {}
for fkey, bname, diff_r, nor_r, rough_r, tint, rv, clip in (
    ("palm_bark", "外景 · 棕榈树干", "bark/palm_tree_bark_diff.jpg", "bark/palm_tree_bark_nor_gl.jpg", "bark/palm_tree_bark_rough.jpg", (0.94, 0.90, 0.84), 0.88, False),
    ("banyan_bark", "外景 · 榕树树干", "bark/bark_brown_02_diff.jpg", "bark/bark_brown_02_nor_gl.jpg", "bark/bark_brown_02_rough.jpg", (0.92, 0.88, 0.82), 0.88, False),
    ("palm_frond", "外景 · 大王椰叶", "foliage/palm_frond_rgba.png", "foliage/palm_frond_nor_gl.png", "foliage/palm_frond_rough.png", (1.0, 1.0, 1.0), 0.56, True),
    ("banyan_leaf", "外景 · 榕树叶卡", "foliage/banyan_leaf_rgba.png", "foliage/banyan_leaf_nor_gl.jpg", "foliage/banyan_leaf_rough.jpg", (0.95, 1.0, 0.92), 0.60, True),
    ("shrub_leaf", "外景 · 灌木叶卡", "foliage/shrub_leaf_rgba.png", "foliage/shrub_leaf_nor_gl.jpg", "foliage/shrub_leaf_rough.jpg", (0.96, 1.0, 0.94), 0.62, True),
):
    fm = bpy.data.materials.get(bname) or bpy.data.materials.new(bname)
    wire_pbr(fm, diff_r, nor_r, rough_r, tint=tint, rough_val=rv, metal_val=0.0, norm_strength=0.65, alpha_clip=clip)
    FOLIAGE_MATS[fkey] = fm

# Upgrade existing base materials in 01/02/04/06 so every surface uses real PBR textures
BASE_PBR_MAP = {
    "road": ("asphalt/asphalt_02_diff.jpg", "asphalt/asphalt_02_nor_gl.jpg", "asphalt/asphalt_02_rough.jpg", (0.74, 0.76, 0.78), 0.84, 0.0, 0.70),
    "walk": ("stone/concrete_floor_worn_001_diff.jpg", "stone/concrete_floor_worn_001_nor_gl.jpg", "stone/concrete_floor_worn_001_rough.jpg", (0.94, 0.91, 0.86), 0.80, 0.0, 0.65),
    "stripe": ("plaster/painted_plaster_bright_diff.jpg", "plaster/painted_plaster_wall_nor_gl.jpg", "plaster/painted_plaster_wall_rough.jpg", (0.96, 0.94, 0.86), 0.76, 0.0, 0.25),
    "shore": ("stone/granite_tile_diff.jpg", "stone/granite_tile_nor_gl.jpg", "stone/granite_tile_rough.jpg", (0.76, 0.80, 0.76), 0.82, 0.0, 0.75),
    "grass": ("grass/Grass004_diff.jpg", "grass/Grass004_nor_gl.jpg", "grass/Grass004_rough.jpg", (0.70, 0.92, 0.52), 0.90, 0.0, 0.55),
    "concrete": ("plaster/painted_plaster_bright_diff.jpg", "stone/concrete_floor_worn_001_nor_gl.jpg", "stone/concrete_floor_worn_001_rough.jpg", (0.86, 0.86, 0.82), 0.80, 0.0, 0.45),
    "trim": ("paving/Terrazzo013_diff.jpg", "paving/Terrazzo013_nor_gl.jpg", "paving/Terrazzo013_rough.jpg", (0.94, 0.91, 0.84), 0.66, 0.0, 0.50),
    "steel": (None, None, None, (0.86, 0.89, 0.92), 0.08, 0.95, 0.0),
    "globe": ("plaster/painted_plaster_bright_diff.jpg", "plaster/painted_plaster_wall_nor_gl.jpg", "plaster/painted_plaster_wall_rough.jpg", (0.12, 0.46, 0.86), 0.32, 0.15, 0.20),
    "globeLand": ("plaster/painted_plaster_bright_diff.jpg", "plaster/painted_plaster_wall_nor_gl.jpg", "plaster/painted_plaster_wall_rough.jpg", (0.34, 0.68, 0.36), 0.50, 0.05, 0.25),
    "globeWarm": ("plaster/painted_plaster_bright_diff.jpg", "plaster/painted_plaster_wall_nor_gl.jpg", "plaster/painted_plaster_wall_rough.jpg", (0.86, 0.68, 0.36), 0.50, 0.05, 0.25),
    "globeRing": ("signage/globe_ring_slogan.png", None, None, (1.0, 1.0, 1.0), 0.28, 0.20, 0.0),
    "water": (None, None, None, (0.07, 0.24, 0.30), 0.10, 0.05, 0.0),
}
for bm_name, recipe in BASE_PBR_MAP.items():
    bm_mat = bpy.data.materials.get(bm_name)
    if bm_mat:
        d, n, r, tint, rv, mv, ns = recipe
        wire_pbr(bm_mat, d, n, r, tint=tint, rough_val=rv, metal_val=mv, norm_strength=ns)

MAT_TILE_M = {
    "外景 · 红砖": 2.4, "外景 · 深砖": 2.4, "外景 · 浅赭砖": 2.4,
    "外景 · 米白": 4.0, "外景 · 石灰白": 4.0, "外景 · 浅灰": 4.0, "外景 · 墙板": 4.0, "外景 · 檐口": 3.0,
    "外景 · 水泥台基": 2.8, "外景 · 石板路": 2.4, "外景 · 水磨石": 2.4, "外景 · 混凝土路缘": 2.5, "外景 · 水岸石": 2.5,
    "外景 · 青灰瓦": 2.4, "外景 · 陶瓦": 2.4, "外景 · 暖屋面": 3.5, "外景 · 灰屋面": 3.5, "外景 · 退台屋面": 3.5,
    "外景 · 冷灰金属": 3.0, "外景 · 黑灰立柱": 3.0, "外景 · 金属格栅": 2.5,
    "外景 · 玻璃窗_Emissive_Window": 3.2, "外景 · 通透蓝幕墙窗_Emissive_Window": 4.2,
    "外景 · 华南草坪": 12.0, "外景 · 花坛草": 10.0, "外景 · 草坪底": 14.0,
    "外景 · 周边山体平滑地形": 36.0,
    "外景 · 低地绿": 32.0, "外景 · 远山浅色": 38.0, "外景 · 远山深色": 42.0, "外景 · 滨海水面": 25.0,
    "外景 · 球场绿": 12.0, "外景 · 场道红": 12.0, "外景 · 标线白": 4.0, "外景 · 标线黄": 4.0,
    "road": 6.0, "walk": 2.4, "stripe": 4.0, "shore": 2.8, "grass": 12.0,
    "concrete": 2.8, "trim": 2.4, "steel": 3.0, "water": 16.0,
}


def apply_metric_tangent_uv(obj):
    me = obj.data
    if not me or not me.polygons:
        return
    if not me.uv_layers:
        me.uv_layers.new(name="UVMap")
    bm = bmesh.new()
    bm.from_mesh(me)
    uv_layer = bm.loops.layers.uv.active or bm.loops.layers.uv.new("UVMap")
    mat_world = obj.matrix_world
    norm_mat = mat_world.to_3x3().inverted().transposed()
    mats = me.materials

    for face in bm.faces:
        mname = mats[face.material_index].name if (mats and face.material_index < len(mats) and mats[face.material_index]) else ""
        tile_m = MAT_TILE_M.get(mname, 3.5)
        wn = (norm_mat @ face.normal).normalized()
        if hypot(wn.x, wn.y) > 1e-3 and abs(wn.z) < 0.92:
            u_ax = Vector((-wn.y, wn.x, 0.0)).normalized()
            v_ax = wn.cross(u_ax).normalized()
        else:
            u_ax = Vector((1.0, 0.0, 0.0))
            v_ax = Vector((0.0, 1.0 if wn.z >= 0 else -1.0, 0.0))
        for loop in face.loops:
            wp = mat_world @ loop.vert.co
            loop[uv_layer].uv = (wp.dot(u_ax) / tile_m, wp.dot(v_ax) / tile_m)

    bm.to_mesh(me)
    bm.free()
    me.update()


def apply_ribbon_uv(obj, tile_m=4.5):
    me = obj.data
    if not me or not me.polygons:
        return
    if not me.uv_layers:
        me.uv_layers.new(name="UVMap")
    bm = bmesh.new()
    bm.from_mesh(me)
    uv_layer = bm.loops.layers.uv.active or bm.loops.layers.uv.new("UVMap")
    mat_world = obj.matrix_world

    if not all(len(f.verts) == 4 for f in bm.faces):
        bm.free()
        apply_metric_tangent_uv(obj)
        return

    s = 0.0
    for face in bm.faces:
        l0, l1, l2, l3 = face.loops
        p0 = mat_world @ l0.vert.co
        p1 = mat_world @ l1.vert.co
        p2 = mat_world @ l2.vert.co
        p3 = mat_world @ l3.vert.co
        w0 = (p0 - p1).length
        w1 = (p3 - p2).length
        mid0 = (p0 + p1) * 0.5
        mid1 = (p3 + p2) * 0.5
        ds = (mid1 - mid0).length
        l0[uv_layer].uv = (0.0, s / tile_m)
        l1[uv_layer].uv = (w0 / tile_m, s / tile_m)
        s_next = s + ds
        l2[uv_layer].uv = (w1 / tile_m, s_next / tile_m)
        l3[uv_layer].uv = (0.0, s_next / tile_m)
        s = s_next

    bm.to_mesh(me)
    bm.free()
    me.update()


class Batch:
    def __init__(self):
        self.verts = []
        self.faces = []
        self.materials = []
        self.orig = Vector((0, 0, 0))

    def append(self, vertices, faces, mat):
        first = len(self.verts)
        self.verts.extend(tuple(Vector(p) - self.orig) for p in vertices)
        self.faces.extend(tuple(first + i for i in f) for f in faces)
        self.materials.extend([mat] * len(faces))

    def quad(self, a, b, c, d, mat):
        self.append([a, b, c, d], [(0, 1, 2, 3)], mat)

    def block(self, p, axis, w, d, h, z, mat):
        if w <= 0.005 or d <= 0.005 or h <= 0.005:
            return
        q = Vector((p[0], p[1], z))
        ax = Vector((axis[0], axis[1], 0))
        if ax.length < 1e-6:
            ax = Vector((1, 0, 0))
        else:
            ax = ax.normalized()
        tangent = Vector((-ax.y, ax.x, 0))
        vecs = [
            q + ax * x + tangent * y + Vector((0, 0, k))
            for k in (0, h)
            for x, y in ((-w / 2, -d / 2), (w / 2, -d / 2), (w / 2, d / 2), (-w / 2, d / 2))
        ]
        self.append(vecs, [(3, 2, 1, 0), (4, 5, 6, 7), (0, 1, 5, 4), (1, 2, 6, 5), (2, 3, 7, 6), (3, 0, 4, 7)], mat)

    def slanted_column(self, p_bot, p_top, axis, w, d, mat):
        """Build a column slanted from p_bot (x,y,z) to p_top (x,y,z) with rectangular cross section (w along axis, d along tangent)."""
        ax = Vector((axis[0], axis[1], 0)).normalized()
        tg = Vector((-ax.y, ax.x, 0))
        b = Vector(p_bot)
        t = Vector(p_top)
        vecs = [
            b + ax * x + tg * y for x, y in ((-w / 2, -d / 2), (w / 2, -d / 2), (w / 2, d / 2), (-w / 2, d / 2))
        ] + [
            t + ax * x + tg * y for x, y in ((-w / 2, -d / 2), (w / 2, -d / 2), (w / 2, d / 2), (-w / 2, d / 2))
        ]
        self.append(vecs, [(3, 2, 1, 0), (4, 5, 6, 7), (0, 1, 5, 4), (1, 2, 6, 5), (2, 3, 7, 6), (3, 0, 4, 7)], mat)

    def wall_box(self, a, u, n, x1, x2, d1, d2, z1, z2, mat):
        if x2 - x1 <= 0.005 or d2 - d1 <= 0.005 or z2 - z1 <= 0.005:
            return
        mid = a + u * ((x1 + x2) * 0.5) + n * ((d1 + d2) * 0.5)
        self.block(mid, u, x2 - x1, d2 - d1, z2 - z1, z1, mat)

    def slope(self, p, axis, w, d, base, rise, h, wall, roof):
        u = Vector((axis[0], axis[1], 0)).normalized()
        v = Vector((-u.y, u.x, 0))
        q = Vector((p[0], p[1], base))
        vts = [
            q + u * x + v * y + Vector((0, 0, k))
            for x, y, k in (
                (-w / 2, -d / 2, 0), (w / 2, -d / 2, 0), (w / 2, d / 2, 0), (-w / 2, d / 2, 0),
                (-w / 2, -d / 2, h), (w / 2, -d / 2, h), (w / 2, d / 2, h), (-w / 2, d / 2, h),
                (-w / 2, 0, h + rise), (w / 2, 0, h + rise),
            )
        ]
        self.append(vts, [(0, 1, 5, 4), (3, 7, 6, 2), (0, 4, 8, 7, 3), (1, 2, 6, 9, 5)], wall)
        self.append(vts, [(4, 5, 9, 8), (8, 9, 6, 7)], roof)

    def hip_roof(self, p, axis, w, d, base, rise, eave_h, eave_mat, roof_mat):
        u = Vector((axis[0], axis[1], 0)).normalized()
        v = Vector((-u.y, u.x, 0))
        q = Vector((p[0], p[1], base))
        rw = max(0.05, w - d * 0.72)
        vts = [
            q + u * (-w / 2) + v * (-d / 2),
            q + u * (w / 2) + v * (-d / 2),
            q + u * (w / 2) + v * (d / 2),
            q + u * (-w / 2) + v * (d / 2),
            q + u * (-w / 2) + v * (-d / 2) + Vector((0, 0, eave_h)),
            q + u * (w / 2) + v * (-d / 2) + Vector((0, 0, eave_h)),
            q + u * (w / 2) + v * (d / 2) + Vector((0, 0, eave_h)),
            q + u * (-w / 2) + v * (d / 2) + Vector((0, 0, eave_h)),
            q + u * (-rw / 2) + Vector((0, 0, eave_h + rise)),
            q + u * (rw / 2) + Vector((0, 0, eave_h + rise)),
        ]
        self.append(vts, [(3, 2, 1, 0), (0, 1, 5, 4), (1, 2, 6, 5), (2, 3, 7, 6), (3, 0, 4, 7)], eave_mat)
        self.append(vts, [(4, 5, 9, 8), (6, 7, 8, 9), (7, 4, 8), (5, 6, 9)], roof_mat)

    def pyramid_roof(self, p, axis, w, d, base_z, rise, mat):
        u = Vector((axis[0], axis[1], 0)).normalized()
        v = Vector((-u.y, u.x, 0))
        q = Vector((p[0], p[1], base_z))
        vts = [
            q + u * (-w / 2) + v * (-d / 2),
            q + u * (w / 2) + v * (-d / 2),
            q + u * (w / 2) + v * (d / 2),
            q + u * (-w / 2) + v * (d / 2),
            q + Vector((0, 0, rise)),
        ]
        self.append(vts, [(3, 2, 1, 0), (0, 1, 4), (1, 2, 4), (2, 3, 4), (3, 0, 4)], mat)

    def torus_ring(self, center, normal_dir, major_r, minor_r, mat, seg_u=24, seg_v=8):
        n = Vector(normal_dir).normalized()
        up = Vector((0, 0, 1)) if abs(n.z) < 0.95 else Vector((1, 0, 0))
        e1 = up.cross(n).normalized()
        e2 = n.cross(e1).normalized()
        c = Vector(center)
        rings = []
        for i in range(seg_u):
            phi = i * 2 * pi / seg_u
            rc = e1 * cos(phi) + e2 * sin(phi)
            ring = []
            for j in range(seg_v):
                th = j * 2 * pi / seg_v
                pt = c + rc * (major_r + minor_r * cos(th)) + n * (minor_r * sin(th))
                ring.append(pt)
            rings.append(ring)
        vts = [pt for ring in rings for pt in ring]
        fcs = []
        for i in range(seg_u):
            ni = (i + 1) % seg_u
            for j in range(seg_v):
                nj = (j + 1) % seg_v
                fcs.append((i * seg_v + j, ni * seg_v + j, ni * seg_v + nj, i * seg_v + nj))
        self.append(vts, fcs, mat)

    def circular(self, p, radius, z, height, mat, n=20):
        x, y = p[:2]
        coords = [(x + radius * cos(i * 2 * pi / n), y + radius * sin(i * 2 * pi / n), z + h) for h in (0, height) for i in range(n)]
        faces = [tuple(reversed(range(n))), tuple(range(n, 2 * n))]
        faces.extend((i, (i + 1) % n, (i + 1) % n + n, i + n) for i in range(n))
        self.append(coords, faces, mat)

    def strip(self, a, b, width, z, mat):
        va = Vector((a[0], a[1]))
        vb = Vector((b[0], b[1]))
        u = (vb - va).normalized()
        t = Vector((-u.y, u.x)) * width / 2
        at = lambda p: (p.x, p.y, z)
        self.quad(at(va - t), at(vb - t), at(vb + t), at(va + t), mat)

    def finish(self, name, collection):
        if not self.faces:
            return None
        me = bpy.data.meshes.new(name)
        me.from_pydata(self.verts, [], self.faces)
        me.validate()
        me.update()
        mats = list(dict.fromkeys(self.materials))
        for m in mats:
            me.materials.append(M[m])
        indexes = {mname: i for i, mname in enumerate(mats)}
        for f, mname in zip(me.polygons, self.materials):
            f.material_index = indexes[mname]
        ob = bpy.data.objects.new(name, me)
        ob.location = self.orig
        collection.objects.link(ob)
        apply_metric_tangent_uv(ob)
        return ob


class SignBatch:
    """Builds signage/clock/banner quads with exact [0, 1] UVs that are never overwritten by world-metric projection."""
    def __init__(self):
        self.bm = bmesh.new()
        self.uv_layer = self.bm.loops.layers.uv.new("UVMap")
        self.mat_list = []
        self.mat_idx = {}

    def _get_mat_index(self, mat):
        key = mat.name
        if key not in self.mat_idx:
            self.mat_idx[key] = len(self.mat_list)
            self.mat_list.append(mat)
        return self.mat_idx[key]

    def add_quad(self, p_bl, p_br, p_tr, p_tl, mat, uv_rect=(0.0, 0.0, 1.0, 1.0)):
        u0, v0, u1, v1 = uv_rect
        vs = [self.bm.verts.new(Vector(p)) for p in (p_bl, p_br, p_tr, p_tl)]
        f = self.bm.faces.new(vs)
        f.material_index = self._get_mat_index(mat)
        for lp, uv in zip(f.loops, ((u0, v0), (u1, v0), (u1, v1), (u0, v1))):
            lp[self.uv_layer].uv = uv

    def add_sign(self, pos, normal, w, h, sign_mat, uv_rect=(0.0, 0.0, 1.0, 1.0), double_sided=False, back_mat=None, depth=0.08, tilt_deg=0.0):
        """Place a clean framed sign facing +normal. Right = (+Z) x (+normal) ensures text is never mirrored."""
        n = Vector((normal[0], normal[1], 0.0)).normalized()
        right = Vector((-n.y, n.x, 0.0)).normalized()
        up = Vector((0.0, 0.0, 1.0))
        if abs(tilt_deg) > 1e-3:
            rot = Matrix.Rotation(radians(tilt_deg), 3, right)
            n = (rot @ n).normalized()
            up = (rot @ up).normalized()
        c = Vector(pos)
        hw, hh = w * 0.5, h * 0.5

        if depth > 0.005:
            f_mat = back_mat or M["黑灰立柱"]
            f_idx = self._get_mat_index(f_mat)
            pad = 0.05
            fw, fh = hw + pad, hh + pad
            # Generous normal offset prevents 16-bit Draco quantization Z-fighting across campus bounds
            front_c = c - n * 0.10
            back_c = c - n * (depth + 0.12)
            f_pts = [
                front_c - right * fw - up * fh,
                front_c + right * fw - up * fh,
                front_c + right * fw + up * fh,
                front_c - right * fw + up * fh,
            ]
            b_pts = [
                back_c - right * fw - up * fh,
                back_c + right * fw - up * fh,
                back_c + right * fw + up * fh,
                back_c - right * fw + up * fh,
            ]
            fvs = [self.bm.verts.new(p) for p in f_pts]
            bvs = [self.bm.verts.new(p) for p in b_pts]
            for quad_vs in (
                (fvs[0], fvs[1], fvs[2], fvs[3]),
                (bvs[3], bvs[2], bvs[1], bvs[0]),
                (fvs[0], fvs[1], bvs[1], bvs[0]),
                (fvs[1], fvs[2], bvs[2], bvs[1]),
                (fvs[2], fvs[3], bvs[3], bvs[2]),
                (fvs[3], fvs[0], bvs[0], bvs[3]),
            ):
                ff = self.bm.faces.new(quad_vs)
                ff.material_index = f_idx
                for lp, uv in zip(ff.loops, ((0, 0), (1, 0), (1, 1), (0, 1))):
                    lp[self.uv_layer].uv = uv

        self.add_quad(
            c - right * hw - up * hh + n * 0.04,
            c + right * hw - up * hh + n * 0.04,
            c + right * hw + up * hh + n * 0.04,
            c - right * hw + up * hh + n * 0.04,
            sign_mat,
            uv_rect=uv_rect,
        )
        if double_sided:
            bc = c - n * (depth + 0.014)
            self.add_quad(
                bc + right * hw - up * hh,
                bc - right * hw - up * hh,
                bc - right * hw + up * hh,
                bc + right * hw + up * hh,
                sign_mat,
                uv_rect=uv_rect,
            )

    def finish(self, name, collection):
        if not self.bm.faces:
            self.bm.free()
            return None
        self.bm.normal_update()
        me = bpy.data.meshes.new(name)
        self.bm.to_mesh(me)
        self.bm.free()
        for m in self.mat_list:
            me.materials.append(m)
        me.update()
        ob = bpy.data.objects.new(name, me)
        collection.objects.link(ob)
        return ob


sign_batch = SignBatch()


# ==============================================================================
# 1. Library 1:1 Massing Reconstruction (osm_id == 20125294, 05.jpg & 06.jpg)
# ==============================================================================
def reconstruct_library_solid(lib_obj):
    """Rebuild Library 20125294 as one closed watertight stepped manifold: 31m 8-floor center + 13.8m side wings."""
    bm = bmesh.new()
    bm.from_mesh(lib_obj.data)
    top_verts = [v for v in bm.verts if v.co.z > 1.0]
    if len(top_verts) != 18:
        bm.free()
        raise RuntimeError(f"Expected 18 top vertices on Library, got {len(top_verts)}")

    top_set = set(top_verts)
    adj = defaultdict(list)
    for e in bm.edges:
        if e.verts[0] in top_set and e.verts[1] in top_set:
            if any(abs(f.normal.z) < 0.2 for f in e.link_faces):
                adj[e.verts[0]].append(e.verts[1])
                adj[e.verts[1]].append(e.verts[0])
    start_v = min(top_verts, key=lambda v: (v.co.x + 55.44) ** 2 + (v.co.y + 16.15) ** 2)
    ordered = [start_v]
    prev_v = None
    cur_v = start_v
    while len(ordered) < 18:
        nxt_cands = [v for v in adj[cur_v] if v != prev_v]
        if not nxt_cands:
            break
        nxt_v = nxt_cands[0]
        ordered.append(nxt_v)
        prev_v, cur_v = cur_v, nxt_v
    ring_xy = [(v.co.x, v.co.y) for v in ordered]
    bm.free()
    assert len(ring_xy) == 18, f"Expected 18 perimeter verts, got {len(ring_xy)}"

    if (ring_xy[1][0] + 81.07) ** 2 + (ring_xy[1][1] + 60.61) ** 2 > 10.0:
        ring_xy = [ring_xy[0]] + list(reversed(ring_xy[1:]))

    z_bot = 0.04
    z_wing = 13.84
    z_main = 31.04

    bm2 = bmesh.new()
    vb = [bm2.verts.new((x, y, z_bot)) for x, y in ring_xy]
    vw = [bm2.verts.new((x, y, z_wing)) for x, y in ring_xy]
    vm = {idx: bm2.verts.new((ring_xy[idx][0], ring_xy[idx][1], z_main)) for idx in (0, 8, 9, 17)}

    f_bot = bm2.faces.new(list(reversed(vb)))
    f_bot.material_index = 1

    for i in range(8):
        f = bm2.faces.new((vb[i], vb[i + 1], vw[i + 1], vw[i]))
        f.material_index = 0
    f_lw_roof = bm2.faces.new([vw[i] for i in range(9)])
    f_lw_roof.material_index = 1

    for i in range(9, 17):
        f = bm2.faces.new((vb[i], vb[i + 1], vw[i + 1], vw[i]))
        f.material_index = 0
    f_rw_roof = bm2.faces.new([vw[i] for i in range(9, 18)])
    f_rw_roof.material_index = 1

    f_back_lo = bm2.faces.new((vb[8], vb[9], vw[9], vw[8]))
    f_back_lo.material_index = 0
    f_back_hi = bm2.faces.new((vw[8], vw[9], vm[9], vm[8]))
    f_back_hi.material_index = 0

    f_front_lo = bm2.faces.new((vb[17], vb[0], vw[0], vw[17]))
    f_front_lo.material_index = 0
    f_front_hi = bm2.faces.new((vw[17], vw[0], vm[0], vm[17]))
    f_front_hi.material_index = 0

    f_side_l = bm2.faces.new((vw[0], vw[8], vm[8], vm[0]))
    f_side_l.material_index = 0
    f_side_r = bm2.faces.new((vw[9], vw[17], vm[17], vm[9]))
    f_side_r.material_index = 0

    f_main_roof = bm2.faces.new((vm[0], vm[8], vm[9], vm[17]))
    f_main_roof.material_index = 1

    bmesh.ops.recalc_face_normals(bm2, faces=bm2.faces)
    bad = sum(not e.is_manifold for e in bm2.edges)
    vol = bm2.calc_volume(signed=True)
    assert bad == 0 and vol > 0, f"Library stepped solid invalid: bad={bad}, vol={vol}"

    bm2.to_mesh(lib_obj.data)
    bm2.free()
    lib_obj.data.materials[0] = M["红砖"]
    lib_obj.data.materials[1] = M["退台屋面"]
    lib_obj.data.update()
    print(f"[Library] Reconstructed stepped watertight solid: bad={bad}, vol={vol:.1f} m^3")


def build_library_landmark(lib_obj, grounds_col, sign_b):
    """Build 1:1 Library facade, 8th floor reading gallery, glass atrium, wing rooftop pergolas, grand stairs, flagpoles & Lotus Pond."""
    c = Vector((lib_obj.location.x, lib_obj.location.y, 0.0))
    u = Vector((0.5, 0.8660254, 0.0))
    s_dir = Vector((0.8660254, -0.5, 0.0))
    n_dir = -s_dir

    b = Batch()
    b.orig = c.copy()
    ext = Batch()
    ext.orig = c.copy()

    # Central 8-floor main hall (u in [-42.0, +41.7], s in [-40.0, -4.55], z=0.04..31.04)
    u0, u1 = -42.0, 41.73
    s_back, s_front = -40.0, -4.55
    z_m_top = 31.04
    for sa, sb, nn, w_len in (
        (c + u * u0 + s_dir * s_front, c + u * u1 + s_dir * s_front, s_dir, u1 - u0),
        (c + u * u1 + s_dir * s_back, c + u * u0 + s_dir * s_back, n_dir, u1 - u0),
    ):
        uu = (sb - sa).normalized()
        b.wall_box(sa, uu, nn, -0.25, w_len + 0.25, -0.02, 0.25, 0.04, 1.0, "水泥台基")
        b.wall_box(sa, uu, nn, -0.35, w_len + 0.35, -0.04, 0.45, z_m_top - 0.35, z_m_top + 0.85, "红砖")
        b.wall_box(sa, uu, nn, -0.40, w_len + 0.40, -0.06, 0.50, z_m_top + 0.85, z_m_top + 0.98, "石灰白")

        c_mid = w_len * 0.5
        atr_w = 22.0
        a1, a2 = c_mid - atr_w * 0.5, c_mid + atr_w * 0.5
        on_wall(b, sa, uu, nn, a1, a2, 1.05, z_m_top - 0.55, "通透蓝玻璃", 0.08)
        b.wall_box(sa, uu, nn, a1 - 0.85, a1 + 0.15, -0.02, 0.65, 0.95, z_m_top, "红砖")
        b.wall_box(sa, uu, nn, a2 - 0.15, a2 + 0.85, -0.02, 0.65, 0.95, z_m_top, "红砖")
        for fl in range(1, 8):
            fz = 1.0 + fl * 3.65
            b.wall_box(sa, uu, nn, a1, a2, 0.08, 0.26, fz - 0.08, fz + 0.08, "冷灰金属")
        for m_i in range(1, 7):
            mx = a1 + (a2 - a1) * m_i / 7.0
            b.wall_box(sa, uu, nn, mx - 0.07, mx + 0.07, 0.08, 0.24, 1.05, z_m_top - 0.55, "窗框")

        for side_x1, side_x2 in ((0.4, a1 - 0.85), (a2 + 0.85, w_len - 0.4)):
            span = side_x2 - side_x1
            n_piers = max(4, round(span / 3.4))
            for fl in range(7):
                fz0 = 1.15 + fl * 3.52
                fz1 = fz0 + 2.55
                on_wall(b, sa, uu, nn, side_x1, side_x2, fz0, fz1, "玻璃", 0.06)
                b.wall_box(sa, uu, nn, side_x1, side_x2, 0.0, 0.24, fz1, fz1 + 0.95, "浅赭砖")
            on_wall(b, sa, uu, nn, side_x1, side_x2, 26.2, 30.3, "通透蓝玻璃", 0.07)
            for p_i in range(n_piers + 1):
                px = side_x1 + span * p_i / n_piers
                b.wall_box(sa, uu, nn, px - 0.28, px + 0.28, -0.02, 0.44, 0.95, z_m_top, "红砖")

    for sa, sb, nn in (
        (c + u * u0 + s_dir * s_back, c + u * u0 + s_dir * s_front, -u),
        (c + u * u1 + s_dir * s_front, c + u * u1 + s_dir * s_back, u),
    ):
        uu = (sb - sa).normalized()
        w_len = (sb - sa).length
        b.wall_box(sa, uu, nn, -0.2, w_len + 0.2, -0.04, 0.45, z_m_top - 0.35, z_m_top + 0.85, "红砖")
        b.wall_box(sa, uu, nn, -0.25, w_len + 0.25, -0.06, 0.50, z_m_top + 0.85, z_m_top + 0.98, "石灰白")
        on_wall(b, sa, uu, nn, 0.8, w_len - 0.8, 26.2, 30.3, "通透蓝玻璃", 0.07)
        for fl in range(3, 7):
            fz0 = 14.2 + (fl - 3) * 3.0
            on_wall(b, sa, uu, nn, 0.8, w_len - 0.8, fz0, fz0 + 2.1, "玻璃", 0.06)
        n_p = max(4, round(w_len / 4.2))
        for p_i in range(n_p + 1):
            px = w_len * p_i / n_p
            b.wall_box(sa, uu, nn, px - 0.26, px + 0.26, -0.02, 0.40, 13.84, z_m_top, "红砖")

    # Left & Right 3-4 floor side wings (z=0.04..13.84) + rooftop concrete pergolas
    wing_outer_segments = [
        (u0, -s_back, -93.0, -s_back, n_dir),
        (-93.0, -s_back, -93.0, 39.3, -u),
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
    z_w_top = 13.84
    for ua, sa_v, ub, sb_v, nn in wing_outer_segments:
        p1 = c + u * ua + s_dir * sa_v
        p2 = c + u * ub + s_dir * sb_v
        w_len = (p2 - p1).length
        uu = (p2 - p1).normalized()
        b.wall_box(p1, uu, nn, -0.2, w_len + 0.2, -0.02, 0.22, 0.04, 0.90, "水泥台基")
        b.wall_box(p1, uu, nn, -0.28, w_len + 0.28, -0.04, 0.36, z_w_top - 0.3, z_w_top + 0.65, "红砖")
        b.wall_box(p1, uu, nn, -0.34, w_len + 0.34, -0.05, 0.42, z_w_top + 0.65, z_w_top + 0.80, "石灰白")
        for fl in range(3):
            fz0 = 1.2 + fl * 4.05
            on_wall(b, p1, uu, nn, 0.4, w_len - 0.4, fz0, fz0 + 2.85, "玻璃", 0.06)
            b.wall_box(p1, uu, nn, 0.0, w_len, 0.0, 0.22, fz0 + 2.85, fz0 + 4.05, "浅赭砖")
        n_p = max(3, round(w_len / 3.6))
        for p_i in range(n_p + 1):
            px = w_len * p_i / n_p
            b.wall_box(p1, uu, nn, px - 0.26, px + 0.26, -0.02, 0.38, 0.88, z_w_top, "红砖")

    for wing_u0, wing_u1 in ((-91.5, -45.5), (45.5, 90.0)):
        for bar_u0, bar_u1, bar_s0, bar_s1 in (
            (wing_u0, wing_u0 + 20.5 if wing_u0 < 0 else wing_u1, -37.5, 37.5) if wing_u0 < 0 else (wing_u1 - 20.0, wing_u1, -37.5, 37.5),
            (wing_u0, wing_u1, -38.0, -21.5),
            (wing_u0, wing_u0 + 42.0 if wing_u0 < 0 else wing_u1 - 40.0, 24.5, 37.5) if wing_u0 < 0 else (wing_u1 - 40.0, wing_u1, 24.5, 37.5),
        ):
            bu_len = abs(bar_u1 - bar_u0)
            bs_len = abs(bar_s1 - bar_s0)
            b_ctr = c + u * ((bar_u0 + bar_u1) * 0.5) + s_dir * ((bar_s0 + bar_s1) * 0.5)
            ext.block(b_ctr + s_dir * (bs_len * 0.44), u, bu_len, 0.55, 0.48, z_w_top + 2.05, "石灰白")
            ext.block(b_ctr - s_dir * (bs_len * 0.44), u, bu_len, 0.55, 0.48, z_w_top + 2.05, "石灰白")
            ext.block(b_ctr + u * (bu_len * 0.45), u, 0.55, bs_len, 0.48, z_w_top + 2.05, "石灰白")
            ext.block(b_ctr - u * (bu_len * 0.45), u, 0.55, bs_len, 0.48, z_w_top + 2.05, "石灰白")
            if bu_len >= bs_len:
                n_ribs = max(4, int(bu_len / 4.2))
                for r_i in range(n_ribs):
                    rx = (r_i / max(1, n_ribs - 1) - 0.5) * (bu_len - 1.6)
                    ext.block(b_ctr + u * rx, u, 0.36, bs_len * 0.90, 0.38, z_w_top + 2.08, "石灰白")
                    if r_i % 2 == 0:
                        ext.block(b_ctr + u * rx + s_dir * (bs_len * 0.44), u, 0.42, 0.42, 2.08, z_w_top, "石灰白")
                        ext.block(b_ctr + u * rx - s_dir * (bs_len * 0.44), u, 0.42, 0.42, 2.08, z_w_top, "石灰白")
            else:
                n_ribs = max(4, int(bs_len / 4.2))
                for r_i in range(n_ribs):
                    rs = (r_i / max(1, n_ribs - 1) - 0.5) * (bs_len - 1.6)
                    ext.block(b_ctr + s_dir * rs, u, bu_len * 0.90, 0.36, 0.38, z_w_top + 2.08, "石灰白")
                    if r_i % 2 == 0:
                        ext.block(b_ctr + s_dir * rs + u * (bu_len * 0.45), u, 0.42, 0.42, 2.08, z_w_top, "石灰白")
                        ext.block(b_ctr + s_dir * rs - u * (bu_len * 0.45), u, 0.42, 0.42, 2.08, z_w_top, "石灰白")

    # Front Main Entrance Portal, Nameplate, Grand Granite Steps & 3 Flagpoles
    front_portal = c + s_dir * s_front
    ext.block(front_portal + s_dir * 2.1, u, 20.0, 4.2, 0.50, 4.9, "石灰白")
    for p_x in (-8.8, -4.4, 4.4, 8.8):
        ext.block(front_portal + u * p_x + s_dir * 3.7, u, 0.52, 0.52, 4.9, 0.20, "石灰白")
    sign_b.add_sign(front_portal + s_dir * 4.35 + Vector((0, 0, 5.25)), s_dir, 4.8, 1.5, SIGN_MATS["nameplate_library"])

    rear_portal = c + s_dir * s_back
    ext.block(rear_portal + n_dir * 1.8, u, 18.0, 3.6, 0.45, 4.6, "石灰白")
    for p_x in (-7.5, -3.5, 3.5, 7.5):
        ext.block(rear_portal + u * p_x + n_dir * 3.1, u, 0.48, 0.48, 4.6, 0.20, "石灰白")
    sign_b.add_sign(rear_portal + n_dir * 3.75 + Vector((0, 0, 4.95)), n_dir, 4.5, 1.4, SIGN_MATS["nameplate_library"])

    plaza = Batch()
    plaza.orig = c.copy()
    plaza.block(c + s_dir * 14.0, u, 68.0, 37.0, 0.90, 0.03, "水磨石")
    for st_i in range(7):
        st_z = 0.03 + (6 - st_i) * 0.13
        plaza.block(c + s_dir * (33.5 + st_i * 1.4), u, 54.0, 1.5, st_z, 0.03, "石板路")
    plaza.block(c + s_dir * 55.0, u, 62.0, 26.0, 0.14, 0.02, "水磨石")
    for fp_i, fp_h in ((-1, 13.0), (0, 14.8), (1, 13.0)):
        fp_pos = c + s_dir * 56.0 + u * (fp_i * 2.8)
        plaza.circular(fp_pos, 0.55, 0.14, 0.35, "混凝土路缘", 12)
        plaza.circular(fp_pos, 0.08, 0.45, fp_h, "镜面不锈钢", 10)
    for seg_i in range(28):
        t0 = -pi * 0.48 + (pi * 0.96) * (seg_i / 28.0)
        t1 = -pi * 0.48 + (pi * 0.96) * ((seg_i + 1) / 28.0)
        p_a = c + s_dir * (70.0 + 115.0 * cos(t0)) + u * (122.0 * sin(t0))
        p_b = c + s_dir * (70.0 + 115.0 * cos(t1)) + u * (122.0 * sin(t1))
        plaza.strip(p_a, p_b, 5.2, 0.11, "石板路")

    # Front Lotus Pond ("水体 · 图书馆荷花池") + stone curb + Lotus-Leaf Grass Islands + Yellow Paths + Lotus Flowers
    pond_pts = []
    for seg_i in range(32):
        ang = 2 * pi * seg_i / 32.0
        su = 104.0 * sin(ang)
        ss = 127.0 + 48.0 * cos(ang) - 10.0 * cos(2 * ang)
        pond_pts.append(c + s_dir * ss + u * su)
    pond_bm = bmesh.new()
    p_vs = [pond_bm.verts.new(Vector((p.x, p.y, 0.08))) for p in pond_pts]
    pond_bm.faces.new(p_vs)
    pond_bm.normal_update()
    pond_me = bpy.data.meshes.new("水体 · 图书馆荷花池")
    pond_bm.to_mesh(pond_me)
    pond_bm.free()
    pond_me.materials.append(M["荷花池水体"])
    pond_ob = bpy.data.objects.new("水体 · 图书馆荷花池", pond_me)
    grounds_col.objects.link(pond_ob)
    apply_metric_tangent_uv(pond_ob)

    # Crisp granite pond rim around the Lotus Pond
    for seg_i in range(len(pond_pts)):
        pa = pond_pts[seg_i]
        pb = pond_pts[(seg_i + 1) % len(pond_pts)]
        plaza.strip(pa, pb, 0.95, 0.125, "水岸石")

    island_specs = [
        (0.0, 128.0, 34.0, 20.0, 0.10),
        (-62.0, 118.0, 26.0, 17.0, -0.32),
        (64.0, 120.0, 25.0, 17.0, 0.35),
    ]
    for iu, is_pos, rx, ry, rot_a in island_specs:
        ictr = c + s_dir * is_pos + u * iu
        n_ring = 28
        ring_outer = []
        ring_inner = []
        for k in range(n_ring):
            th = 2 * pi * k / n_ring
            wobble = 1.0 + 0.16 * cos(3 * th + rot_a) + 0.09 * sin(5 * th)
            lx = rx * wobble * cos(th)
            ly = ry * wobble * sin(th)
            px_u = lx * cos(rot_a) - ly * sin(rot_a)
            py_s = lx * sin(rot_a) + ly * cos(rot_a)
            ring_outer.append(ictr + u * px_u + s_dir * py_s)
            ring_inner.append(ictr + u * (px_u * 0.94) + s_dir * (py_s * 0.94))
        for k in range(n_ring):
            kn = (k + 1) % n_ring
            plaza.quad(
                (ring_outer[k].x, ring_outer[k].y, 0.13),
                (ring_outer[kn].x, ring_outer[kn].y, 0.13),
                (ring_inner[kn].x, ring_inner[kn].y, 0.15),
                (ring_inner[k].x, ring_inner[k].y, 0.15),
                "标线黄",
            )
        plaza.append([(p.x, p.y, 0.15) for p in ring_inner], [tuple(range(n_ring))], "华南草坪")
        plaza.circular(ictr, 3.8, 0.15, 0.05, "水磨石", 16)
        for ray_i in range(5):
            r_ang = ray_i * 2 * pi / 5 + rot_a
            p_end = ictr + u * (rx * 0.86 * cos(r_ang)) + s_dir * (ry * 0.86 * sin(r_ang))
            plaza.strip(ictr, p_end, 1.35, 0.165, "标线黄")

    pond_rng = random.Random(20125294)
    for cl_i in range(95):
        ang = pond_rng.uniform(0, 2 * pi)
        rad = pond_rng.uniform(0.15, 0.90)
        pu = 92.0 * rad * sin(ang)
        ps = 127.0 + 42.0 * rad * cos(ang)
        if any(((pu - iu) / (rx * 1.05)) ** 2 + ((ps - is_pos) / (ry * 1.05)) ** 2 < 1.0 for iu, is_pos, rx, ry, _ in island_specs):
            continue
        lp = c + s_dir * ps + u * pu
        for pad_i in range(3):
            pp = lp + Vector((pond_rng.uniform(-1.6, 1.6), pond_rng.uniform(-1.6, 1.6), 0.0))
            plaza.circular(pp, pond_rng.uniform(0.55, 0.95), 0.10, 0.025, "荷叶绿", 8)
            if cl_i % 2 == 0 and pad_i == 0:
                plaza.circular(pp, 0.24, 0.14, 0.22, "莲花粉", 6)

    plaza.finish("图书馆 · 实拍参考门前广场与荷花岛", grounds_col)
    b.finish("珠海科技学院图书馆 · 窗框与层间线 20125294", facades)
    ext.finish("珠海科技学院图书馆 · 屋面和入口外构 20125294", entrances)


# ==============================================================================
# 2. East Gate Globe & Main Entrance Plaza (东门实拍底图.jpg)
# ==============================================================================
def upgrade_east_gate(sign_b, grounds_col, entrances_col):
    e = Vector((287.0, -601.0, 0.0))
    dir_east = Vector((326.0 - 287.0, -626.0 - (-601.0), 0.0)).normalized()

    for ob in list(campus.all_objects):
        if ob.name.startswith("东门地球仪 · 银色基座"):
            ob.data.materials[0] = M["镜面不锈钢"]
            for f in ob.data.polygons:
                f.use_smooth = abs(f.normal.z) < 0.5
        elif ob.name.startswith("东门地球仪 · 圆形花池"):
            ob.data.materials[0] = M["水磨石"]
        elif ob.name.startswith("东门地球仪 · 顶板"):
            ob.data.materials[0] = M["镜面不锈钢"]

    for ring_name in ("东门地球仪 · 外环", "东门地球仪 · 斜环"):
        rob = bpy.data.objects.get(ring_name)
        if not rob:
            continue
        rob.data.materials[0] = M["镜面不锈钢"]
        rob.data.materials[1] = SIGN_MATS["globe_ring"]
        bm = bmesh.new()
        bm.from_mesh(rob.data)
        uv_layer = bm.loops.layers.uv.active or bm.loops.layers.uv.new("UVMap")
        center_l = sum((v.co for v in bm.verts), Vector()) / max(1, len(bm.verts))
        rim_normals = [f.normal for f in bm.faces if f.material_index == 0]
        axis_r = rim_normals[0].normalized() if rim_normals else Vector((0, 0, 1))
        ref_v = Vector((1, 0, 0)) if abs(axis_r.x) < 0.9 else Vector((0, 1, 0))
        e1 = axis_r.cross(ref_v).normalized()
        e2 = axis_r.cross(e1).normalized()
        max_w = max((abs((v.co - center_l).dot(axis_r)) for v in bm.verts), default=0.25) or 0.25
        for f in bm.faces:
            if f.material_index == 1:
                angs = [atan2((lp.vert.co - center_l).dot(e2), (lp.vert.co - center_l).dot(e1)) / (2 * pi) for lp in f.loops]
                base_a = angs[0]
                angs_unwrapped = [a + (1.0 if base_a - a > 0.5 else (-1.0 if a - base_a > 0.5 else 0.0)) for a in angs]
                for lp, au in zip(f.loops, angs_unwrapped):
                    vv = ((lp.vert.co - center_l).dot(axis_r) / max_w) * 0.5 + 0.5
                    lp[uv_layer].uv = (au + 0.5, vv)
            else:
                for lp in f.loops:
                    lp[uv_layer].uv = (0.5, 0.5)
        bm.to_mesh(rob.data)
        bm.free()
        rob.data.update()

    plaque_pos = e + dir_east * 3.36 + Vector((0, 0, 1.12))
    sign_b.add_sign(plaque_pos, dir_east, 3.8, 0.98, SIGN_MATS["plaque_east"], depth=0.10)

    txt_curve = bpy.data.curves.new("东门3D校名曲线", type="FONT")
    txt_curve.body = "珠海科技学院"
    txt_curve.font = bpy.data.fonts.load(r"C:\Windows\Fonts\msyhbd.ttc")
    txt_curve.size = 0.54
    txt_curve.extrude = 0.045
    txt_curve.bevel_depth = 0.006
    txt_curve.align_x = "CENTER"
    txt_curve.align_y = "CENTER"
    txt_obj = bpy.data.objects.new("东门3D校名临时", txt_curve)
    entrances_col.objects.link(txt_obj)
    right_eg = Vector((-dir_east.y, dir_east.x, 0.0)).normalized()
    up_z = Vector((0.0, 0.0, 1.0))
    rot_m = Matrix((right_eg, up_z, dir_east)).transposed().to_4x4()
    txt_obj.matrix_world = Matrix.Translation(plaque_pos + dir_east * 0.065 + Vector((0, 0, 0.05))) @ rot_m
    bpy.context.view_layer.update()
    depsgraph = bpy.context.evaluated_depsgraph_get()
    eval_obj = txt_obj.evaluated_get(depsgraph)
    gold_me = bpy.data.meshes.new_from_object(eval_obj)
    gold_me.name = "东门地球仪 · 立体金字校名"
    gold_me.materials.clear()
    gold_me.materials.append(M["立体金字"])
    gold_ob = bpy.data.objects.new("东门地球仪 · 立体金字校名", gold_me)
    gold_ob.matrix_world = txt_obj.matrix_world.copy()
    entrances_col.objects.link(gold_ob)
    apply_metric_tangent_uv(gold_ob)
    bpy.data.objects.remove(txt_obj, do_unlink=True)
    bpy.data.curves.remove(txt_curve)

    eg_b = Batch()
    eg_b.orig = e.copy()
    for r_i in range(9):
        ang = -0.85 + r_i * 0.22 + atan2(dir_east.y, dir_east.x)
        rock_p = e + Vector((cos(ang) * 3.85, sin(ang) * 3.85, 0.0))
        eg_b.block(rock_p, Vector((cos(ang), sin(ang))), 0.65 + (r_i % 2) * 0.25, 0.55, 0.42 + (r_i % 3) * 0.12, 0.26, "水岸石")
    for j in range(28):
        t = 2 * pi * j / 28
        pf = e + Vector((cos(t) * 4.15, sin(t) * 4.15, 0.0))
        eg_b.circular(pf, 0.15, 0.36, 0.11, "粉花" if j % 3 != 0 else "莲花粉", 7)

    u_eg = Vector((-0.8660254, 0.5, 0.0))
    n_eg = Vector((0.5, 0.8660254, 0.0))
    eg_b.block(e - u_eg * 14.0, u_eg, 34.0, 56.0, 0.04, 0.01, "水磨石")

    booth_c = Vector((301.5, -606.5, 0.0))
    eg_b.block(booth_c, u_eg, 3.6, 2.4, 2.85, 0.05, "黑灰立柱")
    eg_b.block(booth_c, u_eg, 3.4, 2.5, 1.55, 1.05, "通透蓝玻璃")
    eg_b.block(booth_c, u_eg, 4.4, 3.1, 0.30, 2.90, "石灰白")

    for can_pos, uv_v0, uv_v1 in (
        (Vector((303.0, -582.5, 0.0)), 0.52, 0.98),
        (Vector((294.0, -630.0, 0.0)), 0.02, 0.48),
    ):
        for sx in (-3.6, 3.6):
            for sy in (-1.8, 1.8):
                eg_b.circular(can_pos + u_eg * sx + n_eg * sy, 0.11, 0.05, 3.25, "冷灰金属", 10)
        eg_b.pyramid_roof(can_pos, u_eg, 8.2, 4.4, 3.25, 1.25, "绿篱青")
        sign_b.add_sign(
            can_pos - u_eg * 4.08 + Vector((0, 0, 3.05)),
            -u_eg,
            4.2,
            0.68,
            SIGN_MATS["gate_channel"],
            uv_rect=(0.02, uv_v0, 0.98, uv_v1),
            double_sided=True,
            depth=0.06,
        )

    for b_pos in (Vector((305.5, -603.2, 0.0)), Vector((298.5, -613.5, 0.0))):
        eg_b.block(b_pos, u_eg, 0.48, 0.48, 1.12, 0.05, "标线黄")
        eg_b.slanted_column(b_pos + Vector((0, 0, 0.95)), b_pos + n_eg * 0.95 + Vector((0, 0, 4.15)), u_eg, 0.10, 0.08, "标线白")

    for f_start, f_end in (
        (Vector((317.0, -593.0, 0.0)), Vector((332.0, -568.0, 0.0))),
        (Vector((302.0, -635.0, 0.0)), Vector((286.0, -660.0, 0.0))),
    ):
        f_len = (f_end - f_start).length
        f_u = (f_end - f_start).normalized()
        f_mid = (f_start + f_end) * 0.5
        eg_b.block(f_mid, f_u, f_len, 0.10, 0.08, 1.18, "铁艺深灰")
        eg_b.block(f_mid, f_u, f_len, 0.08, 0.08, 0.25, "铁艺深灰")
        n_post = max(4, int(f_len / 2.6))
        for p_i in range(n_post + 1):
            pp = f_start + f_u * (f_len * p_i / n_post)
            eg_b.block(pp, f_u, 0.14, 0.14, 1.32, 0.04, "铁艺深灰")

    eg_b.finish("东门广场 · 雨棚门卫护栏与花池", entrances_col)


# ==============================================================================
# 3. Landmark Upgrades (Mingde, Bowen, Zhishan, Shiyan, Guoxue, Gym, Canteens, Dorms)
# ==============================================================================
def add_olympic_rings(b: Batch, pos: Vector, normal: Vector, scale: float = 1.0):
    n = Vector((normal[0], normal[1], 0.0)).normalized()
    right = Vector((-n.y, n.x, 0.0)).normalized()
    up = Vector((0.0, 0.0, 1.0))
    r = 1.05 * scale
    tube = 0.11 * scale
    specs = [
        (-2.35 * r, 0.55 * r, "奥运蓝"),
        (0.0, 0.55 * r, "奥运黑"),
        (2.35 * r, 0.55 * r, "奥运红"),
        (-1.175 * r, -0.55 * r, "奥运黄"),
        (1.175 * r, -0.55 * r, "奥运绿"),
    ]
    for dx, dz, mat_key in specs:
        b.torus_ring(pos + right * dx + up * dz, n, r, tube, mat_key, seg_u=20, seg_v=6)


def add_landmark_details(key: int, body, b: Batch, additions: Batch, sign_b: SignBatch, front_edge):
    a, q, n = front_edge
    u = (q - a).normalized()
    p = (a + q) * 0.5
    roofz = 0.04 + float(body["height_m"])
    center = Vector(body.location[:2])

    if key == 9241371:
        lake_a = Vector((-47.8, -419.7))
        lake_q = Vector((-31.6, -281.0))
        lu = (lake_q - lake_a).normalized()
        ln = Vector((-0.99, 0.12))
        lm = (lake_a + lake_q) * 0.5
        for fl in range(4):
            fz = 0.9 + fl * 3.55
            b.wall_box(lake_a, lu, ln, 10.0, 92.0, 0.15, 1.05, fz + 2.85, fz + 3.45, "红砖")
        for c_i in range(18):
            cx = 10.0 + c_i * (82.0 / 17.0)
            b.wall_box(lake_a, lu, ln, cx - 0.28, cx + 0.28, 0.15, 1.05, 0.04, 14.8, "红砖")
        additions.block(lm - ln * 6.5, lu, 82.0, 7.5, 3.2, roofz, "米白")
        additions.block(lake_q - lu * 8.0 + ln * 0.25, lu, 16.0, 0.65, roofz + 2.2, 0.04, "石灰白")
        sign_b.add_sign(Vector((-40.5, -350.3, 4.9)), ln, 4.2, 1.35, SIGN_MATS["nameplate_mingde"])

    elif key == 633679400:
        la = Vector((20.3, -128.9))
        lq = Vector((64.9, -18.5))
        lu = (lq - la).normalized()
        ln = Vector((-0.93, 0.37)).normalized()
        llen = (lq - la).length
        tw_pos = la + lu * (llen * 0.44) + ln * 1.1
        tw_h = roofz + 6.4
        additions.block(tw_pos, lu, 9.6, 4.2, tw_h, 0.04, "红砖")
        additions.block(tw_pos, lu, 10.0, 4.6, 0.38, tw_h, "混凝土路缘")
        on_wall(additions, tw_pos - lu * 2.1 + ln * 2.12, lu, ln, -1.35, 1.35, 1.2, tw_h - 3.6, "通透蓝玻璃", 0.05)
        for fl in range(1, 6):
            additions.block(tw_pos - lu * 2.1 + ln * 2.18, lu, 2.8, 0.16, 0.14, 1.2 + fl * 3.1, "石灰白")
        sign_b.add_sign(tw_pos.to_3d() + lu.to_3d() * 1.8 + ln.to_3d() * 2.16 + Vector((0, 0, tw_h - 2.1)), ln, 2.6, 2.6, SIGN_MATS["clock_face"], depth=0.10)

        wh_pos = la + lu * 5.2 + ln * 0.85
        wh_h = roofz + 4.8
        additions.block(wh_pos, lu, 11.2, 2.2, wh_h, 0.04, "石灰白")
        additions.block(wh_pos - lu * 2.6 + ln * 0.8, lu, 2.4, 0.9, 2.6, wh_h - 4.2, "黑灰立柱")
        sign_b.add_sign(Vector((41.8, -73.7, 4.8)) + ln.to_3d() * 0.65, ln, 4.2, 1.35, SIGN_MATS["nameplate_bowen"])

    elif key == 1306620026:
        fn = Vector((0.5, 0.87)).normalized()
        sign_b.add_sign(Vector((199.0, -310.9, 5.2)) + fn.to_3d() * 3.4, fn, 4.2, 1.35, SIGN_MATS["nameplate_zhishan"])
        sa = Vector((241.0, -335.3))
        sq = Vector((163.1, -468.5))
        su = (sq - sa).normalized()
        sn = Vector((0.86, -0.51)).normalized()
        slen = (sq - sa).length
        f_cnt = max(12, int(slen / 4.2))
        for f_i in range(f_cnt):
            fx = (f_i + 0.5) * (slen / f_cnt)
            b.wall_box(sa, su, sn, fx - 0.28, fx + 0.28, 0.20, 1.75, 0.04, roofz + 0.9, "石灰白")
        b.wall_box(sa, su, sn, 0.0, slen, 0.16, 1.85, roofz + 0.4, roofz + 0.9, "石灰白")

    elif key == 1306620025:
        for tp, tu in ((Vector((151.6, 98.4)), Vector((0.79, -0.61))), (Vector((240.0, 126.0)), Vector((0.61, 0.79)))):
            additions.block(tp, tu, 7.2, 7.2, roofz + 1.4, 0.04, "通透蓝玻璃")
            for fl in range(5):
                additions.block(tp, tu, 7.6, 7.6, 0.32, 0.8 + fl * 3.6, "石灰白")

    elif key in (20125195, 20125186):
        if key == 20125195:
            sign_b.add_sign(p.to_3d() + n.to_3d() * 2.3 + Vector((0, 0, 4.6)), n, 4.4, 1.4, SIGN_MATS["nameplate_guoxue"])
            bw_a = Vector((-492.0, -395.0, 0.0))
            bw_b = Vector((-528.0, -475.0, 0.0))
            bw_u = (bw_b - bw_a).normalized()
            bw_n = Vector((bw_u.y, -bw_u.x, 0.0)).normalized()
            bw_len = (bw_b - bw_a).length
            bw_mid = (bw_a + bw_b) * 0.5
            additions.block(bw_mid, bw_u, bw_len, 2.8, 0.22, 0.35, "木栈道")
            additions.block(bw_mid + bw_n * 1.25, bw_u, bw_len, 0.14, 0.92, 0.55, "水岸石")
            for post_i in range(18):
                pp = bw_a + bw_u * (bw_len * post_i / 17.0)
                additions.block(pp + bw_n * 1.25, bw_u, 0.22, 0.22, 1.15, 0.50, "水岸石")
                if post_i % 2 == 0:
                    additions.circular(pp - bw_n * 0.9, 0.14, 0.04, 0.50, "黑灰立柱", 6)
            b_rng = random.Random(20125195)
            for bm_i in range(28):
                bp = bw_a + bw_u * (bw_len * bm_i / 27.0) - bw_n * 2.2
                for _ in range(3):
                    sp = bp + Vector((b_rng.uniform(-0.8, 0.8), b_rng.uniform(-0.8, 0.8), 0.0))
                    additions.circular(sp, 0.06, 0.04, b_rng.uniform(4.2, 6.2), "翠竹绿", 5)
                    additions.circular(sp, 0.45, b_rng.uniform(3.6, 5.2), 1.4, "榕树叶", 6)
        for ge_a, ge_q, ge_n in facade_edges(body, min_len=8.0)[:4]:
            gu = (ge_q - ge_a).normalized()
            gl = (ge_q - ge_a).length
            gm = (ge_a + ge_q) * 0.5
            if gl > 12:
                additions.block(gm + ge_n * 0.12, gu, gl * 0.85, 0.22, 0.26, roofz - 0.15, "檐口")

    elif key == 1469345056:
        additions.circular(center, 0.22, 0.40 + 7 * 2.72 + 1.5, 2.2, "立体金字", 10)

    elif key == 170277511:
        fg_a = Vector((-226.7, -960.9))
        fg_q = Vector((-132.9, -1015.2))
        fg_n = Vector((0.5, 0.866)).normalized()
        fg_mid = (fg_a + fg_q) * 0.5
        add_olympic_rings(additions, Vector((fg_mid.x, fg_mid.y, 9.7)) + fg_n.to_3d() * 0.65, fg_n, scale=1.18)

    elif key == 170640776:
        for ca, cq in ((Vector((-450.1, -764.4)), Vector((-445.2, -821.4))), (Vector((-459.0, -684.5)), Vector((-453.5, -740.4)))):
            cu = (cq - ca).normalized()
            cn = Vector((0.996, 0.09)).normalized()
            cl = (cq - ca).length
            cm = (ca + cq) * 0.5
            depth_c = 7.4
            can_h = 5.6
            additions.block(cm + cn * (depth_c * 0.5), cu, cl + 1.5, depth_c, 0.58, can_h, "石灰白")
            n_cols = max(5, int(cl / 7.5))
            for k in range(n_cols):
                cx = (k / (n_cols - 1) - 0.5) * (cl - 2.4)
                p_bot = (cm + cu * cx + cn * (depth_c * 0.72)).to_3d() + Vector((0, 0, 0.14))
                p_top = (cm + cu * cx + cn * (depth_c * 0.86)).to_3d() + Vector((0, 0, can_h))
                additions.slanted_column(p_bot, p_top, cu, 0.56, 0.56, "石灰白")
            additions.block(cm + cn * (depth_c * 0.52), cu, cl + 1.5, depth_c + 0.8, 0.25, 0.04, "水磨石")
        sign_b.add_sign(Vector((-447.6, -792.9, 6.1)) + Vector((0.996, 0.09, 0.0)) * 7.6, Vector((0.996, 0.09, 0.0)), 4.6, 1.45, SIGN_MATS["nameplate_canteen1"])

    elif key == 1306711848:
        wa = Vector((360.9, 480.0))
        wq = Vector((292.5, 518.9))
        wu = (wq - wa).normalized()
        wn = Vector((-0.49, -0.87)).normalized()
        wl = (wq - wa).length
        wm = (wa + wq) * 0.5
        on_wall(b, wa, wu, wn, 2.0, wl - 2.0, 1.2, roofz - 0.8, "通透蓝玻璃", 0.09)
        additions.block(wm + wn * 3.8, wu, wl + 2.0, 7.6, 0.65, roofz - 0.2, "墙板")
        for b_i in range(10):
            bx = (b_i / 9.0 - 0.5) * (wl - 2.0)
            additions.block(wm + wu * bx + wn * 3.8, wu, 0.35, 7.2, 0.45, roofz - 0.6, "暖屋面")
        n_c = 8
        for j in range(n_c):
            cx = (j / (n_c - 1) - 0.5) * (wl - 3.0)
            additions.circular(wm + wu * cx + wn * 6.8, 0.28, 0.14, roofz - 0.6, "墙板", 10)

    dorm_plate_map = {
        665161078: "nameplate_mei1",
        665161077: "nameplate_mei2",
        665161076: "nameplate_mei3",
        665161075: "nameplate_mei4",
        665161074: "nameplate_mei5",
        1015267948: "nameplate_lan1",
        1015267949: "nameplate_lan2",
        1015267950: "nameplate_lan3",
        1015267951: "nameplate_lan4",
        1469350845: "nameplate_lan5",
    }
    if key in dorm_plate_map:
        end_edges = [ed for ed in facade_edges(body, min_len=8.0) if 12.0 <= (ed[1] - ed[0]).length <= 24.0]
        target_pt = Vector((-147.6, 31.0)) if key < 700000000 else Vector((-302.6, -836.8))
        pick = max(end_edges, key=lambda ed: ed[2].dot((target_pt - (ed[0] + ed[1]) * 0.5).normalized())) if end_edges else front_edge
        ea, eq, en = pick
        em = (ea + eq) * 0.5
        sign_b.add_sign(Vector((em.x, em.y, roofz - 2.6)) + en.to_3d() * 0.42, en, 3.6, 1.8, SIGN_MATS[dorm_plate_map[key]])


# ==============================================================================
# Build All 92 OSM Buildings (Lean Modular Facades + 8 Landmarks)
# ==============================================================================
FACADE = {
    20125294: ("红砖主体、竖向壁柱、玻璃中庭与侧翼屋顶花架", ["05", "06"], "library"),
    9241371: ("红砖内凹窗格与两端浅色体块", ["18"], "lecture"),
    633679400: ("砖红色主体、楼梯塔和白色端墙", ["19"], "lecture"),
    1306620026: ("浅石材竖向列柱外廊与红砖框架", ["20"], "lightlecture"),
    1306620025: ("红砖框架和楼板水平带", ["22"], "lecture"),
    20125290: ("红砖与浅石材外墙，保留测图内院", ["23"], "lightlecture"),
    20125195: ("国学院沿水立面，砖体和传统坡檐", ["21"], "chinese"),
    20125186: ("沿水砖红墙及屋顶坡檐", ["09"], "chinese"),
    1469345056: ("七层叠出檐与环廊护栏景观阁", ["09", "21"], "pagoda"),
    170277511: ("金属宽悬挑坡屋檐、暖色立面、红砖转角柱及高窗", ["28"], "sport"),
    170640776: ("大悬挑井字格雨棚与红砖底层立面", ["26"], "canteen"),
    1306711848: ("外挑屋盖和大面玻璃入口", ["27"], "canteen_glass"),
    1306711849: ("黄棕线脚和浅赭砖外墙", ["25"], "art"),
}

bay_lookup = {
    "generic": ("米白", "暖屋面", 4.5),
    "dorm": ("米白", "暖屋面", 4.2),
    "library": ("红砖", "退台屋面", 3.85),
    "lecture": ("红砖", "暖屋面", 4.25),
    "lightlecture": ("石灰白", "暖屋面", 3.95),
    "chinese": ("红砖", "青灰瓦", 4.25),
    "pagoda": ("红砖", "青灰瓦", 3.45),
    "sport": ("墙板", "冷灰金属", 6.1),
    "canteen": ("红砖", "石灰白", 5.2),
    "canteen_glass": ("浅灰", "退台屋面", 4.9),
    "art": ("浅赭砖", "暖屋面", 4.1),
}

build = [obj for obj in scene.objects if obj.get("osm_id")]
course_stats = Counter()
refs = []
rng = random.Random(681930)
for old in list(scene.objects):
    if "窗带 " in old.name:
        bpy.data.objects.remove(old, do_unlink=True)


def facade_edges(body, min_len=0.8):
    edges = []
    for face in body.data.polygons:
        if abs(face.normal.z) > 0.1:
            continue
        points = [body.matrix_world @ body.data.vertices[idx].co for idx in face.vertices]
        highest = max(q.z for q in points)
        ends = [Vector(q[:2]) for q in points if abs(q.z - highest) < 0.004]
        if len(ends) != 2 or (ends[1] - ends[0]).length < min_len:
            continue
        a, b = ends
        normal = Vector(face.normal[:2]).normalized()
        if (b - a).x * normal.y - (b - a).y * normal.x > 0:
            a, b = b, a
        edges.append((a, b, normal))
    return edges


def on_wall(batch, a, u, n, x1, x2, z1, z2, material, disp=0.04):
    b_pt = a + u * x1 + n * disp
    c_pt = a + u * x2 + n * disp
    batch.quad((b_pt.x, b_pt.y, z1), (c_pt.x, c_pt.y, z1), (c_pt.x, c_pt.y, z2), (b_pt.x, b_pt.y, z2), material)


lakes = {
    "library": Vector((-84, -153)),
    "lecture": Vector((-77, -153)),
    "lightlecture": Vector((-83, -133)),
    "chinese": Vector((-414, -187)),
    "canteen": Vector((-318, -749)),
    "canteen_glass": Vector((294, 504)),
    "sport": Vector((-183, -943)),
}

lib_ob = next(obj for obj in build if obj["osm_id"] == 20125294)
reconstruct_library_solid(lib_ob)

for body in build:
    key = int(body["osm_id"])
    name = body.name.split(" · ")[0]
    note, pics, style = FACADE.get(
        key,
        ("未完成逐栋立面核对", [], "dorm" if (name.startswith(("宿舍", "兰园", "梅")) or "dormitory" in str(body.get("osm_name", ""))) else "generic"),
    )
    height = float(body["height_m"])
    body["exterior_reference"] = ",".join(pics) if pics else "图库航拍和同类建筑；逐栋待核"
    body["exterior_source"] = "https://www.zcst.edu.cn/xyfg_4603/list.htm"
    body["exterior_accuracy"] = "照片特征已使用，尺寸及未见立面仍需核对" if pics else "通用外墙样式"

    if style == "library":
        build_library_landmark(body, grounds, sign_batch)
        course_stats["建筑外墙施工"] += 1
        course_stats["外观照片已匹配"] += 1
        refs.append({
            "osm_id": key, "name": name, "height_m": height, "height_basis": body.get("height_basis"),
            "photos": pics, "feature": note, "type": style,
        })
        continue

    wall, roof, spacing = bay_lookup[style]
    slots = body.data.materials
    slots[0] = M[wall]
    slots[1] = M[roof]

    edges = facade_edges(body, min_len=0.8)
    if not edges:
        raise RuntimeError("Missing extruded walls: " + body.name)
    center = Vector(body.location[:2])
    b = Batch()
    b.orig = body.location.copy()
    additions = Batch()
    additions.orig = body.location.copy()
    size = body.dimensions
    facing = (lakes.get(style, center + Vector((0, -1))) - center).normalized()
    long_edges = [ed for ed in edges if (ed[1] - ed[0]).length >= 2.3] or edges
    longest = max(long_edges, key=lambda r: (r[1] - r[0]).length)
    front = max(long_edges, key=lambda r: (r[1] - r[0]).length * (0.45 + max(0, r[2].dot(facing))))
    if style in {"lecture", "chinese"}:
        front = max(long_edges, key=lambda r: (r[1] - r[0]).length * (0.22 + 2.7 * max(0, r[2].dot(facing)) ** 2))

    floor_count = max(1, round(height / (3.16 if style == "dorm" else 3.8)))
    if style == "sport":
        floor_count = 2
    floor_step = (height - 0.95) / floor_count
    roofz = 0.04 + height

    for a, q, n in edges:
        length = (q - a).length
        u = (q - a).normalized()
        mid = (a + q) / 2
        is_front = (a, q, n) == front

        if height > 5.5:
            b.wall_box(a, u, n, -0.18, length + 0.18, -0.02, 0.18, 0.04, 0.90, "水泥台基")
            eave_mat = "石灰白" if style in {"lightlecture", "canteen"} else "米白" if style in {"dorm", "lecture", "generic", "art"} else "冷灰金属" if style == "sport" else "檐口"
            if style not in {"chinese", "pagoda"}:
                b.wall_box(a, u, n, -0.42, length + 0.42, -0.05, 0.48, roofz - 0.28, roofz + 0.05, eave_mat)
                parapet_mat = "红砖" if style in {"lecture"} else "米白" if style in {"dorm", "generic", "art"} else "石灰白" if style == "lightlecture" else wall
                b.wall_box(a, u, n, -0.26, length + 0.26, -0.02, 0.26, roofz + 0.05, roofz + 0.80, parapet_mat)
                b.wall_box(a, u, n, -0.32, length + 0.32, -0.04, 0.32, roofz + 0.80, roofz + 0.92, "混凝土路缘")

        if not (length > 3.1 and height > 6.0) or style == "pagoda":
            continue

        corner_mat = "米白" if style == "dorm" and length <= 25 else "红砖" if style in {"lecture", "chinese", "sport"} else "石灰白" if style == "lightlecture" else wall
        b.wall_box(a, u, n, -0.32, 0.32, -0.02, 0.34, 0.88, roofz, corner_mat)
        b.wall_box(a, u, n, length - 0.32, length + 0.32, -0.02, 0.34, 0.88, roofz, corner_mat)

        if style in {"dorm", "generic"}:
            is_long_dorm = (style == "dorm" and length > 25.0)
            if is_long_dorm:
                n_pil = max(4, round(length / 4.8))
                for p_i in range(1, n_pil):
                    px = length * p_i / n_pil
                    b.wall_box(a, u, n, px - 0.20, px + 0.20, -0.02, 0.46, 0.88, roofz, "红砖")
            elif style == "generic" and length > 10.0:
                n_pil = max(3, round(length / 5.5))
                for p_i in range(1, n_pil):
                    px = length * p_i / n_pil
                    b.wall_box(a, u, n, px - 0.20, px + 0.20, -0.02, 0.26, 0.88, roofz, wall)

            for j in range(floor_count):
                z = 0.89 + j * floor_step
                if z + floor_step * 0.80 > height:
                    break
                if is_long_dorm:
                    b.wall_box(a, u, n, 0.0, length, 0.0, 0.56, z - 0.04, z + 0.14, "米白")
                    b.wall_box(a, u, n, 0.15, length - 0.15, 0.44, 0.56, z + 0.14, z + 0.62, "米白")
                    b.wall_box(a, u, n, 0.2, length - 0.2, 0.47, 0.54, z + 0.90, z + 0.97, "冷灰金属")
                    on_wall(b, a, u, n, 0.35, length - 0.35, z + 0.16, z + floor_step * 0.78, "玻璃", 0.06)
                elif style == "dorm":
                    cols = 2 if length > 14 else 1
                    for c_i in range(cols):
                        mx = length * (0.34 + 0.32 * c_i) if cols == 2 else length * 0.5
                        on_wall(b, a, u, n, mx - 0.62, mx + 0.62, z + 0.52, z + floor_step * 0.72, "玻璃", 0.06)
                        b.wall_box(a, u, n, mx - 0.66, mx + 0.66, 0.0, 0.18, z + 0.40, z + 0.52, "混凝土路缘")
                else:
                    b.wall_box(a, u, n, -0.32, length + 0.32, -0.02, 0.28, z + floor_step * 0.80, z + floor_step * 0.98, "米白")
                    on_wall(b, a, u, n, 0.4, length - 0.4, z + 0.38, z + floor_step * 0.78, "玻璃", 0.06)

            if is_long_dorm and is_front:
                can_pos = mid + n * 1.15
                additions.block(can_pos, u, min(9.5, length * 0.22), 2.3, 0.30, 3.25, "石灰白")
                additions.block(mid + n * 2.1, u, min(9.5, length * 0.22), 1.4, 0.28, 0.05, "水磨石")
            continue

        band_mat = "米白" if style in {"lecture", "lightlecture", "art"} else "墙板" if style == "sport" else "灰屋面"
        pil_mat = "红砖" if style in {"lecture", "chinese"} else "浅赭砖" if style == "art" else "石灰白" if style == "lightlecture" else "墙板" if style == "sport" else wall
        g_mat = "通透蓝玻璃" if (style in {"canteen_glass", "sport"} and is_front) else "玻璃"
        rec_d = 0.42 if style == "lecture" else 0.32
        n_bays = max(2, round(length / spacing))
        for p_i in range(1, n_bays):
            px = length * p_i / n_bays
            b.wall_box(a, u, n, px - 0.22, px + 0.22, -0.02, rec_d, 0.88, roofz, pil_mat)
        for j in range(floor_count):
            z = 0.89 + j * floor_step
            if z + floor_step * 0.80 > height:
                break
            b.wall_box(a, u, n, -0.32, length + 0.32, -0.02, rec_d + 0.06, z + floor_step * 0.82, z + floor_step * 0.98, band_mat)
            on_wall(b, a, u, n, 0.35, length - 0.35, z + 0.42, z + floor_step * 0.78, g_mat, 0.07)

        if style == "lightlecture" and is_front and length > 28:
            fin_count = max(8, int(length / 4.2))
            col_top = min(roofz + 1.2, 0.90 + 3 * floor_step)
            for f_i in range(fin_count):
                fx = (f_i + 0.5) * (length / fin_count)
                b.wall_box(a, u, n, fx - 0.28, fx + 0.28, 0.25, 1.85, 0.04, col_top, "石灰白")
            b.wall_box(a, u, n, 0.0, length, 0.20, 1.95, col_top - 0.45, col_top, "石灰白")

    a, q, n = front
    u = (q - a).normalized()
    L = (q - a).length
    p = (a + q) / 2
    if style in {"lecture", "lightlecture", "art", "canteen_glass", "sport", "chinese"}:
        width = min(L * 0.65, 36)
        depth = 3.2 if style == "canteen_glass" else 2.2
        canopy_h = 3.6
        can_pos = p + n * depth * 0.49
        additions.block(can_pos, u, width, depth, 0.38, canopy_h, "石灰白" if style != "canteen_glass" else "暖屋面")
        cnt = max(3, int(width / 4.0))
        for j in range(cnt):
            s = can_pos + u * ((j / (cnt - 1) - 0.5) * (width - 0.9)) + n * (depth * 0.35)
            additions.block(s, u, 0.36, 0.36, canopy_h, 0.19, "黑灰立柱" if style == "canteen_glass" else "石灰白")
        for i in range(3):
            step = p + n * (depth + 1.15 - i * 0.34)
            additions.block(step, u, width + 0.65, 1.7 - i * 0.16, 0.16 + i * 0.14, 0.09, "水磨石")

    if style == "sport":
        dir_u = (longest[1] - longest[0]).normalized()
        span_w = max(size.x, size.y) * 1.06
        span_d = min(size.x, size.y) * 1.08
        additions.slope(center, dir_u, span_w, span_d, roofz - 0.15, 2.8, 1.1, "冷灰金属", "冷灰金属")
        for edge_a, edge_q, edge_n in long_edges:
            eu = (edge_q - edge_a).normalized()
            el = (edge_q - edge_a).length
            if el > 12:
                additions.block(edge_a + eu * 1.6 + edge_n * 0.25, eu, 3.2, 0.65, height - 0.6, 0.04, "红砖")
                additions.block(edge_q - eu * 1.6 + edge_n * 0.25, eu, 3.2, 0.65, height - 0.6, 0.04, "红砖")

    if style in {"canteen", "canteen_glass"}:
        for x1, x2, normal in long_edges:
            d = (x2 - x1).normalized()
            pos_e = (x1 + x2) / 2 + normal * 0.85
            additions.block(pos_e, d, (x2 - x1).length + 0.8, 2.1, 0.52, roofz, "石灰白" if style != "canteen_glass" else "檐口")

    if style == "pagoda":
        direction = (longest[1] - longest[0]).normalized()
        tiers = 7
        tier_h = 2.75
        base_span = max(size.x, size.y)
        for j in range(tiers):
            sc = 1.15 - 0.065 * j
            w_t = base_span * sc
            z_t = 0.40 + j * tier_h
            core_w = w_t * 0.72
            additions.block(center, direction, core_w, core_w, tier_h - 0.30, z_t, "红砖")
            bal_w = w_t * 0.95
            additions.block(center, direction, bal_w, bal_w, 0.20, z_t, "米白")
            tang = Vector((-direction.y, direction.x))
            for s_side in (-1, 1):
                additions.block(center + tang * (s_side * bal_w * 0.48), direction, bal_w, 0.12, 0.75, z_t + 0.20, "檐口")
                additions.block(center + direction * (s_side * bal_w * 0.48), tang, bal_w, 0.12, 0.75, z_t + 0.20, "檐口")
            additions.slope(center, direction, w_t * 1.12, w_t * 1.12, z_t + tier_h - 0.42, 0.72 if j < tiers - 1 else 1.65, 0.24, "檐口", "青灰瓦")

    if style == "chinese":
        sections = sorted(long_edges, key=lambda ed: (ed[1] - ed[0]).length, reverse=True)
        for j in range(min(10, sum((q - a).length > 11 for a, q, n in long_edges))):
            a_e, q_e, n_e = sections[j]
            direction = (q_e - a_e).normalized()
            length_e = (q_e - a_e).length
            p_e = (a_e + q_e) / 2 - n_e * 1.26
            additions.slope(p_e, direction, length_e * 0.98, 4.75, roofz - 0.07, min(1.68, length_e / 12), 0.37, "檐口", "青灰瓦")

    if style == "generic" and height <= 5.5:
        direction = (longest[1] - longest[0]).normalized()
        pw = max(size.x, size.y) + 1.15
        pd = min(size.x, size.y) + 1.15
        additions.hip_roof(center, direction, pw, pd, roofz - 0.12, 1.35, 0.28, "檐口", "青灰瓦")
        tang = Vector((-direction.y, direction.x))
        for sx in (-0.42, 0.42):
            for sy in (-0.42, 0.42):
                additions.block(center + direction * (sx * size.x) + tang * (sy * size.y), direction, 0.36, 0.36, height, 0.04, "红砖")

    add_landmark_details(key, body, b, additions, sign_batch, front)

    named = b.finish(name + " · 窗框与层间线 " + str(key), facades)
    extra = additions.finish(name + " · 屋面和入口外构 " + str(key), entrances)
    for item in (named, extra):
        if item:
            item["facade_for_osm"] = key
    course_stats["建筑外墙施工"] += 1
    course_stats["外观照片已匹配"] += bool(pics)
    refs.append({
        "osm_id": key, "name": name, "height_m": height, "height_basis": body.get("height_basis"),
        "photos": pics, "feature": note, "type": style,
    })

# 梅园 & 兰园 Dormitory Zone Entry Gateways (门头)
dorm_gates = Batch()
dorm_gates.orig = Vector((0, 0, 0))
mg_pos = Vector((-136.0, 21.0, 0.0))
mg_n = Vector((-147.6 + 136.0, 31.0 - 21.0, 0.0)).normalized()
mg_u = Vector((-mg_n.y, mg_n.x, 0.0)).normalized()
dorm_gates.block(mg_pos - mg_u * 2.8, mg_u, 1.1, 1.1, 4.1, 0.04, "红砖")
dorm_gates.block(mg_pos + mg_u * 2.8, mg_u, 1.1, 1.1, 4.1, 0.04, "红砖")
dorm_gates.block(mg_pos, mg_u, 7.2, 1.3, 0.95, 3.85, "米白")
sign_batch.add_sign(mg_pos + mg_n * 0.68 + Vector((0, 0, 4.3)), mg_n, 3.8, 1.25, SIGN_MATS["nameplate_meiyuan"], double_sided=True)

lg_pos = Vector((-314.0, -844.5, 0.0))
lg_n = Vector((-302.6 + 314.0, -836.8 + 844.5, 0.0)).normalized()
lg_u = Vector((-lg_n.y, lg_n.x, 0.0)).normalized()
dorm_gates.block(lg_pos - lg_u * 2.8, lg_u, 1.1, 1.1, 4.1, 0.04, "石灰白")
dorm_gates.block(lg_pos + lg_u * 2.8, lg_u, 1.1, 1.1, 4.1, 0.04, "石灰白")
dorm_gates.block(lg_pos, lg_u, 7.2, 1.3, 0.95, 3.85, "冷灰金属")
sign_batch.add_sign(lg_pos + lg_n * 0.68 + Vector((0, 0, 4.3)), lg_n, 3.8, 1.25, SIGN_MATS["nameplate_lanyuan"], double_sided=True)
dorm_gates.finish("梅园兰园 · 宿舍区门头", entrances)

for ob in campus.all_objects:
    if ob.type != "MESH" or not ob.data.materials:
        continue
    if ob.name.startswith("公开地图校区边界"):
        ob.data.materials[0] = M["华南草坪"]
    if ob.name.startswith("场景底座"):
        ob.data.materials[0] = M["草坪底"]
    if ob.name.startswith("场地 ·"):
        mat = ob.data.materials[0]
        if mat.name.startswith(("turf", "court")):
            ob.data.materials[0] = M["球场绿"]
        if mat.name.startswith("track"):
            ob.data.materials[0] = M["场道红"]

way_info = json.loads((ROOT.parent / "珠科校园3D初版" / "campus-osm.json").read_text(encoding="utf-8"))["elements"]
geo = {r["id"]: r for r in way_info if r["type"] == "node"}
lon0, lat0 = scene["origin_lon"], scene["origin_lat"]
sx = 111319.49 * cos(radians(lat0))


def pos(node):
    e_n = geo[node]
    return Vector(((e_n["lon"] - lon0) * sx, (e_n["lat"] - lat0) * 110747.0))


roadnames = {"椰风路", "丹桂路", "吉林大路", "翠榕路", "金海东路", "安基东路"}
paints = Batch()
for record in way_info:
    tags = record.get("tags", {})
    if record["type"] != "way" or tags.get("name") not in roadnames or tags.get("highway") not in {"residential", "secondary", "primary", "unclassified"}:
        continue
    line = [pos(n) for n in record["nodes"] if n in geo]
    for a_r, b_pt in zip(line, line[1:]):
        if max(abs(a_r.x), abs(b_pt.x)) > 1100 or min(a_r.y, b_pt.y) < -1520 or max(a_r.y, b_pt.y) > 1020:
            continue
        length = (b_pt - a_r).length
        u_r = (b_pt - a_r).normalized()
        if length < 12:
            continue
        for i in range(4, int(length) - 4, 9):
            s = a_r + u_r * i
            end = s + u_r * 4.5
            paints.strip(s, end, 0.145, 0.219, "标线黄" if tags.get("oneway") != "yes" and tags.get("highway") == "residential" else "标线白")
paints.finish("主路道路标线 · 场景表达", grounds)


# ==============================================================================
# Road 2D Clearance Index (0 shrubs/trees inside asphalt road meshes!)
# ==============================================================================
def build_road_clearance():
    col_02 = next((c for c in campus.children if c.name.startswith("02 ·")), None)
    tris = []
    grid = defaultdict(list)
    CELL = 24.0
    if col_02:
        for ob in col_02.objects:
            if ob.type != "MESH" or not ob.name.startswith("道路 ·"):
                continue
            mw = ob.matrix_world
            me = ob.data
            verts_2d = [(mw @ v.co).xy for v in me.vertices]
            for poly in me.polygons:
                idx = poly.vertices
                for t_i in range(1, len(idx) - 1):
                    p0 = (verts_2d[idx[0]].x, verts_2d[idx[0]].y)
                    p1 = (verts_2d[idx[t_i]].x, verts_2d[idx[t_i]].y)
                    p2 = (verts_2d[idx[t_i + 1]].x, verts_2d[idx[t_i + 1]].y)
                    tid = len(tris)
                    tris.append((p0, p1, p2))
                    x0 = int(min(p0[0], p1[0], p2[0]) // CELL) - 1
                    x1 = int(max(p0[0], p1[0], p2[0]) // CELL) + 1
                    y0 = int(min(p0[1], p1[1], p2[1]) // CELL) - 1
                    y1 = int(max(p0[1], p1[1], p2[1]) // CELL) + 1
                    for gx in range(x0, x1 + 1):
                        for gy in range(y0, y1 + 1):
                            grid[(gx, gy)].append(tid)

    def _pt_seg_dist2(px, py, ax, ay, bx, by):
        dx, dy = bx - ax, by - ay
        l2 = dx * dx + dy * dy
        t = max(0.0, min(1.0, ((px - ax) * dx + (py - ay) * dy) / l2)) if l2 > 1e-9 else 0.0
        qx, qy = ax + t * dx, ay + t * dy
        return (px - qx) ** 2 + (py - qy) ** 2

    def _pt_in_tri(px, py, a, b, c):
        d1 = (px - b[0]) * (a[1] - b[1]) - (a[0] - b[0]) * (py - b[1])
        d2 = (px - c[0]) * (b[1] - c[1]) - (b[0] - c[0]) * (py - c[1])
        d3 = (px - a[0]) * (c[1] - a[1]) - (c[0] - a[0]) * (py - a[1])
        return not (((d1 < 0) or (d2 < 0) or (d3 < 0)) and ((d1 > 0) or (d2 > 0) or (d3 > 0)))

    def is_on_road(x, y, margin=0.95):
        m2 = margin * margin
        gx, gy = int(x // CELL), int(y // CELL)
        for tid in grid.get((gx, gy), ()):
            a, b, c = tris[tid]
            if _pt_in_tri(x, y, a, b, c):
                return True
            if margin > 0:
                if (_pt_seg_dist2(x, y, a[0], a[1], b[0], b[1]) < m2 or
                    _pt_seg_dist2(x, y, b[0], b[1], c[0], c[1]) < m2 or
                    _pt_seg_dist2(x, y, c[0], c[1], a[0], a[1]) < m2):
                    return True
        return False

    return is_on_road


is_on_road = build_road_clearance()


# ==============================================================================
# Realistic Instanced Alpha-Card South-China Vegetation (05 · 植被 & East Gate)
# ==============================================================================
def build_proto_royal_palm():
    me = bpy.data.meshes.new("Proto_RoyalPalm")
    bm = bmesh.new()
    uv_layer = bm.loops.layers.uv.new("UVMap")
    n_seg = 8
    z_levels = [(0.0, 0.22), (0.9, 0.19), (2.5, 0.17), (4.2, 0.15), (4.85, 0.13)]
    rings = []
    for zv, rv in z_levels:
        ring = [bm.verts.new((rv * cos(i * 2 * pi / n_seg), rv * sin(i * 2 * pi / n_seg), zv)) for i in range(n_seg)]
        rings.append((zv, ring))
    for r_i in range(len(rings) - 1):
        z0, r0 = rings[r_i]
        z1, r1 = rings[r_i + 1]
        for i in range(n_seg):
            j = (i + 1) % n_seg
            f = bm.faces.new((r0[i], r0[j], r1[j], r1[i]))
            f.material_index = 0
            f.smooth = True
            for lp, (u_c, v_c) in zip(f.loops, ((i / n_seg, z0 * 0.5), ((i + 1) / n_seg, z0 * 0.5), ((i + 1) / n_seg, z1 * 0.5), (i / n_seg, z1 * 0.5))):
                lp[uv_layer].uv = (u_c, v_c)

    crown_z = 4.80
    for k in range(10):
        ang = k * 2 * pi / 10 + (0.18 if k % 2 else -0.08)
        pitch = 0.35 if k % 2 == 0 else -0.05
        reach = 2.85 if k % 2 == 0 else 2.55
        d_vec = Vector((cos(ang), sin(ang), 0))
        s_vec = Vector((-sin(ang), cos(ang), 0))
        half_w = 0.88
        rows = []
        for s_i in range(4):
            t = s_i / 3.0
            center_p = Vector((0, 0, crown_z)) + d_vec * (reach * t) + Vector((0, 0, (0.95 + pitch) * sin(pi * t * 0.72) - 0.78 * (t ** 1.7)))
            droop_side = Vector((0, 0, -0.14 * sin(pi * t)))
            v_l = bm.verts.new(center_p - s_vec * half_w + droop_side)
            v_r = bm.verts.new(center_p + s_vec * half_w + droop_side)
            rows.append((t, v_l, v_r))
        for s_i in range(3):
            t0, l0, r0 = rows[s_i]
            t1, l1, r1 = rows[s_i + 1]
            f = bm.faces.new((l0, r0, r1, l1))
            f.material_index = 1
            for lp, uv in zip(f.loops, ((0.0, t0), (1.0, t0), (1.0, t1), (0.0, t1))):
                lp[uv_layer].uv = uv

    bm.normal_update()
    bm.to_mesh(me)
    bm.free()
    me.materials.append(FOLIAGE_MATS["palm_bark"])
    me.materials.append(FOLIAGE_MATS["palm_frond"])
    me.update()
    return me


def build_proto_banyan():
    me = bpy.data.meshes.new("Proto_Banyan")
    bm = bmesh.new()
    uv_layer = bm.loops.layers.uv.new("UVMap")
    n_seg = 6
    z_levels = [(0.0, 0.34), (1.2, 0.22), (2.4, 0.18)]
    rings = [[bm.verts.new((rv * cos(i * 2 * pi / n_seg), rv * sin(i * 2 * pi / n_seg), zv)) for i in range(n_seg)] for zv, rv in z_levels]
    for r_i in range(len(rings) - 1):
        z0, _ = z_levels[r_i]
        z1, _ = z_levels[r_i + 1]
        for i in range(n_seg):
            j = (i + 1) % n_seg
            f = bm.faces.new((rings[r_i][i], rings[r_i][j], rings[r_i + 1][j], rings[r_i + 1][i]))
            f.material_index = 0
            f.smooth = True
            for lp, uv in zip(f.loops, ((i / n_seg, z0), ((i + 1) / n_seg, z0), ((i + 1) / n_seg, z1), (i / n_seg, z1))):
                lp[uv_layer].uv = uv

    for b_i in range(3):
        ba = b_i * 2 * pi / 3 + 0.3
        b_dir = Vector((cos(ba), sin(ba), 0))
        b_side = Vector((-sin(ba), cos(ba), 0))
        p0 = Vector((0, 0, 2.0))
        p1 = b_dir * 1.1 + Vector((0, 0, 3.4))
        w0, w1 = 0.13, 0.08
        for s_off in (-1, 1):
            v0 = bm.verts.new(p0 + b_side * (s_off * w0))
            v1 = bm.verts.new(p0 + Vector((0, 0, 0.18)))
            v2 = bm.verts.new(p1 + Vector((0, 0, 0.12)))
            v3 = bm.verts.new(p1 + b_side * (s_off * w1))
            f = bm.faces.new((v0, v1, v2, v3) if s_off > 0 else (v1, v0, v3, v2))
            f.material_index = 0
            for lp, uv in zip(f.loops, ((0, 0), (1, 0), (1, 1), (0, 1))):
                lp[uv_layer].uv = uv

    prng = random.Random(303)
    card_specs = []
    for i in range(8):
        ang = i * 2 * pi / 8
        card_specs.append((Vector((cos(ang) * 1.25, sin(ang) * 1.25, 3.45 + (i % 2) * 0.25)), ang, 0.42, 2.25))
    for i in range(6):
        ang = i * 2 * pi / 6 + 0.4
        card_specs.append((Vector((cos(ang) * 0.65, sin(ang) * 0.65, 4.35)), ang, 0.85, 2.15))
    card_specs.append((Vector((0, 0, 3.85)), 0.0, 0.15, 2.65))
    card_specs.append((Vector((0, 0, 3.85)), pi / 2, 0.15, 2.65))

    for center_p, yaw, tilt, sz in card_specs:
        rot = Matrix.Rotation(yaw, 3, "Z") @ Matrix.Rotation(tilt, 3, "X")
        hw = sz * 0.5 * prng.uniform(0.92, 1.08)
        corners = [
            center_p + rot @ Vector((-hw, 0, -hw)),
            center_p + rot @ Vector((hw, 0, -hw)),
            center_p + rot @ Vector((hw, 0, hw)),
            center_p + rot @ Vector((-hw, 0, hw)),
        ]
        vs = [bm.verts.new(c) for c in corners]
        f = bm.faces.new(vs)
        f.material_index = 1
        for lp, uv in zip(f.loops, ((0, 0), (1, 0), (1, 1), (0, 1))):
            lp[uv_layer].uv = uv

    bm.normal_update()
    bm.to_mesh(me)
    bm.free()
    me.materials.append(FOLIAGE_MATS["banyan_bark"])
    me.materials.append(FOLIAGE_MATS["banyan_leaf"])
    me.update()
    return me


def build_proto_shrub():
    me = bpy.data.meshes.new("Proto_Shrub")
    bm = bmesh.new()
    uv_layer = bm.loops.layers.uv.new("UVMap")
    for i in range(6):
        ang = i * pi / 3
        rot = Matrix.Rotation(ang, 3, "Z") @ Matrix.Rotation(0.32 if i % 2 else -0.25, 3, "X")
        hw = 0.56
        c = Vector((0, 0, 0.48))
        vs = [bm.verts.new(c + rot @ Vector((x, 0, z))) for x, z in ((-hw, -hw), (hw, -hw), (hw, hw), (-hw, hw))]
        f = bm.faces.new(vs)
        f.material_index = 0
        for lp, uv in zip(f.loops, ((0, 0), (1, 0), (1, 1), (0, 1))):
            lp[uv_layer].uv = uv
    vs = [bm.verts.new(Vector((x, y, 0.58))) for x, y in ((-0.52, -0.52), (0.52, -0.52), (0.52, 0.52), (-0.52, 0.52))]
    f = bm.faces.new(vs)
    f.material_index = 0
    for lp, uv in zip(f.loops, ((0, 0), (1, 0), (1, 1), (0, 1))):
        lp[uv_layer].uv = uv

    bm.normal_update()
    bm.to_mesh(me)
    bm.free()
    me.materials.append(FOLIAGE_MATS["shrub_leaf"])
    me.update()
    return me


proto_palm = build_proto_royal_palm()
proto_banyan = build_proto_banyan()
proto_shrub = build_proto_shrub()

veg_col = next(c for c in campus.children if c.name.startswith("05 ·"))


def make_instance_group(name):
    emp = bpy.data.objects.new(name, None)
    emp.empty_display_type = "PLAIN_AXES"
    emp.empty_display_size = 1.0
    veg_col.objects.link(emp)
    return emp


grp_palm = make_instance_group("植被实例 · 大王椰")
grp_banyan = make_instance_group("植被实例 · 榕树")
grp_shrub = make_instance_group("植被实例 · 球形灌木")

skipped_road_veg = 0


def spawn_tree(name, proto, parent_empty, loc, scale_xyz, yaw, check_road=True):
    global skipped_road_veg
    if check_road and is_on_road(loc[0], loc[1], margin=0.95):
        nudged = None
        for r_nudge in (2.2, 3.8):
            for ang_i in range(8):
                ang = ang_i * pi / 4
                nx, ny = loc[0] + cos(ang) * r_nudge, loc[1] + sin(ang) * r_nudge
                if not is_on_road(nx, ny, margin=1.1):
                    nudged = (nx, ny, loc[2])
                    break
            if nudged:
                break
        if nudged is None:
            skipped_road_veg += 1
            return None
        loc = nudged
    ob = bpy.data.objects.new(name, proto)
    ob.location = loc
    ob.scale = scale_xyz
    ob.rotation_euler = (0.0, 0.0, yaw)
    ob.parent = parent_empty
    veg_col.objects.link(ob)
    return ob


old_veg = list(veg_col.objects)
trunks_05 = {}
for ob in old_veg:
    if ob.name.endswith("_干"):
        trunks_05[ob.name[:-2]] = ob

e_gate = Vector((287, -601))
veg_rng = random.Random(202611)
idx_tree = 0
for prefix, tr_ob in sorted(trunks_05.items()):
    pos_xy = (tr_ob.location.x, tr_ob.location.y, 0.0)
    sc_base = max(0.75, float(tr_ob.scale.x))
    dist_eg = hypot(tr_ob.location.x - e_gate.x, tr_ob.location.y - e_gate.y)
    if dist_eg < 240 and idx_tree % 3 == 0:
        h_scale = sc_base * veg_rng.uniform(0.95, 1.25)
        w_scale = sc_base * veg_rng.uniform(0.88, 1.08)
        spawn_tree(f"{prefix}_大王椰", proto_palm, grp_palm, pos_xy, (w_scale, w_scale, h_scale), veg_rng.uniform(0, 2 * pi))
    elif sc_base < 0.92 and idx_tree % 4 == 0:
        s_sc = sc_base * veg_rng.uniform(1.3, 1.7)
        spawn_tree(f"{prefix}_灌木", proto_shrub, grp_shrub, pos_xy, (s_sc, s_sc, s_sc * 0.9), veg_rng.uniform(0, 2 * pi))
    else:
        w_sc = sc_base * veg_rng.uniform(0.92, 1.18)
        h_sc = sc_base * veg_rng.uniform(0.95, 1.16)
        spawn_tree(f"{prefix}_榕树", proto_banyan, grp_banyan, pos_xy, (w_sc, w_sc, h_sc), veg_rng.uniform(0, 2 * pi))
    idx_tree += 1

for ob in old_veg:
    if ob.type == "MESH":
        bpy.data.objects.remove(ob, do_unlink=True)

col_06 = next((c for c in campus.children if c.name.startswith("06 ·")), None)
if col_06:
    legacy_palms = [o for o in list(col_06.objects) if "棕榈" in o.name]
    palm_locs = [(o.location.x, o.location.y, 0.08) for o in legacy_palms if "树干" in o.name]
    for o in legacy_palms:
        bpy.data.objects.remove(o, do_unlink=True)
    for p_i, ploc in enumerate(palm_locs):
        spawn_tree(f"东门广场 · 大王椰_{p_i:02d}", proto_palm, grp_palm, ploc, (0.95, 0.95, 1.05 + 0.08 * (p_i % 3)), veg_rng.uniform(0, 2 * pi))

upgrade_east_gate(sign_batch, grounds, entrances)

e = Vector((287, -601))
east_detail = Batch()
east_detail.orig = Vector((e.x, e.y, 0))
for j in range(18):
    t = 2 * pi * j / 18
    p_f = e + Vector((cos(t) * 4.07, sin(t) * 4.07))
    spawn_tree(f"东门花坛_灌木_{j:02d}", proto_shrub, grp_shrub, (p_f.x, p_f.y, 0.14), (0.65, 0.65, 0.55), rng.uniform(0, 2 * pi), check_road=False)
for idx_s, (u0, v0) in enumerate(((-18, 25), (-32, 34), (-47, 43), (-18, -26), (-33, -14))):
    a_s = e + Vector((u0, v0))
    spawn_tree(f"东门绿篱_大灌木_{idx_s:02d}", proto_shrub, grp_shrub, (a_s.x, a_s.y, 0.05), (1.45, 1.45, 1.25), rng.uniform(0, 2 * pi))
    spawn_tree(f"东门绿篱_旁灌木_{idx_s:02d}", proto_shrub, grp_shrub, (a_s.x + 1.45, a_s.y + 0.39, 0.05), (1.15, 1.15, 1.0), rng.uniform(0, 2 * pi))
    for k in range(4):
        p_fl = a_s + Vector((rng.uniform(-0.5, 0.5), rng.uniform(-0.4, 0.4)))
        east_detail.circular(p_fl, 0.16, 0.71, 0.10, "粉花" if k % 2 else "香槟黄", 7)
east_detail.finish("东门地球仪 · 花坛与绿篱", entrances)

for i in range(1, 17):
    for side in (-1, 1):
        centerline = e + Vector((-0.866, 0.5)) * (18 + i * 11)
        p_p = centerline + Vector((0.5, 0.866)) * (side * 15.2)
        h_sc = (5.7 + rng.uniform(-0.55, 0.65)) / 5.0
        spawn_tree(f"东门大道_大王椰_{i:02d}_{side}", proto_palm, grp_palm, (p_p.x, p_p.y, 0.08), (1.0, 1.0, h_sc), rng.uniform(0, 2 * pi))
        if i % 3 == 0:
            small = centerline + Vector((0.5, 0.866)) * (side * 13.0)
            spawn_tree(f"东门大道_低篱_{i:02d}_{side}", proto_shrub, grp_shrub, (small.x, small.y, 0.05), (0.85, 0.85, 0.72), rng.uniform(0, 2 * pi))

print(f"[Veg] Road clearance skipped/relocated unplaceable plants: {skipped_road_veg}")


# ==============================================================================
# 6 Campus Wayfinding Signboards & Collection 10 (迎新报到场景 near welcome=(242,-595))
# ==============================================================================
wf_b = Batch()
wf_b.orig = Vector((0, 0, 0))
wayfinding_spots = [
    (Vector((265.0, -578.0, 0.0)), Vector((0.866, -0.5, 0.0))),
    (Vector((210.0, -250.0, 0.0)), Vector((0.866, -0.5, 0.0))),
    (Vector((185.0, -72.0, 0.0)), Vector((-0.866, 0.5, 0.0))),
    (Vector((70.0, -325.0, 0.0)), Vector((-0.5, 0.866, 0.0))),
    (Vector((-335.0, -210.0, 0.0)), Vector((0.866, 0.5, 0.0))),
    (Vector((-312.0, -820.0, 0.0)), Vector((0.5, 0.866, 0.0))),
]
for wf_pos, wf_n in wayfinding_spots:
    if is_on_road(wf_pos.x, wf_pos.y, margin=0.6):
        wf_pos = wf_pos + wf_n * 3.0
    wf_u = Vector((-wf_n.y, wf_n.x, 0.0)).normalized()
    wf_b.circular(wf_pos - wf_u * 0.65, 0.06, 0.02, 2.35, "冷灰金属", 8)
    wf_b.circular(wf_pos + wf_u * 0.65, 0.06, 0.02, 2.35, "冷灰金属", 8)
    sign_batch.add_sign(wf_pos + Vector((0, 0, 1.88)), wf_n, 1.6, 1.08, SIGN_MATS["wayfinding"], double_sided=True, depth=0.06)
wf_b.finish("校园路口 · 方向指示路牌支架", grounds)

wel_b = Batch()
wel_center = Vector((242.0, -595.0, 0.0))
wel_b.orig = wel_center.copy()
u_w = Vector((-0.8660254, 0.5, 0.0))
n_w = Vector((0.5, 0.8660254, 0.0))

plaza_w_c = wel_center - n_w * 4.5
wel_b.block(plaza_w_c, u_w, 34.0, 11.5, 0.04, 0.01, "水磨石")

for t_i in range(4):
    tu = -10.5 + t_i * 7.0
    t_pos = plaza_w_c + u_w * tu - n_w * 1.4
    for sx in (-1.95, 1.95):
        for sy in (-1.95, 1.95):
            wel_b.circular(t_pos + u_w * sx + n_w * sy, 0.055, 0.04, 2.55, "冷灰金属", 8)
    wel_b.block(t_pos, u_w, 4.1, 4.1, 0.34, 2.50, "迎新棚白")
    wel_b.pyramid_roof(t_pos, u_w, 4.2, 4.2, 2.84, 1.15, "迎新棚蓝" if t_i % 2 == 0 else "迎新棚白")
    wel_b.block(t_pos + n_w * 0.45, u_w, 2.4, 0.82, 0.76, 0.04, "迎新棚蓝")
    wel_b.block(t_pos + n_w * 0.45, u_w, 2.45, 0.86, 0.06, 0.78, "石灰白")
    for ch_x in (-0.65, 0.65):
        wel_b.block(t_pos + u_w * ch_x - n_w * 0.45, u_w, 0.46, 0.46, 0.46, 0.04, "黑灰立柱")
        wel_b.block(t_pos + u_w * ch_x - n_w * 0.64, u_w, 0.46, 0.08, 0.45, 0.50, "迎新棚蓝")

arch_pos = Vector((252.0, -596.5, 0.0))
wel_b.circular(arch_pos - n_w * 2.8, 0.14, 0.04, 4.0, "迎新棚蓝", 10)
wel_b.circular(arch_pos + n_w * 2.8, 0.14, 0.04, 4.0, "迎新棚蓝", 10)
wel_b.block(arch_pos, n_w, 6.2, 0.42, 0.36, 3.85, "立体金字")
sign_batch.add_sign(arch_pos + Vector((0, 0, 3.42)), -u_w, 5.8, 0.96, SIGN_MATS["welcome_banner"], double_sided=True, depth=0.08)

for bu, bn_off, b_rot in ((-14.2, 2.6, 0.25), (0.0, 2.8, 0.0), (14.2, 2.6, -0.25)):
    bd_pos = plaza_w_c + u_w * bu + n_w * bn_off
    bd_n = (Matrix.Rotation(b_rot, 3, "Z") @ n_w).normalized()
    bd_u = Vector((-bd_n.y, bd_n.x, 0.0)).normalized()
    wel_b.block(bd_pos, bd_u, 1.6, 0.52, 0.10, 0.04, "冷灰金属")
    wel_b.block(bd_pos - bd_u * 0.68, bd_u, 0.07, 0.07, 2.15, 0.10, "冷灰金属")
    wel_b.block(bd_pos + bd_u * 0.68, bd_u, 0.07, 0.07, 2.15, 0.10, "冷灰金属")
    sign_batch.add_sign(bd_pos + Vector((0, 0, 1.25)), bd_n, 1.38, 1.84, SIGN_MATS["welcome_board"], double_sided=True, depth=0.05)

wel_b.finish("迎新报到 · 蓝白棚桌椅拱门与展板", welcome_col)
sign_batch.finish("校园标识与迎新展板 · 精建贴图", entrances)


# ==============================================================================
# Distant Mountain Terrain: 3x 3x3 Gaussian Smoothing + Smooth Vertex Color Gradient
# ==============================================================================
elevation_path = ROOT / "校区周边地形采样.json"
if elevation_path.is_file():
    terrain = json.loads(elevation_path.read_text(encoding="utf-8"))
    raw_table = [list(map(float, row)) for row in terrain["rows"]]
    count = len(raw_table)
    half = terrain["half_m"]

    smoothed = [row[:] for row in raw_table]
    for _pass in range(3):
        nxt = [row[:] for row in smoothed]
        for j in range(1, count - 1):
            for i in range(1, count - 1):
                nxt[j][i] = (
                    smoothed[j - 1][i - 1] + 2.0 * smoothed[j - 1][i] + smoothed[j - 1][i + 1]
                    + 2.0 * smoothed[j][i - 1] + 4.0 * smoothed[j][i] + 2.0 * smoothed[j][i + 1]
                    + smoothed[j + 1][i - 1] + 2.0 * smoothed[j + 1][i] + smoothed[j + 1][i + 1]
                ) / 16.0
        smoothed = nxt

    ground_base = next(b_obj for b_obj in campus.all_objects if b_obj.name.startswith("场景底座"))
    local = ground_base.matrix_world.inverted()
    width = max(abs(v[0]) for v in ground_base.bound_box)
    depth = max(abs(v[1]) for v in ground_base.bound_box)

    points = []
    vert_tints = []
    water_flags = []
    c_low = Vector((0.72, 0.88, 0.54))
    c_mid = Vector((0.60, 0.80, 0.46))
    c_high = Vector((0.46, 0.66, 0.35))

    for j, row in enumerate(smoothed):
        y = -half + j * half * 2 / (count - 1)
        for i, raw in enumerate(row):
            x = -half + i * half * 2 / (count - 1)
            u_pt = local @ Vector((x, y, 0))
            outside = max(abs(u_pt.x) - width, abs(u_pt.y) - depth)
            mix_f = min(1.0, max(0.0, outside / 300.0))
            mix_f = mix_f * mix_f * (3.0 - 2.0 * mix_f)
            z = -0.20 * (1.0 - mix_f) + max(-5.1, raw - 4.8) * mix_f
            points.append((x, y, z))
            h_eff = raw * mix_f
            if h_eff <= 22.0:
                t_col = c_low.lerp(c_mid, max(0.0, min(1.0, h_eff / 22.0)))
            else:
                t_col = c_mid.lerp(c_high, max(0.0, min(1.0, (h_eff - 22.0) / 48.0)))
            vert_tints.append((t_col.x, t_col.y, t_col.z, 1.0))
            water_flags.append(raw < -1.8 and mix_f > 0.92)

    verts = []
    face_mats = []
    for j in range(count - 1):
        for i in range(count - 1):
            a_i = j * count + i
            face = (a_i, a_i + 1, a_i + count + 1, a_i + count)
            verts.append(face)
            face_mats.append(1 if all(water_flags[ch] for ch in face) else 0)

    model = bpy.data.meshes.new("珠科周边山体 · 公开高程")
    model.from_pydata(points, [], verts)
    model.materials.append(M["平滑地形"])
    model.materials.append(M["滨海水面"])
    for f, mi in zip(model.polygons, face_mats):
        f.material_index = mi
        f.use_smooth = True

    color_attr = model.color_attributes.new(name="TerrainTint", type="BYTE_COLOR", domain="CORNER")
    for poly in model.polygons:
        for li in poly.loop_indices:
            vi = model.loops[li].vertex_index
            color_attr.data[li].color = vert_tints[vi]
    model.update()

    topo = bpy.data.objects.new("珠科周边公开高程 · 校区内平地过渡", model)
    grounds.objects.link(topo)
    topo["source"] = terrain["source"]
    topo["resolution_m"] = round(2 * half / (count - 1), 1)
    apply_metric_tangent_uv(topo)
    scene["context_terrain"] = "公开高程3轮高斯平滑+连续顶点色调梯度；校园地面维持平地"


# Apply metric tangent/ribbon UVs across all existing base meshes (01, 02, 03, 04, 06), preserving custom globe/ring UVs
for col_prefix in ("01 ·", "02 ·", "03 ·", "04 ·", "06 ·"):
    col = next((c for c in campus.children if c.name.startswith(col_prefix)), None)
    if not col:
        continue
    for ob in col.objects:
        if ob.type != "MESH":
            continue
        if ob.name in {"东门地球仪 · 蓝色球体", "东门地球仪 · 外环", "东门地球仪 · 斜环"} and ob.data.uv_layers:
            continue
        if col_prefix == "02 ·" and ob.name.startswith(("道路 ·", "步道 ·", "路肩 ·")):
            tile_m = 6.0 if ob.name.startswith("道路 ·") else 2.4
            apply_ribbon_uv(ob, tile_m=tile_m)
        else:
            apply_metric_tangent_uv(ob)


# ==============================================================================
# Cameras & Save Master Blend
# ==============================================================================
def camera(name, target, offset, focal, ortho=None):
    obj = bpy.data.objects.get(name)
    if obj is None:
        d = bpy.data.cameras.new(name)
        obj = bpy.data.objects.new(name, d)
        scene.collection.objects.link(obj)
    obj.location = Vector(target) + Vector(offset)
    obj.rotation_euler = (Vector(target) - obj.location).to_track_quat("-Z", "Y").to_euler()
    obj.data.clip_start = 0.5
    obj.data.clip_end = 15000
    obj.data.type = "ORTHO" if ortho else "PERSP"
    if ortho:
        obj.data.ortho_scale = ortho
    else:
        obj.data.lens = focal
    return obj


library = next(obj for obj in build if obj["osm_id"] == 20125294)
lx, ly = library.location[:2]
camera("图书馆与临湖教学楼", (lx + 38, ly - 22, 10), (185, -108, 65), 35)
camera("东门游玩视角", (e.x - 10, e.y - 2, 2.5), (36, -24, 9.5), 35)
camera("宿舍区近景", (-202, -108, 8.5), (105, -98, 10.5), 30)

camera("P2_01_东门入口与地球仪", (276, -602, 3.0), (48, -22, 11.0), 26)
camera("P2_02_图书馆与荷花广场全景", (lx + 58, ly - 32, 8.0), (196, -112, 62), 34)
camera("P2_03_明德博文临湖教学楼", (18, -210, 8.5), (-220, 35, 38), 28)
camera("P2_04_国学院与景观阁", (-425, -245, 10.0), (-155, 135, 48), 24)
camera("P2_05_宿舍区与饭堂", (-415, -830, 8.0), (155, 65, 42), 32)
camera("P2_06_五环体育馆", (-180, -988, 9.0), (46, 82, 11.5), 34)

scene.camera = bpy.data.objects["全校鸟瞰"]
scene.camera.data.clip_start = 5.0
scene.camera.data.clip_end = 15000
scene.render.resolution_x = 1760
scene.render.resolution_y = 1040
scene.render.resolution_percentage = 100
scene.render.filepath = "//全校外景精建鸟瞰.png"
scene.view_settings.view_transform = "AgX"
sun = next(obj for obj in scene.objects if obj.type == "LIGHT" and obj.data.type == "SUN")
sun.data.energy = 3.2
sun.data.angle = radians(8)
scene["exterior_scope"] = "全校 OSM 楼栋外墙、Phase 2 写实精建地标、标识牌、迎新场景。"
scene["exterior_accuracy"] = "校内游玩地面仍为平地，周边采用公开高程3轮平滑。楼高和未见立面包含估算。"
scene["exterior_counts"] = json.dumps(course_stats, ensure_ascii=False)
scene["exterior_reference"] = "https://www.zcst.edu.cn/xyfg_4603/list.htm | https://www.zcst.edu.cn/zkyx/list.htm"
bpy.context.view_layer.update()
for obj in bpy.context.selected_objects:
    obj.select_set(False)
for screen in bpy.data.screens:
    for area in screen.areas:
        if area.type == "VIEW_3D":
            view = area.spaces.active
            view.clip_end = 15000
            view.region_3d.view_rotation = scene.camera.rotation_euler.to_quaternion()
            target = scene.camera.location + scene.camera.rotation_euler.to_matrix() @ Vector((0, 0, -3640))
            view.region_3d.view_location = target
            view.region_3d.view_distance = 3650
            view.shading.color_type = "MATERIAL"
            view.overlay.show_floor = False
(ROOT / "逐栋外景核对.json").write_text(json.dumps(refs, ensure_ascii=False, indent=2), encoding="utf-8")
prefs = bpy.context.preferences.filepaths
save_version = prefs.save_version
try:
    prefs.save_version = 0
    bpy.ops.wm.save_as_mainfile(filepath=str(OUT), compress=True)
finally:
    prefs.save_version = save_version
print("Campus exterior Phase 2", dict(course_stats), len(scene.objects))
