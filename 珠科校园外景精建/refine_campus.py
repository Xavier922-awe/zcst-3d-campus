from pathlib import Path
from collections import Counter, defaultdict
from math import cos, sin, hypot, pi, radians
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
    if col.name.startswith(("07 ·", "08 ·", "09 ·")):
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

# PBR texture recipe: (diff_rel, nor_rel, rough_rel, tint_rgb, rough_val, metal_val, norm_strength)
# Note: tint_rgb multiplies the loaded sRGB texture (already normalized around realistic albedo).
PBR_RECIPES = {
    "红砖": ("brick/red_brick_diff.jpg", "brick/red_brick_nor_gl.jpg", "brick/red_brick_rough.jpg", (1.0, 0.86, 0.78), 0.82, 0.0, 0.85),
    "深砖": ("brick/red_brick_diff.jpg", "brick/red_brick_nor_gl.jpg", "brick/red_brick_rough.jpg", (0.64, 0.50, 0.44), 0.85, 0.0, 0.85),
    "浅赭砖": ("brick/red_brick_diff.jpg", "brick/red_brick_nor_gl.jpg", "brick/red_brick_rough.jpg", (1.0, 0.96, 0.84), 0.80, 0.0, 0.80),
    "米白": ("plaster/white_plaster_bright_diff.jpg", "plaster/white_plaster_02_nor_gl.jpg", "plaster/white_plaster_02_rough.jpg", (0.95, 0.89, 0.76), 0.82, 0.0, 0.35),
    "石灰白": ("plaster/white_plaster_bright_diff.jpg", "plaster/white_plaster_02_nor_gl.jpg", "plaster/white_plaster_02_rough.jpg", (0.91, 0.91, 0.86), 0.80, 0.0, 0.35),
    "浅灰": ("plaster/painted_plaster_bright_diff.jpg", "plaster/painted_plaster_wall_nor_gl.jpg", "plaster/painted_plaster_wall_rough.jpg", (0.76, 0.78, 0.76), 0.78, 0.0, 0.35),
    "墙板": ("plaster/painted_plaster_bright_diff.jpg", "plaster/painted_plaster_wall_nor_gl.jpg", "plaster/painted_plaster_wall_rough.jpg", (0.94, 0.72, 0.52), 0.75, 0.0, 0.40),
    "水泥台基": ("stone/concrete_floor_worn_001_diff.jpg", "stone/concrete_floor_worn_001_nor_gl.jpg", "stone/concrete_floor_worn_001_rough.jpg", (0.86, 0.86, 0.82), 0.84, 0.0, 0.65),
    "石板路": ("paving/Terrazzo013_diff.jpg", "paving/Terrazzo013_nor_gl.jpg", "paving/Terrazzo013_rough.jpg", (0.84, 0.81, 0.76), 0.78, 0.0, 0.65),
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
    "玻璃": ("glass/Facade005_diff.jpg", "glass/Facade005_nor_gl.jpg", "glass/Facade005_rough.jpg", (0.52, 0.78, 0.96), 0.14, 0.16, 0.35),
    "通透蓝玻璃": ("glass/Facade005_diff.jpg", "glass/Facade005_nor_gl.jpg", "glass/Facade005_rough.jpg", (0.42, 0.86, 1.0), 0.10, 0.20, 0.35),
    "标线白": ("plaster/painted_plaster_bright_diff.jpg", "plaster/painted_plaster_wall_nor_gl.jpg", "plaster/painted_plaster_wall_rough.jpg", (0.96, 0.94, 0.86), 0.78, 0.0, 0.25),
    "标线黄": ("plaster/painted_plaster_bright_diff.jpg", "plaster/painted_plaster_wall_nor_gl.jpg", "plaster/painted_plaster_wall_rough.jpg", (0.96, 0.72, 0.20), 0.78, 0.0, 0.25),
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
    "莲花粉": ("plaster/painted_plaster_bright_diff.jpg", None, None, (0.88, 0.28, 0.58), 0.72, 0.0, 0.0),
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
    # Reuse image by exact filename if already loaded with same colorspace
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
            # Scale glass roughness down via Math MULTIPLY (exported cleanly to glTF roughnessFactor)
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


M = {}
for key, color in palette.items():
    bname = MAT_NAMES.get(key, "外景 · " + key)
    # Remove old legacy named material if migrating name
    m = bpy.data.materials.get(bname)
    if m is None:
        m = bpy.data.materials.new(bname)
    m.diffuse_color = (*color, 1.0)
    if key in PBR_RECIPES:
        d, n, r, tint, rv, mv, ns = PBR_RECIPES[key]
        wire_pbr(m, d, n, r, tint=tint, rough_val=rv, metal_val=mv, norm_strength=ns)
    else:
        wire_pbr(m, None, tint=color, rough_val=0.78)
    M[key] = m

# Terrain extra materials
for key, color in (("远山深色", (.105, .222, .104)), ("远山浅色", (.15, .272, .123)), ("滨海水面", (.092, .248, .35)), ("低地绿", (.27, .337, .176))):
    bname = "外景 · " + key
    m = bpy.data.materials.get(bname) or bpy.data.materials.new(bname)
    m.diffuse_color = (*color, 1.0)
    if key in PBR_RECIPES:
        d, n, r, tint, rv, mv, ns = PBR_RECIPES[key]
        wire_pbr(m, d, n, r, tint=tint, rough_val=rv, metal_val=mv, norm_strength=ns)
    else:
        wire_pbr(m, None, tint=(0.09, 0.25, 0.36), rough_val=0.22, metal_val=0.05)
    M[key] = m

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
    "steel": ("plaster/painted_plaster_bright_diff.jpg", "stone/granite_tile_nor_gl.jpg", "stone/granite_tile_rough.jpg", (0.84, 0.88, 0.90), 0.30, 0.62, 0.30),
    "globe": ("plaster/painted_plaster_bright_diff.jpg", "plaster/painted_plaster_wall_nor_gl.jpg", "plaster/painted_plaster_wall_rough.jpg", (0.14, 0.45, 0.82), 0.35, 0.15, 0.25),
    "globeLand": ("plaster/painted_plaster_bright_diff.jpg", "plaster/painted_plaster_wall_nor_gl.jpg", "plaster/painted_plaster_wall_rough.jpg", (0.34, 0.68, 0.36), 0.50, 0.05, 0.25),
    "globeWarm": ("plaster/painted_plaster_bright_diff.jpg", "plaster/painted_plaster_wall_nor_gl.jpg", "plaster/painted_plaster_wall_rough.jpg", (0.86, 0.68, 0.36), 0.50, 0.05, 0.25),
    "globeRing": ("plaster/painted_plaster_bright_diff.jpg", None, None, (0.86, 0.90, 0.94), 0.25, 0.72, 0.0),
    "water": (None, None, None, (0.07, 0.24, 0.30), 0.10, 0.05, 0.0),
}
for bm_name, recipe in BASE_PBR_MAP.items():
    bm_mat = bpy.data.materials.get(bm_name)
    if bm_mat:
        d, n, r, tint, rv, mv, ns = recipe
        wire_pbr(bm_mat, d, n, r, tint=tint, rough_val=rv, metal_val=mv, norm_strength=ns)

# Real-world tile sizes in meters (1.0 UV unit = tile_m meters)
MAT_TILE_M = {
    "外景 · 红砖": 2.4, "外景 · 深砖": 2.4, "外景 · 浅赭砖": 2.4,
    "外景 · 米白": 4.0, "外景 · 石灰白": 4.0, "外景 · 浅灰": 4.0, "外景 · 墙板": 4.0, "外景 · 檐口": 3.0,
    "外景 · 水泥台基": 2.8, "外景 · 石板路": 2.4, "外景 · 水磨石": 2.4, "外景 · 混凝土路缘": 2.5, "外景 · 水岸石": 2.5,
    "外景 · 青灰瓦": 2.4, "外景 · 陶瓦": 2.4, "外景 · 暖屋面": 3.5, "外景 · 灰屋面": 3.5, "外景 · 退台屋面": 3.5,
    "外景 · 冷灰金属": 3.0, "外景 · 黑灰立柱": 3.0, "外景 · 金属格栅": 2.5,
    "外景 · 玻璃窗_Emissive_Window": 3.6, "外景 · 通透蓝幕墙窗_Emissive_Window": 4.2,
    "外景 · 华南草坪": 12.0, "外景 · 花坛草": 10.0, "外景 · 草坪底": 14.0,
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

    # Verify sequential 4-vert ribbon faces as built by build_campus.ribbon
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

    def wall_box(self, a, u, n, x1, x2, d1, d2, z1, z2, mat):
        """Extrude an axis-aligned 3D box along wall tangent u in [x1,x2], normal n in [d1,d2], z in [z1,z2]."""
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

    def circular(self, p, radius, z, height, mat, n=24):
        x, y = p[:2]
        coords = [(x + radius * cos(i * 2 * pi / n), y + radius * sin(i * 2 * pi / n), z + h) for h in (0, height) for i in range(n)]
        faces = [tuple(reversed(range(n))), tuple(range(n, 2 * n))]
        faces.extend((i, (i + 1) % n, (i + 1) % n + n, i + n) for i in range(n))
        self.append(coords, faces, mat)

    def strip(self, a, b, width, z, mat):
        u = (Vector(b) - Vector(a)).normalized()
        t = Vector((-u.y, u.x)) * width / 2
        at = lambda p: (p.x, p.y, z)
        self.quad(at(a - t), at(b - t), at(b + t), at(a + t), mat)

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


# Photo IDs refer to the school's gallery. Alter only OSM-matched footprints.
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
    "generic": ("米白", "暖屋面", 4.3),
    "dorm": ("米白", "暖屋面", 3.7),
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
    b = a + u * x1 + n * disp
    c = a + u * x2 + n * disp
    batch.quad((b.x, b.y, z1), (c.x, c.y, z1), (c.x, c.y, z2), (b.x, b.y, z2), material)


def recessed_bay(b, a, u, n, x1, x2, z_bot, z_top, z_floor_top, pilaster_mat, frame_mat, glass_mat, sill_mat,
                 pilaster_w=0.22, recess_depth=0.36, glass_disp=0.08, sill_proj=0.44, mullions=1, draw_left=True, draw_right=True):
    """Build a true 3D recessed window bay outward from closed 03 solid (disp=0.0)."""
    # Recessed glass pane strictly behind frame & pilasters (0.08m avoids EEVEE depth precision issues at >600m)
    on_wall(b, a, u, n, x1 - 0.02, x2 + 0.02, z_bot, z_top, glass_mat, glass_disp)
    frame_d1 = glass_disp + 0.005
    frame_d2 = glass_disp + 0.055
    if mullions >= 1:
        for m_i in range(1, mullions + 1):
            mx = x1 + (x2 - x1) * m_i / (mullions + 1)
            b.wall_box(a, u, n, mx - 0.032, mx + 0.032, frame_d1, frame_d2, z_bot, z_top, frame_mat)
    tz = z_bot + (z_top - z_bot) * 0.68
    b.wall_box(a, u, n, x1, x2, frame_d1, frame_d2, tz - 0.028, tz + 0.028, frame_mat)

    # 3D brick/stone structural pilasters flanking the window (non-overlapping shared piers)
    if draw_left:
        b.wall_box(a, u, n, x1 - pilaster_w, x1 + 0.02, -0.02, recess_depth, z_bot - 0.35, z_floor_top, pilaster_mat)
    if draw_right:
        b.wall_box(a, u, n, x2 - 0.02, x2 + pilaster_w, -0.02, recess_depth, z_bot - 0.35, z_floor_top, pilaster_mat)
    # Projecting stone/cream sill
    b.wall_box(a, u, n, x1 - 0.06, x2 + 0.06, 0.0, sill_proj, z_bot - 0.13, z_bot, sill_mat)


lakes = {
    "library": Vector((-84, -153)),
    "lecture": Vector((-77, -153)),
    "lightlecture": Vector((-83, -133)),
    "chinese": Vector((-414, -187)),
    "canteen": Vector((-318, -749)),
    "canteen_glass": Vector((294, 504)),
    "sport": Vector((-183, -943)),
}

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
    if style in {"library", "lecture", "chinese"}:
        front = max(long_edges, key=lambda r: (r[1] - r[0]).length * (0.22 + 2.7 * max(0, r[2].dot(facing)) ** 2))

    floor_count = max(1, round(height / (3.16 if style == "dorm" else 3.8)))
    if style == "library":
        floor_count = 8
    if style == "sport":
        floor_count = 2
    floor_step = (height - 0.95) / floor_count
    roofz = 0.04 + height

    for a, q, n in edges:
        length = (q - a).length
        u = (q - a).normalized()
        mid = (a + q) / 2
        is_front = (a, q, n) == front

        # Universal architectural base plinth & perimeter roof eaves + parapet for buildings > 5.5m
        if height > 5.5:
            # Plinth wrapping cleanly around corners
            b.wall_box(a, u, n, -0.18, length + 0.18, -0.02, 0.18, 0.04, 0.90, "水泥台基")
            # Eaves cornice
            eave_mat = "石灰白" if style in {"library", "lightlecture", "canteen"} else "米白" if style in {"dorm", "lecture", "generic", "art"} else "冷灰金属" if style == "sport" else "檐口"
            if style not in {"chinese", "pagoda"}:
                b.wall_box(a, u, n, -0.45, length + 0.45, -0.05, 0.52, roofz - 0.30, roofz + 0.05, eave_mat)
                # Perimeter roof parapet + stone coping cap
                parapet_mat = "红砖" if style in {"library", "lecture"} else "米白" if style in {"dorm", "generic", "art"} else "石灰白" if style == "lightlecture" else wall
                b.wall_box(a, u, n, -0.28, length + 0.28, -0.02, 0.28, roofz + 0.05, roofz + 0.85, parapet_mat)
                b.wall_box(a, u, n, -0.34, length + 0.34, -0.04, 0.34, roofz + 0.85, roofz + 0.96, "混凝土路缘")

        if not (length > 3.1 and height > 6.0) or style == "pagoda":
            continue

        # Continuous horizontal floor stringcourses (楼层腰线)
        band_mat = "米白" if style in {"dorm", "lecture", "lightlecture", "generic", "art", "library"} else "墙板" if style == "sport" else "灰屋面"
        for j in range(floor_count):
            z = 0.89 + j * floor_step
            if z + floor_step * 0.80 > height:
                break
            b.wall_box(a, u, n, -0.34, length + 0.34, -0.02, 0.36, z + floor_step * 0.82, z + floor_step * 0.98, band_mat)

        # Corner interlocking pilasters at ends of each wall face
        corner_mat = "米白" if style == "dorm" and length <= 25 else "红砖" if style in {"library", "lecture", "chinese", "sport"} else "石灰白" if style == "lightlecture" else wall
        b.wall_box(a, u, n, -0.34, 0.34, -0.02, 0.36, 0.88, roofz, corner_mat)
        b.wall_box(a, u, n, length - 0.34, length + 0.34, -0.02, 0.36, 0.88, roofz, corner_mat)

        center_width = (length * 0.28 if style == "library" and is_front else 0)
        cells = max(1, round(length / spacing))
        bay = length / cells
        lower_glass = style in {"library", "canteen_glass", "sport"} and is_front

        # Dormitory 3D balcony vs end-wall logic (54 buildings, matching 10.jpg & 11.jpg)
        if style == "dorm":
            is_long_dorm = length > 25.0
            if not is_long_dorm:
                # 03 solid already carries cream stucco (米白); add recessed staircase/end windows + tall red-brick stair tower
                cols = 2 if length > 14 else 1
                for c_i in range(cols):
                    mx = length * (0.34 + 0.32 * c_i) if cols == 2 else length * 0.5
                    for j in range(floor_count):
                        z = 0.89 + j * floor_step
                        if z + floor_step * 0.80 > height:
                            break
                        recessed_bay(b, a, u, n, mx - 0.65, mx + 0.65, z + 0.55, z + floor_step * 0.72, z + floor_step * 0.84,
                                     "米白", "窗框", "玻璃", "混凝土路缘", pilaster_w=0.18, recess_depth=0.28, glass_disp=0.05, sill_proj=0.32, mullions=1)
                # Projecting red-brick stair/elevator tower rising +3.2m above roof (11.jpg)
                tower_x = length * 0.22 if (key % 2 == 0) else length * 0.78
                tower_w = min(5.4, length * 0.26)
                t_pos = a + u * tower_x + n * 0.26
                additions.block(t_pos, u, tower_w, 1.35, height + 2.8, 0.04, "红砖")
                additions.block(t_pos, u, tower_w + 0.35, 1.55, 0.30, roofz + 2.8, "混凝土路缘")
                # Small vertical slit windows on brick stair tower
                for j in range(1, floor_count + 1):
                    tz = 0.89 + (j - 0.35) * floor_step
                    if tz < roofz + 2.1:
                        on_wall(additions, a, u, n, tower_x - 0.42, tower_x + 0.42, tz, tz + 1.05, "玻璃", 0.95)
            else:
                # Long dormitory facade: deep 0.65m recessed balconies + brick fins + 3D balcony parapets & metal railings!
                for j in range(floor_count):
                    z = 0.89 + j * floor_step
                    if z + floor_step * 0.80 > height:
                        break
                    # Continuous projecting cream balcony floor slab + continuous top handrail
                    b.wall_box(a, u, n, 0.0, length, 0.0, 0.66, z - 0.04, z + 0.14, "米白")
                    b.wall_box(a, u, n, 0.3, length - 0.3, 0.56, 0.63, z + 0.96, z + 1.03, "冷灰金属")
                    for k in range(cells):
                        midx = (k + 0.5) * bay
                        flank_tower = length > 30 and (k == 0 or k == cells - 1)
                        if flank_tower:
                            if j == 0:
                                b.wall_box(a, u, n, max(0.05, midx - bay * 0.48), min(length - 0.05, midx + bay * 0.48),
                                           -0.02, 0.46, 0.88, roofz + 2.4, "红砖")
                                b.wall_box(a, u, n, max(0.0, midx - bay * 0.50), min(length, midx + bay * 0.50),
                                           -0.04, 0.52, roofz + 2.4, roofz + 2.68, "混凝土路缘")
                            w_half = bay * 0.24
                            recessed_bay(b, a, u, n, midx - w_half, midx + w_half, z + 0.45, z + floor_step * 0.72,
                                         z + floor_step * 0.82, "红砖", "窗框", "玻璃", "米白",
                                         pilaster_w=0.22, recess_depth=0.50, glass_disp=0.14, sill_proj=0.54, mullions=0)
                        else:
                            w_half = bay * 0.39
                            x1, x2 = midx - w_half, midx + w_half
                            # Recessed balcony sliding door/window
                            on_wall(b, a, u, n, x1, x2, z + 0.16, z + floor_step * 0.76, "玻璃", 0.08)
                            b.wall_box(a, u, n, midx - 0.035, midx + 0.035, 0.085, 0.13, z + 0.16, z + floor_step * 0.76, "窗框")
                            # Deep red-brick balcony divider piers (single pier per bay boundary, no duplicates!)
                            if k == 0:
                                b.wall_box(a, u, n, 0.0, x1 + 0.04, -0.02, 0.66, z + 0.12, z + floor_step * 0.90, "红砖")
                            b.wall_box(a, u, n, x2 - 0.04, min(length, (k + 1) * bay + (bay - w_half * 2) * 0.5), -0.02, 0.66, z + 0.12, z + floor_step * 0.90, "红砖")
                            # 3D balcony parapet dwarf wall + center metal baluster
                            b.wall_box(a, u, n, x1, x2, 0.54, 0.66, z + 0.14, z + 0.64, "米白")
                            b.wall_box(a, u, n, midx - 0.03, midx + 0.03, 0.57, 0.62, z + 0.64, z + 0.96, "冷灰金属")
                if is_front:
                    # Dormitory ground entrance canopy + steps
                    can_pos = mid + n * 1.15
                    additions.block(can_pos, u, min(9.5, length * 0.22), 2.3, 0.30, 3.25, "石灰白")
                    additions.block(mid + n * 2.1, u, min(9.5, length * 0.22), 1.4, 0.28, 0.05, "水磨石")
            continue

        # All other non-dorm building types: true 3D recessed window bays
        for j in range(floor_count):
            z = 0.89 + j * floor_step
            if z + floor_step * 0.80 > height:
                break
            for k in range(cells):
                midx = (k + 0.5) * bay
                glass_core = center_width and abs(midx - length / 2) < center_width / 2
                if glass_core:
                    continue
                flank_tower = style in {"lecture", "lightlecture"} and length > 14 and (k == 0 or (k == cells - 1 and key % 2 == 1))
                if flank_tower and j == 0:
                    b.wall_box(a, u, n, max(0.08, midx - bay * 0.47), min(length - 0.08, midx + bay * 0.46),
                               -0.02, 0.44, 0.88, roofz + 1.6, "米白" if key == 633679400 else "红砖")
                trim_w = bay * (0.64 if not flank_tower else 0.36)
                a1, a2 = midx - trim_w / 2, midx + trim_w / 2
                bottom = z + 0.44
                top = z + floor_step * 0.74
                pilaster_mat = "红砖" if style in {"library", "lecture", "chinese"} else "浅赭砖" if style == "art" else "石灰白" if style == "lightlecture" else "墙板" if style == "sport" else wall
                sill_mat = "石灰白" if style == "library" else ("米白" if style != "art" else "墙板")
                g_mat = "通透蓝玻璃" if lower_glass else "玻璃"
                rec_d = 0.44 if style in {"library", "lecture"} else 0.36
                pw_half = max(0.18, (bay - trim_w) * 0.5)
                recessed_bay(
                    b, a, u, n, a1, a2, bottom, top, z + floor_step * 0.82,
                    pilaster_mat=pilaster_mat,
                    frame_mat="窗框",
                    glass_mat=g_mat,
                    sill_mat=sill_mat,
                    pilaster_w=pw_half * 2.0 if k < cells - 1 else pw_half,
                    recess_depth=rec_d,
                    glass_disp=0.08,
                    sill_proj=rec_d + 0.10,
                    mullions=1,
                    draw_left=(k == 0),
                    draw_right=True,
                )
                # Library tall stone pilasters between brick bays (05.jpg, 06.jpg)
                if style == "library" and j == 0:
                    b.wall_box(a, u, n, k * bay - 0.16, k * bay + 0.16, 0.0, 0.50, 0.90, roofz, "石灰白")

        # Library central deeply-recessed curtain glass atrium (05.jpg, 06.jpg)
        if center_width:
            a1 = (length - center_width) / 2
            a2 = (length + center_width) / 2
            on_wall(b, a, u, n, a1, a2, 1.15, roofz - 1.0, "通透蓝玻璃", 0.06)
            # Flanking red-brick & stone atrium frame piers
            b.wall_box(a, u, n, a1 - 0.75, a1 + 0.15, -0.02, 0.62, 0.88, roofz, "红砖")
            b.wall_box(a, u, n, a2 - 0.15, a2 + 0.75, -0.02, 0.62, 0.88, roofz, "红砖")
            for j in range(1, floor_count):
                zz = 1.18 + floor_step * j
                b.wall_box(a, u, n, a1, a2, 0.06, 0.24, zz - 0.06, zz + 0.06, "冷灰金属")
            for j in range(1, 9):
                x = a1 + (a2 - a1) * j / 9
                b.wall_box(a, u, n, x - 0.06, x + 0.06, 0.06, 0.26, 1.15, roofz - 1.0, "窗框")

        # 至善楼 (1306620026) & lightlecture signature 3-story white vertical fin colonnade & pergola (20.jpg)
        if style == "lightlecture" and is_front and length > 28:
            fin_count = max(8, int(length / 4.2))
            col_top = min(roofz + 1.2, 0.90 + 3 * floor_step)
            for f_i in range(fin_count):
                fx = (f_i + 0.5) * (length / fin_count)
                b.wall_box(a, u, n, fx - 0.28, fx + 0.28, 0.25, 1.85, 0.04, col_top, "石灰白")
            b.wall_box(a, u, n, 0.0, length, 0.20, 1.95, col_top - 0.45, col_top, "石灰白")

    # Front entrance canopies, steps & landmark additions
    a, q, n = front
    u = (q - a).normalized()
    L = (q - a).length
    p = (a + q) / 2
    if style in {"library", "lecture", "lightlecture", "art", "canteen", "canteen_glass", "sport", "chinese"}:
        width = min(L * 0.69, 42)
        depth = 3.2 if style in {"library", "canteen_glass"} else 6.2 if style == "canteen" else 2.0
        canopy_h = 4.9 if style == "canteen" else 5.4 if style == "library" else 3.5
        if style == "canteen":
            # 26.jpg: wide coffered cream canopy with underside grid beams + tall slender columns
            can_pos = p + n * (depth * 0.48)
            additions.block(can_pos, u, min(L * 0.88, 58), depth, 0.48, canopy_h, "石灰白")
            w_can = min(L * 0.88, 58)
            for b_i in range(8):
                bx = (b_i / 7.0 - 0.5) * (w_can - 2.0)
                additions.block(can_pos + u * bx, u, 0.34, depth - 0.2, 0.36, canopy_h - 0.34, "米白")
            cnt = max(6, int(w_can / 5.2))
            for j in range(cnt):
                s = can_pos + u * ((j / (cnt - 1) - 0.5) * (w_can - 1.4)) + n * (depth * 0.38)
                additions.block(s, u, 0.42, 0.42, canopy_h, 0.14, "米白")
        else:
            can_pos = p + n * depth * 0.49
            additions.block(can_pos, u, width, depth, 0.38, canopy_h, "石灰白" if style != "canteen_glass" else "暖屋面")
            cnt = max(3, int(width / 3.7))
            for j in range(cnt):
                s = can_pos + u * ((j / (cnt - 1) - 0.5) * (width - 0.9)) + n * (depth * 0.35)
                additions.block(s, u, 0.38, 0.38, canopy_h, 0.19, "黑灰立柱" if style == "canteen_glass" else "石灰白")

        for i in range(3):
            step = p + n * (depth + 1.15 - i * 0.34)
            additions.block(step, u, width + 0.65, 1.7 - i * 0.16, 0.16 + i * 0.14, 0.09, "水磨石")

        if style == "library":
            # Library stepped front plaza + flower beds + 3 flagpoles (05.jpg, 06.jpg)
            plaza = Batch()
            plaza.orig = body.location.copy()
            plaza.block(p + n * (depth + 4.8), u, width + 14, 9.6, 0.16, 0.031, "水磨石")
            plaza.block(p + n * (depth + 21), u, 9.5, 24, 0.13, 0.031, "石板路")
            # 3 flagpoles in front of atrium
            for fp_i in (-1, 0, 1):
                fp_pos = p + n * (depth + 7.8) + u * (fp_i * 2.4)
                plaza.circular(fp_pos, 0.42, 0.18, 0.25, "混凝土路缘", 12)
                plaza.circular(fp_pos, 0.075, 0.40, 12.5 if fp_i == 0 else 11.2, "冷灰金属", 10)
            for side in (-1, 1):
                for row in (11.7, 23.7):
                    slot = p + n * (depth + row) + u * (side * 10.5)
                    plaza.circular(slot, 3.65, 0.09, 0.14, "混凝土路缘")
                    plaza.circular(slot, 3.40, 0.22, 0.085, "花坛草")
                    plaza.circular(slot, 1.19, 0.305, 0.11, "粉花" if row < 20 else "篱冠")
            plaza.finish("图书馆 · 实拍参考门前步道与花坛", grounds)

            # Library signature white/stone roof pergola beams & side wing crowns (05.jpg, 06.jpg)
            crown = min(L * 0.4, 25)
            for side in (-1, 1):
                s = p + u * side * (crown * 0.42) + n * 0.25
                additions.block(s, u, 0.72, 0.75, height - 0.8, 0.1, "石灰白")
            for edge_a, edge_q, edge_n in long_edges:
                e_len = (edge_q - edge_a).length
                if e_len > 22 and abs(edge_n.dot(n)) < 0.5:
                    e_u = (edge_q - edge_a).normalized()
                    e_mid = (edge_a + edge_q) / 2 - edge_n * 4.5
                    # Roof pergola ribs along wings
                    perg_cnt = max(4, int(e_len / 4.2))
                    for pg_i in range(perg_cnt):
                        px = (pg_i / max(1, perg_cnt - 1) - 0.5) * (e_len - 3.0)
                        additions.block(e_mid + e_u * px, e_u, 0.45, 9.2, 0.42, roofz + 0.92, "石灰白")
                    additions.block(e_mid - edge_n * 4.2, e_u, e_len - 1.5, 0.55, 0.45, roofz + 0.90, "石灰白")
                    additions.block(e_mid + edge_n * 4.2, e_u, e_len - 1.5, 0.55, 0.45, roofz + 0.90, "石灰白")

        if style == "sport":
            # 28.jpg: Wide cantilevered folded grey metal roof + terracotta red corner pylons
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
                pos = (x1 + x2) / 2 + normal * 0.85
                additions.block(pos, d, (x2 - x1).length + 0.8, 2.1, 0.52, roofz, "石灰白" if style != "canteen_glass" else "檐口")

    # 7-tier 景观阁 (09.jpg) with wrap-around balcony railings & upturned green-glazed tile roofs
    if style == "pagoda":
        direction = (longest[1] - longest[0]).normalized()
        tiers = 7
        tier_h = 2.72
        for j in range(tiers):
            sc = 1.0 - 0.078 * j
            w_t = min(size.x, size.y) * 0.96 * sc
            z_t = 0.40 + j * tier_h
            core_w = w_t * 0.62
            # Red brick core + corner columns
            additions.block(center, direction, core_w, core_w, tier_h - 0.35, z_t, "红砖")
            # Wrap-around cantilevered balcony slab + 3D perimeter railing (护栏)
            bal_w = w_t * 0.86
            additions.block(center, direction, bal_w, bal_w, 0.18, z_t, "米白")
            tang = Vector((-direction.y, direction.x))
            for s_side in (-1, 1):
                additions.block(center + tang * (s_side * bal_w * 0.47), direction, bal_w, 0.10, 0.72, z_t + 0.18, "檐口")
                additions.block(center + direction * (s_side * bal_w * 0.47), tang, bal_w, 0.10, 0.72, z_t + 0.18, "檐口")
            # Upturned green-glazed tile roof eave (青灰瓦)
            additions.slope(center, direction, w_t * 1.06, w_t * 1.06, z_t + tier_h - 0.42, 0.62 if j < tiers - 1 else 1.55, 0.22, "檐口", "青灰瓦")

    if style == "chinese":
        sections = sorted(long_edges, key=lambda ed: (ed[1] - ed[0]).length, reverse=True)
        for j in range(min(10, sum((q - a).length > 11 for a, q, n in long_edges))):
            a_e, q_e, n_e = sections[j]
            direction = (q_e - a_e).normalized()
            length_e = (q_e - a_e).length
            p_e = (a_e + q_e) / 2 - n_e * 1.26
            additions.slope(p_e, direction, length_e * 0.98, 4.75, roofz - 0.07, min(1.68, length_e / 12), 0.37, "檐口", "青灰瓦")

    # Small pavilions (观海亭, 有顶构筑物 <= 5.5m) get overhanging pitched hip roofs & corner columns
    if style == "generic" and height <= 5.5:
        direction = (longest[1] - longest[0]).normalized()
        pw = max(size.x, size.y) + 1.15
        pd = min(size.x, size.y) + 1.15
        additions.hip_roof(center, direction, pw, pd, roofz - 0.12, 1.35, 0.28, "檐口", "青灰瓦")
        tang = Vector((-direction.y, direction.x))
        for sx in (-0.42, 0.42):
            for sy in (-0.42, 0.42):
                additions.block(center + direction * (sx * size.x) + tang * (sy * size.y), direction, 0.36, 0.36, height, 0.04, "红砖")

    if style in {"dorm", "lecture", "lightlecture", "generic"} and height > 8:
        a_l, q_l, n_l = longest
        u_l = (q_l - a_l).normalized()
        p_l = (a_l + q_l) / 2 - n_l * 3.05
        length_l = (q_l - a_l).length
        if length_l > 13:
            additions.block(p_l, u_l, min(8.2, length_l * 0.24), 3.2, 1.35, roofz, "红砖" if style in {"dorm", "lecture"} else "浅灰")
            additions.block(p_l, u_l, min(8.65, length_l * 0.245), 3.7, 0.27, roofz + 1.34, "暖屋面")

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

# Restore brighter land coverings and differentiated water seen in the official aerials.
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

# Reuse mapped road centerlines and do not add new street names.
way_info = json.loads((ROOT.parent / "珠科校园3D初版" / "campus-osm.json").read_text(encoding="utf-8"))["elements"]
geo = {r["id"]: r for r in way_info if r["type"] == "node"}
lon0, lat0 = scene["origin_lon"], scene["origin_lat"]
sx = 111319.49 * cos(radians(lat0))


def pos(node):
    e = geo[node]
    return Vector(((e["lon"] - lon0) * sx, (e["lat"] - lat0) * 110747.0))


roadnames = {"椰风路", "丹桂路", "吉林大路", "翠榕路", "金海东路", "安基东路"}
paints = Batch()
for record in way_info:
    tags = record.get("tags", {})
    if record["type"] != "way" or tags.get("name") not in roadnames or tags.get("highway") not in {"residential", "secondary", "primary", "unclassified"}:
        continue
    line = [pos(n) for n in record["nodes"] if n in geo]
    for a, b_pt in zip(line, line[1:]):
        if max(abs(a.x), abs(b_pt.x)) > 1100 or min(a.y, b_pt.y) < -1520 or max(a.y, b_pt.y) > 1020:
            continue
        length = (b_pt - a).length
        u_r = (b_pt - a).normalized()
        if length < 12:
            continue
        for i in range(4, int(length) - 4, 9):
            s = a + u_r * i
            end = s + u_r * 4.5
            paints.strip(s, end, 0.145, 0.219, "标线黄" if tags.get("oneway") != "yes" and tags.get("highway") == "residential" else "标线白")
paints.finish("主路道路标线 · 场景表达", grounds)


# ==============================================================================
# Realistic Instanced Alpha-Card South-China Vegetation (05 · 植被 & East Gate)
# ==============================================================================
def build_proto_royal_palm():
    """Shared multi-material Royal Palm mesh (~200 tris): ringed trunk + crownshaft + 10 arched pinnate frond cards."""
    me = bpy.data.meshes.new("Proto_RoyalPalm")
    bm = bmesh.new()
    uv_layer = bm.loops.layers.uv.new("UVMap")

    # Slot 0: palm bark, Slot 1: palm frond (alpha mask), Slot 2: green crownshaft (can use palm_frond or bark)
    # Use 2 materials (0=palm_bark, 1=palm_frond) to keep instanced draw calls to 2!
    # Tapered 8-sided trunk from z=0 to z=5.0m (scaled per instance)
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

    # 10 arched pinnate frond cards radiating from crown top (z=4.80)
    crown_z = 4.80
    for k in range(10):
        ang = k * 2 * pi / 10 + (0.18 if k % 2 else -0.08)
        pitch = 0.35 if k % 2 == 0 else -0.05
        reach = 2.85 if k % 2 == 0 else 2.55
        d_vec = Vector((cos(ang), sin(ang), 0))
        s_vec = Vector((-sin(ang), cos(ang), 0))
        half_w = 0.88
        # 3-segment arched curved card for silhouette realism from every angle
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
    """Shared multi-material South-China Banyan mesh (~210 tris): flared trunk+limbs + 16 crossed/layered dome leaf cards."""
    me = bpy.data.meshes.new("Proto_Banyan")
    bm = bmesh.new()
    uv_layer = bm.loops.layers.uv.new("UVMap")

    # Slot 0: banyan_bark, Slot 1: banyan_leaf alpha card
    # Central flared trunk (6-sided x 3 levels)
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

    # 3 main diverging limbs supporting wide canopy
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

    # 16 multi-angled leaf cluster cards forming lush wide South-China canopy (radius ~2.3m, z=2.3..5.3m)
    prng = random.Random(303)
    card_specs = []
    # Outer ring vertical-tilted cards
    for i in range(8):
        ang = i * 2 * pi / 8
        card_specs.append((Vector((cos(ang) * 1.25, sin(ang) * 1.25, 3.45 + (i % 2) * 0.25)), ang, 0.42, 2.25))
    # Upper crown cards (4 angled + 2 crossed top dome)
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
    """Shared spherical shrub alpha-card mesh (~32 tris): 8 crossed/tilted shrub leaf cards."""
    me = bpy.data.meshes.new("Proto_Shrub")
    bm = bmesh.new()
    uv_layer = bm.loops.layers.uv.new("UVMap")

    # Unit radius ~0.55m, height ~1.0m (scaled per placement)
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
    # Cap horizontal card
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


def spawn_tree(name, proto, parent_empty, loc, scale_xyz, yaw):
    ob = bpy.data.objects.new(name, proto)
    ob.location = loc
    ob.scale = scale_xyz
    ob.rotation_euler = (0.0, 0.0, yaw)
    ob.parent = parent_empty
    veg_col.objects.link(ob)
    return ob


# Pair & replace 05 · 植被 1,033 lollipop trees with realistic instanced South-China foliage
old_veg = list(veg_col.objects)
trunks_05 = {}
crowns_05 = {}
for ob in old_veg:
    if ob.name.endswith("_干"):
        trunks_05[ob.name[:-2]] = ob
    elif ob.name.endswith("_冠"):
        crowns_05[ob.name[:-2]] = ob

e_gate = Vector((287, -601))
veg_rng = random.Random(202611)
idx_tree = 0
for prefix, tr_ob in sorted(trunks_05.items()):
    cr_ob = crowns_05.get(prefix)
    pos_xy = (tr_ob.location.x, tr_ob.location.y, 0.0)
    sc_base = max(0.75, float(tr_ob.scale.x))
    dist_eg = hypot(tr_ob.location.x - e_gate.x, tr_ob.location.y - e_gate.y)
    # Use Royal Palms along East Gate / main approach avenues, Banyans for campus shade, Shrubs for small trees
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

# Replace legacy 06 · 东门 · 棕榈树干/叶 (7 palms) with realistic Royal Palms
col_06 = next((c for c in campus.children if c.name.startswith("06 ·")), None)
if col_06:
    legacy_palms = [o for o in list(col_06.objects) if "棕榈" in o.name]
    palm_locs = [(o.location.x, o.location.y, 0.08) for o in legacy_palms if "树干" in o.name]
    for o in legacy_palms:
        bpy.data.objects.remove(o, do_unlink=True)
    for p_i, ploc in enumerate(palm_locs):
        spawn_tree(f"东门广场 · 大王椰_{p_i:02d}", proto_palm, grp_palm, ploc, (0.95, 0.95, 1.05 + 0.08 * (p_i % 3)), veg_rng.uniform(0, 2 * pi))

# Broader lawn landscaping near the school entrance, outside the road edge.
e = Vector((287, -601))
east_detail = Batch()
east_detail.orig = Vector((e.x, e.y, 0))
for ob in list(campus.all_objects):
    if ob.name.startswith("东门地球仪 · 银色基座"):
        ob.data.materials[0] = M["冷灰金属"]
    if ob.name.startswith("东门地球仪 · 圆形花池"):
        ob.data.materials[0] = M["水磨石"]
for j in range(18):
    t = 2 * pi * j / 18
    p_f = e + Vector((cos(t) * 4.07, sin(t) * 4.07))
    spawn_tree(f"东门花坛_灌木_{j:02d}", proto_shrub, grp_shrub, (p_f.x, p_f.y, 0.14), (0.65, 0.65, 0.55), rng.uniform(0, 2 * pi))
    if j % 2 == 0:
        east_detail.circular(p_f + Vector((0.11, -0.09)), 0.115, 0.37, 0.09, "粉花", 8)
for idx_s, (u0, v0) in enumerate(((-18, 25), (-32, 34), (-47, 43), (-18, -26), (-33, -14))):
    a_s = e + Vector((u0, v0))
    spawn_tree(f"东门绿篱_大灌木_{idx_s:02d}", proto_shrub, grp_shrub, (a_s.x, a_s.y, 0.05), (1.45, 1.45, 1.25), rng.uniform(0, 2 * pi))
    spawn_tree(f"东门绿篱_旁灌木_{idx_s:02d}", proto_shrub, grp_shrub, (a_s.x + 1.45, a_s.y + 0.39, 0.05), (1.15, 1.15, 1.0), rng.uniform(0, 2 * pi))
    for k in range(4):
        p_fl = a_s + Vector((rng.uniform(-0.5, 0.5), rng.uniform(-0.4, 0.4)))
        east_detail.circular(p_fl, 0.16, 0.71, 0.10, "粉花" if k % 2 else "香槟黄", 7)
east_detail.finish("东门地球仪 · 花坛与绿篱", entrances)

# Library front flower-bed shrubs (instanced alpha-card shrubs)
lib_ob = next(obj for obj in build if obj["osm_id"] == 20125294)
lib_edges = facade_edges(lib_ob, min_len=2.3)
lib_center = Vector(lib_ob.location[:2])
lib_facing = (lakes["library"] - lib_center).normalized()
lib_front = max(lib_edges, key=lambda r: (r[1] - r[0]).length * (0.22 + 2.7 * max(0, r[2].dot(lib_facing)) ** 2))
lf_a, lf_q, lf_n = lib_front
lf_u = (lf_q - lf_a).normalized()
lf_p = (lf_a + lf_q) / 2
for side in (-1, 1):
    for row in (11.7, 23.7):
        slot = lf_p + lf_n * (3.2 + row) + lf_u * (side * 10.5)
        for j in range(5):
            ang = j * 2 * pi / 5
            sp = slot + Vector((cos(ang) * 2.15, sin(ang) * 2.15))
            spawn_tree(f"图书馆花坛_灌木_{side}_{int(row)}_{j}", proto_shrub, grp_shrub, (sp.x, sp.y, 0.25), (0.72, 0.72, 0.68), rng.uniform(0, 2 * pi))

# East Gate avenue Royal Palms & low shrubs (replacing flat quad palms with shared Proto_RoyalPalm!)
for i in range(1, 17):
    for side in (-1, 1):
        centerline = e + Vector((-0.866, 0.5)) * (18 + i * 11)
        p_p = centerline + Vector((0.5, 0.866)) * (side * 14.7)
        h_sc = (5.7 + rng.uniform(-0.55, 0.65)) / 5.0
        spawn_tree(f"东门大道_大王椰_{i:02d}_{side}", proto_palm, grp_palm, (p_p.x, p_p.y, 0.08), (1.0, 1.0, h_sc), rng.uniform(0, 2 * pi))
        if i % 3 == 0:
            small = centerline + Vector((0.5, 0.866)) * (side * 9)
            spawn_tree(f"东门大道_低篱_{i:02d}_{side}", proto_shrub, grp_shrub, (small.x, small.y, 0.05), (0.85, 0.85, 0.72), rng.uniform(0, 2 * pi))

# Shoulder meadows and gazebo areas remain editable; distant relief uses open elevation samples.
elevation_path = ROOT / "校区周边地形采样.json"
if elevation_path.is_file():
    terrain = json.loads(elevation_path.read_text(encoding="utf-8"))
    table = terrain["rows"]
    count = len(table)
    half = terrain["half_m"]
    ground_base = next(b_obj for b_obj in campus.all_objects if b_obj.name.startswith("场景底座"))
    local = ground_base.matrix_world.inverted()
    width = max(abs(v[0]) for v in ground_base.bound_box)
    depth = max(abs(v[1]) for v in ground_base.bound_box)
    points = []
    weights = []
    for j, row in enumerate(table):
        y = -half + j * half * 2 / (count - 1)
        for i, raw in enumerate(row):
            x = -half + i * half * 2 / (count - 1)
            u_pt = local @ Vector((x, y, 0))
            outside = max(abs(u_pt.x) - width, abs(u_pt.y) - depth)
            mix = min(1.0, max(0.0, outside / 300))
            mix = mix * mix * (3 - 2 * mix)
            z = -0.20 * (1 - mix) + max(-5.1, raw - 4.8) * mix
            points.append((x, y, z))
            weights.append((raw, mix, x, y))
    verts = []
    colors = []
    for j in range(count - 1):
        for i in range(count - 1):
            a_i = j * count + i
            face = (a_i, a_i + 1, a_i + count + 1, a_i + count)
            raw = sum(weights[ch][0] for ch in face) / 4
            blend = sum(weights[ch][1] for ch in face) / 4
            cx = sum(weights[ch][2] for ch in face) / 4
            cy = sum(weights[ch][3] for ch in face) / 4
            # Gentle organic undulation on material thresholds to eliminate boxy pixel-stair silhouette
            organic = raw + 5.5 * sin(cx * 0.018) * cos(cy * 0.018)
            key_t = "滨海水面" if raw < -1.5 and blend > 0.9 else "远山深色" if organic > 57 else "远山浅色" if organic > 24 else "低地绿"
            verts.append(face)
            colors.append(key_t)
    model = bpy.data.meshes.new("珠科周边山体 · 公开高程")
    model.from_pydata(points, [], verts)
    model.update()
    names = list(dict.fromkeys(colors))
    ids = {mname: idx for idx, mname in enumerate(names)}
    for mat_n in names:
        model.materials.append(M[mat_n])
    for face, mname in zip(model.polygons, colors):
        face.material_index = ids[mname]
        face.use_smooth = True
    topo = bpy.data.objects.new("珠科周边公开高程 · 校区内平地过渡", model)
    grounds.objects.link(topo)
    topo["source"] = terrain["source"]
    topo["resolution_m"] = round(2 * half / (count - 1), 1)
    apply_metric_tangent_uv(topo)
    scene["context_terrain"] = "公开高程归一到场景基准；校园游戏地面维持平地"

# Apply metric tangent/ribbon UVs across all existing base meshes (01, 02, 03, 04, 06)
for col_prefix in ("01 ·", "02 ·", "03 ·", "04 ·", "06 ·"):
    col = next((c for c in campus.children if c.name.startswith(col_prefix)), None)
    if not col:
        continue
    for ob in col.objects:
        if ob.type != "MESH":
            continue
        if ob.name == "东门地球仪 · 蓝色球体" and ob.data.uv_layers:
            continue
        if col_prefix == "02 ·" and ob.name.startswith(("道路 ·", "步道 ·", "路肩 ·")):
            tile_m = 6.0 if ob.name.startswith("道路 ·") else 2.4
            apply_ribbon_uv(ob, tile_m=tile_m)
        else:
            apply_metric_tangent_uv(ob)


# Framing variations assess facade detail and the full map within the saved master.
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
camera("图书馆与临湖教学楼", (lx - 35, ly - 12, 10), (-234, -125, 78), 42)
camera("东门游玩视角", (e.x - 13, e.y + 4, 3), (30, -20, 9), 35)
camera("宿舍区近景", (-202, -108, 8.5), (105, -98, 10.5), 30)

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
scene["exterior_scope"] = "全校 OSM 楼栋外墙、首批实拍地标、室外场景。教室及其他楼内区域不在本版。"
scene["exterior_accuracy"] = "校内游玩地面仍为平地，周边采用公开高程。楼高和未见立面包含估算。"
scene["exterior_counts"] = json.dumps(course_stats, ensure_ascii=False)
scene["exterior_reference"] = "https://www.zcst.edu.cn/xyfg_4603/list.htm | https://www.zcst.edu.cn/zkyx/list.psp"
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
print("Campus exterior", dict(course_stats), len(scene.objects))
