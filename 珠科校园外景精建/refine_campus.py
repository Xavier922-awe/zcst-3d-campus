from pathlib import Path
from collections import Counter, defaultdict
from math import atan2, cos, sin, hypot, pi, radians
import json
import random

import bpy
import bmesh
from mathutils import Vector, Matrix

ROOT = Path(__file__).parent
(ROOT/"renders_stage4_10c_fix").mkdir(exist_ok=True)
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
    "红砖": ("brick/red_brick_diff.jpg", "brick/red_brick_nor_gl.jpg", "brick/red_brick_rough.jpg", (0.88, 0.76, 0.70), 0.84, 0.0, 0.85),
    "深砖": ("brick/red_brick_diff.jpg", "brick/red_brick_nor_gl.jpg", "brick/red_brick_rough.jpg", (0.58, 0.48, 0.44), 0.86, 0.0, 0.85),
    "浅赭砖": ("brick/red_brick_diff.jpg", "brick/red_brick_nor_gl.jpg", "brick/red_brick_rough.jpg", (0.90, 0.84, 0.74), 0.82, 0.0, 0.80),
    "米白": ("plaster/white_plaster_bright_diff.jpg", "plaster/white_plaster_02_nor_gl.jpg", "plaster/white_plaster_02_rough.jpg", (0.90, 0.86, 0.78), 0.84, 0.0, 0.38),
    "石灰白": ("plaster/white_plaster_bright_diff.jpg", "plaster/white_plaster_02_nor_gl.jpg", "plaster/white_plaster_02_rough.jpg", (0.90, 0.90, 0.87), 0.82, 0.0, 0.34),
    "浅灰": ("plaster/painted_plaster_bright_diff.jpg", "plaster/painted_plaster_wall_nor_gl.jpg", "plaster/painted_plaster_wall_rough.jpg", (0.74, 0.76, 0.75), 0.80, 0.0, 0.38),
    "墙板": ("plaster/painted_plaster_bright_diff.jpg", "plaster/painted_plaster_wall_nor_gl.jpg", "plaster/painted_plaster_wall_rough.jpg", (0.86, 0.72, 0.58), 0.78, 0.0, 0.42),
    "水泥台基": ("stone/concrete_floor_worn_001_diff.jpg", "stone/concrete_floor_worn_001_nor_gl.jpg", "stone/concrete_floor_worn_001_rough.jpg", (0.86, 0.86, 0.82), 0.84, 0.0, 0.65),
    "石板路": ("paving/Terrazzo013_diff.jpg", "paving/Terrazzo013_nor_gl.jpg", "paving/Terrazzo013_rough.jpg", (0.86, 0.83, 0.78), 0.78, 0.0, 0.65),
    "水磨石": ("paving/Terrazzo013_diff.jpg", "paving/Terrazzo013_nor_gl.jpg", "paving/Terrazzo013_rough.jpg", (0.90, 0.87, 0.80), 0.78, 0.0, 0.50),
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
    "窗框": ("stone/concrete_floor_worn_001_diff.jpg", "stone/concrete_floor_worn_001_nor_gl.jpg", "stone/concrete_floor_worn_001_rough.jpg", (0.36, 0.39, 0.42), 0.36, 0.52, 0.35),
    "玻璃": ("glass/Facade005_diff.jpg", "glass/Facade005_nor_gl.jpg", "glass/Facade005_rough.jpg", (0.56, 0.80, 0.96), 0.10, 0.22, 0.35),
    "通透蓝玻璃": ("glass/Facade005_diff.jpg", "glass/Facade005_nor_gl.jpg", "glass/Facade005_rough.jpg", (0.44, 0.85, 0.99), 0.08, 0.24, 0.32),
    "标线白": ("plaster/painted_plaster_bright_diff.jpg", "plaster/painted_plaster_wall_nor_gl.jpg", "plaster/painted_plaster_wall_rough.jpg", (0.96, 0.94, 0.86), 0.78, 0.0, 0.25),
    "标线黄": ("plaster/painted_plaster_bright_diff.jpg", "plaster/painted_plaster_wall_nor_gl.jpg", "plaster/painted_plaster_wall_rough.jpg", (0.96, 0.74, 0.22), 0.78, 0.0, 0.25),
    "球场绿": ("plaster/painted_plaster_bright_diff.jpg", "plaster/painted_plaster_wall_nor_gl.jpg", "plaster/painted_plaster_wall_rough.jpg", (0.14, 0.50, 0.32), 0.74, 0.0, 0.35),
    "场道红": ("plaster/painted_plaster_bright_diff.jpg", "plaster/painted_plaster_wall_nor_gl.jpg", "plaster/painted_plaster_wall_rough.jpg", (0.68, 0.18, 0.12), 0.74, 0.0, 0.35),
    "华南草坪": ("grass/campus_lawn_natural_diff.jpg", "grass/Grass004_nor_gl.jpg", "grass/Grass004_rough.jpg", (0.92, 0.94, 0.86), 0.95, 0.0, 0.85),
    "花坛草": ("grass/campus_lawn_natural_diff.jpg", "grass/Grass004_nor_gl.jpg", "grass/Grass004_rough.jpg", (0.86, 0.90, 0.80), 0.94, 0.0, 0.50),
    "草坪底": ("grass/campus_lawn_natural_diff.jpg", "grass/Grass004_nor_gl.jpg", "grass/Grass004_rough.jpg", (0.90, 0.92, 0.84), 0.95, 0.0, 0.81),
    "树池泥土": ("terrain/treepit_soil_diff.jpg", "stone/concrete_floor_worn_001_nor_gl.jpg", None, (0.94, 0.90, 0.86), 0.96, 0.0, 0.65),
    "栀子叶": ("grass/campus_lawn_natural_diff.jpg", "grass/Grass004_nor_gl.jpg", "grass/Grass004_rough.jpg", (0.58, 0.76, 0.48), 0.80, 0.0, 0.45),
    "榕树叶": ("grass/campus_lawn_natural_diff.jpg", "grass/Grass004_nor_gl.jpg", "grass/Grass004_rough.jpg", (0.62, 0.80, 0.50), 0.80, 0.0, 0.45),
    "篱冠": ("grass/campus_lawn_natural_diff.jpg", "grass/Grass004_nor_gl.jpg", "grass/Grass004_rough.jpg", (0.68, 0.84, 0.54), 0.82, 0.0, 0.45),
    "粉花": ("plaster/painted_plaster_bright_diff.jpg", None, None, (0.86, 0.22, 0.36), 0.72, 0.0, 0.0),
    "香槟黄": ("plaster/painted_plaster_bright_diff.jpg", None, None, (0.94, 0.58, 0.20), 0.72, 0.0, 0.0),
    "莲花粉": ("plaster/painted_plaster_bright_diff.jpg", None, None, (0.92, 0.34, 0.62), 0.65, 0.0, 0.0),
    "低地绿": ("terrain/mountain_forest_rock_diff.jpg", "terrain/mountain_forest_rock_nor_gl.jpg", None, (0.90, 0.94, 0.84), 0.96, 0.0, 0.65),
    "远山浅色": ("terrain/mountain_forest_rock_diff.jpg", "terrain/mountain_forest_rock_nor_gl.jpg", None, (0.86, 0.90, 0.82), 0.96, 0.0, 0.70),
    "远山深色": ("terrain/mountain_forest_rock_diff.jpg", "terrain/mountain_forest_rock_nor_gl.jpg", None, (0.76, 0.82, 0.74), 0.96, 0.0, 0.75),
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


def wire_pbr(mat, diff_rel, nor_rel=None, rough_rel=None, tint=(1.0, 1.0, 1.0), rough_val=0.78, metal_val=0.0, norm_strength=0.7, alpha_clip=False, vertex_color_attr=None):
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

        color_out = diff_node.outputs["Color"]
        if any(abs(c - 1.0) > 1e-3 for c in tint):
            mix = nt.nodes.new("ShaderNodeMix")
            mix.data_type = "RGBA"
            mix.blend_type = "MULTIPLY"
            mix.location = (-160, 260)
            mix.inputs["Factor"].default_value = 1.0
            mix.inputs["B"].default_value = (*tint, 1.0)
            nt.links.new(color_out, mix.inputs["A"])
            color_out = mix.outputs["Result"]

        if vertex_color_attr:
            vcol = nt.nodes.new("ShaderNodeAttribute")
            vcol.attribute_name = vertex_color_attr
            vcol.location = (-400, 80)
            vmix = nt.nodes.new("ShaderNodeMix")
            vmix.data_type = "RGBA"
            vmix.blend_type = "MULTIPLY"
            vmix.location = (-20, 220)
            vmix.inputs["Factor"].default_value = 0.85
            nt.links.new(color_out, vmix.inputs["A"])
            nt.links.new(vcol.outputs["Color"], vmix.inputs["B"])
            color_out = vmix.outputs["Result"]

        nt.links.new(color_out, bsdf.inputs["Base Color"])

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


def wire_signage(bname: str, rel_path: str, rough_val: float = 0.35, metal_val: float = 0.05, emissive_night: bool = False):
    mat_name = f"{bname} emissive_night" if (emissive_night and "emissive_night" not in bname) else bname
    mat = bpy.data.materials.get(mat_name) or bpy.data.materials.new(mat_name)
    wire_pbr(mat, rel_path, rough_val=rough_val, metal_val=metal_val, norm_strength=0.0)
    if emissive_night and mat.use_nodes:
        nt = mat.node_tree
        bsdf = next((n for n in nt.nodes if n.type == "BSDF_PRINCIPLED"), None)
        tex_node = next((n for n in nt.nodes if n.type == "TEX_IMAGE"), None)
        if bsdf and tex_node:
            if "Emission Color" in bsdf.inputs:
                nt.links.new(tex_node.outputs["Color"], bsdf.inputs["Emission Color"])
            if "Emission Strength" in bsdf.inputs:
                bsdf.inputs["Emission Strength"].default_value = 0.22
    return mat


M = {}
for key, color in palette.items():
    bname = MAT_NAMES.get(key, "外景 · " + key)
    m = bpy.data.materials.get(bname) or bpy.data.materials.new(bname)
    m.diffuse_color = (*color, 1.0)
    if key in PBR_RECIPES:
        d, n, r, tint, rv, mv, ns = PBR_RECIPES[key]
        vcol_attr = "Col" if key in {"华南草坪", "草坪底", "红砖", "深砖", "浅赭砖", "米白", "石灰白", "浅灰", "墙板"} else None
        wire_pbr(m, d, n, r, tint=tint, rough_val=rv, metal_val=mv, norm_strength=ns, vertex_color_attr=vcol_attr)
    else:
        wire_pbr(m, None, tint=color, rough_val=0.78)
    M[key] = m

# Extra terrain & Phase 2 architectural/prop materials
for key, color, rv, mv in (
    ("远山深色", (.105, .222, .104), 0.96, 0.0),
    ("远山浅色", (.15, .272, .123), 0.96, 0.0),
    ("树池泥土", (.24, .20, .15), 0.96, 0.0),
    ("滨海水面", (.092, .248, .35), 0.18, 0.05),
    ("低地绿", (.27, .337, .176), 0.95, 0.0),
    ("镜面不锈钢", (.90, .93, .96), 0.14, 0.88),
    ("立体金字", (1.0, .78, .20), 0.22, 0.88),
    ("荷叶绿", (.14, .42, .14), 0.62, 0.0),
    ("荷花池水体", (.07, .25, .30), 0.10, 0.05),
    ("泳池水体", (.05, .54, .88), 0.08, 0.05),
    ("绿篱青", (.06, .34, .24), 0.55, 0.05),
    ("铁艺深灰", (.16, .18, .21), 0.42, 0.72),
    ("迎新棚蓝", (.07, .35, .74), 0.58, 0.0),
    ("迎新棚白", (.95, .96, .98), 0.58, 0.0),
    ("木栈道", (.46, .31, .19), 0.78, 0.0),
    ("翠竹绿", (.20, .48, .18), 0.64, 0.0),
    ("奥运蓝", (.02, .42, .76), 0.25, 0.65),
    ("奥运黄", (.94, .68, .05), 0.25, 0.65),
    ("奥运黑", (.06, .07, .08), 0.25, 0.65),
    ("薄荷绿", (.38, .74, .55), 0.42, 0.08),
    ("奥运绿", (.04, .56, .24), 0.25, 0.65),
    ("奥运红", (.86, .12, .16), 0.25, 0.65),
    ("文化红", (.76, .11, .12), 0.42, 0.12),
    ("导览绿", (.00, .56, .38), 0.46, 0.08),
    ("单车青", (.06, .72, .68), 0.36, 0.35),
    ("松园粉砖", (.72, .46, .43), 0.82, 0.0),
    ("暖木橙", (.82, .32, .08), 0.72, 0.0),
    ("中式青瓦", (.14, .40, .21), 0.36, 0.04),
    ("张拉膜白", (.94, .95, .97), 0.45, 0.0),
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

night_mat = bpy.data.materials.get("外景 · 夜景暖光灯带_Emissive_Night") or bpy.data.materials.new("外景 · 夜景暖光灯带_Emissive_Night")
night_mat.diffuse_color = (0.93, 0.82, 0.62, 1.0)
wire_pbr(night_mat, None, tint=(0.93, 0.82, 0.62), rough_val=0.5, metal_val=0.0, norm_strength=0.0)
M["夜景暖光"] = night_mat

# Smooth vertex-colored terrain material (multi-scale forest + rock PBR texture with TerrainTint slope/altitude modulation)
terrain_mat = bpy.data.materials.get("外景 · 周边山体平滑地形") or bpy.data.materials.new("外景 · 周边山体平滑地形")
terrain_mat.use_nodes = True
t_nt = terrain_mat.node_tree
t_nt.nodes.clear()
t_out = t_nt.nodes.new("ShaderNodeOutputMaterial")
t_out.location = (520, 0)
t_bsdf = t_nt.nodes.new("ShaderNodeBsdfPrincipled")
t_bsdf.location = (220, 0)
t_bsdf.inputs["Roughness"].default_value = 0.96
if "Specular IOR Level" in t_bsdf.inputs:
    t_bsdf.inputs["Specular IOR Level"].default_value = 0.08
t_nt.links.new(t_bsdf.outputs["BSDF"], t_out.inputs["Surface"])
t_uv = t_nt.nodes.new("ShaderNodeTexCoord")
t_uv.location = (-680, 120)
t_diff = t_nt.nodes.new("ShaderNodeTexImage")
t_diff.location = (-400, 220)
t_diff.image = load_img("terrain/mountain_forest_rock_diff.jpg", "sRGB")
t_nt.links.new(t_uv.outputs["UV"], t_diff.inputs["Vector"])
t_attr = t_nt.nodes.new("ShaderNodeAttribute")
t_attr.attribute_name = "TerrainTint"
t_attr.location = (-400, -40)
t_mix = t_nt.nodes.new("ShaderNodeMix")
t_mix.data_type = "RGBA"
t_mix.blend_type = "MULTIPLY"
t_mix.location = (-80, 140)
t_mix.inputs["Factor"].default_value = 0.85
t_nt.links.new(t_diff.outputs["Color"], t_mix.inputs["A"])
t_nt.links.new(t_attr.outputs["Color"], t_mix.inputs["B"])
t_nt.links.new(t_mix.outputs["Result"], t_bsdf.inputs["Base Color"])
t_nor = t_nt.nodes.new("ShaderNodeTexImage")
t_nor.location = (-400, -320)
t_nor.image = load_img("terrain/mountain_forest_rock_nor_gl.jpg", "Non-Color")
t_nt.links.new(t_uv.outputs["UV"], t_nor.inputs["Vector"])
t_nmap = t_nt.nodes.new("ShaderNodeNormalMap")
t_nmap.location = (-80, -320)
t_nmap.inputs["Strength"].default_value = 0.72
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
    "wall_sign_mingde": wire_signage("外景 · 立面字_明德楼", "signage/wall_sign_mingde.png", rough_val=0.58, metal_val=0.05),
    "wall_sign_bowen": wire_signage("外景 · 立面字_博文楼", "signage/wall_sign_bowen.png", rough_val=0.62, metal_val=0.05),
    "wall_sign_zhishan": wire_signage("外景 · 立面字_至善楼", "signage/wall_sign_zhishan.png", rough_val=0.62, metal_val=0.05),
    "sign_foreign_lang": wire_signage("外景 · 门头_外国语学院", "signage/sign_foreign_lang.png", rough_val=0.55, metal_val=0.05),
    "wall_sign_songyuan3": wire_signage("外景 · 立面字_松园3栋", "signage/wall_sign_songyuan3.png", rough_val=0.62, metal_val=0.05),
    "road_sign_yefeng": wire_signage("外景 · 蓝底路牌_椰风翠榕", "signage/road_sign_yefeng.png", rough_val=0.76, metal_val=0.0),
    "road_sign_dangui": wire_signage("外景 · 蓝底路牌_珠科丹桂", "signage/road_sign_dangui.png", rough_val=0.76, metal_val=0.0),
    "road_sign_cuirong": wire_signage("外景 · 蓝底路牌_珠科翠榕", "signage/road_sign_cuirong.png", rough_val=0.76, metal_val=0.0),
    "campus_map_green": wire_signage("外景 · 东门绿底导览牌", "signage/campus_map_green.png", rough_val=0.68, metal_val=0.0),
    "bus_stop_board": wire_signage("外景 · 智慧校园巴士站点牌", "signage/bus_stop_board.png", rough_val=0.38, metal_val=0.05),
    "canteen_shanxiangyuan": wire_signage("外景 · 门头_膳香园", "signage/canteen_shanxiangyuan.png", rough_val=0.38, metal_val=0.08, emissive_night=True),
    "canteen_zhiweiyuan": wire_signage("外景 · 门头_知味园", "signage/canteen_zhiweiyuan.png", rough_val=0.38, metal_val=0.08, emissive_night=True),
    "shop_yibaijia": wire_signage("外景 · 商铺_益百家超市", "signage/shop_yibaijia.png", rough_val=0.35, metal_val=0.05, emissive_night=True),
    "shop_baozhe": wire_signage("外景 · 商铺_爆蔗甘蔗茶", "signage/shop_baozhe.png", rough_val=0.35, metal_val=0.05, emissive_night=True),
    "shop_mcdonalds": wire_signage("外景 · 商铺_麦当劳", "signage/shop_mcdonalds.png", rough_val=0.30, metal_val=0.10, emissive_night=True),
    "shop_tastien": wire_signage("外景 · 商铺_塔斯汀", "signage/shop_tastien.png", rough_val=0.35, metal_val=0.05, emissive_night=True),
    "shop_alittle": wire_signage("外景 · 商铺_一点点", "signage/shop_alittle.png", rough_val=0.35, metal_val=0.05, emissive_night=True),
    "shop_shengke": wire_signage("外景 · 商铺_盛客超市", "signage/shop_shengke.png", rough_val=0.35, metal_val=0.05, emissive_night=True),
    "sign_hongyi": wire_signage("外景 · 立面字_弘毅楼", "signage/sign_hongyi_building.png", rough_val=0.45, metal_val=0.10),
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
    "grass": ("grass/campus_lawn_natural_diff.jpg", "grass/Grass004_nor_gl.jpg", "grass/Grass004_rough.jpg", (0.90, 0.92, 0.84), 0.95, 0.0, 0.85),
    "concrete": ("plaster/painted_plaster_bright_diff.jpg", "stone/concrete_floor_worn_001_nor_gl.jpg", "stone/concrete_floor_worn_001_rough.jpg", (0.86, 0.86, 0.82), 0.80, 0.0, 0.45),
    "trim": ("paving/Terrazzo013_diff.jpg", "paving/Terrazzo013_nor_gl.jpg", "paving/Terrazzo013_rough.jpg", (0.90, 0.87, 0.80), 0.78, 0.0, 0.50),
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
        vcol_attr = "Col" if bm_name == "grass" else None
        wire_pbr(bm_mat, d, n, r, tint=tint, rough_val=rv, metal_val=mv, norm_strength=ns, vertex_color_attr=vcol_attr)

MAT_TILE_M = {
    "外景 · 红砖": 2.4, "外景 · 深砖": 2.4, "外景 · 浅赭砖": 2.4,
    "外景 · 米白": 4.0, "外景 · 石灰白": 4.0, "外景 · 浅灰": 4.0, "外景 · 墙板": 4.0, "外景 · 檐口": 3.0,
    "外景 · 水泥台基": 2.8, "外景 · 石板路": 2.4, "外景 · 水磨石": 2.4, "外景 · 混凝土路缘": 2.5, "外景 · 水岸石": 2.5,
    "外景 · 青灰瓦": 2.4, "外景 · 陶瓦": 2.4, "外景 · 暖屋面": 3.5, "外景 · 灰屋面": 3.5, "外景 · 退台屋面": 3.5,
    "外景 · 冷灰金属": 3.0, "外景 · 黑灰立柱": 3.0, "外景 · 金属格栅": 2.5,
    "外景 · 玻璃窗_Emissive_Window": 3.2, "外景 · 通透蓝幕墙窗_Emissive_Window": 4.2,
    "外景 · 华南草坪": 3.55, "外景 · 花坛草": 10.0, "外景 · 草坪底": 3.82, "外景 · 树池泥土": 1.6,
    "外景 · 周边山体平滑地形": 78.0,
    "外景 · 低地绿": 32.0, "外景 · 远山浅色": 38.0, "外景 · 远山深色": 42.0, "外景 · 滨海水面": 25.0,
    "外景 · 球场绿": 12.0, "外景 · 场道红": 12.0, "外景 · 标线白": 4.0, "外景 · 标线黄": 4.0,
    "road": 6.0, "walk": 2.4, "stripe": 4.0, "shore": 2.8, "grass": 3.66,
    "concrete": 2.8, "trim": 2.4, "steel": 3.0, "water": 16.0,
}


def campus_paving(key,rgb,rows,tile,stagger=False):
    import numpy as np
    size=512
    y,x=np.indices((size,size))
    cell=size/rows
    if stagger:x=x+((y//cell)%2)*cell
    w=cell*(2 if stagger else 1)
    gap=(x%w<1.8)|(y%cell<1.8)
    rng=np.random.default_rng(rows)
    value=1+rng.normal(0,.009,x.shape)+rng.normal(0,.026,(rows+1,rows+1))[(y//cell).astype(int),(x//w).astype(int)]
    value[gap]*=.81
    pixels=np.ones((size,size,4),np.float32)
    pixels[:,:,:3]=value[:,:,None]*rgb
    if stagger:pixels[:,:,:3][y<6]=(.68,.63,.54)
    img=bpy.data.images.new(key,size,size,alpha=False)
    img.pixels.foreach_set(pixels.ravel())
    img.pack()
    m=bpy.data.materials.new(key)
    m.use_nodes=True
    nt=m.node_tree
    shader=next(node for node in nt.nodes if node.type=='BSDF_PRINCIPLED')
    tex=nt.nodes.new('ShaderNodeTexImage')
    tex.image=img
    nt.links.new(tex.outputs[0],shader.inputs['Base Color'])
    shader.inputs['Roughness'].default_value=.78
    M[key]=m
    MAT_TILE_M[m.name]=tile

campus_paving('暖灰方砖',(.51,.477,.42),8,2.8)
campus_paving('陶红步砖',(.626,.379,.290),16,2.56,True)
campus_paving('广场浅灰板',(.49,.48,.456),5,4.5)
campus_paving('池岸防滑砖',(.862,.844,.781),6,2.4)
campus_paving('升旗台红石',(.35,.105,.078),5,3.2)
for key,rgb in [('缘顶',(.74,.697,.61)),('缘侧',(.33,.30,.255)),('土缝',(.085,.062,.037)),
                ('踏石',(.61,.576,.51)),('踢石',(.25,.23,.206)),('阶沿',(.048,.045,.042)),('石灰涂白',(.86,.85,.76)),('王椰灰干',(.235,.201,.158)),('环纹',(.145,.128,.11)),('嫩叶球',(.34,.49,.065))]:
    m=bpy.data.materials.new(key)
    wire_pbr(m,None,tint=rgb)
    M[key]=m

def clipped_shrub(batch,p,z,r,h,mat):
    rows=9
    verts=[]
    faces=[]
    for i in range(rows+1):
        t=-1.43+i*2.86/rows
        for j in range(16):
            a=j*pi/8
            verts.append((p.x+r*cos(t)*cos(a),p.y+r*cos(t)*sin(a),z+h*sin(t)))
            if i:
                b=(i-1)*16
                k=(j+1)%16
                faces.append((b+j,b+k,b+k+16,b+j+16))
    faces.extend([tuple(reversed(range(16))),tuple(range(rows*16,rows*16+16))])
    batch.append(verts,faces,mat)

def warm_asphalt():
    import numpy as np
    mat=bpy.data.materials.get("road")
    if not mat or not mat.use_nodes:return
    for node in mat.node_tree.nodes:
        if node.type!='TEX_IMAGE' or not node.image or 'asphalt_02_diff' not in node.image.name:continue
        img=node.image.copy()
        pix=np.empty(len(img.pixels),np.float32)
        img.pixels.foreach_get(pix)
        pix.reshape(-1,4)[:,:3]+=(.025,.018,.012)
        img.pixels.foreach_set(pix)
        img.update()
        img.pack()
        node.image=img
warm_asphalt()

def sunny_lawn():
    # Suppress repeated low Fourier peaks; preserve the blades as near detail.
    import numpy as np
    shared=None
    for mat in (M['华南草坪'],M['草坪底'],M['花坛草'],bpy.data.materials.get('grass')):
        if not mat:continue
        for node in mat.node_tree.nodes:
            if node.type=='NORMAL_MAP':node.inputs['Strength'].default_value=.19
            if node.type!='TEX_IMAGE' or not node.image or 'lawn_natural' not in node.image.name:continue
            if shared is None:
                shared=node.image.copy()
                shared.scale(256,256)
                pix=np.empty(len(shared.pixels),np.float32)
                shared.pixels.foreach_get(pix)
                lawn=pix.reshape(256,256,4)[:,:,:3]
                lum=lawn.mean(axis=2)
                f=np.fft.fftfreq(256)*256
                freq=np.hypot(f[:,None],f)
                blade=np.fft.ifft2(np.fft.fft2(lum)*(1-np.exp(-(freq/29)**2))).real
                lawn[:]=np.array([.481,.613,.33])*(1+np.clip(blade*2.15,-.19,.19))[:,:,None]
                shared.pixels.foreach_set(pix)
                shared.update()
                shared.pack()
            node.image=shared
sunny_lawn()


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

    def step(self,p,u,n,w,d,top,base=.02):
        self.block(p,u,w,d,top-base-.023,base,'踢石')
        self.block(p,u,w,d,.023,top-.023,'踏石')
        self.block(p+n*(d/2-.0225),u,w,.045,.014,top-.008,'阶沿')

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
    for sa, sb, nn, w_len, is_front in (
        (c + u * u0 + s_dir * s_front, c + u * u1 + s_dir * s_front, s_dir, u1 - u0, True),
        (c + u * u1 + s_dir * s_back, c + u * u0 + s_dir * s_back, n_dir, u1 - u0, False),
    ):
        uu = (sb - sa).normalized()
        b.wall_box(sa, uu, nn, -0.25, w_len + 0.25, -0.02, 0.25, 0.04, 1.0, "水泥台基")
        b.wall_box(sa, uu, nn, -0.35, w_len + 0.35, -0.04, 0.45, z_m_top - 0.35, z_m_top + 0.85, "红砖")
        b.wall_box(sa, uu, nn, -0.40, w_len + 0.40, -0.06, 0.50, z_m_top + 0.85, z_m_top + 0.98, "石灰白")

        if is_front:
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
                b.wall_box(sa, uu, nn, mx - 0.07, mx + 0.07, 0.08, 0.34, 1.05, z_m_top - 0.55, "窗框")
                b.wall_box(sa, uu, nn, mx - 0.04, mx + 0.04, 0.24, 0.42, 1.05, z_m_top - 0.55, "冷灰金属")
            spans = ((0.4, a1 - 0.85), (a2 + 0.85, w_len - 0.4))
        else:
            # Rear facade facing Bowen/2nd Teaching Bldg (03.jpg): continuous rhythmic red-brick piers & horizontal window bands, no glass atrium
            c_mid = w_len * 0.5
            b.wall_box(sa, uu, nn, c_mid - 5.2, c_mid + 5.2, -0.02, 0.52, 0.95, z_m_top, "红砖")
            for fl in range(1, 7):
                fz = 1.15 + fl * 3.52
                on_wall(b, sa, uu, nn, c_mid - 2.2, c_mid + 2.2, fz, fz + 1.85, "玻璃", 0.54)
            spans = ((0.4, c_mid - 5.2), (c_mid + 5.2, w_len - 0.4))

        for side_x1, side_x2 in spans:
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
                # Stepped chamfered vertical red-brick pilaster (base pier + narrow outer rib)
                b.wall_box(sa, uu, nn, px - 0.30, px + 0.30, -0.02, 0.34, 0.95, z_m_top, "红砖")
                b.wall_box(sa, uu, nn, px - 0.20, px + 0.20, 0.32, 0.48, 0.95, z_m_top, "红砖")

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
            b.wall_box(sa, uu, nn, px - 0.28, px + 0.28, -0.02, 0.32, 13.84, z_m_top, "红砖")
            b.wall_box(sa, uu, nn, px - 0.18, px + 0.18, 0.30, 0.44, 13.84, z_m_top, "红砖")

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
                        ext.block(b_ctr + u * rx + s_dir * (bs_len * 0.44), u, 0.58, 0.58, 0.42, z_w_top + 1.98, "水岸石")
                        ext.block(b_ctr + u * rx - s_dir * (bs_len * 0.44), u, 0.58, 0.58, 0.42, z_w_top + 1.98, "水岸石")
            else:
                n_ribs = max(4, int(bs_len / 4.2))
                for r_i in range(n_ribs):
                    rs = (r_i / max(1, n_ribs - 1) - 0.5) * (bs_len - 1.6)
                    ext.block(b_ctr + s_dir * rs, u, bu_len * 0.90, 0.36, 0.38, z_w_top + 2.08, "石灰白")
                    if r_i % 2 == 0:
                        ext.block(b_ctr + s_dir * rs + u * (bu_len * 0.45), u, 0.42, 0.42, 2.08, z_w_top, "石灰白")
                        ext.block(b_ctr + s_dir * rs - u * (bu_len * 0.45), u, 0.42, 0.42, 2.08, z_w_top, "石灰白")
                        ext.block(b_ctr + s_dir * rs + u * (bu_len * 0.45), u, 0.58, 0.58, 0.42, z_w_top + 1.98, "水岸石")
                        ext.block(b_ctr + s_dir * rs - u * (bu_len * 0.45), u, 0.58, 0.58, 0.42, z_w_top + 1.98, "水岸石")

    # Front Main Entrance Portal, Glass Atrium Mullion Accent, Nameplate, Dark-Grey Granite Steps & 3 Flagpoles (图21-22)
    front_portal = c + s_dir * s_front
    ext.block(front_portal + s_dir * 2.1, u, 20.0, 4.2, 0.50, 4.9, "石灰白")
    for p_x in (-8.8, -4.4, 4.4, 8.8):
        ext.block(front_portal + u * p_x + s_dir * 3.7, u, 0.52, 0.52, 4.9, 0.20, "石灰白")
    # Crisp central full-height blue-green glass curtain wall frame above entrance (图21-22)
    on_wall(ext, front_portal - u * 9.6 + s_dir * 0.18, u, s_dir, 0.0, 19.2, 5.4, 21.8, "通透蓝玻璃", 0.08)
    for m_x in (-9.6, -6.4, -3.2, 0.0, 3.2, 6.4, 9.6):
        ext.block(front_portal + u * m_x + s_dir * 0.26, u, 0.18, 0.20, 16.4, 5.4, "冷灰金属")
    for m_z in (8.8, 12.2, 15.6, 19.0):
        ext.block(front_portal + s_dir * 0.26, u, 19.4, 0.18, 0.16, m_z, "冷灰金属")
    ext.block(front_portal + s_dir * 0.36, u, 19.6, 0.10, 0.14, 5.30, "夜景暖光")
    for na_x in (-9.75, 9.75):
        ext.block(front_portal + u * na_x + s_dir * 0.36, u, 0.12, 0.10, 16.4, 5.4, "夜景暖光")
    sign_b.add_sign(front_portal + s_dir * 4.35 + Vector((0, 0, 5.25)), s_dir, 4.8, 1.5, SIGN_MATS["nameplate_library"])

    # West entrance terrace, grand 7-step staircase & portico facing Bowen Building (二教)
    rear_portal = c + s_dir * s_back
    ext.block(rear_portal + n_dir * 2.1, u, 16.0, 4.2, 0.44, 4.9, "石灰白")
    for p_x in (-6.8, -2.4, 2.4, 6.8):
        ext.block(rear_portal + u * p_x + n_dir * 3.6, u, 0.46, 0.46, 4.0, 0.90, "石灰白")
    ext.block(rear_portal + n_dir * 4.5, u, 34.0, 9.0, 0.90, 0.03, "水磨石")
    for j in range(7):
        ext.step(rear_portal+n_dir*(9.675+j*1.35),u,n_dir,26,1.35,.93-j*.112)
    for side in (-1,1):
        p=rear_portal+u*(side*13.2)
        for k in range(7):
            ext.block(p+n_dir*(9.675+k*1.35),u,.4,1.35,1.08-k*.112,.025,'缘侧')
            ext.block(p+n_dir*(9.675+k*1.35),u,.43,1.35,.06,1.105-k*.112,'缘顶')

    plaza = Batch()
    plaza.orig = c.copy()
    plaza.block(c + s_dir * 14.0, u, 68.0, 37.0, 0.90, 0.03, "广场浅灰板")
    # Far LOD is hidden with the library exterior, not baked into the permanent plaza.
    for j in range(16):
        ext.step(c+s_dir*(32.8+j*.6),u,s_dir,55,.6,.966-j*.050375)
    plaza.block(c + s_dir * 55.0, u, 62.0, 26.0, 0.14, 0.02, "广场浅灰板")
    def site(x,y):return c+u*x+s_dir*y
    # The west plaza ends before the first edge of Zijin Road.
    plaza.block(site(0,-67.7),u,152,51,.115,.03,'广场浅灰板')
    for side in (-1,1):
        for y in (-58,-80):
            for j in range(20):
                p=site(side*(12+2.65*j),y)
                plaza.strip(p-s_dir*2.7,p+s_dir*2.7,.095,.155,'标线白')
            for j in (-1,1):
                plaza.strip(site(side*12,y+j*2.7),site(side*62.35,y+j*2.7),.09,.155,'标线白')
        for tier in range(3):
            for lo,hi in ((9.5,20),(33,72.5)) if side>0 else ((9.5,33),(46,72.5)):
                p=site(side*(lo+hi)*.5,-87.2-tier*1.35)
                plaza.block(p,u,hi-lo,1.33,.28+tier*.16,.14,'华南草坪')
                plaza.block(p,u,hi-lo-.2,1.14,.46,.41+tier*.16,'花坛草')
        for j in range(5):
            if j==(1 if side>0 else 2):continue
            start=7+13*j
            for z in (.29,1.26):
                plaza.block(site(side*(start+6),-92),u,12,.069,.075,z,'石灰涂白')
            for k in range(49):
                p=site(side*(start+k*.25),-92)
                major=k%12==0
                plaza.block(p,u,.093 if major else .038,.067,1.17,.146,'石灰涂白')
                if major:plaza.block(p+n_dir*.041,u,.065,.022,.66,.46,'奥运蓝')
        for y in (14,26):
            p=site(19*side,y)
            plaza.block(p,u,4.4,4.4,.47,.93,'水岸石')
            plaza.block(p,u,3.89,3.89,.05,1.4,'树池泥土')
            plaza.circular(p,.15,1.45,3.1,'王椰灰干',12)
            clipped_shrub(plaza,p,4.86,2.18,1.85,"花坛草")
        for j in range(7):
            plaza.circular(site(5.16*side,54.3+.56*j),.043,.48,1.11,'镜面不锈钢',10)
        for z in (1.18,1.56):plaza.block(site(5.16*side,56),s_dir,3.58,.072,.075,z,'镜面不锈钢')
    for j in range(3):
        w,d,z=12-j*.72,6.1-j*.72,.16+j*.15
        plaza.block(site(0,56),u,w,d,.12,z,'升旗台红石')
        plaza.block(site(0,56),u,w,d,.03,z+.12,'踏石')
        for sign in (-1,1):
            plaza.block(site(0,56+sign*(d/2-.023)),u,w,.045,.013,z+.143,'阶沿')
            plaza.block(site(sign*(w/2-.023),56),u,.045,d-.1,.013,z+.143,'阶沿')
    for fp_i, fp_h in ((-1, 13.0), (0, 14.8), (1, 13.0)):
        fp_pos = c + s_dir * 56.0 + u * (fp_i * 2.8)
        plaza.circular(fp_pos, 0.55, 0.61, 0.35, "混凝土路缘", 12)
        plaza.circular(fp_pos, 0.08, 0.92, fp_h, "镜面不锈钢", 10)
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
    for cl_i in range(230):
        ang = pond_rng.uniform(0, 2 * pi)
        rad = pond_rng.uniform(0.12, 0.92)
        pu = 92.0 * rad * sin(ang)
        ps = 127.0 + 42.0 * rad * cos(ang)
        if any(((pu - iu) / (rx * 1.05)) ** 2 + ((ps - is_pos) / (ry * 1.05)) ** 2 < 1.0 for iu, is_pos, rx, ry, _ in island_specs):
            continue
        lp = c + s_dir * ps + u * pu
        for pad_i in range(5):
            pp = lp + Vector((pond_rng.uniform(-1.9, 1.9), pond_rng.uniform(-1.9, 1.9), 0.0))
            leaf_z = pond_rng.uniform(0.09, 0.18)
            plaza.circular(pp, pond_rng.uniform(0.42, 0.88), leaf_z, 0.025, "荷叶绿", 10)
            if (cl_i + pad_i) % 2 == 0 and pad_i < 2:
                stem_h = pond_rng.uniform(0.18, 0.34)
                plaza.circular(pp, 0.028, leaf_z, stem_h, "荷叶绿", 5)
                plaza.circular(pp, pond_rng.uniform(0.16, 0.26), leaf_z + stem_h, pond_rng.uniform(0.16, 0.24), "莲花粉", 7)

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
    # 1:1 East Gate Globe Flowerbed: 4 iconic triangular granite landscape boulders + circular granite bollards + manicured hedge bed (图04-08)
    for b_idx, (lat_off, fwd_off, bw, bd, bh) in enumerate((
        (-2.15, 4.05, 0.92, 0.62, 0.78),
        (-0.72, 4.28, 1.04, 0.68, 0.94),
        (0.72, 4.28, 1.04, 0.68, 0.94),
        (2.15, 4.05, 0.92, 0.62, 0.78),
    )):
        bp = e + dir_east * fwd_off + right_eg * lat_off
        # Stepped triangular-pyramid granite boulder (wide chamfered base + tapered apex)
        eg_b.block(bp, right_eg, bw, bd, bh * 0.42, 0.24, "水岸石")
        eg_b.pyramid_roof(bp, right_eg, bw * 0.96, bd * 0.92, 0.24 + bh * 0.42, bh * 0.68, "水岸石")
    # Dense manicured low green hedge ring inside flowerbed + floral accents
    for j in range(36):
        t = 2 * pi * j / 36
        hp = e + Vector((cos(t) * 3.95, sin(t) * 3.95, 0.0))
        eg_b.circular(hp, 0.46, 0.22, 0.44, "榕树叶" if j % 2 == 0 else "篱冠", 7)
        if j % 2 == 0:
            pf = e + Vector((cos(t) * 4.28, sin(t) * 4.28, 0.0))
            eg_b.circular(pf, 0.16, 0.34, 0.12, "粉花" if j % 4 != 0 else "香槟黄", 6)
    # Perimeter spherical granite bollards outside the circular granite curb (图04-08)
    for j in range(18):
        t = 2 * pi * j / 18
        sp = e + Vector((cos(t) * 5.35, sin(t) * 5.35, 0.0))
        eg_b.circular(sp, 0.24, 0.04, 0.16, "混凝土路缘", 8)
        eg_b.circular(sp, 0.22, 0.20, 0.30, "水岸石", 8)

    u_eg = Vector((-0.8660254, 0.5, 0.0))
    n_eg = Vector((0.5, 0.8660254, 0.0))
    eg_b.block(e - u_eg * 14.0, u_eg, 34.0, 56.0, 0.04, 0.01, "水磨石")

    # 1:1 Red Circular-Medallion Cultural Sculpture Wall & Emerald-Green Campus Map Board beside East Gate Avenue (图01-02)
    sc_base = e + u_eg * 11.5 + n_eg * 11.2
    sc_u = u_eg
    sc_n = -n_eg  # faces south-east toward East Gate Avenue & incoming visitors
    # Red trapezoidal plinth
    eg_b.block(sc_base, sc_u, 7.6, 0.92, 0.56, 0.04, "文化红")
    eg_b.block(sc_base, sc_u, 7.2, 0.72, 0.18, 0.60, "文化红")
    # Left vertical red plaque column
    eg_b.block(sc_base - sc_u * 3.15, sc_u, 0.78, 0.26, 3.05, 0.72, "文化红")
    eg_b.block(sc_base - sc_u * 3.15 + sc_n * 0.14, sc_u, 0.56, 0.06, 2.72, 0.88, "立体金字")
    # 6 circular red lattice medallions in 2 rows x 3 columns + interlocking rings
    for row_i, z_mid in enumerate((1.55, 2.75)):
        for col_i, x_off in enumerate((-1.45, 0.35, 2.15)):
            mp = sc_base + sc_u * x_off + Vector((0, 0, z_mid))
            eg_b.torus_ring(mp, sc_n, 0.54, 0.085, "文化红", seg_u=18, seg_v=6)
            eg_b.torus_ring(mp, sc_n, 0.32, 0.055, "立体金字", seg_u=14, seg_v=5)
            eg_b.block(mp, sc_u, 0.96, 0.08, 0.07, z_mid - 0.035, "文化红")
            eg_b.block(mp, sc_u, 0.07, 0.08, 0.96, z_mid - 0.48, "文化红")
    # Interlocking steel/red top tie bar
    eg_b.block(sc_base + sc_u * 0.35, sc_u, 4.9, 0.14, 0.12, 3.36, "文化红")

    # Emerald-green Campus Map Board with Red Left Side-Pillar (图01-02)
    map_p = e + u_eg * 5.2 + n_eg * 12.6
    eg_b.block(map_p, sc_u, 3.1, 0.52, 0.22, 0.04, "水岸石")
    eg_b.block(map_p - sc_u * 1.32, sc_u, 0.32, 0.26, 2.38, 0.26, "文化红")
    eg_b.block(map_p + sc_u * 1.28, sc_u, 0.16, 0.18, 2.24, 0.26, "导览绿")
    eg_b.block(map_p + sc_u * 0.06, sc_u, 2.52, 0.16, 1.56, 0.88, "导览绿")
    sign_b.add_sign(map_p + sc_u * 0.06 + sc_n * 0.11 + Vector((0, 0, 1.66)), sc_n, 2.38, 1.44, SIGN_MATS["campus_map_green"], double_sided=True, depth=0.06)

    # Thick manicured continuous green hedge & shrub strips flanking Zhuke Avenue (图03, 16)
    for seg_k in range(14):
        dist_a = 15.0 + seg_k * 5.4
        for side_n in (-11.8, 12.4):
            hp = e + u_eg * dist_a + n_eg * side_n
            eg_b.block(hp, u_eg, 5.2, 1.55, 0.72, 0.04, "榕树叶")
            eg_b.block(hp, u_eg, 4.9, 1.25, 0.34, 0.74, "篱冠")
            if seg_k % 2 == 0:
                eg_b.circular(hp + n_eg * (0.45 if side_n > 0 else -0.45), 0.32, 0.85, 0.26, "粉花" if seg_k % 4 == 0 else "香槟黄", 6)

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
        # 明德楼 (第一教学楼) 1:1 Alignment (图17-19): light-cream ceramic tile main facade + red brick accents + upper-left end-wall signage + wall AC units
        lake_a = Vector((-47.8, -419.7))
        lake_q = Vector((-31.6, -281.0))
        lu = (lake_q - lake_a).normalized()
        ln = Vector((-0.99, 0.12)).normalized()
        lm = (lake_a + lake_q) * 0.5
        for fl in range(4):
            fz = 0.9 + fl * 3.55
            b.wall_box(lake_a, lu, ln, 10.0, 92.0, 0.14, 0.88, fz + 2.85, fz + 3.40, "米白")
            b.wall_box(lake_a, lu, ln, 10.0, 92.0, 0.16, 0.94, fz + 2.68, fz + 2.88, "红砖")
        for c_i in range(18):
            cx = 10.0 + c_i * (82.0 / 17.0)
            b.wall_box(lake_a, lu, ln, cx - 0.26, cx + 0.26, 0.14, 0.90, 0.04, 14.8, "米白" if c_i % 3 != 0 else "红砖")
            if c_i % 2 == 1 and c_i < 16:
                for fl in range(1, 4):
                    ac_p = (lake_a + lu * (cx + 1.8) + ln * 0.55).to_3d() + Vector((0.0, 0.0, 1.35 + fl * 3.55))
                    ac_louver_anchors.append((ac_p, atan2(ln.y, ln.x)))
        additions.block(lm - ln * 6.5, lu, 82.0, 7.5, 3.2, roofz, "米白")
        # Prominent upper-left light-cream ceramic tile end-wall block + 5-line crisp signage (图17-19)
        end_w_pos = lake_q - lu * 8.0 + ln * 0.48
        additions.block(end_w_pos, lu, 16.4, 0.86, roofz + 2.4, 0.04, "石灰白")
        sign_b.add_sign(
            end_w_pos.to_3d() + ln.to_3d() * 0.50 + Vector((0.0, 0.0, roofz - 1.2)),
            ln,
            11.4,
            5.7,
            SIGN_MATS["wall_sign_mingde"],
            depth=0.08,
        )
        sign_b.add_sign(Vector((-40.5, -350.3, 4.9)), ln, 4.2, 1.35, SIGN_MATS["nameplate_mingde"])

    elif key == 633679400:
        # 博文楼 (第二教学楼) 1:1 Alignment (图13-15): towering terracotta red-brick stair tower + recessed balcony glass/railings + small square punch windows + top two-column signage
        la = Vector((20.3, -128.9))
        lq = Vector((64.9, -18.5))
        lu = (lq - la).normalized()
        ln = Vector((-0.93, 0.37)).normalized()
        llen = (lq - la).length
        tw_pos = la + lu * (llen * 0.44) + ln * 1.15
        tw_h = roofz + 6.8
        additions.block(tw_pos, lu, 13.4, 4.6, tw_h, 0.04, "红砖")
        additions.block(tw_pos, lu, 13.8, 5.0, 0.42, tw_h, "混凝土路缘")
        # Stacked recessed vertical balcony glass + horizontal white railings on left/center of tower (图13-15)
        on_wall(additions, tw_pos - lu * 2.2 + ln * 2.32, lu, ln, -3.4, 1.6, 1.4, tw_h - 5.0, "通透蓝玻璃", 0.05)
        for fl in range(5):
            rz = 1.4 + fl * 3.1
            additions.block(tw_pos - lu * 3.1 + ln * 2.40, lu, 5.2, 0.16, 0.14, rz, "石灰白")
            additions.block(tw_pos - lu * 3.1 + ln * 2.44, lu, 5.2, 0.08, 0.08, rz + 0.92, "冷灰金属")
            # 3 columns of small square punch windows on right side of red-brick stair tower (图13-15)
            for sq_i in range(3):
                sx = 1.8 + sq_i * 1.35
                on_wall(additions, tw_pos + lu * sx + ln * 2.32, lu, ln, -0.34, 0.34, rz + 0.95, rz + 1.65, "玻璃", 0.05)
                additions.block(tw_pos + lu * sx + ln * 2.36, lu, 0.78, 0.14, 0.08, rz + 0.88, "窗框")
        # Top wide two-column crisp white signage across red-brick tower (图13-15)
        sign_b.add_sign(
            tw_pos.to_3d() + ln.to_3d() * 2.38 + Vector((0.0, 0.0, tw_h - 2.35)),
            ln,
            11.8,
            4.4,
            SIGN_MATS["wall_sign_bowen"],
            depth=0.08,
        )

        wh_pos = la + lu * 5.2 + ln * 0.85
        wh_h = roofz + 4.8
        additions.block(wh_pos, lu, 11.2, 2.2, wh_h, 0.04, "石灰白")
        additions.block(wh_pos - lu * 2.6 + ln * 0.8, lu, 2.4, 0.9, 2.6, wh_h - 4.2, "黑灰立柱")
        sign_b.add_sign(Vector((41.8, -73.7, 4.8)) + ln.to_3d() * 0.65, ln, 4.2, 1.35, SIGN_MATS["nameplate_bowen"])

    elif key == 1306620026:
        # 至善楼 (第三教学楼) 1:1 Alignment (图10-12): warm cream-beige facade + terracotta-brick right stair wing + top-right signage + burgundy 外国语学院 entrance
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
            b.wall_box(sa, su, sn, fx - 0.28, fx + 0.28, 0.20, 1.75, 0.04, roofz + 0.9, "石灰白" if f_i > 3 else "浅赭砖")
        b.wall_box(sa, su, sn, 0.0, slen, 0.16, 1.85, roofz + 0.4, roofz + 0.9, "浅赭砖")
        # Upper-right terracotta-brick stair wing + 5-line crisp 至善楼 signage (图10-12)
        zs_wing = sa + su * 10.5 + sn * 1.15
        additions.block(zs_wing, su, 14.2, 2.4, roofz + 2.4, 0.04, "浅赭砖")
        additions.block(zs_wing, su, 14.6, 2.7, 0.36, roofz + 2.4, "石灰白")
        sign_b.add_sign(
            zs_wing.to_3d() + sn.to_3d() * 1.28 + Vector((0.0, 0.0, roofz - 1.2)),
            sn,
            10.8,
            5.4,
            SIGN_MATS["wall_sign_zhishan"],
            depth=0.08,
        )
        # Ground-floor left recessed entrance: burgundy 外国语学院 / SCHOOL OF FOREIGN LANGUAGES (图10-11)
        fl_pos = sa + su * 28.5 + sn * 1.82
        additions.block(fl_pos, su, 9.2, 1.2, 0.42, 4.95, "米白")
        sign_b.add_sign(
            fl_pos.to_3d() + sn.to_3d() * 0.65 + Vector((0.0, 0.0, 4.15)),
            sn,
            6.8,
            2.25,
            SIGN_MATS["sign_foreign_lang"],
            depth=0.06,
        )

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
            # Bamboo grove moved after CampusClearance to avoid overlapping roads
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
        # 1:1 知味园 / 第一饭堂 (27.jpg): 暖褐色井字格梁大悬挑屋盖 + 7根通高棕色圆柱 + 通透蓝玻璃幕墙 + 麦当劳/塔斯汀/一点点/盛客底商 + 坡道 + 侧面空调外机排架
        cn = Vector((0.996, 0.09)).normalized()
        wings = [
            (Vector((-450.1, -764.4)), Vector((-445.2, -821.4)), True),   # South/right wing (McDonald's on right)
            (Vector((-459.0, -684.5)), Vector((-453.5, -740.4)), False),  # North/left wing (Tastien/1点点/盛客)
        ]
        for ca, cq, is_south_wing in wings:
            cu = (cq - ca).normalized()
            cl = (cq - ca).length
            cm = (ca + cq) * 0.5
            roof_d = 8.4
            roof_h = roofz - 0.15
            # 2-3 story translucent blue glass curtain wall + light aluminum spandrel bands + black mullions
            on_wall(b, ca, cu, cn, 0.6, cl - 0.6, 3.6, roof_h - 0.4, "通透蓝玻璃", 0.10)
            for sp_z in (3.55, 6.25, 8.95, roof_h - 0.45):
                if sp_z < roof_h - 0.15:
                    additions.block(cm + cn * 0.16, cu, cl - 0.4, 0.24, 0.28, sp_z, "冷灰金属")
            n_mul = max(10, int(cl / 2.8))
            for m_i in range(n_mul + 1):
                mx = (m_i / n_mul - 0.5) * (cl - 1.2)
                additions.block(cm + cu * mx + cn * 0.15, cu, 0.09, 0.14, roof_h - 3.8, 3.6, "黑灰立柱")

            # Massive cantilevered warm-brown waffle/coffered grid roof + 7 full-height brown cylindrical columns (27.jpg)
            rc_p = cm + cn * (roof_d * 0.52)
            # Top roof slab + perimeter fascia
            additions.block(rc_p, cu, cl + 2.4, roof_d + 0.6, 0.36, roof_h + 0.48, "暖木橙")
            # Coffered waffle grid beams underneath
            for gx in range(11):
                bx = (gx / 10.0 - 0.5) * (cl + 1.4)
                additions.block(rc_p + cu * bx, cu, 0.32, roof_d + 0.2, 0.52, roof_h - 0.04, "暖木橙")
            for gy in (-0.34, 0.0, 0.34, 0.48):
                additions.block(rc_p + cn * (gy * roof_d), cu, cl + 2.2, 0.34, 0.52, roof_h - 0.04, "暖木橙")
            # 7 full-height warm-brown cylindrical columns supporting front overhang
            n_cols = 7
            for k in range(n_cols):
                cx = (k / (n_cols - 1) - 0.5) * (cl - 2.4)
                col_p = cm + cu * cx + cn * (roof_d * 0.86)
                additions.circular(col_p, 0.38, 0.22, roof_h - 0.22, "暖木橙", 14)
                additions.circular(col_p, 0.48, 0.04, 0.22, "水岸石", 12)

            # Granite base terrace + 3 steps + stainless-handrail accessibility ramp
            additions.block(cm + cn * (roof_d * 0.55), cu, cl + 2.4, roof_d + 1.6, 0.26, 0.04, "水磨石")
            for st_i in range(3):
                additions.step(cm+cn*(roof_d+.85+st_i*.36),cu,cn,cl+2.4,.36,.28-st_i*.06)
            ramp_c = cm + cu * (cl * 0.28 if is_south_wing else -cl * 0.28) + cn * (roof_d + 1.4)
            additions.block(ramp_c, cu, 6.2, 1.45, 0.22, 0.04, "水磨石")
            for r_s in (-0.65, 0.65):
                for p_k in range(4):
                    rp = ramp_c + cu * (-2.6 + p_k * 1.7) + cn * r_s
                    additions.circular(rp, 0.03, 0.26, 0.88, "冷灰金属", 6)
                additions.block(ramp_c + cn * r_s, cu, 6.0, 0.05, 0.05, 1.12, "冷灰金属")

            # Ground-floor commercial storefronts (0.28m - 3.55m)
            if is_south_wing:
                # Right bay: Black-fascia McDonald's campus store (27.jpg)
                mc_w = 15.5
                mc_c = cm + cu * (cl * 0.5 - mc_w * 0.5 - 1.2)
                additions.block(mc_c + cn * 0.32, cu, mc_w, 0.45, 1.05, 2.55, "黑灰立柱")
                on_wall(b, mc_c - cu * (mc_w * 0.5), cu, cn, 0.4, mc_w - 0.4, 0.28, 2.52, "通透蓝玻璃", 0.16)
                for mx_i in range(6):
                    additions.block(mc_c + cu * (-mc_w * 0.46 + mx_i * (mc_w * 0.92 / 5.0)) + cn * 0.20, cu, 0.08, 0.12, 2.26, 0.28, "黑灰立柱")
                # 3D yellow golden arch M accent in front window + PIL black McDonald's fascia lightbox
                for dx_m in (-0.32, 0.32):
                    additions.block(mc_c + cu * (mc_w * 0.18 + dx_m) + cn * 0.30, cu, 0.14, 0.08, 1.45, 0.45, "标线黄")
                additions.block(mc_c + cu * (mc_w * 0.18) + cn * 0.30, cu, 0.80, 0.08, 0.16, 1.85, "标线黄")
                mc_sp = mc_c + cn * 0.60
                sign_b.add_sign(Vector((mc_sp.x, mc_sp.y, 3.08)), cn, 9.2, 0.96, SIGN_MATS["shop_mcdonalds"], double_sided=False, depth=0.10)
            else:
                # Left wing: Red-header campus shops (塔斯汀 / 一点点 / 盛客超市)
                shop_specs = [
                    (-cl * 0.30, "shop_tastien"),
                    (0.0, "shop_alittle"),
                    (cl * 0.30, "shop_shengke"),
                ]
                for sx_off, s_mat_key in shop_specs:
                    sc_p = cm + cu * sx_off
                    additions.block(sc_p + cn * 0.32, cu, 11.5, 0.42, 0.98, 2.55, "文化红")
                    on_wall(b, sc_p - cu * 5.6, cu, cn, 0.3, 10.9, 0.28, 2.52, "通透蓝玻璃", 0.16)
                    sp_p = sc_p + cn * 0.58
                    sign_b.add_sign(Vector((sp_p.x, sp_p.y, 3.04)), cn, 7.6, 0.88, SIGN_MATS[s_mat_key], double_sided=False, depth=0.10)

        # Main 知味园 · 第一饭堂 sign + dense AC outdoor unit racks on side white wall (27.jpg)
        zw_sp = Vector((-447.6, -792.9)) + cn * 7.8
        sign_b.add_sign(Vector((zw_sp.x, zw_sp.y, roofz - 0.1)), cn, 6.2, 1.45, SIGN_MATS["canteen_zhiweiyuan"], double_sided=True, depth=0.12)
        side_ac_base = Vector((-445.2, -821.4)) - cn * 6.0
        for row_k in range(2):
            for col_k in range(5):
                ac_p = side_ac_base - cn * (col_k * 2.6)
                additions.block(ac_p, -cn, 1.35, 0.65, 0.95, 1.2 + row_k * 3.1, "冷灰金属")
                additions.block(ac_p, -cn, 1.45, 0.72, 0.12, 1.1 + row_k * 3.1, "黑灰立柱")

    elif key == 1306711848:
        # 1:1 膳香园 / 新饭 (26.jpg): 1层高挑红砖主体 + 规整竖向黑框高窗 + 12根米白色斜方柱支撑大悬挑平屋檐 + 4级深灰花岗岩台阶 + 右侧坡道（面向六教）
        wa = Vector((360.9, 480.0))
        wq = Vector((415.7, 572.5))
        wu = (wq - wa).normalized()
        wn = Vector((0.860, -0.510)).normalized()
        wl = (wq - wa).length
        wm = (wa + wq) * 0.5
        # Red-brick facade + regular tall vertical black-framed windows (26.jpg)
        n_win = 24
        for w_i in range(n_win):
            wx = 2.6 + w_i * ((wl - 5.2) / n_win)
            on_wall(b, wa, wu, wn, wx, wx + 1.85, 1.15, roofz - 1.15, "通透蓝玻璃", 0.08)
            b.wall_box(wa, wu, wn, wx - 0.08, wx + 0.04, 0.04, 0.16, 1.15, roofz - 1.15, "黑灰立柱")
            b.wall_box(wa, wu, wn, wx + 1.81, wx + 1.93, 0.04, 0.16, 1.15, roofz - 1.15, "黑灰立柱")
            b.wall_box(wa, wu, wn, wx - 0.08, wx + 1.93, 0.04, 0.16, 2.85, 2.95, "黑灰立柱")
            b.wall_box(wa, wu, wn, wx - 0.08, wx + 1.93, 0.04, 0.16, 4.35, 4.45, "黑灰立柱")
            b.wall_box(wa, wu, wn, wx - 0.10, wx + 1.95, 0.0, 0.22, 1.03, 1.15, "水岸石")
        # Massive forward-cantilevered thick cream-white flat roof eave (米白, 1.15m thick, 9.2m deep)
        eave_c = wm + wn * 4.55
        additions.block(eave_c, wu, wl + 3.2, 9.2, 1.15, roofz - 0.62, "米白")
        additions.block(eave_c + wn * 4.56, wu, wl + 3.25, 0.12, 0.16, roofz + 0.50, "冷灰金属")
        # 12 outward-slanted cream-white square columns (26.jpg)
        for k in range(12):
            cx = (k / 11.0 - 0.5) * (wl - 2.8)
            p_bot = (wm + wu * cx + wn * 6.35).to_3d() + Vector((0, 0, 0.52))
            p_top = (wm + wu * cx + wn * 8.15).to_3d() + Vector((0, 0, roofz - 0.60))
            additions.slanted_column(p_bot, p_top, wu, 0.58, 0.58, "米白")
        # 4 full-width dark-grey granite steps + right-side accessibility ramp with stainless handrails (26.jpg)
        additions.block(wm + wn * 4.7, wu, wl + 3.2, 9.6, 0.48, 0.04, "水磨石")
        for st_i in range(4):
            additions.step(wm+wn*(9.55+st_i*.42),wu,wn,wl+3.2,.42,.48-st_i*.1)
        ramp_p = wq - wu * 2.6 + wn * 7.8
        additions.block(ramp_p, wu, 5.2, 1.55, 0.36, 0.04, "水磨石")
        for r_s in (-0.70, 0.70):
            for pk in range(4):
                additions.circular(ramp_p + wu * (-2.1 + pk * 1.4) + wn * r_s, 0.03, 0.40, 0.88, "冷灰金属", 6)
            additions.block(ramp_p + wn * r_s, wu, 4.6, 0.05, 0.05, 1.24, "冷灰金属")
        # The independent Hero owns the entrance name. Keep adjacent shop lightboxes.
        for sh_off, sh_key in ((-wl * 0.28, "shop_yibaijia"), (wl * 0.28, "shop_baozhe")):
            sh_p = wm + wu * sh_off + wn * 0.32
            sign_b.add_sign(Vector((sh_p.x, sh_p.y, 4.95)), wn, 5.4, 0.96, SIGN_MATS[sh_key], double_sided=False, depth=0.10)

    dorm_plate_map = {
        665161078: "nameplate_mei1",
        665161077: "nameplate_mei2",
        665161076: "nameplate_mei3",
        665161075: "nameplate_mei4",
        665161074: "nameplate_mei5",
    }
    if key in dorm_plate_map:
        end_edges = [ed for ed in facade_edges(body, min_len=8.0) if 12.0 <= (ed[1] - ed[0]).length <= 24.0]
        target_pt = Vector((-147.6, 31.0))
        pick = max(end_edges, key=lambda ed: ed[2].dot((target_pt - (ed[0] + ed[1]) * 0.5).normalized())) if end_edges else front_edge
        ea, eq, en = pick
        em = (ea + eq) * 0.5
        plates = SignBatch()
        plates.add_sign(Vector((em.x, em.y, roofz - 2.6)) + en.to_3d() * 0.42, en, 3.6, 1.8, SIGN_MATS[dorm_plate_map[key]])
        plate = plates.finish(f"梅园楼牌 · {key}",entrances)
        plate["facade_for_osm"] = key
    elif key == 1469345101:
        # 松园 3 栋 1:1 Alignment (图23): dusty-pink brick stair tower + top 松园 3 栋 sign + glass canopy + white slanted bicycle shed
        add_landmark_details._songyuan3_done = True
        st_pos = p + n * 0.65
        additions.block(st_pos, u, 8.6, 2.2, roofz + 1.8, 0.04, "松园粉砖")
        additions.block(st_pos, u, 9.0, 2.5, 0.32, roofz + 1.8, "石灰白")
        sign_b.add_sign(Vector((st_pos.x, st_pos.y, roofz - 1.1)) + n.to_3d() * 1.18, n, 4.6, 2.85, SIGN_MATS["wall_sign_songyuan3"], depth=0.08)
        # Ground-floor glass entrance canopy
        additions.block(p + n * 2.2, u, 7.2, 2.8, 0.14, 3.6, "通透蓝玻璃")
        for sx in (-3.2, 3.2):
            additions.circular(p + u * sx + n * 3.3, 0.10, 0.04, 3.6, "冷灰金属", 8)
        # White slanted bicycle shed in front of dorm (图23)
        sh_p = p + u * 11.5 + n * 5.2
        additions.block(sh_p, u, 11.0, 3.4, 0.12, 2.55, "石灰白")
        for sx in (-4.8, 0.0, 4.8):
            additions.circular(sh_p + u * sx - n * 1.2, 0.08, 0.04, 2.55, "冷灰金属", 8)
            additions.circular(sh_p + u * sx + n * 1.2, 0.07, 0.04, 2.30, "冷灰金属", 8)


# ==============================================================================
# Build All 92 OSM Buildings (Lean Modular Facades + 8 Landmarks)
# ==============================================================================
OFFICIAL_NAME_MAP = {
    20125186: "国际交流中心（学术交流中心）",
    20125182: "健康学院",
    1306711852: "观海亭南", 1306711853: "观海亭北",
    1469345099: "桂松南连廊", 1469345100: "桂松北连廊",
    1469345085: "教工宿舍（A/B区）",
    1469345086: "教工宿舍（A/B区）",
    1469345087: "教工宿舍（A/B区）",
    1469345088: "教工宿舍（A/B区）",
    1469345089: "教师公寓（教②）",
    1469345090: "教师公寓（教①）",
    1306711849: "雅韵楼（音乐舞蹈学院）",
    1306711839: "吉林大学研究生院（卓越工程师学院）",
    1469350849: "游泳馆",
    1314976476: "知行楼（继续教育学院）",
    1469350840: "怀德楼（机电工程实训楼，西段）",
    1469350841: "怀德楼（机电工程实训楼，东翼）",
    665161078: "梅园1栋", 665161077: "梅园2栋", 665161076: "梅园3栋",
    665161075: "梅园4栋", 665161074: "梅园5栋", 665161073: "梅园6栋",
    665161079: "榕园1栋", 665161080: "榕园2栋", 665161081: "榕园3栋", 665161082: "榕园4栋",
    20125287: "榕园5栋", 20125286: "榕园6栋", 20125285: "榕园7栋",
    20125284: "榕园8栋", 20125283: "榕园9栋", 20125282: "榕园10栋",
    665161088: "榕园11栋", 665161087: "榕园12栋", 665161086: "榕园13栋", 665161089: "榕园14栋",
    665161072: "桂园1栋", 665161071: "桂园2栋", 665161066: "桂园3栋", 665161065: "桂园4栋",
    635574388: "桂园5栋", 665161068: "桂园6栋", 665161069: "桂园7栋（含卫生服务中心）",
    1469345103: "松园1栋", 1469345102: "松园2栋", 1469345101: "松园3栋",
    1015267948: "康园1栋", 1015267949: "康园2栋",
    1015267950: "竹园1栋", 1015267951: "竹园2栋", 1469350845: "竹园3栋",
    1314976408: "竹园4栋", 1314976407: "竹园5栋", 1314976406: "竹园6栋",
    1314976405: "竹园7栋", 1314976404: "竹园8栋", 1314976409: "竹园9栋", 1314976410: "竹园10栋",
    **{tid: "教师公寓（东北片区 教③–教⑫组团）" for tid in range(1469350851, 1469350861)},
}

FACADE = {
    20125294: ("红砖主体、竖向壁柱、玻璃中庭与侧翼屋顶花架", ["05", "06"], "library"),
    9241371: ("浅米白瓷砖立面、红砖横带与左上端墙挂字", ["18"], "lightlecture"),
    633679400: ("砖红色主体、楼梯塔和白色端墙", ["19"], "lecture"),
    1306620026: ("浅石材竖向列柱外廊与红砖框架", ["20"], "lightlecture"),
    1306620025: ("红砖框架和楼板水平带", ["22"], "lecture"),
    20125290: ("红砖与浅石材外墙，保留测图内院", ["23"], "lightlecture"),
    20125195: ("国学院教学楼（正心楼）沿水人字坡屋顶与红砖木廊", ["21", "07"], "chinese"),
    20125186: ("国际交流中心（学术交流中心）中式合院（橙红木门楼+对称双山墙）", ["08", "09", "07"], "chinese"),
    20125182: ("健康学院中式青瓦坡顶教学楼", ["07"], "chinese"),
    1469345086: ("教工宿舍（A/B区）红砖青瓦坡顶小楼", ["07"], "chinese"),
    1469345087: ("教工宿舍（A/B区）红砖青瓦坡顶小楼", ["07"], "chinese"),
    1469345056: ("五层翘角飞檐木构观景塔", ["09", "21"], "pagoda"),
    170277511: ("大跨度弧形金属拱顶、暖黄橙红撞色立面与奥运五环", ["28", "17"], "sport"),
    170640776: ("知味园（第一饭堂）：暖褐色井字格梁大悬挑屋盖、7根通高棕色圆柱、蓝玻璃幕墙与麦当劳/塔斯汀/一点点/盛客底商", ["27"], "canteen"),
    1306711848: ("膳香园（新饭）：1层高挑红砖主体、12根米白色斜方柱支撑大悬挑平屋檐、4级花岗岩台阶与益百家/爆蔗商铺", ["26"], "canteen_glass"),
    1306711849: ("雅韵楼（音乐舞蹈学院）：黄棕线脚和浅赭砖外墙", ["25"], "art"),
    1314976476: ("知行楼（继续教育学院）七层白色框架与底商", [], "lightlecture"),
    1306711852: ("观海亭：石质基座+暖木橙立柱+石栏木凳+双层翘角青瓦攒尖顶", [], "pavilion"),
    1306711853: ("观海亭：石质基座+暖木橙立柱+石栏木凳+双层翘角青瓦攒尖顶", [], "pavilion"),
    1306711839: ("吉林大学研究生院（卓越工程师学院）：米白+红砖四合院建筑，东侧附设弧形前场广场与既有绿地", ["吉林大学研究生院"], "lightlecture"),
    20125196: ("浅色石材立面、水平遮阳挑檐与底层柱廊", [], "lightlecture"),
    1469350840: ("怀德楼（机电工程实训楼，西段）橙红砖主体与凹窗立面", ["24", "sup_aerial_30"], "huaide"),
    1469350841: ("怀德楼（机电工程实训楼，东翼）橙红砖主体、中央4层高塔楼与薄荷绿入口幕墙", ["24", "sup_aerial_30"], "huaide"),
    1469350846: ("田径场西侧看台配套功能房（红砖+浅灰金属檐口）", ["17"], "sport_annex"),
    1469350847: ("田径场西侧看台配套功能房（红砖+浅灰金属檐口）", ["17"], "sport_annex"),
    1469350848: ("田径场西侧看台配套功能房（红砖+浅灰金属檐口）", ["17"], "sport_annex"),
    1469345085: ("教工宿舍（A/B区）红砖墙与中式青瓦坡顶", ["07"], "chinese"),
    1469345088: ("教工宿舍（A/B区）红砖墙与中式青瓦坡顶", ["07"], "chinese"),
    226145683: ("西南/生活区红砖米白校园配套房（凹窗套+雨棚+女儿墙压顶）", [], "campus_aux"),
    226145685: ("西南/生活区红砖米白校园配套房（凹窗套+雨棚+女儿墙压顶）", [], "campus_aux"),
    1469350849: ("游泳馆：红砖基座、四角楼梯塔、二楼双50m露天池", [], "lightlecture"),
    1469350850: ("西南/生活区红砖米白校园配套房（凹窗套+雨棚+女儿墙压顶）", [], "campus_aux"),
    1469345099: ("校园有顶风雨连廊/小亭（通透立柱+顶棚+长凳）", [], "shelter"),
    1469345100: ("校园有顶风雨连廊/小亭（通透立柱+顶棚+长凳）", [], "shelter"),
    1469350844: ("校园有顶风雨连廊/小亭（通透立柱+顶棚+长凳）", [], "shelter"),
    1469350888: ("广场四角歇山小亭/风雨连廊（通透立柱+顶棚+长凳）", [], "shelter"),
    1469350889: ("广场四角歇山小亭/风雨连廊（通透立柱+顶棚+长凳）", [], "shelter"),
    1469350890: ("广场四角歇山小亭/风雨连廊（通透立柱+顶棚+长凳）", [], "shelter"),
    1469350891: ("广场四角歇山小亭/风雨连廊（通透立柱+顶棚+长凳）", [], "shelter"),
}

bay_lookup = {
    "generic": ("米白", "暖屋面", 4.5),
    "dorm": ("米白", "暖屋面", 4.2),
    "library": ("红砖", "退台屋面", 3.85),
    "lecture": ("红砖", "暖屋面", 4.25),
    "lightlecture": ("石灰白", "暖屋面", 3.95),
    "chinese": ("红砖", "中式青瓦", 4.25),
    "pagoda": ("红砖", "青灰瓦", 3.45),
    "pavilion": ("暖木橙", "中式青瓦", 4.0),
    "shelter": ("暖木橙", "中式青瓦", 3.6),
    "sport": ("墙板", "冷灰金属", 6.1),
    "sport_annex": ("红砖", "冷灰金属", 4.0),
    "campus_aux": ("红砖", "暖屋面", 4.0),
    "canteen": ("米白", "暖木橙", 4.9),
    "canteen_glass": ("红砖", "米白", 4.6),
    "art": ("浅赭砖", "暖屋面", 4.1),
    "huaide": ("红砖", "石灰白", 5.2),
}

build = [obj for obj in scene.objects if obj.get("osm_id")]
course_stats = Counter()
refs = []
building_fronts = {}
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
    "canteen_glass": Vector((562, 468)),
    "sport": Vector((-183, -943)),
}

lib_ob = next(obj for obj in build if obj["osm_id"] == 20125294)
reconstruct_library_solid(lib_ob)

ac_louver_anchors = []      # (world_pos_3d, yaw_rad) for instanced dorm AC louver grilles
hvac_anchors = []           # (world_pos_3d, yaw_rad, scale_f) for instanced rooftop HVAC units
cooling_tower_anchors = []  # (world_pos_3d, yaw_rad) for instanced rooftop cooling towers

DORM_SETBACK = {
    # road-normal affine setbacks, fixed inland edge; service 435018948/9 and canteen spur
    20125284: (.995523779,.024916602,.861303322,-16.226655,90.324643),
    20125283: (.998492519,.009910084,.934851752,-7.112103,46.754507),
    665161089: (.967873822,-.070677591,.844509300,42.281779,93.019913),
}
gate_graphics={key:wire_signage('南一门 · '+key,str(ROOT/'renders_stage4_9'/(key+'.png'))) for key in ('south','seven','lawson','zhixing')}
for body in build:
    key = int(body["osm_id"])
    name = OFFICIAL_NAME_MAP.get(key, body.name.split(" · ")[0])
    # No individual door numbers inferred for the northeast or A/B groups.
    corner = (1469350851 <= key <= 1469350860 or 1469345085 <= key <= 1469345090
              or key in (1469345101,1469345102,1469345103,1306711852,1306711853,1469345099,1469345100))
    if key in DORM_SETBACK:
        aa,ab,bb,dx,dy=DORM_SETBACK[key]
        mw=body.matrix_world.copy()
        for vert in body.data.vertices:
            x,y,z=mw @ vert.co
            vert.co=mw.inverted() @ Vector((aa*x+ab*y+dx,ab*x+bb*y+dy,z))
        body.data.update()
    if corner:
        # Keep the unique key inside Blender 4.5's 63-byte ID limit.
        label="东北教师公寓" if 1469350851<=key<=1469350860 else name
        body.name=f"{label} · {key}"
    dorm_lod = name.startswith(("梅园","桂园","榕园","竹园","康园"))
    ac_start,hvac_start=len(ac_louver_anchors),len(hvac_anchors)
    note, pics, style = FACADE.get(
        key,
        ("未完成逐栋立面核对", [], "dorm" if (name.startswith(("宿舍", "兰园", "梅", "榕园", "桂园", "松园", "竹园", "康园", "教师公寓")) or "dormitory" in str(body.get("osm_name", ""))) else "generic"),
    )
    if key == 1306711848:
        # 新饭（膳香园）实景为单层高挑建筑，压缩顶部顶点至 6.8m 单层高度
        for v in body.data.vertices:
            if v.co.z > 1.0:
                v.co.z = 6.84
        body.data.update()
        body["height_m"] = 6.8
        body["height_basis"] = "field check (1 floor)"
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

    if key in (1469350846,1469350847,1469350848):
        # Keep the surveyed rear wall and share a flat bearing line with the stand.
        mw=body.matrix_world.copy()
        inv=mw.inverted()
        top=6.26 if key==1469350846 else 5.56
        for v in body.data.vertices:
            q=mw@v.co
            if q.x>-774:q.x=-770.55
            if q.z>1:q.z=top
            v.co=inv@q
        body.data.update()
        body.data.materials[0]=M['红砖']
        body.data.materials[1]=M['水岸石']
        body['height_m']=top-.04
        body['height_basis']='west grandstand service rooms'
        body.name='西看台配套房 · '+str(key)
        trim=Batch()
        trim.orig=body.location.copy()
        for a,b,n in facade_edges(body):
            if n.x>.75:continue
            L=(b-a).length
            u=(b-a).normalized()
            trim.block((a+b)/2+n*.12,u,L,.34,.19,top-.19,'石灰白')
            count=max(1,round(L/4.1))
            for j in range(count):
                q=a+u*(L*(j+.5)/count)
                door=n.x<-.8 and j==count//2
                trim.block(q+n*.05,u,min(2.5,L/count*.78),.13,2.96 if door else 1.42,.1 if door else 1.64,'玻璃')
                trim.block(q+n*.13,u,.07,.06,2.96 if door else 1.42,.1 if door else 1.64,'冷灰金属')
        trim.finish('西看台后勤窗廊 '+str(key),facades)
        course_stats['建筑外墙施工']+=1
        course_stats['外观照片已匹配']+=1
        refs.append(dict(osm_id=key,name=body.name,height_m=body['height_m'],height_basis=body['height_basis'],photos=['02','03','04'],feature=note,type=style))
        continue

    if key==1314976476:
        body.name='知行楼（继续教育学院） · 1314976476'
        body['osm_name']=name
        body['height_m']=24.5
        body['height_basis']='7 storeys, photo estimate'
        mw=body.matrix_world.copy()
        ring=[(mw@v.co).xy for v in body.data.vertices if (mw@v.co).z>1]
        for v in body.data.vertices:
            q=mw@v.co
            if q.z>1:
                q.z=24.54
                v.co=mw.inverted()@q
        body.data.update()
        body.data.materials[0]=M['石灰白']
        body.data.materials[1]=M['暖屋面']
        edges=facade_edges(body,min_len=.8)
        center=body.location.xy
        facing=(lakes.get(style,center+Vector((0,-1)))-center).normalized()
        front=max(edges,key=lambda r:(r[1]-r[0]).length*(.45+max(0,r[2].dot(facing))))
        building_fronts[key]=(body,front,edges,style,name)
        facade=Batch()
        facade.orig=body.location.copy()
        for a,b in zip(ring,ring[1:]+ring[:1]):
            u=(b-a).normalized()
            n=Vector((u.y,-u.x))
            if n.dot((a+b)/2-body.location.xy)<0:n=-n
            L=(b-a).length
            m=(a+b)/2
            count=round(L/4.3)
            bay=L/count
            def part(x,y,w,d,z,h,mat):
                facade.block(a+u*x+n*y,u,w,d,h,z,mat)
            part(L/2,.08,L,.2,.14,3.6,'玻璃')
            part(L/2,.37,L+.55,.94,3.56,.32,'石灰白')
            for j in range(count):
                x=(j+.5)*bay
                part(x,.25,.13,.33,.12,3.36,'冷灰金属')
                part(x-bay/2,.34,.32,.77,.05,24.45,'石灰白')
                for f in range(6):
                    z=3.87+f*3.4
                    part(x,.1,bay-.14,.22,z+.56,2.22,'玻璃')
                    for dx in (-.86,0,.86):part(x+dx,.25,.087,.16,z+.56,2.22,'窗框')
                    part(x,.24,bay,.14,z+2.28,.088,'窗框')
                    part(x,.33,bay,.74,z,.54,'石灰白')
                    part(x,.32,bay,.7,z+2.78,.6,'米白')
                    if j%3==1:
                        part(x+.98,.47,1.38,.35,z+.37,2.68,'浅灰')
                        for k in range(10):part(x+.98,.68,1.26,.17,z+.58+.23*k,.092,'窗框')
                part(x,.39,bay,.98,24.15,.42,'石灰白')
                if j%2==0:part(x,.0,.32,5.4,24.42,.34,'石灰白')
            part(L/2,-2.5,L,.31,24.43,.32,'石灰白')
            if n.y<-.8:
                for x,keyname,w in ((12,'seven',15),(31,'lawson',16),(L*.52,'zhixing',14)):
                    q=m+u*(x-L/2)+n*.89
                    sign_batch.add_sign((*q,3.15),n,w,1.03,gate_graphics[keyname])
                part(L*.52,1.52,15,3.24,3.9,.24,'浅灰')
                for k in range(3):
                    facade.step(m+u*L*.02+n*(3.4+k*.42),u,n,14,.42,.51-k*.12)
        facade.finish('知行楼 · 窗廊百叶与商业裙房',facades)
        refs.append(dict(osm_id=key,name=name,height_m=24.5,height_basis=body['height_basis'],photos=['04','05','06'],feature=note,type='education'))
        course_stats['建筑外墙施工']+=1
        continue

    if key == 1469350849:
        # Rebuild 游泳馆 (1469350849) as north entrance/changing annex + open-air twin 50m blue swimming pools
        mw_inv = body.matrix_world.inverted()
        bm_sp = bmesh.new()
        ax0, ax1, ay0, ay1, az0, az1 = -681.1, -643.3, -879.4, -863.2, 0.04, 8.64
        corners_w = [
            Vector((ax0, ay0, az0)), Vector((ax1, ay0, az0)), Vector((ax1, ay1, az0)), Vector((ax0, ay1, az0)),
            Vector((ax0, ay0, az1)), Vector((ax1, ay0, az1)), Vector((ax1, ay1, az1)), Vector((ax0, ay1, az1)),
        ]
        vs = [bm_sp.verts.new(mw_inv @ p) for p in corners_w]
        faces_idx = [(0, 3, 2, 1), (4, 5, 6, 7), (0, 1, 5, 4), (1, 2, 6, 5), (2, 3, 7, 6), (3, 0, 4, 7)]
        for fi, f_idx in enumerate(faces_idx):
            f = bm_sp.faces.new([vs[k] for k in f_idx])
            f.material_index = 1 if fi == 1 else 0
        bm_sp.normal_update()
        bm_sp.to_mesh(body.data)
        bm_sp.free()
        body.data.materials.clear()
        body.data.materials.append(M["红砖"])
        body.data.materials.append(M["暖屋面"])
        body["height_m"] = 8.6
        body["height_basis"] = "field check (open-air pool + north annex)"

        sp_fac = Batch()
        sp_fac.orig = Vector((-662.2, -871.3, 0.0))
        sp_ent = Batch()
        sp_ent.orig = Vector((-662.2, -871.3, 0.0))
        sp_deck = Batch()
        sp_deck.orig = Vector((-662.2, -908.7, 0.0))

        ux = Vector((1.0, 0.0))
        vy = Vector((0.0, 1.0))
        # Two-storey distant annex. Keep the deck in 09: 04 is purged during sports replacement.
        sp_ent.block(Vector((-662.2,-871.3)),ux,39.2,17.6,.24,8.47,'石灰白')
        for side in (-1,1):
            for floor in (0,4.3):
                for j in range(10):
                    sp_fac.block(Vector((-679.3+j*3.8,-871.3+side*8.15)),ux,3.3,.16,2.54,floor+1,'玻璃')
        # Temporary sports footprint for the existing clearance / vegetation masks.
        footprint=Batch()
        footprint.block(Vector((-662.4,-909.6)),ux,78.4,60.4,.22,.02,'水岸石')
        footprint.finish('场地 · 泳池净空范围',next(c for c in campus.children if c.name.startswith('04 ·')))
        center=Vector((-662.4,-909.6))
        sp_deck.block(center,ux,78.4,60.4,4.24,0,'红砖')
        sp_deck.block(center,ux,78.4,60.4,.06,4.24,'池岸防滑砖')
        for axis,n,L,offset in [(ux,vy,78.4,30.2),(vy,ux,60.4,39.2)]:
            for side in (-1,1):
                outward=n*side
                mid=center+outward*offset
                bays=round(L/4)
                for z in (.56,3.41,4.13):sp_deck.block(mid,axis,L,.22,.135,z,'石灰白')
                for j in range(bays):
                    x=L*((j+.5)/bays-.5)
                    entry=axis==vy and abs(x-28)<1.6
                    h=3.29 if entry else 2.52
                    q=mid+axis*x
                    sp_deck.block(q+outward*.06,axis,L/bays-.34,.1,h,3.34-h,'玻璃')
                    for k in (-2,-1,0,1,2):
                        sp_deck.block(q+axis*(L/bays-.34)*k/4+outward*.13,axis,.092,.13,h,3.34-h,'石灰白')
                    sp_deck.block(q+outward*.14,axis,L/bays-.34,.095,.082,2.85,'石灰白')
                    if entry:sp_deck.block(q+outward*.72,axis,4,1.5,.16,3.48,'石灰白')
                intervals=[(-L/2+1.3,L/2-1.3)] if axis==vy else ([(-39.2,-19.6),(19.6,39.2)] if side==1 else [(-39.2,39.2)])
                for a,b in intervals:
                    p=mid+axis*((a+b)/2)-outward*.16
                    for z,w,h,m in [(4.3,.31,.8,'红砖'),(5.10,.39,.065,'石灰白'),(5.32,.055,.05,'标线白'),(5.53,.065,.055,'标线白')]:
                        sp_deck.block(p,axis,b-a,w,h,z,m)
                    count=round((b-a)/1.65)
                    for j in range(count+1):
                        sp_deck.circular(p+axis*((b-a)*(j/count-.5)),.035,5.16,.415,'标线白',6)
        water_bm=bmesh.new()
        for px in (-681.2,-645.8):
            pc=Vector((px,-908.7))
            sp_deck.block(pc,ux,25,50,.028,4.31,'奥运蓝')
            for i in range(8):
                x=(i-3.5)*3.125
                sp_deck.block(pc+ux*x,vy,46,.21,.015,4.34,'黑灰立柱')
                for side in (-1,1):
                    q=pc+ux*x+vy*side*25.74
                    sp_deck.block(q,ux,.61,.56,.56,4.58,'石灰白')
                    sp_deck.block(q,ux,.79,.76,.1,5.14,'奥运蓝')
                    for seg in ('bc','abged','abgcd','fgbc','afgcd','afgecd','abc','abcdefg')[i]:
                        dx,dy={'a':(0,.16),'b':(.1,.08),'c':(.1,-.08),'d':(0,-.16),'e':(-.1,-.08),'f':(-.1,.08),'g':(0,0)}[seg]
                        sp_deck.block(q-ux*dx*side+vy*.292*side,ux,.04 if dx else .22,.028,.16 if dx else .036,4.84+dy,'奥运蓝')
            for i in range(1,8):
                for j in range(50):
                    sp_deck.block(pc+ux*((i-4)*3.125)+vy*(j-24.5),vy,.972,.085,.085,4.522,'场道红' if j<5 or j>=45 else ('标线白' if j%2 else '奥运蓝'))
            for side in (-1,1):
                for axis,n,dist,L in ((ux,vy,25,26),(vy,ux,12.5,50)):
                    for off,w,h,m in ((.19,.38,.31,'陶瓦'),(.52,.28,.28,'池岸防滑砖')):
                        sp_deck.block(pc+n*(side*(dist+off)),axis,L,w,h,4.3,m)
                for end in (-20,20):
                    q=pc+ux*side*12.45+vy*end
                    for k in (-.32,.32):
                        for dx in (-.17,.59):sp_deck.circular(q+ux*side*dx+vy*k,.037,4.32,1.03,'镜面不锈钢',8)
                        sp_deck.block(q+ux*.21*side+vy*k,ux,.82,.075,.075,5.32,'镜面不锈钢')
                    for z in (4.5,4.76):sp_deck.block(q-ux*.17*side,vy,.64,.06,.05,z,'镜面不锈钢')
            water_bm.faces.new([water_bm.verts.new((px+x,-908.7+y,4.55)) for x,y in ((-12.5,-25),(12.5,-25),(12.5,25),(-12.5,25))])

        water_bm.normal_update()
        water_me = bpy.data.meshes.new("水体 · 游泳馆双泳池")
        water_bm.to_mesh(water_me)
        water_bm.free()
        water_me.materials.append(M["泳池水体"])
        water_ob = bpy.data.objects.new("水体 · 游泳馆双泳池", water_me)
        grounds.objects.link(water_ob)
        apply_metric_tangent_uv(water_ob)

        sp_fac.finish("游泳馆 · 窗框与层间线 1469350849", facades)
        sp_ent.finish("游泳馆 · 屋面和入口外构 1469350849", entrances)
        sp_deck.finish("游泳馆 · 二楼双池甲板与红砖基座",grounds)

        course_stats["建筑外墙施工"] += 1
        course_stats["外观照片已匹配"] += 1
        refs.append({
            "osm_id": key, "name": name, "height_m": 8.6, "height_basis": body.get("height_basis"),
            "photos": pics, "feature": note, "type": "open_pool",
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
    building_fronts[key] = (body, front, edges, style, name)

    floor_count = max(1, round(height / (3.16 if style == "dorm" else 3.8)))
    if style == "sport":
        floor_count = 2
    elif style == "canteen_glass":
        floor_count = 1
    floor_step = (height - 0.95) / floor_count
    roofz = 0.04 + height

    for a, q, n in edges:
        length = (q - a).length
        u = (q - a).normalized()
        mid = (a + q) / 2
        is_front = (a, q, n) == front

        if (height > 5.5 or style in {"campus_aux", "sport_annex"}) and style not in {"pavilion", "shelter"}:
            b.wall_box(a, u, n, -0.18, length + 0.18, -0.02, 0.18, 0.04, 0.90, "水泥台基")
            eave_mat = "石灰白" if style in {"lightlecture", "canteen"} else "米白" if style in {"dorm", "lecture", "generic", "art", "campus_aux"} else "冷灰金属" if style in {"sport", "sport_annex"} else "檐口"
            if style not in {"chinese", "pagoda"}:
                eave_out = 0.72 if style == "sport_annex" else 0.48
                b.wall_box(a, u, n, -0.42, length + 0.42, -0.05, eave_out, roofz - 0.28, roofz + 0.05, eave_mat)
                parapet_mat = "红砖" if style in {"lecture", "sport_annex", "campus_aux"} else "米白" if style in {"dorm", "generic", "art"} else "石灰白" if style == "lightlecture" else wall
                b.wall_box(a, u, n, -0.26, length + 0.26, -0.02, 0.26, roofz + 0.05, roofz + 0.80, parapet_mat)
                # Parapet stone coping cap (女儿墙压顶石材线条)
                b.wall_box(a, u, n, -0.34, length + 0.34, -0.06, 0.36, roofz + 0.80, roofz + 0.95, "水岸石")

        if (not (length > 3.1 and (height > 6.0 or style in {"campus_aux", "sport_annex"}))) or style in {"pagoda", "pavilion", "shelter"}:
            continue

        corner_mat = "米白" if style == "dorm" and length <= 25 else "红砖" if style in {"lecture", "chinese", "sport", "sport_annex", "campus_aux"} else "石灰白" if style == "lightlecture" else wall
        b.wall_box(a, u, n, -0.32, 0.32, -0.02, 0.34, 0.88, roofz, corner_mat)
        b.wall_box(a, u, n, length - 0.32, length + 0.32, -0.02, 0.34, 0.88, roofz, corner_mat)

        # Vertical rainwater downspouts (竖向雨水落水管) tucked cleanly into facade corner niche
        if height > 7.5 and length > 10.0 and style not in {"pagoda"}:
            b.wall_box(a, u, n, 0.34, 0.44, 0.01, 0.11, 0.20, roofz - 0.12, "冷灰金属")
            b.wall_box(a, u, n, length - 0.44, length - 0.34, 0.01, 0.11, 0.20, roofz - 0.12, "冷灰金属")

        if style in {"dorm", "generic"}:
            is_long_dorm = (style == "dorm" and length > 25.0)
            pil_xs = []
            if is_long_dorm:
                n_pil = max(4, round(length / 4.8))
                for p_i in range(1, n_pil):
                    px = length * p_i / n_pil
                    pil_xs.append(px)
                    b.wall_box(a, u, n, px - 0.22, px + 0.22, -0.02, 0.66, 0.88, roofz, "红砖")
                # Ground-floor red-brick colonnade piers (10.jpg, 11.jpg)
                for p_i in range(0, n_pil + 1, 2):
                    px = length * p_i / n_pil
                    b.wall_box(a, u, n, px - 0.28, px + 0.28, 0.0, 0.60, 0.04, 0.92, "红砖")
            elif style == "generic" and length > 10.0:
                n_pil = max(3, round(length / 5.5))
                for p_i in range(1, n_pil):
                    px = length * p_i / n_pil
                    pil_xs.append(px)
                    b.wall_box(a, u, n, px - 0.20, px + 0.20, -0.02, 0.26, 0.88, roofz, wall)

            edge_yaw = atan2(n.y, n.x)
            bay_bounds = [0.35] + pil_xs + [length - 0.35]
            if is_long_dorm:
                for bi in range(len(bay_bounds) - 1):
                    bx0, bx1 = bay_bounds[bi], bay_bounds[bi + 1]
                    if bx1 - bx0 > 2.2:
                        bmid = 0.5 * (bx0 + bx1)
                        b.wall_box(a, u, n, bmid - 0.04, bmid + 0.04, 0.04, 0.12, 0.90, roofz - 0.15, "窗框")

            for j in range(floor_count):
                z = 0.89 + j * floor_step
                if z + floor_step * 0.80 > height:
                    break
                if is_long_dorm:
                    # Balcony concrete slab (0.66m) + 0.35m low parapet wall + 2 stainless handrails + 4 vertical pickets per bay
                    b.wall_box(a, u, n, 0.0, length, 0.0, 0.66, z - 0.04, z + 0.14, "米白")
                    b.wall_box(a, u, n, 0.15, length - 0.15, 0.52, 0.64, z + 0.14, z + 0.49, "米白")
                    b.wall_box(a, u, n, 0.20, length - 0.20, 0.55, 0.61, z + 0.72, z + 0.77, "冷灰金属")
                    b.wall_box(a, u, n, 0.20, length - 0.20, 0.55, 0.61, z + 0.96, z + 1.02, "冷灰金属")
                    for bi in range(len(bay_bounds) - 1):
                        bx0, bx1 = bay_bounds[bi], bay_bounds[bi + 1]
                        if bx1 - bx0 > 1.8:
                            for pk_i in range(1, 5):
                                pkx = bx0 + (bx1 - bx0) * (pk_i / 5.0)
                                b.wall_box(a, u, n, pkx - 0.02, pkx + 0.02, 0.56, 0.60, z + 0.49, z + 0.98, "冷灰金属")
                    wz0, wz1 = z + 0.16, z + floor_step * 0.78
                    on_wall(b, a, u, n, 0.35, length - 0.35, wz0, wz1, "玻璃", 0.04)
                    b.wall_box(a, u, n, 0.32, length - 0.32, 0.04, 0.12, wz0 + (wz1 - wz0) * 0.68, wz0 + (wz1 - wz0) * 0.73, "窗框")
                    # Instanced AC outdoor unit louver grille tucked cleanly inside recessed niche
                    if j >= 1 and len(ac_louver_anchors) < 520:
                        for bi in range(0, len(bay_bounds) - 1, 2):
                            bx0, bx1 = bay_bounds[bi], bay_bounds[bi + 1]
                            if (bx1 - bx0) > 2.6 and len(ac_louver_anchors) < 520:
                                ac_xy = a + u * (bx0 + 0.68) + n * 0.22
                                ac_louver_anchors.append(((ac_xy.x, ac_xy.y, z + 0.52), edge_yaw))
                elif style == "dorm":
                    # Detailed dorm end-wall windows: protruding stone sill + drip brow + aluminum outer frame + center mullion + transom
                    cols = 2 if length > 14 else 1
                    wz0, wz1 = z + 0.52, z + floor_step * 0.74
                    w_tr = wz0 + (wz1 - wz0) * 0.66
                    for c_i in range(cols):
                        mx = length * (0.34 + 0.32 * c_i) if cols == 2 else length * 0.5
                        x0, x1 = mx - 0.66, mx + 0.66
                        on_wall(b, a, u, n, x0 + 0.04, x1 - 0.04, wz0, wz1, "玻璃", 0.06)
                        # Aluminum outer frame (jambs + head + sill bar) + center mullion + transom
                        b.wall_box(a, u, n, x0, x0 + 0.07, 0.03, 0.13, wz0, wz1, "窗框")
                        b.wall_box(a, u, n, x1 - 0.07, x1, 0.03, 0.13, wz0, wz1, "窗框")
                        b.wall_box(a, u, n, x0, x1, 0.03, 0.13, wz1 - 0.07, wz1 + 0.02, "窗框")
                        b.wall_box(a, u, n, mx - 0.035, mx + 0.035, 0.04, 0.12, wz0, wz1, "窗框")
                        b.wall_box(a, u, n, x0 + 0.05, x1 - 0.05, 0.04, 0.12, w_tr - 0.03, w_tr + 0.03, "窗框")
                        # Protruding stone window sill & upper concrete drip brow
                        b.wall_box(a, u, n, x0 - 0.10, x1 + 0.10, 0.0, 0.24, wz0 - 0.12, wz0, "水岸石")
                        b.wall_box(a, u, n, x0 - 0.08, x1 + 0.08, 0.0, 0.18, wz1 + 0.02, wz1 + 0.11, "米白")
                        # AC louver next to upper-floor end-wall window
                        if j >= 1 and c_i == 0 and length > 10.0 and len(ac_louver_anchors) < 520:
                            ac_xy = a + u * (x1 + 0.55) + n * 0.24
                            ac_louver_anchors.append(((ac_xy.x, ac_xy.y, wz0 + 0.35), edge_yaw))
                else:
                    wz0, wz1 = z + 0.38, z + floor_step * 0.78
                    b.wall_box(a, u, n, -0.32, length + 0.32, -0.02, 0.32, z + floor_step * 0.80, z + floor_step * 0.98, "米白")
                    b.wall_box(a, u, n, 0.32, length - 0.32, 0.0, 0.16, wz0 - 0.10, wz0, "混凝土路缘")
                    on_wall(b, a, u, n, 0.4, length - 0.4, wz0, wz1, "玻璃", 0.06)
                    b.wall_box(a, u, n, 0.36, length - 0.36, 0.04, 0.13, wz1 - 0.07, wz1 + 0.02, "窗框")
                    b.wall_box(a, u, n, 0.36, length - 0.36, 0.04, 0.12, wz0 + (wz1 - wz0) * 0.68, wz0 + (wz1 - wz0) * 0.73, "窗框")

            if is_long_dorm and is_front:
                # Unit entrance steel tie-rod glass/metal canopy (单元门头钢拉杆玻璃雨棚)
                can_w = min(8.8, length * 0.20)
                can_d = 2.35
                can_z = 3.25
                can_pos = mid + n * (can_d * 0.5)
                additions.block(can_pos, u, can_w, can_d, 0.16, can_z, "冷灰金属")
                additions.block(can_pos, u, can_w - 0.36, can_d - 0.32, 0.08, can_z + 0.14, "通透蓝玻璃")
                # Two diagonal steel tension tie-rods anchored up into facade wall
                for sx in (-can_w * 0.36, can_w * 0.36):
                    rod_p = mid + u * sx
                    p_low = rod_p + n * (can_d * 0.86)
                    p_hi = rod_p + n * 0.08
                    for step_k in range(5):
                        t0 = step_k / 5.0
                        t1 = (step_k + 1) / 5.0
                        pm = p_low.lerp(p_hi, 0.5 * (t0 + t1))
                        zm = (can_z + 0.16) + 1.55 * (0.5 * (t0 + t1))
                        additions.block(pm, u, 0.055, (can_d * 0.80) / 5.0 + 0.06, 0.055, zm, "黑灰立柱")
                    # Wall anchor bracket
                    additions.block(p_hi + n * 0.05, u, 0.18, 0.14, 0.18, can_z + 1.66, "黑灰立柱")
                additions.block(mid + n * 2.1, u, can_w + 0.4, 1.5, 0.26, 0.05, "水磨石")
            continue

        band_mat = "冷灰金属" if style == "sport_annex" else "米白" if style in {"lecture", "lightlecture", "art", "huaide", "campus_aux"} else "墙板" if style == "sport" else "灰屋面"
        pil_mat = "红砖" if style in {"lecture", "chinese", "huaide", "sport_annex", "campus_aux"} else "浅赭砖" if style == "art" else "石灰白" if style == "lightlecture" else "墙板" if style == "sport" else wall
        g_mat = "通透蓝玻璃" if (style in {"canteen_glass", "sport"} and is_front) else "玻璃"
        is_deep_win = style in {"lecture", "lightlecture", "art", "huaide", "sport_annex", "campus_aux"}
        rec_d = 0.38 if is_deep_win else 0.32
        n_bays = max(2, round(length / spacing))
        bay_xs = [0.35]
        for p_i in range(1, n_bays):
            px = length * p_i / n_bays
            bay_xs.append(px)
            b.wall_box(a, u, n, px - 0.24, px + 0.24, -0.02, rec_d, 0.88, roofz, pil_mat)
        bay_xs.append(length - 0.35)
        # Continuous full-height vertical aluminum mullions per bay
        for bi in range(len(bay_xs) - 1):
            bx0, bx1 = bay_xs[bi], bay_xs[bi + 1]
            span_b = bx1 - bx0
            if span_b > 2.0:
                mx = 0.5 * (bx0 + bx1)
                b.wall_box(a, u, n, mx - 0.045, mx + 0.045, 0.04, 0.14, 0.90, roofz - 0.15, "窗框")
        for j in range(floor_count):
            z = 0.89 + j * floor_step
            if z + floor_step * 0.80 > height:
                break
            wz0, wz1 = z + 0.42, z + floor_step * 0.78
            # Protruding horizontal floor sunshade / cornice stringcourse (楼层外凸遮阳板)
            b.wall_box(a, u, n, -0.34, length + 0.34, -0.02, rec_d + 0.22, z + floor_step * 0.80, z + floor_step * 0.98, band_mat)
            # 0.35m deep recessed window casing: protruding 0.16m stone sill + upper drip brow + recessed glass + transom bar
            sill_out = rec_d + 0.16 if is_deep_win else (rec_d * 0.45 + 0.12)
            b.wall_box(a, u, n, 0.28, length - 0.28, 0.0, sill_out, wz0 - 0.12, wz0, "水岸石")
            if is_deep_win:
                b.wall_box(a, u, n, 0.28, length - 0.28, 0.0, rec_d + 0.10, wz1, wz1 + 0.10, band_mat)
            on_wall(b, a, u, n, 0.35, length - 0.35, wz0, wz1, g_mat, 0.04 if is_deep_win else 0.07)
            b.wall_box(a, u, n, 0.32, length - 0.32, 0.04, 0.14, wz0 + (wz1 - wz0) * 0.68, wz0 + (wz1 - wz0) * 0.74, "窗框")
            # Open-corridor entity railings on front lecture facades (0.35m low parapet + 2 rails + 4 pickets/bay)
            if style == "lecture" and is_front and j >= 1 and length > 24.0:
                b.wall_box(a, u, n, 0.25, length - 0.25, rec_d + 0.04, rec_d + 0.16, z + 0.06, z + 0.41, "米白")
                b.wall_box(a, u, n, 0.28, length - 0.28, rec_d + 0.06, rec_d + 0.13, z + 0.66, z + 0.71, "冷灰金属")
                b.wall_box(a, u, n, 0.28, length - 0.28, rec_d + 0.06, rec_d + 0.13, z + 0.92, z + 0.98, "冷灰金属")
                for bi in range(len(bay_xs) - 1):
                    bx0, bx1 = bay_xs[bi], bay_xs[bi + 1]
                    if bx1 - bx0 > 1.8:
                        for pk_i in range(1, 5):
                            pkx = bx0 + (bx1 - bx0) * (pk_i / 5.0)
                            b.wall_box(a, u, n, pkx - 0.02, pkx + 0.02, rec_d + 0.07, rec_d + 0.11, z + 0.41, z + 0.94, "冷灰金属")

        if style == "lightlecture" and is_front and length > 28:
            fin_count = max(8, int(length / 4.2))
            col_top = min(roofz + 1.2, 0.90 + 3 * floor_step)
            for f_i in range(fin_count):
                fx = (f_i + 0.5) * (length / fin_count)
                b.wall_box(a, u, n, fx - 0.28, fx + 0.28, 0.25, 1.85, 0.04, col_top, "石灰白")
                # Colonnade plinth base & capital trim
                b.wall_box(a, u, n, fx - 0.38, fx + 0.38, 0.18, 1.94, 0.04, 0.42, "水岸石")
                b.wall_box(a, u, n, fx - 0.36, fx + 0.36, 0.20, 1.92, col_top - 0.68, col_top - 0.45, "米白")
            b.wall_box(a, u, n, 0.0, length, 0.20, 1.95, col_top - 0.45, col_top, "石灰白")

    a, q, n = front
    u = (q - a).normalized()
    L = (q - a).length
    p = (a + q) / 2
    if style in {"lecture", "lightlecture", "art", "sport", "chinese", "sport_annex", "campus_aux"}:
        width = min(L * 0.58, 9.5 if style in {"sport_annex", "campus_aux"} else 36)
        depth = 3.2 if style == "canteen_glass" else 2.2
        canopy_h = min(3.6, max(2.85, height - 0.85))
        can_pos = p + n * depth * 0.49
        can_mat = "冷灰金属" if style == "sport_annex" else "暖屋面" if style == "canteen_glass" else "石灰白"
        additions.block(can_pos, u, width, depth, 0.36, canopy_h, can_mat)
        # Fascia metallic edge trim on entrance canopy
        additions.block(can_pos + n * (depth * 0.49), u, width + 0.12, 0.10, 0.14, canopy_h + 0.24, "冷灰金属")
        cnt = max(2, int(width / 4.0))
        col_mat = "黑灰立柱" if style in {"canteen_glass", "sport_annex"} else "石灰白"
        for j in range(cnt):
            s = can_pos + u * ((j / (cnt - 1) - 0.5) * (width - 0.9)) + n * (depth * 0.35)
            # Column shaft + stepped granite plinth base + flared column capital (柱基与柱头细节)
            additions.block(s, u, 0.36, 0.36, canopy_h, 0.19, col_mat)
            additions.block(s, u, 0.56, 0.56, 0.34, 0.19, "水岸石")
            additions.block(s, u, 0.52, 0.52, 0.22, canopy_h - 0.18, "米白")
            additions.block(s, u, 0.64, 0.64, 0.12, canopy_h - 0.02, "水岸石")
        for i in range(3):
            step = p + n * (depth + 1.15 - i * 0.34)
            additions.block(step, u, width + 0.65, 1.7 - i * 0.16, 0.16 + i * 0.14, 0.09, "水磨石")
    if key in (170277511, 170640776, 1306711848):
        additions.block(p + n * 0.62, u, L * 0.6, 0.14, 0.12, 4.4, "夜景暖光")
        if key == 170277511:
            additions.block(p + n * 0.62, u, L * 0.9, 0.14, 0.12, roofz - 0.45, "夜景暖光")

    # Rooftop mechanical equipment penthouses + instanced HVAC & cooling tower anchors (屋顶设备机房/空调/冷却塔)
    if style in {"lecture", "lightlecture", "art", "dorm", "canteen", "canteen_glass", "generic"} and height >= 9.0 and size.x * size.y >= 240:
        roof_u = (longest[1] - longest[0]).normalized()
        roof_n = Vector((-roof_u.y, roof_u.x))
        roof_yaw = atan2(roof_u.y, roof_u.x)
        # Stairwell / elevator mechanical penthouse box on roof
        ph_w = min(6.2, max(3.6, size.x * 0.14))
        ph_d = min(4.6, max(3.0, size.y * 0.14))
        ph_pos = center + roof_u * (min(size.x, size.y) * 0.12)
        additions.block(ph_pos, roof_u, ph_w, ph_d, 2.65, roofz, "浅灰")
        additions.block(ph_pos, roof_u, ph_w + 0.35, ph_d + 0.35, 0.22, roofz + 2.65, "水岸石")
        # Instanced rooftop HVAC chiller units
        if len(hvac_anchors) < 140:
            hp1 = center - roof_u * (min(size.x, size.y) * 0.16) + roof_n * 1.2
            hvac_anchors.append(((hp1.x, hp1.y, roofz + 0.02), roof_yaw, 1.0))
            if size.x * size.y >= 600:
                hp2 = hp1 + roof_u * 3.8
                hvac_anchors.append(((hp2.x, hp2.y, roofz + 0.02), roof_yaw, 0.88))
        # Instanced cylindrical rooftop cooling towers on larger academic/canteen buildings
        if style in {"lecture", "lightlecture", "art", "canteen", "canteen_glass"} and size.x * size.y >= 550 and len(cooling_tower_anchors) < 60:
            ct_p = center - roof_u * (min(size.x, size.y) * 0.18) - roof_n * 2.2
            cooling_tower_anchors.append(((ct_p.x, ct_p.y, roofz + 0.02), roof_yaw))

    if style == "sport":
        # 1:1 弧形金属拱顶 + 两侧斜切橙红几何撞色立面 (28.jpg & 17.jpg)
        dir_u = (longest[1] - longest[0]).normalized()
        span_w = max(size.x, size.y) * 1.08
        span_d = min(size.x, size.y) * 1.12
        tang_v = Vector((-dir_u.y, dir_u.x))
        # Build true curved arched roof in 10 segments across span_d
        n_arc = 10
        arc_rise = 4.2
        for ai in range(n_arc):
            t0 = (ai / n_arc - 0.5) * 2.0
            t1 = ((ai + 1) / n_arc - 0.5) * 2.0
            tm = 0.5 * (t0 + t1)
            z0 = roofz + 0.65 + arc_rise * (1.0 - t0 * t0)
            z1 = roofz + 0.65 + arc_rise * (1.0 - t1 * t1)
            seg_c = center + tang_v * (tm * span_d * 0.5)
            seg_d = span_d / n_arc + 0.35
            additions.block(seg_c, dir_u, span_w, seg_d, 0.42, 0.5 * (z0 + z1), "冷灰金属")
        # Deep fascia overhang trim along front & back eaves
        for side_s in (-1, 1):
            additions.block(center + tang_v * (side_s * span_d * 0.5), dir_u, span_w + 0.6, 0.9, 1.35, roofz - 0.35, "冷灰金属")
        # Warm cream + orange-red corner accent walls & cyan trim blocks (28.jpg)
        for edge_a, edge_q, edge_n in long_edges:
            eu = (edge_q - edge_a).normalized()
            el = (edge_q - edge_a).length
            if el > 12:
                additions.block((edge_a + edge_q) * 0.5 + edge_n * 0.14, eu, el - 14.0, 0.25, height - 1.2, 0.5, "米白")
                additions.block(edge_a + eu * 3.8 + edge_n * 0.22, eu, 7.6, 0.45, height - 0.5, 0.04, "暖木橙")
                additions.block(edge_q - eu * 3.8 + edge_n * 0.22, eu, 7.6, 0.45, height - 0.5, 0.04, "暖木橙")
                additions.block(edge_a + eu * 3.8 + edge_n * 0.48, eu, 2.8, 0.14, 0.55, height * 0.62, "通透蓝玻璃")
                additions.block(edge_q - eu * 3.8 + edge_n * 0.48, eu, 2.8, 0.14, 0.55, height * 0.62, "通透蓝玻璃")

    if style in {"canteen", "canteen_glass"} and key not in (170640776, 1306711848):
        for x1, x2, normal in long_edges:
            d = (x2 - x1).normalized()
            pos_e = (x1 + x2) / 2 + normal * 0.85
            additions.block(pos_e, d, (x2 - x1).length + 0.8, 2.1, 0.52, roofz, "石灰白" if style != "canteen_glass" else "檐口")

    if style == "pagoda":
        # Collapse raw OSM extruded box so the 5-tier stepped pagoda is not buried inside a brick cube
        for v in body.data.vertices:
            v.co.x = v.co.x * 0.05
            v.co.y = v.co.y * 0.05
            if v.co.z > 0.5:
                v.co.z = 0.35
        body.data.update()
        # 5-tier classic upturned Chinese wooden viewing tower (09.jpg)
        direction = (longest[1] - longest[0]).normalized()
        pts_2d = [ed[0] for ed in edges]
        tang = Vector((-direction.y, direction.x))
        us = [p.dot(direction) for p in pts_2d]
        vs = [p.dot(tang) for p in pts_2d]
        obb_c = direction * (0.5 * (min(us) + max(us))) + tang * (0.5 * (min(vs) + max(vs)))
        tiers = 5
        tier_h = 3.65
        base_span = min(14.5, max(max(us) - min(us), max(vs) - min(vs)) * 0.78)
        for j in range(tiers):
            sc = 1.0 - 0.11 * j
            w_t = base_span * sc
            z_t = 0.40 + j * tier_h
            core_w = w_t * 0.66
            additions.block(obb_c, direction, core_w, core_w, tier_h - 0.30, z_t, "红砖")
            bal_w = w_t * 0.92
            additions.block(obb_c, direction, bal_w, bal_w, 0.24, z_t, "水岸石")
            for s_side in (-1, 1):
                additions.block(obb_c + tang * (s_side * bal_w * 0.47), direction, bal_w, 0.16, 0.85, z_t + 0.24, "暖木橙")
                additions.block(obb_c + direction * (s_side * bal_w * 0.47), tang, bal_w, 0.16, 0.85, z_t + 0.24, "暖木橙")
                additions.block(obb_c + tang * (s_side * w_t * 0.56), direction, w_t * 1.12, 0.12, 0.10, z_t + tier_h - 0.45, "夜景暖光")
                additions.block(obb_c + direction * (s_side * w_t * 0.56), tang, w_t * 1.12, 0.12, 0.10, z_t + tier_h - 0.45, "夜景暖光")
            additions.slope(obb_c, direction, w_t * 1.18, w_t * 1.18, z_t + tier_h - 0.35, 1.15 if j < tiers - 1 else 2.35, 0.32, "暖木橙", "中式青瓦")

    if style == "pavilion":
        # Collapse raw OSM extruded box so the double-tier Chinese viewing pavilion stands cleanly on stone plinth
        for v in body.data.vertices:
            v.co.x = v.co.x * 0.05
            v.co.y = v.co.y * 0.05
            if v.co.z > 0.5:
                v.co.z = 0.35
        body.data.update()
        direction = (longest[1] - longest[0]).normalized()
        pts_2d = [ed[0] for ed in edges]
        tang = Vector((-direction.y, direction.x))
        us = [pt.dot(direction) for pt in pts_2d]
        vs = [pt.dot(tang) for pt in pts_2d]
        obb_c = direction * (0.5 * (min(us) + max(us))) + tang * (0.5 * (min(vs) + max(vs)))
        span = min(9.5, max(max(us) - min(us), max(vs) - min(vs)) * 0.55)
        half = span * 0.5
        # 3-step stone plinth & entrance steps on ±direction sides
        additions.block(obb_c, direction, span + 1.6, span + 1.6, 0.18, 0.02, "水岸石")
        additions.block(obb_c, direction, span + 0.8, span + 0.8, 0.22, 0.20, "水岸石")
        additions.block(obb_c, direction, span, span, 0.18, 0.42, "水磨石")
        floor_z = 0.60
        for s_dir in (-1.0, 1.0):
            additions.block(obb_c + direction * (s_dir * (half + 0.55)), tang, 2.6, 1.1, 0.30, 0.02, "水岸石")
        # 8 octagonal columns (stone drum base + warm orange timber shaft)
        r_c = span * 0.40
        cols = []
        for k in range(8):
            ang = k * pi / 4.0 + pi / 8.0
            cp = obb_c + direction * (cos(ang) * r_c) + tang * (sin(ang) * r_c)
            cols.append(cp)
            additions.circular(cp, 0.30, floor_z, 0.22, "水岸石", 10)
            additions.circular(cp, 0.20, floor_z + 0.22, 3.4, "暖木橙", 12)
        # Balustrades, benches & full lintel ring
        for k in range(8):
            cp0 = cols[k]
            cp1 = cols[(k + 1) % 8]
            mid_s = (cp0 + cp1) * 0.5
            seg_u = (cp1 - cp0).normalized()
            seg_len = (cp1 - cp0).length
            radial = (mid_s - obb_c).normalized()
            additions.block(mid_s, seg_u, seg_len + 0.3, 0.28, 0.36, floor_z + 3.62, "暖木橙")
            if k in (3, 7):
                continue
            additions.block(mid_s, seg_u, seg_len - 0.5, 0.22, 0.62, floor_z, "水岸石")
            additions.block(mid_s, seg_u, seg_len - 0.4, 0.32, 0.08, floor_z + 0.62, "石灰白")
            bench_c = mid_s - radial * 0.45
            additions.block(bench_c, seg_u, seg_len - 0.7, 0.42, 0.08, floor_z + 0.42, "木栈道")
            for s_leg in (-1.0, 1.0):
                additions.block(bench_c + seg_u * (s_leg * max(0.3, (seg_len - 1.0) * 0.5)), seg_u, 0.10, 0.36, 0.42, floor_z, "木栈道")
        # Double-tier upturned green-tile pyramid roof + golden finial
        z1 = floor_z + 3.98
        additions.block(obb_c, direction, span * 1.22, span * 1.22, 0.28, z1, "暖木橙")
        additions.pyramid_roof(obb_c, direction, span * 1.30, span * 1.30, z1 + 0.28, 1.6, "中式青瓦")
        additions.block(obb_c, direction, span * 0.58, span * 0.58, 1.1, z1 + 1.05, "暖木橙")
        z2 = z1 + 2.15
        additions.block(obb_c, direction, span * 0.80, span * 0.80, 0.26, z2, "暖木橙")
        additions.pyramid_roof(obb_c, direction, span * 0.88, span * 0.88, z2 + 0.26, 1.9, "中式青瓦")
        additions.circular(obb_c, 0.16, z2 + 0.26 + 1.75, 0.9, "立体金字", 10)
        for zt, h_t in ((z1, span * 0.65), (z2, span * 0.44)):
            for sx in (-1.0, 1.0):
                for sy in (-1.0, 1.0):
                    c0 = obb_c + direction * (sx * h_t) + tang * (sy * h_t)
                    c1 = obb_c + direction * (sx * h_t * 1.14) + tang * (sy * h_t * 1.14)
                    additions.slanted_column((c0.x, c0.y, zt + 0.28), (c1.x, c1.y, zt + 0.28 + 0.55), c1 - c0, 0.22, 0.22, "中式青瓦")

    if style == "shelter" and key in (1469345099,1469345100):
        # Follow the surveyed bends. The old oriented bounding boxes bridged the
        # green space and extended beyond the actual walkway at both ends.
        mesh=body.data
        mesh.calc_loop_triangles()
        caps=[]
        for tri in mesh.loop_triangles:
            if tri.normal.z>.99:
                caps.append([body.matrix_world @ mesh.vertices[j].co for j in tri.vertices])
        assert caps
        for z,thickness,material in ((.20,.17,"水磨石"),(3.62,.19,"灰屋面")):
            for tri in caps:
                additions.append([(v.x,v.y,z) for v in tri]+[(v.x,v.y,z-thickness) for v in tri],
                                 [(0,1,2),(5,4,3)],material)
            for aa,bb,nn in edges:
                additions.block((aa+bb)*.5,bb-aa,(bb-aa).length+.02,.14,thickness+.02,z-thickness,"石灰白")
        for aa,bb,nn in edges:
            if (bb-aa).length<3:continue
            bays=max(1,round((bb-aa).length/4.8))
            for k in range(bays):
                cp=aa.lerp(bb,(k+.5)/bays)-nn*.26
                additions.circular(cp,.14,.2,3.25,"暖木橙",10)
                additions.circular(cp,.22,.2,.32,"水岸石",10)
        for vertex in mesh.vertices:
            if vertex.co.z>.4:vertex.co.z=.12
        mesh.update()
    elif style == "shelter":
        # Collapse solid OSM prism for covered walkways & plaza pavilions -> open columns + canopy + benches
        for v in body.data.vertices:
            v.co.x = v.co.x * 0.05
            v.co.y = v.co.y * 0.05
            if v.co.z > 0.4:
                v.co.z = 0.16
        body.data.update()
        direction = (longest[1] - longest[0]).normalized()
        tang = Vector((-direction.y, direction.x))
        pts_2d = [ed[0] for ed in edges]
        us = [pt.dot(direction) for pt in pts_2d]
        vs = [pt.dot(tang) for pt in pts_2d]
        obb_c = direction * (0.5 * (min(us) + max(us))) + tang * (0.5 * (min(vs) + max(vs)))
        u_span = max(3.6, max(us) - min(us))
        v_span = max(2.6, max(vs) - min(vs))
        additions.block(obb_c, direction, u_span + 0.6, v_span + 0.6, 0.18, 0.02, "水磨石")
        floor_z = 0.20
        col_h = min(3.45, max(2.9, height - 0.85))
        if u_span / max(1.0, v_span) > 1.55:
            # Covered walkway / 风雨连廊: paired columns + longitudinal/cross beams + wooden benches + hip roof
            n_bays = max(2, round(u_span / 3.8))
            col_u = u_span * 0.44
            col_v = v_span * 0.40
            for i in range(n_bays + 1):
                ux = -col_u + (2.0 * col_u) * (i / n_bays)
                for sv in (-1.0, 1.0):
                    cp = obb_c + direction * ux + tang * (sv * col_v)
                    additions.block(cp, direction, 0.34, 0.34, 0.24, floor_z, "水岸石")
                    additions.circular(cp, 0.14, floor_z + 0.24, col_h - 0.24, "暖木橙", 10)
                additions.block(obb_c + direction * ux, tang, v_span * 0.86, 0.22, 0.26, floor_z + col_h, "暖木橙")
            for sv in (-1.0, 1.0):
                additions.block(obb_c + tang * (sv * col_v), direction, u_span * 0.94, 0.24, 0.28, floor_z + col_h, "暖木橙")
            # Rest benches inside alternate bays
            for i in range(0, n_bays, 2):
                bx = -col_u + (2.0 * col_u) * ((i + 0.5) / n_bays)
                bp = obb_c + direction * bx - tang * (col_v * 0.55)
                additions.block(bp, direction, min(2.4, (2.0 * col_u) / n_bays * 0.68), 0.48, 0.08, floor_z + 0.42, "木栈道")
                for sl in (-0.8, 0.8):
                    additions.block(bp + direction * sl, direction, 0.10, 0.40, 0.42, floor_z, "黑灰立柱")
            additions.hip_roof(obb_c, direction, u_span + 1.2, v_span + 1.2, floor_z + col_h + 0.26, min(1.45, v_span * 0.26), 0.24, "暖木橙", "中式青瓦")
        else:
            # Square/compact plaza pavilion / 四角歇山小亭: 4 corner columns + lintel + benches + double hip/xieshan roof
            span_u = min(7.2, u_span)
            span_v = min(7.2, v_span)
            cu, cv = span_u * 0.40, span_v * 0.40
            for su in (-1.0, 1.0):
                for sv in (-1.0, 1.0):
                    cp = obb_c + direction * (su * cu) + tang * (sv * cv)
                    additions.block(cp, direction, 0.38, 0.38, 0.26, floor_z, "水岸石")
                    additions.circular(cp, 0.16, floor_z + 0.26, col_h - 0.26, "暖木橙", 10)
            for su in (-1.0, 1.0):
                additions.block(obb_c + direction * (su * cu), tang, span_v * 0.86, 0.24, 0.28, floor_z + col_h, "暖木橙")
            for sv in (-1.0, 1.0):
                additions.block(obb_c + tang * (sv * cv), direction, span_u * 0.86, 0.24, 0.28, floor_z + col_h, "暖木橙")
            # Perimeter wooden benches on 2 opposite sides
            for sv in (-1.0, 1.0):
                bp = obb_c + tang * (sv * (cv * 0.72))
                additions.block(bp, direction, span_u * 0.56, 0.46, 0.08, floor_z + 0.42, "木栈道")
                for sl in (-span_u * 0.22, span_u * 0.22):
                    additions.block(bp + direction * sl, direction, 0.10, 0.38, 0.42, floor_z, "黑灰立柱")
            rz = floor_z + col_h + 0.28
            additions.hip_roof(obb_c, direction, span_u * 1.24, span_v * 1.24, rz, 1.25, 0.24, "暖木橙", "中式青瓦")
            additions.hip_roof(obb_c, direction, span_u * 0.72, span_v * 0.72, rz + 0.95, 1.15, 0.20, "暖木橙", "中式青瓦")
            additions.circular(obb_c, 0.12, rz + 2.15, 0.55, "立体金字", 8)

    if style == "chinese":
        # Full-span Chinese pitched green-tile gable roofs fitted to oriented footprint (07.jpg, 08.jpg, 21.jpg)
        direction = (longest[1] - longest[0]).normalized()
        tang = Vector((-direction.y, direction.x))
        pts_2d = [ed[0] for ed in edges]
        us = [p.dot(direction) for p in pts_2d]
        vs = [p.dot(tang) for p in pts_2d]
        obb_c = direction * (0.5 * (min(us) + max(us))) + tang * (0.5 * (min(vs) + max(vs)))
        w_span = (max(us) - min(us)) * 0.98
        d_span = min(26.0, (max(vs) - min(vs)) * 0.96)
        ridge_h = min(3.8, max(2.2, d_span * 0.15))
        additions.slope(obb_c, direction, w_span + 1.4, d_span + 1.2, roofz - 0.08, ridge_h, 0.35, "米白", "中式青瓦")
        # Timber gable framing on both short ends
        for s_side in (-1, 1):
            g_pos = obb_c + direction * (s_side * w_span * 0.5)
            additions.block(g_pos, tang, d_span * 0.92, 0.32, 0.28, roofz + 0.65, "檐口")
            additions.block(g_pos, tang, 0.36, 0.34, ridge_h * 0.9, roofz, "檐口")
        # Central ridge skylight monitor
        additions.slope(obb_c, direction, min(11.0, w_span * 0.22), 3.6, roofz + ridge_h, 1.35, 1.25, "红砖", "中式青瓦")
        # Additional perimeter eave canopies
        sections = sorted(long_edges, key=lambda ed: (ed[1] - ed[0]).length, reverse=True)
        for j in range(min(6, sum((q - a).length > 12 for a, q, n in long_edges))):
            a_e, q_e, n_e = sections[j]
            ed_dir = (q_e - a_e).normalized()
            length_e = (q_e - a_e).length
            p_e = (a_e + q_e) / 2 + n_e * 0.75
            additions.slope(p_e, ed_dir, length_e * 0.96, 2.4, 3.85, 0.85, 0.22, "檐口", "中式青瓦")
            if key in (20125195, 20125186):
                additions.block(p_e + n_e * 1.15, ed_dir, length_e * 0.94, 0.10, 0.10, 3.72, "夜景暖光")

        # 1:1 学术交流中心中式大门楼与双对称翼山墙 (08.jpg, osm_id == 20125186)
        if key == 20125186:
            f_a, f_q, f_n = front
            fu = (f_q - f_a).normalized()
            fm = (f_a + f_q) * 0.5
            # Central orange-timber gable portico extending toward plaza (08.jpg)
            port_ctr = fm + f_n * 6.8
            additions.block(port_ctr, fu, 16.5, 13.0, 0.45, 0.04, "水岸石")
            for sx in (-6.6, 6.6):
                additions.circular(fm + fu * sx + f_n * 10.6, 0.62, 0.45, 5.4, "米白", 14)
                additions.block(fm + fu * sx + f_n * 10.6, fu, 1.55, 1.55, 1.05, 0.45, "水岸石")
            additions.block(port_ctr + f_n * 2.0, fu, 16.2, 8.8, 0.95, 5.85, "暖木橙")
            additions.slope(port_ctr + f_n * 2.0, f_n, 14.5, 17.6, 6.75, 3.8, 0.35, "暖木橙", "中式青瓦")
            # Two flanking symmetrical gable wings with timber-framed cream panels (08.jpg)
            for sx in (-16.5, 16.5):
                wing_p = fm + fu * sx + f_n * 1.2
                additions.block(wing_p, fu, 13.5, 3.6, 12.6, 0.04, "红砖")
                additions.block(wing_p + f_n * 0.25, fu, 7.2, 3.3, 12.2, 0.04, "米白")
                additions.slope(wing_p, f_n, 8.2, 14.8, 12.6, 3.6, 0.32, "米白", "中式青瓦")
                additions.block(wing_p + f_n * 1.85, fu, 7.4, 0.28, 0.32, 10.8, "檐口")
            # Broad granite entrance plaza with red brick strip (08.jpg)
            additions.block(fm + f_n * 21.0, fu, 56.0, 26.0, 0.14, 0.02, "水磨石")
            additions.block(fm + f_n * 24.0, fu, 56.0, 2.4, 0.16, 0.02, "红砖")

    if style == "generic" and height <= 5.5 and not name.startswith("有顶构筑物") and size.x * size.y < 650:
        direction = (longest[1] - longest[0]).normalized()
        pw = max(size.x, size.y) + 1.15
        pd = min(size.x, size.y) + 1.15
        additions.hip_roof(center, direction, pw, pd, roofz - 0.12, 1.35, 0.28, "檐口", "青灰瓦")
        tang = Vector((-direction.y, direction.x))
        for sx in (-0.42, 0.42):
            for sy in (-0.42, 0.42):
                additions.block(center + direction * (sx * size.x) + tang * (sy * size.y), direction, 0.36, 0.36, height, 0.04, "红砖")

    if style == "dorm" and height >= 14.0:
        # Iconic ZCST dorm stairwell/elevator red-brick core tower + rooftop solar collector rows (10.jpg, 11.jpg, zcst_27.jpg)
        dir_d = (longest[1] - longest[0]).normalized()
        tang_d = Vector((-dir_d.y, dir_d.x))
        pts_d = [ed[0] for ed in edges]
        us_d = [p.dot(dir_d) for p in pts_d]
        vs_d = [p.dot(tang_d) for p in pts_d]
        u_len_d = max(us_d) - min(us_d)
        v_len_d = max(vs_d) - min(vs_d)
        obb_d = dir_d * (0.5 * (min(us_d) + max(us_d))) + tang_d * (0.5 * (min(vs_d) + max(vs_d)))
        if u_len_d > 24.0:
            # Tall protruding red-brick stairwell tower on the road-facing short end
            end_sign = 1.0 if dir_d.dot(facing) >= 0 else -1.0
            tw_c = obb_d + dir_d * (end_sign * (u_len_d * 0.5 - 2.4))
            additions.block(tw_c, dir_d, 5.2, min(7.2, v_len_d * 0.48), height + 2.7, 0.04, "红砖")
            additions.block(tw_c, dir_d, 5.35, min(7.35, v_len_d * 0.49), 0.22, height + 2.74, "石灰白")
            additions.block(tw_c + dir_d * (end_sign * 2.65), tang_d, 2.2, 0.14, 1.55, height + 0.65, "通透蓝玻璃")
            # Two rows of tilted rooftop solar collector arrays along long axis
            for row_s in (-0.22, 0.22):
                for s_i in range(max(3, int(u_len_d / 11.0))):
                    su = -u_len_d * 0.36 + s_i * (u_len_d * 0.72 / max(1, int(u_len_d / 11.0) - 1))
                    sp_c = obb_d + dir_d * su + tang_d * (row_s * v_len_d)
                    additions.slope(sp_c, dir_d, 6.4, 2.2, roofz + 0.15, 0.65, 0.08, "冷灰金属", "通透蓝玻璃")

    if style == "huaide":
        # 1:1 怀德楼（机电工程实训楼）橙红砖主体 + 中央4层高塔楼（圆窗孔+楼梯间通窗分隔）+ 薄荷绿入口幕墙（细密分格+双级台阶雨棚）(24.jpg)
        f_a, f_q, f_n = front
        fu = (f_q - f_a).normalized()
        fm = (f_a + f_q) * 0.5
        flen = (f_q - f_a).length
        # Stepped chamfered white top coping trim along roof perimeter
        for ea, eq, en in long_edges:
            eu = (eq - ea).normalized()
            additions.block((ea + eq) * 0.5 + en * 0.12, eu, (eq - ea).length + 0.4, 0.38, 0.24, roofz - 0.12, "石灰白")
            additions.block((ea + eq) * 0.5 + en * 0.16, eu, (eq - ea).length + 0.5, 0.46, 0.14, roofz + 0.12, "水岸石")
        # Central 4-story protruding red-brick stairwell tower + mint-green entrance on main wing (1469350841)
        if key == 1469350841:
            tw_pos = fm - fu * (flen * 0.12) + f_n * 0.9
            additions.block(tw_pos, fu, 11.5, 5.8, 15.2, 0.04, "红砖")
            additions.block(tw_pos, fu, 11.8, 6.1, 0.24, 15.24, "石灰白")
            additions.block(tw_pos, fu, 12.1, 6.4, 0.14, 15.48, "水岸石")
            # Left stairwell vertical curtain glass + horizontal floor dividers + vertical aluminum mullions
            st_x = -2.4
            additions.block(tw_pos + fu * st_x + f_n * 2.92, fu, 3.8, 0.12, 12.6, 1.1, "通透蓝玻璃")
            for m_dx in (-1.9, -0.65, 0.65, 1.9):
                additions.block(tw_pos + fu * (st_x + m_dx) + f_n * 2.98, fu, 0.09, 0.12, 12.6, 1.1, "窗框")
            for fl_z in (1.1, 4.2, 7.3, 10.4, 13.7):
                additions.block(tw_pos + fu * st_x + f_n * 2.98, fu, 3.9, 0.14, 0.18, fl_z, "石灰白")
            # Right tower facade: 2 columns x 4 floors of circular porthole windows (圆窗孔)
            for col_dx in (1.5, 3.6):
                for fl_z in (2.6, 5.7, 8.8, 11.9):
                    port_p = (tw_pos + fu * col_dx + f_n * 2.94).to_3d() + Vector((0.0, 0.0, fl_z))
                    additions.torus_ring(port_p, f_n.to_3d(), 0.42, 0.065, "石灰白", seg_u=12, seg_v=5)
                    additions.block(tw_pos + fu * col_dx + f_n * 2.91, fu, 0.72, 0.06, 0.72, fl_z - 0.36, "通透蓝玻璃")
            # Mint-green entrance glass curtain wall block with dense 4x3 aluminum grid, double steps & canopy (24.jpg)
            mint_pos = fm + fu * (flen * 0.06) + f_n * 1.15
            additions.block(mint_pos, fu, 13.8, 4.2, height + 0.15, 0.04, "薄荷绿")
            additions.block(mint_pos + f_n * 2.12, fu, 11.4, 0.12, height - 1.3, 0.75, "通透蓝玻璃")
            for gx in (-5.7, -3.8, -1.9, 0.0, 1.9, 3.8, 5.7):
                additions.block(mint_pos + fu * gx + f_n * 2.18, fu, 0.08, 0.12, height - 1.3, 0.75, "窗框")
            for gz in (0.75, 2.35, 3.95, 5.55, 7.15, 8.75, 10.35):
                if gz < height - 0.5:
                    additions.block(mint_pos + f_n * 2.18, fu, 11.5, 0.12, 0.08, gz, "窗框")
            additions.block(mint_pos + f_n * 2.2, fu, 14.0, 0.45, 0.28, height + 0.18, "石灰白")
            # Entrance canopy + 2 steel columns + double granite steps
            additions.block(mint_pos + f_n * 3.15, fu, 6.8, 2.1, 0.24, 3.75, "石灰白")
            for cx in (-2.9, 2.9):
                additions.circular(mint_pos + fu * cx + f_n * 3.95, 0.12, 0.30, 3.45, "冷灰金属", 8)
            for st_i in range(2):
                additions.step(mint_pos+f_n*(2.8+st_i*.55),fu,f_n,7.4,.55,.36-st_i*.16)

    add_landmark_details(key, body, b, additions, sign_batch, front)

    if dorm_lod:
        # Grouped HVAC instances cannot follow a single streamed building.
        del ac_louver_anchors[ac_start:]
        del hvac_anchors[hvac_start:]
    if corner and style=="dorm":
        # Terminate the stairwell coping and recess the end-wall reveals.
        for a4,q4,n4 in edges:
            d4=q4-a4
            if d4.length<3:continue
            additions.block((a4+q4)*.5+n4*.045,d4,d4.length,.22,.22,roofz-.08,"石灰白")
            if 8<d4.length<18:
                for side4 in (-1,1):
                    b.block((a4+q4)*.5+d4.normalized()*side4*1.18+n4*.20,d4,.15,.36,
                            height-.68,.36,"松园粉砖" if key in (1469345101,1469345102,1469345103) else "红砖")
    if corner:
        name=label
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

# 梅园 Dormitory Zone Entry Gateway (门头，移除原误标兰园门头)
dorm_gates = Batch()
dorm_gates.orig = Vector((0, 0, 0))
mg_pos = Vector((-136.0, 21.0, 0.0))
mg_n = Vector((-147.6 + 136.0, 31.0 - 21.0, 0.0)).normalized()
mg_u = Vector((-mg_n.y, mg_n.x, 0.0)).normalized()
dorm_gates.block(mg_pos - mg_u * 2.8, mg_u, 1.1, 1.1, 4.1, 0.04, "红砖")
dorm_gates.block(mg_pos + mg_u * 2.8, mg_u, 1.1, 1.1, 4.1, 0.04, "红砖")
dorm_gates.block(mg_pos, mg_u, 7.2, 1.3, 0.95, 3.85, "米白")
sign_batch.add_sign(mg_pos + mg_n * 0.68 + Vector((0, 0, 4.3)), mg_n, 3.8, 1.25, SIGN_MATS["nameplate_meiyuan"], double_sided=True)
dorm_gates.finish("梅园 · 宿舍区门头", entrances)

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


# Read the actual mitered ribbons (first edge runs across the carriageway).
street_segments=[]
for obj in list(scene.objects):
    if obj.name.startswith("斑马线 ·"):
        bpy.data.objects.remove(obj,do_unlink=True)
        continue
    if not obj.name.startswith("道路 ·"):continue
    vs=[obj.matrix_world @ v.co for v in obj.data.vertices]
    for j in range(0,len(vs)-2,2):
        l,r,ll,rr=vs[j:j+4]
        a,b=(l+r)*.5,(ll+rr)*.5
        d=(b-a).to_2d()
        if d.length<.25:continue
        u=d.normalized()
        n=Vector((-u.y,u.x))
        w=abs((l-r).to_2d().dot(n))
        if j==0 and obj.data.materials:
            tier='主干' if w>=7 else '校道' if w>=4 else '支路'
            key='沥青 · '+tier
            asphalt=bpy.data.materials.get(key)
            if not asphalt:
                asphalt=obj.data.materials[0].copy()
                asphalt.name=key
                for node in asphalt.node_tree.nodes:
                    if node.type=='NORMAL_MAP':node.inputs['Strength'].default_value={'主干':.42,'校道':.62,'支路':.84}[tier]
            obj.data.materials[0]=asphalt
        street_segments.append((a.to_2d(),u,n,d.length,w,a.z,obj.name))




# ==============================================================================
# Global 2D Spatial Clearance Index (Roads, Water, Buildings, Sports, Hardscape)
# ==============================================================================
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


class _TriGrid2D:
    def __init__(self, cell=24.0):
        self.cell = cell
        self.tris = []
        self.tags = []
        self.grid = defaultdict(list)

    def add_tri(self, p0, p1, p2, tag=None):
        tid = len(self.tris)
        self.tris.append((p0, p1, p2))
        self.tags.append(tag)
        c = self.cell
        x0 = int(min(p0[0], p1[0], p2[0]) // c) - 1
        x1 = int(max(p0[0], p1[0], p2[0]) // c) + 1
        y0 = int(min(p0[1], p1[1], p2[1]) // c) - 1
        y1 = int(max(p0[1], p1[1], p2[1]) // c) + 1
        for gx in range(x0, x1 + 1):
            for gy in range(y0, y1 + 1):
                self.grid[(gx, gy)].append(tid)

    def add_mesh(self, ob, tag=None):
        mw = ob.matrix_world
        me = ob.data
        verts_2d = [(mw @ v.co).xy for v in me.vertices]
        for poly in me.polygons:
            if poly.normal.z < 0.25 and abs(poly.normal.z) < 0.25:
                continue
            idx = poly.vertices
            for t_i in range(1, len(idx) - 1):
                p0 = (verts_2d[idx[0]].x, verts_2d[idx[0]].y)
                p1 = (verts_2d[idx[t_i]].x, verts_2d[idx[t_i]].y)
                p2 = (verts_2d[idx[t_i + 1]].x, verts_2d[idx[t_i + 1]].y)
                self.add_tri(p0, p1, p2, tag=tag)

    def add_quad(self, p0, p1, p2, p3, tag=None):
        self.add_tri(p0, p1, p2, tag=tag)
        self.add_tri(p0, p2, p3, tag=tag)

    def contains(self, x, y, margin=0.0, ignore_tag=None):
        m2 = margin * margin
        gx, gy = int(x // self.cell), int(y // self.cell)
        for tid in self.grid.get((gx, gy), ()):
            if ignore_tag is not None and self.tags[tid] == ignore_tag:
                continue
            a, b, c = self.tris[tid]
            if _pt_in_tri(x, y, a, b, c):
                return True
            if margin > 0:
                if (_pt_seg_dist2(x, y, a[0], a[1], b[0], b[1]) < m2 or
                    _pt_seg_dist2(x, y, b[0], b[1], c[0], c[1]) < m2 or
                    _pt_seg_dist2(x, y, c[0], c[1], a[0], a[1]) < m2):
                    return True
        return False


class CampusClearance:
    def __init__(self):
        self.roads = _TriGrid2D(24.0)
        self.all_paths = _TriGrid2D(24.0)
        self.water = _TriGrid2D(28.0)
        self.buildings = _TriGrid2D(24.0)
        self.sports = _TriGrid2D(28.0)
        self.hardscape = _TriGrid2D(24.0)
        self.boundary = _TriGrid2D(40.0)
        self.road_network_pts = []
        self.road_edge_samples = []

        col_01 = next((c for c in campus.children if c.name.startswith("01 ·")), None)
        col_02 = next((c for c in campus.children if c.name.startswith("02 ·")), None)
        col_04 = next((c for c in campus.children if c.name.startswith("04 ·")), None)

        if col_02:
            for ob in col_02.objects:
                if ob.type != "MESH":
                    continue
                if ob.name.startswith("道路 ·"):
                    self.roads.add_mesh(ob)
                    self.all_paths.add_mesh(ob)
                elif ob.name.startswith(("步道 ·", "路肩 ·")):
                    self.all_paths.add_mesh(ob)
                if ob.name.startswith(("道路 ·", "步道 ·")):
                    mw = ob.matrix_world
                    for poly in ob.data.polygons:
                        c = mw @ poly.center
                        self.road_network_pts.append(Vector((c.x, c.y)))
                        if ob.name.startswith("道路 ·") and len(poly.vertices) >= 2:
                            v0 = mw @ ob.data.vertices[poly.vertices[0]].co
                            v1 = mw @ ob.data.vertices[poly.vertices[1]].co
                            d = Vector((v1.x - v0.x, v1.y - v0.y))
                            if d.length > 0.5:
                                n = d.normalized()
                                self.road_edge_samples.append((Vector((c.x, c.y)), n))

        if col_01:
            for ob in col_01.objects:
                if ob.type != "MESH":
                    continue
                if ob.name.startswith("水体 ·"):
                    self.water.add_mesh(ob)
                elif ob.name.startswith("公开地图校区边界"):
                    self.boundary.add_mesh(ob)

        for ob in grounds.objects:
            if ob.type == "MESH" and ob.name.startswith("水体 ·"):
                self.water.add_mesh(ob)

        for ob in build:
            self.buildings.add_mesh(ob, tag=int(ob["osm_id"]))

        if col_04:
            for ob in col_04.objects:
                if ob.type == "MESH" and ob.name.startswith("场地 ·"):
                    self.sports.add_mesh(ob)

    def add_hardscape_box(self, center, u, w, d):
        ax = Vector((u[0], u[1])).normalized()
        tg = Vector((-ax.y, ax.x))
        c = Vector((center[0], center[1]))
        p0 = tuple(c - ax * (w * 0.5) - tg * (d * 0.5))
        p1 = tuple(c + ax * (w * 0.5) - tg * (d * 0.5))
        p2 = tuple(c + ax * (w * 0.5) + tg * (d * 0.5))
        p3 = tuple(c - ax * (w * 0.5) + tg * (d * 0.5))
        self.hardscape.add_quad(p0, p1, p2, p3)

    def add_sports_box(self, center, u, w, d):
        ax = Vector((u[0], u[1])).normalized()
        tg = Vector((-ax.y, ax.x))
        c = Vector((center[0], center[1]))
        p0 = tuple(c - ax * (w * 0.5) - tg * (d * 0.5))
        p1 = tuple(c + ax * (w * 0.5) - tg * (d * 0.5))
        p2 = tuple(c + ax * (w * 0.5) + tg * (d * 0.5))
        p3 = tuple(c - ax * (w * 0.5) + tg * (d * 0.5))
        self.sports.add_quad(p0, p1, p2, p3)

    def add_hardscape_strip(self, a, b, width):
        va, vb = Vector((a[0], a[1])), Vector((b[0], b[1]))
        if (vb - va).length < 0.05:
            return
        u = (vb - va).normalized()
        t = Vector((-u.y, u.x)) * (width * 0.5)
        self.hardscape.add_quad(tuple(va - t), tuple(vb - t), tuple(vb + t), tuple(va + t))

    def is_on_road(self, x, y, margin=0.95):
        return self.roads.contains(x, y, margin=margin)

    def is_in_east_gate_sightline(self, x, y):
        # East Gate Globe at (287, -601) + welcome plaza at (242, -595)
        dx, dy = x - 287.0, y + 601.0
        dist = hypot(dx, dy)
        if dist < 17.0:
            return True
        # Clear sightline cone in front of East Gate (+X, -Y direction)
        if 12.0 <= dist <= 75.0 and dx > 0 and dy < 22.0 and abs(dy + dx * 0.58) < 22.0:
            return True
        # Welcome plaza clear area
        if 220.0 < x < 264.0 and -610.0 < y < -582.0:
            return True
        return False

    def is_inside_campus(self, x, y):
        return self.boundary.contains(x, y, margin=0.0)

    def is_area_clear(self, x, y, r=10.0, allow_hardscape=False):
        if not self.is_inside_campus(x, y):
            return False
        if self.roads.contains(x, y, margin=r * 0.65) or self.all_paths.contains(x, y, margin=r * 0.45):
            return False
        if self.water.contains(x, y, margin=r + 1.5):
            return False
        if self.buildings.contains(x, y, margin=r + 1.5):
            return False
        if self.sports.contains(x, y, margin=r + 1.0):
            return False
        if not allow_hardscape and self.hardscape.contains(x, y, margin=r * 0.5):
            return False
        if self.is_in_east_gate_sightline(x, y):
            return False
        return True

    def is_veg_blocked(self, x, y, margin=1.2, allow_hardscape=False):
        if self.all_paths.contains(x, y, margin=margin):
            return True
        if self.water.contains(x, y, margin=margin + 0.6):
            return True
        if self.buildings.contains(x, y, margin=margin + 0.8):
            return True
        if self.sports.contains(x, y, margin=margin + 0.5):
            return True
        if not allow_hardscape and self.hardscape.contains(x, y, margin=max(0.25, margin * 0.55)):
            return True
        if self.is_in_east_gate_sightline(x, y):
            return True
        return False

    def segment_clear_for_path(self, a, b, ignore_osm=None):
        steps = max(4, int((b - a).length / 2.2))
        for s_i in range(1, steps):
            t = s_i / steps
            pt = a.lerp(b, t)
            if self.water.contains(pt.x, pt.y, margin=1.2):
                return False
            if self.buildings.contains(pt.x, pt.y, margin=0.6, ignore_tag=ignore_osm):
                return False
            if self.sports.contains(pt.x, pt.y, margin=0.5):
                return False
        return True


clearance = CampusClearance()
# Reserve footprints for manual 弘毅楼 (402, 386) and 研究生院 east basketball court (588, 256) so trees never spawn inside
clearance.add_hardscape_box(Vector((402.0, 386.0)), Vector((0.737, 0.676)), 122.0, 86.0)
clearance.add_hardscape_box(Vector((372.0, 446.0)), Vector((0.737, 0.676)), 20.0, 14.0)
clearance.add_hardscape_box(Vector((588.0, 256.0)), Vector((0.866, -0.500)), 36.0, 24.0)
# Reserve footprints + 2m buffer for the 3 blue basketball courts NW of 吉林大路
_sw_court_u = Vector((0.740, 0.673)).normalized()
for _cx, _cy in ((248.0, 390.0), (263.5, 404.0), (279.0, 418.0)):
    clearance.add_sports_box(Vector((_cx, _cy)), _sw_court_u, 19.0, 34.0)
is_on_road = clearance.is_on_road


# ==============================================================================
# Phase 3-1: Building Aprons, Entry Plazas, Connector Paths, Parking & Dorm Yards
# ==============================================================================
paving_b = Batch()
paving_b.orig = Vector((0, 0, 0))
plaza_planters = []  # (Vector(x, y, z), is_flower)

# Build a fast spatial lookup for road network points
ROAD_CELL = 40.0
road_pt_grid = defaultdict(list)
for rp in clearance.road_network_pts:
    road_pt_grid[(int(rp.x // ROAD_CELL), int(rp.y // ROAD_CELL))].append(rp)


def find_nearest_road_pt(pt, max_dist=85.0):
    gx, gy = int(pt.x // ROAD_CELL), int(pt.y // ROAD_CELL)
    best_p, best_d2 = None, max_dist * max_dist
    span = int(max_dist // ROAD_CELL) + 1
    for ix in range(gx - span, gx + span + 1):
        for iy in range(gy - span, gy + span + 1):
            for cand in road_pt_grid.get((ix, iy), ()):
                d2 = (cand.x - pt.x) ** 2 + (cand.y - pt.y) ** 2
                if d2 < best_d2:
                    best_d2 = d2
                    best_p = cand
    return best_p


for key, (body, front, edges, style, bname) in building_fronts.items():
    if key in (20125294,20125186,20125195,20125196,1306711839) or bname.startswith("有顶构筑物"):
        # Keep Library (20125294) front plaza & lotus pond untouched; skip open-air corridors
        continue

    # 1) 2.8m concrete/stone apron around all exterior walls + corner miter patches
    apron_w = 2.8
    for a, q, n in edges:
        length = (q - a).length
        if length < 1.2:
            continue
        u = (q - a).normalized()
        mid = (a + q) * 0.5 + n * (apron_w * 0.5)
        paving_b.block(mid, u, length + apron_w * 0.85, apron_w, 0.035, 0.015, "水泥台基" if style in {"dorm", "generic"} else "石板路")
        clearance.add_hardscape_box(mid, u, length + apron_w * 0.85, apron_w)

    # 2) Front Entry Plaza + flanking planter boxes
    fa, fq, fn = front
    fu = (fq - fa).normalized()
    fl = (fq - fa).length
    fmid = (fa + fq) * 0.5
    plaza_w = min(max(6.0, fl * 0.62), 20.0)
    plaza_d = 7.2 if style in {"lecture", "lightlecture", "art", "sport", "chinese", "canteen", "canteen_glass"} else 5.0
    # Shrink depth if road or water is close
    while plaza_d > 3.2:
        test_pt = fmid + fn * (apron_w + plaza_d)
        if not clearance.roads.contains(test_pt.x, test_pt.y, margin=0.8) and not clearance.water.contains(test_pt.x, test_pt.y, margin=1.2):
            break
        plaza_d -= 1.2
    if plaza_d >= 3.0:
        plaza_c = fmid + fn * (apron_w * 0.5 + plaza_d * 0.5)
        paving_b.block(plaza_c, fu, plaza_w, plaza_d, 0.045, 0.018, "广场浅灰板")
        paving_b.block(fmid + fn * (apron_w * 0.5 + plaza_d + 0.12), fu, plaza_w + 0.4, 0.24, 0.07, 0.018, "混凝土路缘")
        clearance.add_hardscape_box(plaza_c, fu, plaza_w + 0.5, plaza_d + 0.4)

        # Flanking planter boxes on left & right of entry plaza
        if plaza_w >= 8.0:
            for side in (-1, 1):
                pl_c = plaza_c + fu * (side * (plaza_w * 0.5 + 1.15))
                if not clearance.roads.contains(pl_c.x, pl_c.y, margin=0.8) and not clearance.water.contains(pl_c.x, pl_c.y, margin=1.0):
                    paving_b.block(pl_c, fu, 2.1, min(3.4, plaza_d * 0.65), 0.26, 0.02, "混凝土路缘")
                    paving_b.block(pl_c, fu, 1.75, min(3.0, plaza_d * 0.65) - 0.32, 0.22, 0.08, "花坛草")
                    clearance.add_hardscape_box(pl_c, fu, 2.2, 3.4)
                    plaza_planters.append((Vector((pl_c.x, pl_c.y, 0.22)), True))

        # 3) Safe connector path to nearest road/walkway
        p_entry = fmid + fn * (apron_w * 0.5 + plaza_d)
        p_road = find_nearest_road_pt(p_entry, max_dist=85.0)
        if p_road is not None and 2.5 < (p_road - p_entry).length < 85.0:
            if clearance.segment_clear_for_path(p_entry, p_road, ignore_osm=key):
                paving_b.strip(p_entry, p_road, 2.8, 0.028, "石板路")
                clearance.add_hardscape_strip(p_entry, p_road, 3.0)


def find_clear_spot(target_xy, r=12.0, step=8.0, rings=5):
    tx, ty = target_xy
    if clearance.is_area_clear(tx, ty, r=r):
        return Vector((tx, ty))
    for ring in range(1, rings + 1):
        rad = ring * step
        for k in range(12):
            ang = k * 2 * pi / 12
            cx, cy = tx + cos(ang) * rad, ty + sin(ang) * rad
            if clearance.is_area_clear(cx, cy, r=r):
                return Vector((cx, cy))
    return None


# 4) 6 Campus Surface Parking Lots (asphalt pad, curbs, white stall lines, wheel stops, instanced cars)
car_spawns = []  # (Vector(x,y,z), yaw)
parking_candidates = [
    ("五环体育馆旁停车场", (-265.0, -1065.0), Vector((0.866, 0.5)), 28.0, 15.5),
    ("明德至善外侧停车场", (100.0, -525.0), Vector((0.866, 0.5)), 30.0, 15.5),
    ("实验楼外侧停车场", (390.0, 180.0), Vector((0.0, 1.0)), 28.0, 15.5),
    ("新饭门前停车场", (327.0, 446.5), Vector((0.74, 0.67)), 42.0, 15.5),
    ("国学院外侧停车场", (-575.0, -285.0), Vector((0.5, 0.866)), 26.0, 15.5),
    ("第一饭堂兰园旁停车场", (-535.0, -825.0), Vector((0.0, 1.0)), 26.0, 15.5),
]
lot_rng = random.Random(3301)
for pname, cand_xy, axis_u, lot_w, lot_d in parking_candidates:
    # 新饭门前停车场 sits in a tight corridor between 膳香园 and 吉林大路; keep exact placement if clear or use tighter search
    if pname == "新饭门前停车场":
        spot = Vector(cand_xy)
    else:
        spot = find_clear_spot(cand_xy, r=max(lot_w, lot_d) * 0.45, step=9.0, rings=6)
    if spot is None:
        continue
    u = axis_u.normalized()
    n = Vector((-u.y, u.x))
    yaw = atan2(u.y, u.x)
    # Asphalt base + curb border
    paving_b.block(spot, u, lot_w, lot_d, 0.035, 0.015, "水泥台基")
    for s_side in (-1, 1):
        if pname=='新饭门前停车场' and s_side==-1:
            for sign in (-1,1):
                paving_b.block(spot-n*(lot_d*.5+.12)+u*sign*13.25,u,15.5,.24,.10,.015,'混凝土路缘')
        else:
            paving_b.block(spot + n * (s_side * (lot_d * 0.5 + 0.12)), u, lot_w + 0.4, 0.24, 0.10, 0.015, "混凝土路缘")
        paving_b.block(spot + u * (s_side * (lot_w * 0.5 + 0.12)), n, lot_d + 0.4, 0.24, 0.10, 0.015, "混凝土路缘")
    clearance.add_hardscape_box(spot, u, lot_w + 1.5, lot_d + 1.5)
    # Driveway apron connecting parking lot to nearest road so no lot floats in grass
    p_lot_road = find_nearest_road_pt(spot, max_dist=65.0)
    if p_lot_road is not None and 4.0 < (p_lot_road - spot).length < 65.0:
        paving_b.strip(spot, p_lot_road, 6.2, 0.030, "水泥台基")
        clearance.add_hardscape_strip(spot, p_lot_road, 6.4)

    # Double-row stalls (2.6m wide x 5.0m deep) with center aisle
    n_stalls = int((lot_w - 2.0) // 2.7)
    start_u = -((n_stalls - 1) * 2.7) * 0.5
    for row_s in (-1, 1):
        row_c = spot + n * (row_s * (lot_d * 0.5 - 2.65))
        for si in range(n_stalls + 1):
            line_u = start_u + (si - 0.5) * 2.7
            if pname=='新饭门前停车场' and row_s<0 and abs(line_u)<5.3:continue
            p_line = row_c + u * line_u
            paving_b.block(p_line, n, 4.9, 0.12, 0.015, 0.048, "标线白")
        for si in range(n_stalls):
            stall_c = row_c + u * (start_u + si * 2.7)
            if pname=='新饭门前停车场' and row_s<0 and abs(start_u+si*2.7)<5.4:
                # Advance the seeded parking sequence without populating the driveway.
                if lot_rng.random()<.68:lot_rng.uniform(-.04,.04)
                continue
            stop_p = stall_c + n * (row_s * 1.85)
            paving_b.block(stop_p, u, 1.75, 0.16, 0.12, 0.048, "混凝土路缘")
            if lot_rng.random() < 0.68:
                car_yaw = yaw + (pi * 0.5 if row_s > 0 else -pi * 0.5) + lot_rng.uniform(-0.04, 0.04)
                car_spawns.append((Vector((stall_c.x, stall_c.y, 0.05)), car_yaw))

# 5) 7 Covered E-Bike / Bicycle Parking Sheds
ebike_spawns = []  # (Vector(x,y,z), yaw)
shed_candidates = [
    ("梅园电动车棚", (-175.0, -45.0), Vector((0.866, 0.5)), 16.0, 4.2),
    ("兰园电动车棚", (-385.0, -830.0), Vector((1.0, 0.0)), 18.0, 4.2),
    ("第一饭堂电动车棚", (-430.0, -730.0), Vector((0.0, 1.0)), 16.0, 4.2),
    ("新饭电动车棚", (285.0, 465.0), Vector((1.0, 0.0)), 16.0, 4.2),
    ("明德楼旁电动车棚", (-65.0, -340.0), Vector((0.0, 1.0)), 16.0, 4.2),
    ("实验楼旁电动车棚", (165.0, 140.0), Vector((0.0, 1.0)), 16.0, 4.2),
    ("艺术楼旁电动车棚", (-250.0, -1185.0), Vector((1.0, 0.0)), 16.0, 4.2),
]
for sname, cand_xy, axis_u, sw, sd in shed_candidates:
    spot = find_clear_spot(cand_xy, r=sw * 0.35, step=6.5, rings=6)
    if spot is None:
        continue
    u = axis_u.normalized()
    n = Vector((-u.y, u.x))
    yaw = atan2(u.y, u.x)
    paving_b.block(spot, u, sw + 0.8, sd + 0.8, 0.04, 0.015, "水泥台基")
    clearance.add_hardscape_box(spot, u, sw + 1.2, sd + 1.2)
    # Metal posts & slanted canopy roof
    n_posts = max(3, int(sw // 4.0) + 1)
    for pi_i in range(n_posts):
        pu = -sw * 0.45 + pi_i * (sw * 0.9 / (n_posts - 1))
        for side_n in (-1.6, 1.6):
            pp = spot + u * pu + n * side_n
            paving_b.circular(pp, 0.075, 0.05, 2.55, "冷灰金属", 8)
    paving_b.slope(spot, u, sw + 0.6, sd + 0.5, 2.50, 0.55, 0.12, "冷灰金属", "迎新棚蓝")
    # Wheel rack rail
    paving_b.block(spot, u, sw - 0.8, 0.14, 0.35, 0.05, "黑灰立柱")
    n_bikes = int((sw - 1.5) // 1.1)
    for bi in range(n_bikes):
        if lot_rng.random() < 0.78:
            bp = spot + u * (-sw * 0.42 + bi * 1.1) + n * lot_rng.uniform(-0.35, 0.35)
            ebike_spawns.append((Vector((bp.x, bp.y, 0.05)), yaw + pi * 0.5 + lot_rng.uniform(-0.08, 0.08)))

# 6) Meiyuan & Lanyuan Dormitory Courtyards (drying racks, parcel lockers, guard booths, benches, planters)
dorm_courtyards = [
    ("梅园生活小院_北", (-155.0, -55.0), Vector((0.78, 0.62)), 18.0, 10.5),
    ("梅园生活小院_南", (-235.0, -148.0), Vector((0.78, 0.62)), 18.0, 10.5),
    ("兰园生活小院_中", (-405.0, -920.0), Vector((0.95, 0.30)), 20.0, 11.5),
]
for cname, cand_xy, axis_u, cw, cd in dorm_courtyards:
    spot = find_clear_spot(cand_xy, r=max(cw, cd) * 0.40, step=5.5, rings=6)
    if spot is None:
        continue
    u = axis_u.normalized()
    n = Vector((-u.y, u.x))
    paving_b.block(spot, u, cw, cd, 0.04, 0.018, "广场浅灰板")
    paving_b.block(spot + n * (cd * 0.5 + 0.10), u, cw + 0.3, 0.20, 0.07, 0.018, "混凝土路缘")
    paving_b.block(spot - n * (cd * 0.5 + 0.10), u, cw + 0.3, 0.20, 0.07, 0.018, "混凝土路缘")
    clearance.add_hardscape_box(spot, u, cw + 0.8, cd + 0.8)

    # Clothes drying racks (晾晒架)
    for rx in (-4.5, -1.5):
        rp = spot + u * rx + n * 2.0
        for p_end in (-2.2, 2.2):
            paving_b.circular(rp + n * p_end, 0.045, 0.05, 1.95, "冷灰金属", 6)
        paving_b.block(rp, n, 4.6, 0.07, 0.07, 1.92, "冷灰金属")
        paving_b.block(rp, n, 4.6, 0.05, 0.05, 1.45, "冷灰金属")

    # Parcel locker bank (快递自助柜) + canopy
    lk_p = spot + u * 4.5 + n * (cd * 0.5 - 1.3)
    paving_b.block(lk_p, u, 4.8, 0.85, 2.05, 0.05, "迎新棚蓝")
    paving_b.block(lk_p - n * 0.44, u, 4.6, 0.06, 1.90, 0.12, "冷灰金属")
    paving_b.block(lk_p, u, 5.2, 1.45, 0.12, 2.12, "石灰白")

    # Dorm guard / service kiosk (值班亭)
    kp = spot + u * (cw * 0.5 - 2.2) - n * (cd * 0.5 - 2.0)
    paving_b.block(kp, u, 2.8, 2.4, 2.55, 0.05, "石灰白")
    paving_b.block(kp - n * 1.22, u, 1.8, 0.08, 1.15, 1.05, "玻璃")
    paving_b.hip_roof(kp, u, 3.3, 2.9, 2.60, 0.65, 0.14, "冷灰金属", "迎新棚蓝")

    # Stone benches & flower planters
    for bx in (-4.0, 2.0):
        bp = spot + u * bx - n * (cd * 0.5 - 1.4)
        paving_b.block(bp, u, 2.0, 0.55, 0.42, 0.05, "水岸石")
    for px_s in (-cw * 0.5 + 1.6, cw * 0.5 - 1.6):
        plp = spot + u * px_s
        paving_b.block(plp, u, 2.2, 2.2, 0.30, 0.05, "混凝土路缘")
        paving_b.block(plp, u, 1.85, 1.85, 0.25, 0.12, "花坛草")
        plaza_planters.append((Vector((plp.x, plp.y, 0.26)), True))

# 6) Road-network & plaza connectors: 新饭-榕园支路 + 图书馆-紫荆路-风荷湖中轴步道
for a_c, b_c, w_c, mat_c in (
    (Vector((348.0, 452.0)), Vector((300.0, 495.0)), 5.4, "水泥台基"),
    (Vector((300.0, 495.0)), Vector((245.0, 520.0)), 4.8, "石板路"),
    (Vector((398.0, 498.0)), Vector((432.0, 545.0)), 5.4, "水泥台基"),
    (Vector((215.0, -85.0)), Vector((252.0, -126.0)), 6.5, "石板路"),
    (Vector((265.0, -142.0)), Vector((312.0, -175.0)), 7.5, "水磨石"),
):
    paving_b.strip(a_c, b_c, w_c, 0.032, mat_c)
    clearance.add_hardscape_strip(a_c, b_c, w_c + 0.4)

# East gate promenade, world XY. Bend around the SW shore instead of crossing the water.
# Use 09 ground surfaces below road decks; no change to road or building geometry.
axis_paving = Batch()
axis_paving.orig = Vector((0,0,0))
axis_palms = []
def stone_walk(coords, width, level, palms=False):
    import math
    pts = [Vector(p) for p in coords]
    # Round each interior corner with a quadratic arc, with a shared section at each joint.
    path = pts[:1]
    for p,q,r in zip(pts,pts[1:],pts[2:]):
        a,b = q.lerp(p,.22),q.lerp(r,.22)
        for j in range(9):
            t=j/8
            path.append(a*(1-t)**2+q*(2*t*(1-t))+b*t*t)
    path.append(pts[-1])
    distance = 0
    for a,b in zip(path,path[1:]):
        d=b-a
        length=d.length
        u=d.normalized()
        v=Vector((-u.y,u.x))
        axis_paving.strip(a-u*.08,b+u*.08,width,level,"广场浅灰板")
        clearance.add_hardscape_strip(a,b,width+.6)
        for side in (-1,1):
            for off,w,mat,dz in ((width/2,.42,"混凝土路缘",.009),(width/2-.62,.32,"石板路",.006)):
                shift=v*off*side
                axis_paving.strip(a+shift-u*.10,b+shift+u*.10,w,level+dz,mat)
        for j in range(math.ceil(distance/3),math.ceil((distance+length)/3)):
            p=a+u*(j*3-distance)
            axis_paving.strip(p-v*(width/2-.24),p+v*(width/2-.24),.055,level+.003,"石板路")
            if palms and j%4==2:
                for side in (-1,1):
                    loc=p+v*side*(width/2+2.35)
                    if clearance.is_area_clear(loc.x,loc.y,1.35,allow_hardscape=True):
                        axis_palms.append(loc)
        distance+=length

stone_walk([(277,-594),(265,-567),(282,-506),(303,-421),(317,-345),
            (309,-288),(284,-231),(278,-188),(290,-156)],14,.073,True)
stone_walk([(244,-589),(265,-567),(308,-579)],8,.067)
# A symmetrical fan of granite paving from the foot of the library steps.
axis_u=Vector((.5,.8660254))
axis_s=Vector((.8660254,-.5))
axis_c=Vector((255.774,-125.566))
for side in (-1,1):
    def apron(x,y):
        return axis_c+axis_u*(side*x)+axis_s*y
    stone_walk([apron(0,50),apron(37,50),apron(66,58),apron(96,76),apron(121,86)],9,.083)
    for k in range(7):
        center=apron(34+k*5,45)
        axis_paving.block(center,axis_u,5.01,14,.055,.023,"石板路")
        axis_paving.strip(center-axis_s*7,center+axis_s*7,.095,.081,"水磨石")
stone_walk([(309,-288),(331,-279),(362,-268)],6,.064)
stone_walk([(303,-421),(264,-410),(224,-389)],6,.061)
# 759c90 / 344627 and WX 81: segmented curb, clipped planting and
# diagonal approach markings. Keep the island within the existing 9.7 m bed.
island=Vector((287,-601))
toward_gate=Vector((39,-25)).normalized()
across=Vector((-toward_gate.y,toward_gate.x))
for j in range(96):
    ang=j*2*pi/96
    radial=Vector((cos(ang),sin(ang)))
    tangent=Vector((-radial.y,radial.x))
    axis_paving.block(island+radial*9.48,tangent,.609,.38,.32,.224,"混凝土路缘")
    axis_paving.block(island+radial*8.02,tangent,.553,2.43,.34,.56,"花坛草")
    if j%8==0:
        loc=island+radial*9.47
        axis_paving.circular(loc,.18,.52,.49,"水岸石",12)
        for layer,radius in enumerate((.166,.211,.214,.182,.119)):
            axis_paving.circular(loc,radius,1.01+layer*.069,.07,"混凝土路缘",16)
for side in (-1,1):
    for j in range(5):
        centre=island+toward_gate*(10.45+j*1.42)
        axis_paving.strip(centre,centre+toward_gate*1.24+across*side*2.45,.27,.232,"标线白")
    axis_paving.strip(island+toward_gate*10+across*side*2.5,
                      island+toward_gate*17.7+across*side*2.5,.18,.233,"标线白")
# Brick edge bands and planted buffers along the approach, interrupted at crossings.
for a0,b0 in [((282,-506),(303,-421)),((303,-421),(317,-345))]:
    a,b=Vector(a0),Vector(b0)
    u=(b-a).normalized()
    v=Vector((-u.y,u.x))
    for side in (-1,1):
        axis_paving.strip(a+u*5+v*side*5.81,b-u*5+v*side*5.81,1.48,.086,"红砖")
        for j in range(6,int((b-a).length)-5,2):
            loc=a+u*j+v*side*7.9
            if clearance.is_area_clear(loc.x,loc.y,1.1,allow_hardscape=True):
                axis_paving.block(loc,u,1.98,1.06,.59,.044,"花坛草")
axis_paving.finish("东门中轴 · 花岗岩广场与弧形路缘",grounds)

paving_b.finish("全校建筑散水广场支路停车场与宿舍院落", grounds)


# ==============================================================================
# Realistic Instanced Alpha-Card South-China Vegetation (05 · 植被 & East Gate)
# ==============================================================================
def build_proto_royal_palm():
    """Volumetric Royal Palm: smooth 12-seg curved ringed trunk + 15 multi-tier 3-segment V-folded 3D arching fronds."""
    me = bpy.data.meshes.new("Proto_RoyalPalm")
    bm = bmesh.new()
    uv_layer = bm.loops.layers.uv.new("UVMap")
    n_seg = 12
    z_levels=[(0,.26,0,0),(1.2,.218,0,0)]
    for band in range(1,26):
        z=1.2+band*.34
        r=.184+.033*sin(z*.46)
        z_levels.extend([(z-.026,r,0,0),(z,r+.005,0,0)])
    rings = []
    for zv, rv, cx, cy in z_levels:
        ring = [
            bm.verts.new((cx + rv * cos(i * 2 * pi / n_seg), cy + rv * sin(i * 2 * pi / n_seg), zv))
            for i in range(n_seg)
        ]
        rings.append((zv, ring))
    for r_i in range(len(rings) - 1):
        z0, r0 = rings[r_i]
        z1, r1 = rings[r_i + 1]
        for i in range(n_seg):
            j = (i + 1) % n_seg
            f = bm.faces.new((r0[i], r0[j], r1[j], r1[i]))
            f.material_index = 2 if r_i==0 else 3 if z1-z0<.03 else 0
            f.smooth = True
            for lp, (u_c, v_c) in zip(f.loops, ((i / n_seg, z0 * 0.5), ((i + 1) / n_seg, z0 * 0.5), ((i + 1) / n_seg, z1 * 0.5), (i / n_seg, z1 * 0.5))):
                lp[uv_layer].uv = (u_c, v_c)

    # 15 multi-tier 3D V-folded fronds (5 lower drooping, 6 mid arching, 4 upper rising; 3 arched segments per frond)
    crown_base = Vector((0,0,9.58))
    tiers = [
        (5, -0.18, 2.85, 0.12, 0.74, 1.08, 0.92),  # lower drooping skirt
        (6,  0.34, 3.15, 0.45, 1.10, 0.88, 0.96),  # mid arching ring
        (4,  0.94, 2.40, 0.82, 1.50, 0.58, 0.82),  # upper rising crown
    ]
    for tier_idx, (count_f, pitch, reach, ang_off, lift_h, droop_k, half_w) in enumerate(tiers):
        for k in range(count_f):
            ang = k * 2 * pi / count_f + ang_off + (0.14 if k % 2 else -0.09)
            d_vec = Vector((cos(ang), sin(ang), 0))
            s_vec = Vector((-sin(ang), cos(ang), 0))
            base_z_off = (tier_idx - 1) * 0.16
            rows = []
            for s_i in range(4):
                t = s_i / 3.0
                z_curve = (lift_h + pitch * 0.4) * sin(pi * t * 0.74) - droop_k * (t ** 1.75)
                spine_p = crown_base + Vector((0, 0, base_z_off)) + d_vec * (reach * 1.24 * t) + Vector((0, 0, z_curve))
                w_t = half_w * (0.48 + 0.64 * sin(pi * min(1.0, t * 0.92 + 0.08)))
                v_drop = Vector((0, 0, -0.22 * sin(pi * t * 0.9 + 0.1)))
                v_l = bm.verts.new(spine_p - s_vec * w_t + v_drop)
                v_c = bm.verts.new(spine_p + Vector((0, 0, 0.05 * (1.0 - t))))
                v_r = bm.verts.new(spine_p + s_vec * w_t + v_drop)
                rows.append((t, v_l, v_c, v_r))
            for s_i in range(3):
                t0, l0, c0, r0 = rows[s_i]
                t1, l1, c1, r1 = rows[s_i + 1]
                f1 = bm.faces.new((l0, c0, c1, l1))
                f1.material_index = 1
                f1.smooth = True
                for lp, uv in zip(f1.loops, ((0.0, t0), (0.5, t0), (0.5, t1), (0.0, t1))):
                    lp[uv_layer].uv = uv
                f2 = bm.faces.new((c0, r0, r1, c1))
                f2.material_index = 1
                f2.smooth = True
                for lp, uv in zip(f2.loops, ((0.5, t0), (1.0, t0), (1.0, t1), (0.5, t1))):
                    lp[uv_layer].uv = uv

    bm.normal_update()
    bm.to_mesh(me)
    bm.free()
    me.materials.append(M["王椰灰干"])
    me.materials.append(FOLIAGE_MATS["palm_frond"])
    me.materials.append(M["石灰涂白"])
    me.materials.append(M["环纹"])
    me.update()
    return me


def build_proto_banyan():
    """Volumetric South-China Banyan: smooth buttress trunk + 2-level forked limbs + 22 multi-layer smooth-shaded dome leaf clusters."""
    me = bpy.data.meshes.new("Proto_Banyan")
    bm = bmesh.new()
    uv_layer = bm.loops.layers.uv.new("UVMap")

    def add_tube(pts_r, segs=8, mat_idx=0):
        rings_t = []
        for idx_p, (pt, rad) in enumerate(pts_r):
            if idx_p == 0:
                tang = (pts_r[1][0] - pt).normalized()
            elif idx_p == len(pts_r) - 1:
                tang = (pt - pts_r[-2][0]).normalized()
            else:
                tang = (pts_r[idx_p + 1][0] - pts_r[idx_p - 1][0]).normalized()
            ref = Vector((1, 0, 0)) if abs(tang.z) > 0.92 else Vector((0, 0, 1))
            u_ax = tang.cross(ref).normalized()
            v_ax = tang.cross(u_ax).normalized()
            ring = [
                bm.verts.new(pt + (u_ax * cos(i * 2 * pi / segs) + v_ax * sin(i * 2 * pi / segs)) * rad)
                for i in range(segs)
            ]
            rings_t.append((idx_p, ring))
        for k_r in range(len(rings_t) - 1):
            _, r0 = rings_t[k_r]
            _, r1 = rings_t[k_r + 1]
            v0, v1 = k_r * 0.65, (k_r + 1) * 0.65
            for i in range(segs):
                j = (i + 1) % segs
                f = bm.faces.new((r0[i], r0[j], r1[j], r1[i]))
                f.material_index = mat_idx
                f.smooth = True
                for lp, uv in zip(f.loops, ((i / segs, v0), ((i + 1) / segs, v0), ((i + 1) / segs, v1), (i / segs, v1))):
                    lp[uv_layer].uv = uv

    # 1) Gently curving main trunk with flared banyan buttress root base
    add_tube([
        (Vector((0.00, 0.00, 0.00)), 0.44),
        (Vector((0.03, 0.01, 0.48)), 0.30),
        (Vector((0.05, 0.03, 1.35)), 0.24),
        (Vector((0.06, 0.05, 2.45)), 0.19),
    ], segs=8, mat_idx=0)

    # 2) 5 curved 3D primary limbs + 5 secondary forks reaching into the crown
    for b_i in range(5):
        ba = b_i * 2 * pi / 5 + 0.32
        b_dir = Vector((cos(ba), sin(ba), 0))
        b_side = Vector((-sin(ba), cos(ba), 0))
        p0 = Vector((0.05, 0.05, 2.15 + (b_i % 2) * 0.18))
        p1 = p0 + b_dir * 0.85 + b_side * (0.16 if b_i % 2 else -0.16) + Vector((0, 0, 0.78))
        p2 = p1 + b_dir * 0.90 + Vector((0, 0, 0.72))
        add_tube([(p0, 0.135), (p1, 0.095), (p2, 0.052)], segs=6, mat_idx=0)

        sa = ba + (0.56 if b_i % 2 == 0 else -0.56)
        s_dir = Vector((cos(sa), sin(sa), 0))
        sp2 = p1 + s_dir * 0.96 + Vector((0, 0, 1.08))
        add_tube([(p1, 0.075), (sp2, 0.040)], segs=5, mat_idx=0)

    # 3) 22 multi-layer staggered cupped foliage clusters (3-panel dome-curved leaf tufts with smooth normals)
    prng = random.Random(309)

    def add_cupped_cluster(center_p, yaw, pitch, roll, sz):
        rot = Matrix.Rotation(yaw, 3, "Z") @ Matrix.Rotation(pitch, 3, "X") @ Matrix.Rotation(roll, 3, "Y")
        hw = sz * 0.52 * prng.uniform(0.90, 1.10)
        hh = sz * 0.46 * prng.uniform(0.90, 1.10)
        bend = hw * 0.32
        jit = lambda: prng.uniform(-0.08, 0.08) * sz
        pts_l = [
            Vector((-hw, bend + jit(), hh * 0.92)),
            Vector((-hw * 0.35, -bend * 0.35, hh * 1.06)),
            Vector((hw * 0.35, -bend * 0.35, hh * 1.06)),
            Vector((hw, bend + jit(), hh * 0.92)),
            Vector((-hw * 0.95, bend + jit(), -hh * 0.88)),
            Vector((-hw * 0.35, -bend * 0.35, -hh)),
            Vector((hw * 0.35, -bend * 0.35, -hh)),
            Vector((hw * 0.95, bend + jit(), -hh * 0.88)),
        ]
        vs = [bm.verts.new(center_p + rot @ pt) for pt in pts_l]
        for q_idx, u0, u1 in ((0, 0.0, 0.33), (1, 0.33, 0.67), (2, 0.67, 1.0)):
            f = bm.faces.new((vs[4 + q_idx], vs[5 + q_idx], vs[1 + q_idx], vs[q_idx]))
            f.material_index = 1
            f.smooth = True
            for lp, uv in zip(f.loops, ((u0, 0.0), (u1, 0.0), (u1, 1.0), (u0, 1.0))):
                lp[uv_layer].uv = uv

    # Outer lower-mid skirt (10 staggered clusters)
    for i in range(10):
        ang = i * 2 * pi / 10 + prng.uniform(-0.14, 0.14)
        rad = prng.uniform(1.42, 1.88)
        cz = prng.uniform(3.15, 3.85)
        add_cupped_cluster(
            Vector((cos(ang) * rad, sin(ang) * rad, cz)),
            ang + pi * 0.5 + prng.uniform(-0.25, 0.25),
            prng.uniform(0.32, 0.65),
            prng.uniform(-0.24, 0.24),
            prng.uniform(1.95, 2.38),
        )

    # Mid-upper ring (8 clusters)
    for i in range(8):
        ang = i * 2 * pi / 8 + 0.28 + prng.uniform(-0.15, 0.15)
        rad = prng.uniform(0.72, 1.18)
        cz = prng.uniform(4.05, 4.65)
        add_cupped_cluster(
            Vector((cos(ang) * rad, sin(ang) * rad, cz)),
            ang + pi * 0.5 + prng.uniform(-0.3, 0.3),
            prng.uniform(0.72, 1.10),
            prng.uniform(-0.25, 0.25),
            prng.uniform(1.88, 2.30),
        )

    # Top dome crown (4 overlapping high-angle clusters)
    for i in range(4):
        ang = i * pi * 0.5 + 0.35
        rad = prng.uniform(0.18, 0.42)
        add_cupped_cluster(
            Vector((cos(ang) * rad, sin(ang) * rad, prng.uniform(4.78, 5.18))),
            ang,
            prng.uniform(1.18, 1.42),
            prng.uniform(-0.18, 0.18),
            prng.uniform(2.05, 2.45),
        )

    bm.normal_update()
    bm.to_mesh(me)
    bm.free()
    me.materials.append(FOLIAGE_MATS["banyan_bark"])
    me.materials.append(FOLIAGE_MATS["banyan_leaf"])
    me.update()
    return me


def build_proto_treepit():
    """Granite-curb + loam/gravel tree pit with rounded river pebbles & corner shrub tufts."""
    me = bpy.data.meshes.new("Proto_TreePit")
    bm = bmesh.new()
    uv_layer = bm.loops.layers.uv.new("UVMap")

    def add_box(x0, x1, y0, y1, z0, z1, mat_idx, tile=1.6):
        v0 = bm.verts.new((x0, y0, z0))
        v1 = bm.verts.new((x1, y0, z0))
        v2 = bm.verts.new((x1, y1, z0))
        v3 = bm.verts.new((x0, y1, z0))
        v4 = bm.verts.new((x0, y0, z1))
        v5 = bm.verts.new((x1, y0, z1))
        v6 = bm.verts.new((x1, y1, z1))
        v7 = bm.verts.new((x0, y1, z1))
        for vs in (
            (v4, v5, v6, v7),
            (v0, v1, v5, v4),
            (v1, v2, v6, v5),
            (v2, v3, v7, v6),
            (v3, v0, v4, v7),
        ):
            f = bm.faces.new(vs)
            f.material_index = mat_idx
            for lp in f.loops:
                co = lp.vert.co
                lp[uv_layer].uv = (co.x / tile, co.y / tile)

    # Granite curb border (1.50m x 1.50m outer, 1.24m inner, 0.09m tall)
    o, i, h = 0.75, 0.62, 0.09
    add_box(-o, o, -o, -i, 0.0, h, 0, tile=2.0)
    add_box(-o, o, i, o, 0.0, h, 0, tile=2.0)
    add_box(-o, -i, -i, i, 0.0, h, 0, tile=2.0)
    add_box(i, o, -i, i, 0.0, h, 0, tile=2.0)
    # Recessed dark soil & gravel bed inside curb
    add_box(-i, i, -i, i, 0.0, 0.045, 1, tile=1.4)
    # Decorative river pebbles & low corner groundcover shrub tufts inside the tree pit
    for px, py, pr in ((-0.40, -0.38, 0.08), (0.42, -0.34, 0.07), (-0.36, 0.41, 0.075), (0.39, 0.39, 0.085), (0.04, -0.46, 0.065), (-0.45, 0.05, 0.06)):
        ring_b = [bm.verts.new((px + pr * cos(k * pi / 3), py + pr * sin(k * pi / 3), 0.045)) for k in range(6)]
        v_top = bm.verts.new((px, py, 0.045 + pr * 0.65))
        for k in range(6):
            f = bm.faces.new((ring_b[k], ring_b[(k + 1) % 6], v_top))
            f.material_index = 0
            f.smooth = True
            for lp in f.loops:
                lp[uv_layer].uv = (0.5, 0.5)
    # Low corner shrub balls & warm-colored flowerbed clusters inside the tree pit
    for sx, sy, sr, m_idx in (
        (-0.42, 0.42, 0.16, 2), (0.42, -0.42, 0.16, 2), (-0.42, -0.42, 0.14, 2), (0.42, 0.42, 0.14, 2),
        (-0.28, 0.44, 0.085, 3), (0.28, -0.44, 0.085, 4), (0.44, 0.26, 0.08, 3), (-0.44, -0.26, 0.08, 4),
    ):
        res_s = bmesh.ops.create_icosphere(bm, subdivisions=1, radius=sr, matrix=Matrix.Translation((sx, sy, 0.06 + sr * 0.72)) @ Matrix.Scale(0.75, 4, (0, 0, 1)))
        for v in res_s["verts"]:
            for f in v.link_faces:
                f.material_index = m_idx
                f.smooth = True
                for lp in f.loops:
                    lp[uv_layer].uv = (0.5 + lp.vert.co.x, 0.5 + lp.vert.co.y)

    bm.normal_update()
    bm.to_mesh(me)
    bm.free()
    me.materials.append(M["水岸石"])
    me.materials.append(M["树池泥土"])
    me.materials.append(FOLIAGE_MATS["shrub_leaf"])
    me.materials.append(M["粉花"])
    me.materials.append(M["香槟黄"])
    me.update()
    return me


def build_proto_shrub():
    """Multi-layer 10-panel organic shrub tuft with smooth normals."""
    me = bpy.data.meshes.new("Proto_Shrub")
    bm = bmesh.new()
    uv_layer = bm.loops.layers.uv.new("UVMap")
    s_rng = random.Random(417)
    for i in range(8):
        ang = i * pi / 4 + s_rng.uniform(-0.12, 0.12)
        rot = Matrix.Rotation(ang, 3, "Z") @ Matrix.Rotation(0.38 if i % 2 else -0.28, 3, "X")
        hw = 0.56 * s_rng.uniform(0.88, 1.08)
        c = Vector((cos(ang) * 0.12, sin(ang) * 0.12, 0.46 + (i % 2) * 0.08))
        vs = [bm.verts.new(c + rot @ Vector((x, 0, z))) for x, z in ((-hw, -hw * 0.85), (hw, -hw * 0.85), (hw, hw * 0.85), (-hw, hw * 0.85))]
        f = bm.faces.new(vs)
        f.material_index = 0
        f.smooth = True
        for lp, uv in zip(f.loops, ((0, 0), (1, 0), (1, 1), (0, 1))):
            lp[uv_layer].uv = uv
    for z_top, hw in ((0.60, 0.50), (0.74, 0.36)):
        vs = [bm.verts.new(Vector((x, y, z_top))) for x, y in ((-hw, -hw), (hw, -hw), (hw, hw), (-hw, hw))]
        f = bm.faces.new(vs)
        f.material_index = 0
        f.smooth = True
        for lp, uv in zip(f.loops, ((0, 0), (1, 0), (1, 1), (0, 1))):
            lp[uv_layer].uv = uv

    bm.normal_update()
    bm.to_mesh(me)
    bm.free()
    me.materials.append(FOLIAGE_MATS["shrub_leaf"])
    me.update()
    return me


def build_proto_flower_shrub():
    """Multi-layer flowering bougainvillea shrub with rounded blossom clusters."""
    me = bpy.data.meshes.new("Proto_FlowerShrub")
    bm = bmesh.new()
    uv_layer = bm.loops.layers.uv.new("UVMap")
    for i in range(8):
        ang = i * pi / 4
        rot = Matrix.Rotation(ang, 3, "Z") @ Matrix.Rotation(0.34 if i % 2 else -0.26, 3, "X")
        hw = 0.54
        c = Vector((cos(ang) * 0.10, sin(ang) * 0.10, 0.44 + (i % 2) * 0.06))
        vs = [bm.verts.new(c + rot @ Vector((x, 0, z))) for x, z in ((-hw, -hw * 0.85), (hw, -hw * 0.85), (hw, hw * 0.85), (-hw, hw * 0.85))]
        f = bm.faces.new(vs)
        f.material_index = 0
        f.smooth = True
        for lp, uv in zip(f.loops, ((0, 0), (1, 0), (1, 1), (0, 1))):
            lp[uv_layer].uv = uv
    # Pink bougainvillea blossom clusters on top and sides
    for k in range(6):
        ang = k * pi / 3 + 0.35
        fc = Vector((cos(ang) * 0.28, sin(ang) * 0.28, 0.64 + (k % 2) * 0.10))
        rot = Matrix.Rotation(ang, 3, "Z") @ Matrix.Rotation(0.42, 3, "X")
        hw = 0.22
        vs = [bm.verts.new(fc + rot @ Vector((x, y, 0))) for x, y in ((-hw, -hw), (hw, -hw), (hw, hw), (-hw, hw))]
        f = bm.faces.new(vs)
        f.material_index = 1
        f.smooth = True
        for lp, uv in zip(f.loops, ((0, 0), (1, 0), (1, 1), (0, 1))):
            lp[uv_layer].uv = uv
    bm.normal_update()
    bm.to_mesh(me)
    bm.free()
    me.materials.append(FOLIAGE_MATS["shrub_leaf"])
    me.materials.append(M["粉花"])
    me.update()
    return me


def build_proto_hedge():
    me = bpy.data.meshes.new("Proto_Hedge")
    bm = bmesh.new()
    uv_layer = bm.loops.layers.uv.new("UVMap")
    # Tapered box hedge segment (1.8m x 0.85m x 0.72m) + top foliage cards
    bw, bd, bh = 0.90, 0.44, 0.72
    tw, td = 0.84, 0.36
    b_pts = [(-bw, -bd, 0.0), (bw, -bd, 0.0), (bw, bd, 0.0), (-bw, bd, 0.0)]
    t_pts = [(-tw, -td, bh), (tw, -td, bh), (tw, td, bh), (-tw, td, bh)]
    bv = [bm.verts.new(p) for p in b_pts]
    tv = [bm.verts.new(p) for p in t_pts]
    faces = [
        (tv[0], tv[1], tv[2], tv[3]),
        (bv[0], bv[1], tv[1], tv[0]),
        (bv[1], bv[2], tv[2], tv[1]),
        (bv[2], bv[3], tv[3], tv[2]),
        (bv[3], bv[0], tv[0], tv[3]),
    ]
    for f_vs in faces:
        f = bm.faces.new(f_vs)
        f.material_index = 0
        for lp, uv in zip(f.loops, ((0, 0), (1, 0), (1, 1), (0, 1))):
            lp[uv_layer].uv = uv
    bm.normal_update()
    bm.to_mesh(me)
    bm.free()
    me.materials.append(M["篱冠"])
    me.update()
    return me


def build_proto_car():
    me = bpy.data.meshes.new("Proto_Car")
    bm = bmesh.new()
    uv_layer = bm.loops.layers.uv.new("UVMap")

    def add_box(cx, cy, cz, sx, sy, sz, mat_idx):
        hx, hy = sx * 0.5, sy * 0.5
        v = [
            bm.verts.new((cx + x, cy + y, cz + z))
            for z in (0.0, sz)
            for x, y in ((-hx, -hy), (hx, -hy), (hx, hy), (-hx, hy))
        ]
        for f_idx in ((3, 2, 1, 0), (4, 5, 6, 7), (0, 1, 5, 4), (1, 2, 6, 5), (2, 3, 7, 6), (3, 0, 4, 7)):
            f = bm.faces.new([v[i] for i in f_idx])
            f.material_index = mat_idx
            for lp, uv in zip(f.loops, ((0, 0), (1, 0), (1, 1), (0, 1))):
                lp[uv_layer].uv = uv

    # Lower body, cabin glass, 4 wheels (oriented along +X)
    add_box(0.0, 0.0, 0.22, 4.35, 1.82, 0.68, 0)
    add_box(-0.15, 0.0, 0.90, 2.25, 1.54, 0.52, 1)
    for wx in (-1.35, 1.35):
        for wy in (-0.82, 0.82):
            add_box(wx, wy, 0.0, 0.62, 0.24, 0.56, 2)
    bm.normal_update()
    bm.to_mesh(me)
    bm.free()
    me.materials.append(M["冷灰金属"])
    me.materials.append(M["玻璃"])
    me.materials.append(M["黑灰立柱"])
    me.update()
    return me


def build_proto_ebike():
    me = bpy.data.meshes.new("Proto_EBike")
    bm = bmesh.new()
    uv_layer = bm.loops.layers.uv.new("UVMap")

    def add_box(cx, cy, cz, sx, sy, sz, mat_idx):
        hx, hy = sx * 0.5, sy * 0.5
        v = [
            bm.verts.new((cx + x, cy + y, cz + z))
            for z in (0.0, sz)
            for x, y in ((-hx, -hy), (hx, -hy), (hx, hy), (-hx, hy))
        ]
        for f_idx in ((4, 5, 6, 7), (0, 1, 5, 4), (1, 2, 6, 5), (2, 3, 7, 6), (3, 0, 4, 7)):
            f = bm.faces.new([v[i] for i in f_idx])
            f.material_index = mat_idx
            for lp, uv in zip(f.loops, ((0, 0), (1, 0), (1, 1), (0, 1))):
                lp[uv_layer].uv = uv

    add_box(0.0, 0.0, 0.22, 1.55, 0.42, 0.55, 0)
    add_box(0.55, 0.0, 0.77, 0.22, 0.62, 0.35, 1)
    for wx in (-0.52, 0.52):
        add_box(wx, 0.0, 0.0, 0.42, 0.14, 0.42, 1)
    bm.normal_update()
    bm.to_mesh(me)
    bm.free()
    me.materials.append(M["迎新棚蓝"])
    me.materials.append(M["黑灰立柱"])
    me.update()
    return me


def build_proto_shared_bike():
    """High-detail GPU-instanced Qingju cyan-teal shared bicycle (torus tires, rims, triangular tubular frame, swept handlebar, basket, saddle, pedals, mudguard)."""
    me = bpy.data.meshes.new("Proto_SharedBike")
    bm = bmesh.new()
    uv_layer = bm.loops.layers.uv.new("UVMap")

    def add_tube(p0, p1, r, segs, mat_idx):
        a, b = Vector(p0), Vector(p1)
        d = b - a
        if d.length < 1e-5:
            return
        ax = d.normalized()
        ref = Vector((0, 0, 1)) if abs(ax.z) < 0.92 else Vector((1, 0, 0))
        u = ax.cross(ref).normalized()
        v = ax.cross(u).normalized()
        ring0 = [bm.verts.new(a + (u * cos(i * 2 * pi / segs) + v * sin(i * 2 * pi / segs)) * r) for i in range(segs)]
        ring1 = [bm.verts.new(b + (u * cos(i * 2 * pi / segs) + v * sin(i * 2 * pi / segs)) * r) for i in range(segs)]
        for i in range(segs):
            j = (i + 1) % segs
            f = bm.faces.new((ring0[i], ring0[j], ring1[j], ring1[i]))
            f.material_index = mat_idx
            f.smooth = True
            for lp, uv in zip(f.loops, ((0, 0), (1, 0), (1, 1), (0, 1))):
                lp[uv_layer].uv = uv

    def add_torus(center, major_r, minor_r, seg_u, seg_v, mat_idx, arc=2 * pi, start_ang=0.0):
        c = Vector(center)
        rings = []
        steps = seg_u if arc >= 2 * pi - 1e-3 else seg_u + 1
        for i in range(steps):
            phi = start_ang + arc * (i / seg_u)
            rc = Vector((cos(phi), 0.0, sin(phi)))
            ring = []
            for j in range(seg_v):
                th = j * 2 * pi / seg_v
                pt = c + rc * (major_r + minor_r * cos(th)) + Vector((0.0, minor_r * sin(th), 0.0))
                ring.append(bm.verts.new(pt))
            rings.append(ring)
        lim = seg_u if arc >= 2 * pi - 1e-3 else seg_u
        for i in range(lim):
            ni = (i + 1) % len(rings)
            for j in range(seg_v):
                nj = (j + 1) % seg_v
                f = bm.faces.new((rings[i][j], rings[ni][j], rings[ni][nj], rings[i][nj]))
                f.material_index = mat_idx
                f.smooth = True
                for lp, uv in zip(f.loops, ((0, 0), (1, 0), (1, 1), (0, 1))):
                    lp[uv_layer].uv = uv

    def add_box(cx, cy, cz, sx, sy, sz, mat_idx, tilt_y=0.0):
        hx, hy, hz = sx * 0.5, sy * 0.5, sz * 0.5
        rot = Matrix.Rotation(tilt_y, 3, "Y")
        c = Vector((cx, cy, cz))
        v = [
            bm.verts.new(c + rot @ Vector((x, y, z)))
            for z in (-hz, hz)
            for x, y in ((-hx, -hy), (hx, -hy), (hx, hy), (-hx, hy))
        ]
        for f_idx in ((3, 2, 1, 0), (4, 5, 6, 7), (0, 1, 5, 4), (1, 2, 6, 5), (2, 3, 7, 6), (3, 0, 4, 7)):
            f = bm.faces.new([v[i] for i in f_idx])
            f.material_index = mat_idx
            for lp, uv in zip(f.loops, ((0, 0), (1, 0), (1, 1), (0, 1))):
                lp[uv_layer].uv = uv

    # 1) Front & rear Torus tires (mat 1: rubber) + metallic wheel rims & spoke hubs (mat 2: silver/metal)
    w_r = 0.285
    for wx in (-0.53, 0.53):
        add_torus((wx, 0.0, w_r), w_r - 0.032, 0.032, 18, 6, 1)
        add_torus((wx, 0.0, w_r), w_r - 0.062, 0.014, 16, 4, 2)
        add_tube((wx, -0.055, w_r), (wx, 0.055, w_r), 0.028, 8, 2)
        for sp_i in range(6):
            sa = sp_i * pi / 3.0
            add_tube((wx, 0.0, w_r), (wx + cos(sa) * (w_r - 0.065), 0.0, w_r + sin(sa) * (w_r - 0.065)), 0.007, 4, 2)

    # 2) Rear mudguard arc (mat 0: cyan-teal)
    add_torus((-0.53, 0.0, w_r), w_r + 0.022, 0.016, 8, 4, 0, arc=pi * 0.95, start_ang=pi * 0.15)

    # 3) Slanted front fork, triangular/step-through cyan-teal tubular frame & rear stays (mat 0)
    bb = (-0.10, 0.0, 0.27)
    seat_top = (-0.22, 0.0, 0.71)
    head_bot = (0.37, 0.0, 0.62)
    head_top = (0.32, 0.0, 0.80)
    add_tube(bb, seat_top, 0.024, 6, 0)         # seat tube
    add_tube(bb, head_bot, 0.026, 6, 0)         # down tube
    add_tube((-0.18, 0.0, 0.56), head_top, 0.020, 6, 0)  # step-through upper brace
    add_tube(head_bot, head_top, 0.024, 6, 0)   # head tube
    for sy in (-0.045, 0.045):
        add_tube((0.37, sy, 0.62), (0.53, sy, w_r), 0.015, 5, 0)   # front fork blades
        add_tube(bb, (-0.53, sy, w_r), 0.014, 5, 0)                # chainstays
        add_tube((-0.20, sy * 0.5, 0.64), (-0.53, sy, w_r), 0.013, 5, 0)  # seatstays

    # 4) Seatpost + ergonomic black saddle (mat 2 & mat 1)
    add_tube(seat_top, (-0.25, 0.0, 0.82), 0.016, 6, 2)
    add_box(-0.26, 0.0, 0.84, 0.25, 0.15, 0.055, 1, tilt_y=-0.08)

    # 5) Stem + swept handlebar + black rubber grips (mat 2 & mat 1)
    add_tube(head_top, (0.30, 0.0, 0.93), 0.018, 6, 2)
    add_tube((0.30, -0.22, 0.93), (0.30, 0.22, 0.93), 0.015, 6, 2)
    add_tube((0.30, -0.22, 0.93), (0.24, -0.27, 0.92), 0.018, 6, 1)
    add_tube((0.30, 0.22, 0.93), (0.24, 0.27, 0.92), 0.018, 6, 1)

    # 6) Wireframe front basket + support strut (mat 2)
    add_tube((0.37, 0.0, 0.62), (0.50, 0.0, 0.68), 0.012, 4, 2)
    bx0, bx1, by0, by1, bz0, bz1 = 0.40, 0.64, -0.15, 0.15, 0.68, 0.87
    for z_ring in (bz0, bz1):
        add_tube((bx0, by0, z_ring), (bx1, by0, z_ring), 0.008, 4, 2)
        add_tube((bx1, by0, z_ring), (bx1, by1, z_ring), 0.008, 4, 2)
        add_tube((bx1, by1, z_ring), (bx0, by1, z_ring), 0.008, 4, 2)
        add_tube((bx0, by1, z_ring), (bx0, by0, z_ring), 0.008, 4, 2)
    for px, py in ((bx0, by0), (bx1, by0), (bx1, by1), (bx0, by1)):
        add_tube((px, py, bz0), (px, py, bz1), 0.008, 4, 2)
    add_box(0.52, 0.0, bz0 + 0.01, 0.23, 0.29, 0.015, 2)

    # 7) Crankset & pedals (mat 2 & mat 1)
    add_tube((-0.10, -0.10, 0.27), (-0.10, 0.10, 0.27), 0.014, 5, 2)
    add_tube((-0.10, -0.10, 0.27), (-0.10, -0.10, 0.14), 0.011, 4, 2)
    add_tube((-0.10, 0.10, 0.27), (-0.10, 0.10, 0.40), 0.011, 4, 2)
    add_box(-0.10, -0.14, 0.14, 0.09, 0.08, 0.025, 1)
    add_box(-0.10, 0.14, 0.40, 0.09, 0.08, 0.025, 1)

    bm.normal_update()
    bm.to_mesh(me)
    bm.free()
    me.materials.append(M["单车青"])
    me.materials.append(M["黑灰立柱"])
    me.materials.append(M["冷灰金属"])
    me.update()
    return me


def build_proto_bench():
    """Slatted hardwood campus bench with cast-iron armrests and legs."""
    me = bpy.data.meshes.new("Proto_Bench")
    bm = bmesh.new()
    uv_layer = bm.loops.layers.uv.new("UVMap")

    def add_box(cx, cy, cz, sx, sy, sz, mat_idx):
        hx, hy = sx * 0.5, sy * 0.5
        v = [
            bm.verts.new((cx + x, cy + y, cz + z))
            for z in (0.0, sz)
            for x, y in ((-hx, -hy), (hx, -hy), (hx, hy), (-hx, hy))
        ]
        for f_idx in ((4, 5, 6, 7), (0, 1, 5, 4), (1, 2, 6, 5), (2, 3, 7, 6), (3, 0, 4, 7)):
            f = bm.faces.new([v[i] for i in f_idx])
            f.material_index = mat_idx
            for lp, uv in zip(f.loops, ((0, 0), (1, 0), (1, 1), (0, 1))):
                lp[uv_layer].uv = uv

    # 3 slatted wooden seat planks + 3 backrest planks
    for sy in (-0.16, 0.0, 0.16):
        add_box(0.0, sy, 0.40, 1.85, 0.12, 0.055, 0)
    for bz in (0.52, 0.66, 0.80):
        add_box(0.0, -0.22, bz, 1.85, 0.055, 0.10, 0)
    # Cast-iron side frames, legs & armrests
    for lx in (-0.78, 0.78):
        add_box(lx, 0.0, 0.0, 0.07, 0.48, 0.40, 1)
        add_box(lx, -0.22, 0.40, 0.06, 0.06, 0.46, 1)
        add_box(lx, -0.02, 0.56, 0.06, 0.44, 0.05, 1)
        add_box(lx, 0.19, 0.40, 0.05, 0.05, 0.18, 1)
    bm.normal_update()
    bm.to_mesh(me)
    bm.free()
    me.materials.append(M["木栈道"])
    me.materials.append(M["铁艺深灰"])
    me.update()
    return me


def build_proto_trash_bin():
    """Dual-compartment campus recycling & trash sorting station with canopy roof."""
    me = bpy.data.meshes.new("Proto_TrashBin")
    bm = bmesh.new()
    uv_layer = bm.loops.layers.uv.new("UVMap")

    def add_box(cx, cy, cz, sx, sy, sz, mat_idx):
        hx, hy = sx * 0.5, sy * 0.5
        v = [
            bm.verts.new((cx + x, cy + y, cz + z))
            for z in (0.0, sz)
            for x, y in ((-hx, -hy), (hx, -hy), (hx, hy), (-hx, hy))
        ]
        for f_idx in ((4, 5, 6, 7), (0, 1, 5, 4), (1, 2, 6, 5), (2, 3, 7, 6), (3, 0, 4, 7)):
            f = bm.faces.new([v[i] for i in f_idx])
            f.material_index = mat_idx
            for lp, uv in zip(f.loops, ((0, 0), (1, 0), (1, 1), (0, 1))):
                lp[uv_layer].uv = uv

    # Base plinth + two sorting bins (blue recyclable + green other) + upright posts + canopy
    add_box(0.0, 0.0, 0.0, 1.15, 0.48, 0.06, 0)
    add_box(-0.26, 0.0, 0.06, 0.44, 0.38, 0.78, 1)
    add_box(0.26, 0.0, 0.06, 0.44, 0.38, 0.78, 2)
    for px in (-0.52, 0.52):
        add_box(px, 0.0, 0.06, 0.06, 0.06, 1.32, 0)
    add_box(0.0, 0.0, 1.36, 1.24, 0.56, 0.08, 0)
    bm.normal_update()
    bm.to_mesh(me)
    bm.free()
    me.materials.append(M["冷灰金属"])
    me.materials.append(M["迎新棚蓝"])
    me.materials.append(M["导览绿"])
    me.update()
    return me


def build_proto_sport_light():
    me = bpy.data.meshes.new("Proto_SportLight")
    bm = bmesh.new()
    uv_layer = bm.loops.layers.uv.new("UVMap")

    def add_box(cx, cy, cz, sx, sy, sz, mat_idx):
        hx, hy = sx * 0.5, sy * 0.5
        v = [
            bm.verts.new((cx + x, cy + y, cz + z))
            for z in (0.0, sz)
            for x, y in ((-hx, -hy), (hx, -hy), (hx, hy), (-hx, hy))
        ]
        for f_idx in ((4, 5, 6, 7), (0, 1, 5, 4), (1, 2, 6, 5), (2, 3, 7, 6), (3, 0, 4, 7)):
            f = bm.faces.new([v[i] for i in f_idx])
            f.material_index = mat_idx
            for lp, uv in zip(f.loops, ((0, 0), (1, 0), (1, 1), (0, 1))):
                lp[uv_layer].uv = uv

    add_box(0.0, 0.0, 0.0, 0.28, 0.28, 10.5, 0)
    add_box(0.0, 0.25, 10.45, 1.8, 0.32, 0.55, 0)
    add_box(0.0, 0.42, 10.50, 1.5, 0.10, 0.42, 1)
    bm.normal_update()
    bm.to_mesh(me)
    bm.free()
    me.materials.append(M["冷灰金属"])
    me.materials.append(M["标线白"])
    me.update()
    return me


def build_proto_ac_louver():
    """Instanced dormitory AC outdoor unit + metallic horizontal louver grille box."""
    me = bpy.data.meshes.new("Proto_AC_Louver")
    bm = bmesh.new()
    uv_layer = bm.loops.layers.uv.new("UVMap")

    def add_box(cx, cy, cz, sx, sy, sz, mat_idx):
        x0, x1 = cx - sx * 0.5, cx + sx * 0.5
        y0, y1 = cy - sy * 0.5, cy + sy * 0.5
        z0, z1 = cz, cz + sz
        vs = [
            bm.verts.new((x0, y0, z0)), bm.verts.new((x1, y0, z0)),
            bm.verts.new((x1, y1, z0)), bm.verts.new((x0, y1, z0)),
            bm.verts.new((x0, y0, z1)), bm.verts.new((x1, y0, z1)),
            bm.verts.new((x1, y1, z1)), bm.verts.new((x0, y1, z1)),
        ]
        for fvs in ((vs[4], vs[5], vs[6], vs[7]), (vs[0], vs[1], vs[5], vs[4]), (vs[1], vs[2], vs[6], vs[5]),
                    (vs[2], vs[3], vs[7], vs[6]), (vs[3], vs[0], vs[4], vs[7])):
            f = bm.faces.new(fvs)
            f.material_index = mat_idx
            for lp in f.loops:
                lp[uv_layer].uv = (lp.vert.co.x + lp.vert.co.y, lp.vert.co.z)

    # Local +X points outward from wall, Y along wall, Z up
    # Inner white AC outdoor unit housing
    add_box(0.06, 0.0, 0.06, 0.34, 0.78, 0.58, 0)
    # Dark fan grille recess on front
    add_box(0.24, -0.10, 0.14, 0.04, 0.40, 0.40, 1)
    # Outer architectural metallic louver frame (top, bottom, left, right + 4 horizontal slats)
    add_box(0.14, 0.0, 0.00, 0.44, 0.94, 0.04, 2)
    add_box(0.14, 0.0, 0.68, 0.44, 0.94, 0.04, 2)
    add_box(0.14, -0.45, 0.04, 0.44, 0.04, 0.64, 2)
    add_box(0.14, 0.45, 0.04, 0.44, 0.04, 0.64, 2)
    for sz_i in range(4):
        add_box(0.35, 0.0, 0.12 + sz_i * 0.145, 0.05, 0.88, 0.035, 2)

    bm.normal_update()
    bm.to_mesh(me)
    bm.free()
    me.materials.append(M["石灰白"])
    me.materials.append(M["黑灰立柱"])
    me.materials.append(M["冷灰金属"])
    me.update()
    return me


def build_proto_hvac_unit():
    """Instanced rooftop HVAC air-handling chiller unit with dual top fan shrouds."""
    me = bpy.data.meshes.new("Proto_HVAC_Unit")
    bm = bmesh.new()
    uv_layer = bm.loops.layers.uv.new("UVMap")

    def add_box(cx, cy, cz, sx, sy, sz, mat_idx):
        x0, x1 = cx - sx * 0.5, cx + sx * 0.5
        y0, y1 = cy - sy * 0.5, cy + sy * 0.5
        z0, z1 = cz, cz + sz
        vs = [
            bm.verts.new((x0, y0, z0)), bm.verts.new((x1, y0, z0)),
            bm.verts.new((x1, y1, z0)), bm.verts.new((x0, y1, z0)),
            bm.verts.new((x0, y0, z1)), bm.verts.new((x1, y0, z1)),
            bm.verts.new((x1, y1, z1)), bm.verts.new((x0, y1, z1)),
        ]
        for fvs in ((vs[4], vs[5], vs[6], vs[7]), (vs[0], vs[1], vs[5], vs[4]), (vs[1], vs[2], vs[6], vs[5]),
                    (vs[2], vs[3], vs[7], vs[6]), (vs[3], vs[0], vs[4], vs[7])):
            f = bm.faces.new(fvs)
            f.material_index = mat_idx
            for lp in f.loops:
                lp[uv_layer].uv = (lp.vert.co.x * 0.5, lp.vert.co.z * 0.5)

    # Concrete plinth + main metallic housing + dark louver intake panels + 2 top fan rings
    add_box(0.0, 0.0, 0.0, 2.8, 1.5, 0.16, 2)
    add_box(0.0, 0.0, 0.16, 2.6, 1.35, 1.28, 0)
    add_box(0.0, 0.69, 0.34, 2.1, 0.04, 0.78, 1)
    add_box(0.0, -0.69, 0.34, 2.1, 0.04, 0.78, 1)
    for fx in (-0.65, 0.65):
        add_box(fx, 0.0, 1.44, 0.88, 0.88, 0.24, 1)

    bm.normal_update()
    bm.to_mesh(me)
    bm.free()
    me.materials.append(M["冷灰金属"])
    me.materials.append(M["黑灰立柱"])
    me.materials.append(M["水泥台基"])
    me.update()
    return me


def build_proto_cooling_tower():
    """Instanced rooftop cylindrical HVAC cooling tower."""
    me = bpy.data.meshes.new("Proto_CoolingTower")
    bm = bmesh.new()
    uv_layer = bm.loops.layers.uv.new("UVMap")
    n_seg = 10
    z_rings = [(0.0, 1.15), (0.35, 1.15), (0.45, 1.05), (1.95, 1.05), (2.25, 0.72), (2.55, 0.72)]
    rings = []
    for zv, rv in z_rings:
        rings.append([bm.verts.new((rv * cos(i * 2 * pi / n_seg), rv * sin(i * 2 * pi / n_seg), zv)) for i in range(n_seg)])
    for r_i in range(len(rings) - 1):
        mat_idx = 2 if r_i == 0 else (1 if r_i in (1, 4) else 0)
        for i in range(n_seg):
            j = (i + 1) % n_seg
            f = bm.faces.new((rings[r_i][i], rings[r_i][j], rings[r_i + 1][j], rings[r_i + 1][i]))
            f.material_index = mat_idx
            f.smooth = True
            for lp in f.loops:
                lp[uv_layer].uv = (i / n_seg, z_rings[r_i][0] * 0.4)
    # Dark top fan opening cap
    f_top = bm.faces.new(rings[-1])
    f_top.material_index = 1
    for lp in f_top.loops:
        lp[uv_layer].uv = (0.5, 0.5)

    bm.normal_update()
    bm.to_mesh(me)
    bm.free()
    me.materials.append(M["冷灰金属"])
    me.materials.append(M["黑灰立柱"])
    me.materials.append(M["水泥台基"])
    me.update()
    return me


proto_palm = build_proto_royal_palm()
proto_banyan = build_proto_banyan()
proto_treepit = build_proto_treepit()
proto_ac_louver = build_proto_ac_louver()
proto_hvac = build_proto_hvac_unit()
proto_cooling_tower = build_proto_cooling_tower()
proto_shrub = build_proto_shrub()
proto_flower = build_proto_flower_shrub()
proto_hedge = build_proto_hedge()
proto_car = build_proto_car()
proto_ebike = build_proto_ebike()
proto_bench = build_proto_bench()
proto_sport_light = build_proto_sport_light()

veg_col = next(c for c in campus.children if c.name.startswith("05 ·"))


def make_instance_group(name, target_col=veg_col):
    emp = bpy.data.objects.new(name, None)
    emp.empty_display_type = "PLAIN_AXES"
    emp.empty_display_size = 1.0
    target_col.objects.link(emp)
    return emp


grp_palm = make_instance_group("植被实例 · 大王椰")
grp_banyan = make_instance_group("植被实例 · 榕树")
grp_shrub = make_instance_group("植被实例 · 球形灌木")
grp_flower = make_instance_group("植被实例 · 三角梅花灌木")
grp_hedge = make_instance_group("植被实例 · 修剪绿篱")

grp_cars = make_instance_group("设施实例 · 简约汽车", grounds)
grp_ebikes = make_instance_group("设施实例 · 电动车", grounds)
grp_benches = make_instance_group("设施实例 · 休息长椅", grounds)
grp_lights = make_instance_group("设施实例 · 球场高杆灯", grounds)
grp_treepits = make_instance_group("设施实例 · 行道树池", grounds)
grp_ac_louvers = make_instance_group("设施实例 · 空调外机格栅", grounds)
grp_hvac = make_instance_group("设施实例 · 屋顶空调机组", grounds)
grp_cooling_towers = make_instance_group("设施实例 · 屋顶冷却塔", grounds)

skipped_road_veg = 0
treepit_count = 0


def spawn_instance(name, proto, parent_empty, loc, scale_xyz, yaw, target_col):
    ob = bpy.data.objects.new(name, proto)
    ob.location = loc
    ob.scale = (*scale_xyz[:2],max(.91,min(1.18,scale_xyz[2]))) if proto is proto_palm else scale_xyz
    ob.rotation_euler = (0.0, 0.0, yaw)
    ob.parent = parent_empty
    target_col.objects.link(ob)
    return ob


for idx_ac, (loc_ac, yaw_ac) in enumerate(ac_louver_anchors):
    spawn_instance(f"空调格栅_{idx_ac:03d}", proto_ac_louver, grp_ac_louvers, loc_ac, (1.0, 1.0, 1.0), yaw_ac, grounds)
for idx_hv, (loc_hv, yaw_hv, sc_hv) in enumerate(hvac_anchors):
    spawn_instance(f"屋顶空调_{idx_hv:03d}", proto_hvac, grp_hvac, loc_hv, (sc_hv, sc_hv, sc_hv), yaw_hv, grounds)
for idx_ct, (loc_ct, yaw_ct) in enumerate(cooling_tower_anchors):
    spawn_instance(f"屋顶冷却塔_{idx_ct:03d}", proto_cooling_tower, grp_cooling_towers, loc_ct, (1.0, 1.0, 1.0), yaw_ct, grounds)


def spawn_tree(name, proto, parent_empty, loc, scale_xyz, yaw, check_road=True, margin=1.1, allow_hardscape=False):
    global skipped_road_veg, treepit_count
    # Keep 知味园 (170640776) McDonald's & east storefront plaza clear of blocking trees
    if -456.0 <= loc[0] <= -426.0 and -830.0 <= loc[1] <= -758.0:
        skipped_road_veg += 1
        return None
    # Keep 膳香园 (1306711848) east-southeast entrance colonnade & plaza facing 六教 clear of blocking trees
    sx_rel = Vector((loc[0] - 388.3, loc[1] - 526.25))
    sx_u = Vector((0.510, 0.860))
    sx_n = Vector((0.860, -0.510))
    if abs(sx_rel.dot(sx_u)) <= 56.0 and -2.0 <= sx_rel.dot(sx_n) <= 18.0:
        skipped_road_veg += 1
        return None
    # Keep Library (20125294) front grand steps & red-carpet axis clear of blocking trees
    lib_rel = Vector((loc[0] - 256.0, loc[1] - (-126.0)))
    lib_u = Vector((0.5, 0.8660254))
    lib_s = Vector((0.8660254, -0.5))
    if abs(lib_rel.dot(lib_u)) <= 12.0 and 24.0 <= lib_rel.dot(lib_s) <= 50.0:
        skipped_road_veg += 1
        return None
    if check_road and clearance.is_veg_blocked(loc[0], loc[1], margin=margin, allow_hardscape=allow_hardscape):
        nudged = None
        for r_nudge in (2.2, 3.8):
            for ang_i in range(8):
                ang = ang_i * pi / 4
                nx, ny = loc[0] + cos(ang) * r_nudge, loc[1] + sin(ang) * r_nudge
                if not clearance.is_veg_blocked(nx, ny, margin=margin + 0.15, allow_hardscape=allow_hardscape):
                    nudged = (nx, ny, loc[2])
                    break
            if nudged:
                break
        if nudged is None:
            skipped_road_veg += 1
            return None
        loc = nudged
    ob = spawn_instance(name, proto, parent_empty, loc, scale_xyz, yaw, veg_col)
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
        spawn_tree(f"{prefix}_大王椰", proto_palm, grp_palm, pos_xy, (w_scale, w_scale, h_scale), veg_rng.uniform(0, 2 * pi), margin=1.2)
    elif sc_base < 0.92 and idx_tree % 4 == 0:
        s_sc = sc_base * veg_rng.uniform(1.3, 1.7)
        spawn_tree(f"{prefix}_灌木", proto_shrub, grp_shrub, pos_xy, (s_sc, s_sc, s_sc * 0.9), veg_rng.uniform(0, 2 * pi), margin=0.95)
    else:
        w_sc = sc_base * veg_rng.uniform(0.92, 1.18)
        h_sc = sc_base * veg_rng.uniform(0.95, 1.16)
        spawn_tree(f"{prefix}_榕树", proto_banyan, grp_banyan, pos_xy, (w_sc, w_sc, h_sc), veg_rng.uniform(0, 2 * pi), margin=1.25)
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
        spawn_tree(f"东门广场 · 大王椰_{p_i:02d}", proto_palm, grp_palm, ploc, (0.95, 0.95, 1.05 + 0.08 * (p_i % 3)), veg_rng.uniform(0, 2 * pi), check_road=False)

upgrade_east_gate(sign_batch, grounds, entrances)

e = Vector((287, -601))
east_detail = Batch()
east_detail.orig = Vector((e.x, e.y, 0))
for j in range(18):
    t = 2 * pi * j / 18
    p_f = e + Vector((cos(t) * 4.07, sin(t) * 4.07))
    spawn_tree(f"东门花坛_灌木_{j:02d}", proto_flower if j % 2 == 0 else proto_shrub, grp_flower if j % 2 == 0 else grp_shrub, (p_f.x, p_f.y, 0.14), (0.65, 0.65, 0.55), rng.uniform(0, 2 * pi), check_road=False)
for idx_s, (u0, v0) in enumerate(((-18, 25), (-32, 34), (-47, 43), (-18, -26), (-33, -14))):
    a_s = e + Vector((u0, v0))
    spawn_tree(f"东门绿篱_大灌木_{idx_s:02d}", proto_shrub, grp_shrub, (a_s.x, a_s.y, 0.05), (1.45, 1.45, 1.25), rng.uniform(0, 2 * pi), check_road=False)
    spawn_tree(f"东门绿篱_旁灌木_{idx_s:02d}", proto_flower, grp_flower, (a_s.x + 1.45, a_s.y + 0.39, 0.05), (1.15, 1.15, 1.0), rng.uniform(0, 2 * pi), check_road=False)
east_detail.finish("东门地球仪 · 花坛与绿篱", entrances)

for i in range(1, 17):
    centerline = e + Vector((-0.866, 0.5)) * (18 + i * 11)
    for side in (-1, 1):
        p_p = centerline + Vector((0.5, 0.866)) * (side * 15.2)
        h_sc = (5.7 + rng.uniform(-0.55, 0.65)) / 5.0
        spawn_tree(f"东门大道_大王椰_{i:02d}_{side}", proto_palm, grp_palm, (p_p.x, p_p.y, 0.08), (1.0, 1.0, h_sc), rng.uniform(0, 2 * pi), margin=0.95)
        small = centerline + Vector((0.5, 0.866)) * (side * 13.0)
        spawn_tree(f"东门大道_绿篱_{i:02d}_{side}", proto_hedge, grp_hedge, (small.x, small.y, 0.02), (1.25, 1.0, 0.95), atan2(0.5, -0.866), margin=0.85)
        if i % 2 == 0:
            outer_sh = centerline + Vector((0.5, 0.866)) * (side * 14.3)
            spawn_tree(f"东门大道_花灌木_{i:02d}_{side}", proto_flower, grp_flower, (outer_sh.x, outer_sh.y, 0.05), (0.88, 0.88, 0.76), rng.uniform(0, 2 * pi), margin=0.85)

# Phase 3-2A: Building/Courtyard Planter Flower Shrubs
for p_i, (pl_pos, is_fl) in enumerate(plaza_planters):
    for sub in (-0.45, 0.45):
        sp = (pl_pos.x + sub * 0.6, pl_pos.y + sub * 0.4, pl_pos.z)
        spawn_tree(f"花坛花灌木_{p_i:03d}_{sub:+.1f}", proto_flower if is_fl else proto_shrub, grp_flower if is_fl else grp_shrub, sp, (0.78, 0.78, 0.72), veg_rng.uniform(0, 2 * pi), check_road=False)

# Phase 3-2B: Road-edge Continuous Hedges & Bougainvillea Flower Shrubs
placed_hedge_pts = []
hedge_cell = 8.0
hedge_grid = set()
for s_pt, s_n in clearance.road_edge_samples[::3]:
    if len(placed_hedge_pts) >= 420:
        break
    for side in (-1, 1):
        cand = s_pt + s_n * (side * 6.8)
        key_c = (int(cand.x // hedge_cell), int(cand.y // hedge_cell))
        if key_c in hedge_grid:
            continue
        if not clearance.is_inside_campus(cand.x, cand.y):
            continue
        if clearance.is_veg_blocked(cand.x, cand.y, margin=1.05):
            continue
        hedge_grid.add(key_c)
        placed_hedge_pts.append(cand)
        yaw_h = atan2(-s_n.x, s_n.y)
        if len(placed_hedge_pts) % 3 == 0:
            spawn_instance(f"沿路花灌木_{len(placed_hedge_pts):03d}", proto_flower, grp_flower, (cand.x, cand.y, 0.02), (1.05, 1.05, 0.92), veg_rng.uniform(0, 2 * pi), veg_col)
        else:
            spawn_instance(f"沿路绿篱_{len(placed_hedge_pts):03d}", proto_hedge, grp_hedge, (cand.x, cand.y, 0.02), (1.15, 0.95, 0.95), yaw_h, veg_col)

# Phase 3-2C: Natural Clustered Campus Woods (target total 05 · 植被 = 2,650 - 2,850)
placed_pts = [(o.location.x, o.location.y) for o in veg_col.objects if o.type == "MESH"]
VEG_MIN_DIST2 = 4.2 * 4.2
PCELL = 6.0
p_grid = defaultdict(list)
for px, py in placed_pts:
    p_grid[(int(px // PCELL), int(py // PCELL))].append((px, py))


def too_close_to_veg(x, y, min_d2=VEG_MIN_DIST2):
    gx, gy = int(x // PCELL), int(y // PCELL)
    for ix in range(gx - 1, gx + 2):
        for iy in range(gy - 1, gy + 2):
            for ox, oy in p_grid.get((ix, iy), ()):
                if (ox - x) ** 2 + (oy - y) ** 2 < min_d2:
                    return True
    return False


def try_add_cluster_veg(x, y, kind_roll):
    if not clearance.is_inside_campus(x, y):
        return False
    if clearance.is_veg_blocked(x, y, margin=1.45):
        return False
    if too_close_to_veg(x, y):
        return False
    p_grid[(int(x // PCELL), int(y // PCELL))].append((x, y))
    idx_n = sum(len(v) for v in p_grid.values())
    if kind_roll < 0.52:
        sc = veg_rng.uniform(0.88, 1.24)
        spawn_instance(f"林荫榕树_{idx_n:04d}", proto_banyan, grp_banyan, (x, y, 0.0), (sc, sc, sc * veg_rng.uniform(0.95, 1.12)), veg_rng.uniform(0, 2 * pi), veg_col)
    elif kind_roll < 0.70:
        sc = veg_rng.uniform(0.90, 1.18)
        spawn_instance(f"林荫椰树_{idx_n:04d}", proto_palm, grp_palm, (x, y, 0.0), (sc, sc, sc * veg_rng.uniform(0.95, 1.22)), veg_rng.uniform(0, 2 * pi), veg_col)
    elif kind_roll < 0.86:
        sc = veg_rng.uniform(0.95, 1.45)
        spawn_instance(f"林下灌木_{idx_n:04d}", proto_shrub, grp_shrub, (x, y, 0.0), (sc, sc, sc * 0.90), veg_rng.uniform(0, 2 * pi), veg_col)
    else:
        sc = veg_rng.uniform(0.95, 1.35)
        spawn_instance(f"林缘花灌木_{idx_n:04d}", proto_flower, grp_flower, (x, y, 0.0), (sc, sc, sc * 0.88), veg_rng.uniform(0, 2 * pi), veg_col)
    return True


# Seed cluster centers across East Gate flanks, lakeshores, academic lawns, and campus edges
cluster_seeds = [
    # East gate north & south flanks (dense near East Gate boulevard)
    (320, -490), (355, -530), (260, -460), (210, -510), (295, -535), (245, -545), (345, -570),
    (315, -670), (275, -715), (210, -680), (350, -630), (290, -645), (235, -640), (195, -605),
    (165, -560), (130, -630), (140, -720),
    # Lakeshore groves (Swan, Lotus, Droplet, North lake)
    (-90, -40), (10, -30), (-155, -160), (-155, -350), (-80, -450), (-210, -560),
    (-140, -680), (-230, -780), (-110, -820), (120, 60), (190, 260), (40, 220),
    # Academic & lab surrounds
    (150, -230), (260, -320), (310, -260), (340, 40), (420, 110), (430, 320),
    (110, 120), (80, 260), (-20, 160), (-100, 140),
    # Dormitory & western athletic/boundary edges
    (-350, -50), (-450, -100), (-580, -200), (-680, -330), (-740, -520),
    (-680, -640), (-580, -780), (-580, -940), (-450, -1100), (-260, -1120),
    # North & south campus woods
    (220, 420), (320, 380), (480, 460), (540, 560), (620, 680),
    (150, -780), (50, -850), (-80, -900), (-120, -1100), (-40, -1180),
]
# Add extra procedural cluster seeds inside campus boundary
for _ in range(80):
    rx = veg_rng.uniform(-820, 820)
    ry = veg_rng.uniform(-1320, 900)
    if clearance.is_inside_campus(rx, ry) and not clearance.is_veg_blocked(rx, ry, margin=4.0):
        cluster_seeds.append((rx, ry))

TARGET_TOTAL_VEG = 2850
cur_veg_count = sum(1 for o in veg_col.objects if o.type == "MESH")
for cx_s, cy_s in cluster_seeds:
    if cur_veg_count >= TARGET_TOTAL_VEG:
        break
    n_in_cluster = veg_rng.randint(14, 24)
    rad_c = veg_rng.uniform(14.0, 28.0)
    for _ in range(n_in_cluster * 2):
        if cur_veg_count >= TARGET_TOTAL_VEG:
            break
        r_pt = rad_c * (veg_rng.random() ** 0.6)
        ang_pt = veg_rng.uniform(0, 2 * pi)
        px = cx_s + cos(ang_pt) * r_pt
        py = cy_s + sin(ang_pt) * r_pt
        if try_add_cluster_veg(px, py, veg_rng.random()):
            cur_veg_count += 1

# Top up with scattered campus trees if still below 2,650
for _ in range(2500):
    if cur_veg_count >= 2720:
        break
    px = veg_rng.uniform(-850, 860)
    py = veg_rng.uniform(-1350, 920)
    if try_add_cluster_veg(px, py, veg_rng.random()):
        cur_veg_count += 1

# Spawn instanced cars & ebikes
for ci, (cloc, cyaw) in enumerate(car_spawns):
    spawn_instance(f"停车场汽车_{ci:03d}", proto_car, grp_cars, cloc, (1.0, 1.0, 1.0), cyaw, grounds)
for ei, (eloc, eyaw) in enumerate(ebike_spawns):
    spawn_instance(f"停放电动车_{ei:03d}", proto_ebike, grp_ebikes, eloc, (1.0, 1.0, 1.0), eyaw, grounds)

# A changed sports parcel must not advance the seeded scatter across the
# campus. Reuse the accepted planting plan and tree wells before baking AO.
def restore_planting():
    data=json.loads((ROOT/'renders_stage4_9/survey48.json').read_text('utf8'))
    templates={}
    for col in (grounds,veg_col):
        for obj in list(col.objects):
            if obj.type!='MESH' or not obj.parent:continue
            parent=obj.parent
            if not parent.name.startswith('植被实例') and parent!=grp_treepits:continue
            templates[parent.name]=(parent,obj.data,col)
            bpy.data.objects.remove(obj,do_unlink=True)
    for label,group,loc,angles,scale in data:
        if label.startswith(('中轴广场_大王椰','护树桩补植','国学院翠竹')):continue
        if '国学院竹林' in group:continue
        if label.startswith('花坛花灌木') and -770<loc[0]<-761 and -824<loc[1]<-665:continue
        if label=='林荫榕树_2098':loc=(-630,-734,.47)
        if group==grp_treepits.name:continue
        parent,mesh,col=templates[group]
        obj=bpy.data.objects.new(label,mesh)
        obj.parent=parent
        obj.location=loc
        obj.rotation_euler=angles
        obj.scale=scale
        col.objects.link(obj)
restore_planting()

print(f"[Veg] Total 05 · 植被 instances: {sum(1 for o in veg_col.objects if o.type == 'MESH')} (skipped={skipped_road_veg}, cars={len(car_spawns)}, ebikes={len(ebike_spawns)})")

# ==============================================================================
# GPU-Instanced Roadside Shared Bicycle Rows (明德楼 / 博文楼 / 至善楼 / 宿舍区, 图10-19)
# ==============================================================================
proto_shared_bike = build_proto_shared_bike()
grp_shared_bikes = bpy.data.objects.new("设施实例 · 共享单车", None)
grounds.objects.link(grp_shared_bikes)
shared_bike_rows = [
    # 明德楼 front roadside row (图17-19)
    (Vector((-52.5, -315.0)), Vector((0.117, 0.993)), 34, 0.88),
    (Vector((-55.5, -365.0)), Vector((0.117, 0.993)), 28, 0.88),
    # 博文楼 front roadside row (图13-15)
    (Vector((28.0, -96.0)), Vector((0.37, 0.93)), 34, 0.88),
    # 至善楼 front roadside row (图10-12)
    (Vector((234.0, -354.0)), Vector((-0.51, -0.86)), 38, 0.88),
    # 梅园/松园 dorm roadside row (图23)
    (Vector((-170.0, -52.0)), Vector((0.866, 0.5)), 26, 0.92),
]
sb_idx = 0
sb_rng = random.Random(20261202)
for row_start, row_dir, count, spacing in shared_bike_rows:
    ru = row_dir.normalized()
    rn = Vector((-ru.y, ru.x))
    yaw_bike = atan2(rn.y, rn.x)
    for k in range(count):
        bp = row_start + ru * (k * spacing) + rn * sb_rng.uniform(-0.12, 0.12)
        if is_on_road(bp.x, bp.y, margin=0.2):
            continue
        spawn_instance(
            f"共享单车_{sb_idx:03d}",
            proto_shared_bike,
            grp_shared_bikes,
            (bp.x, bp.y, 0.04),
            (1.0, 1.0, 1.0),
            yaw_bike + sb_rng.uniform(-0.14, 0.14),
            grounds,
        )
        sb_idx += 1
print(f"[Props] Spawned {sb_idx} GPU-instanced shared bicycles across academic & dorm zones")

# Roadside benches, dual-compartment trash/recycling stations & upright campus guide totems
# (Library Plaza, East Gate Avenue, Guoxueyuan & Dormitory roadsides)
proto_trash_bin = build_proto_trash_bin()
grp_trash_bins = make_instance_group("设施实例 · 垃圾分类亭", grounds)
roadside_bench_spots = [
    # Library Plaza
    (Vector((265.0, -145.0)), 0.52),
    (Vector((285.0, -110.0)), 0.52),
    # East Gate Avenue
    (Vector((270.0, -585.0)), 2.62),
    (Vector((222.0, -565.0)), 2.62),
    # Guoxueyuan lakeside/plaza
    (Vector((-503.0, -226.0)), 1.15),
    (Vector((-522.0, -372.0)), 0.40),
    # Dormitory zones (Meiyuan & Lanyuan)
    (Vector((-138.0, 14.0)), 0.85),
    (Vector((-322.0, -842.0)), 0.40),
]
for rb_i, (rb_xy, rb_yaw) in enumerate(roadside_bench_spots):
    if not is_on_road(rb_xy.x, rb_xy.y, margin=0.6):
        spawn_instance(f"路侧长椅_{rb_i:02d}", proto_bench, grp_benches, (rb_xy.x, rb_xy.y, .188 if rb_i in (4,5) else .03), (1.0, 1.0, 1.0), rb_yaw, grounds)
        tb_xy = rb_xy + Vector((cos(rb_yaw) * 1.65, sin(rb_yaw) * 1.65))
        if not is_on_road(tb_xy.x, tb_xy.y, margin=0.5):
            spawn_instance(f"垃圾分类亭_{rb_i:02d}", proto_trash_bin, grp_trash_bins, (tb_xy.x, tb_xy.y, .188 if rb_i in (4,5) else .03), (1.0, 1.0, 1.0), rb_yaw, grounds)

totem_b = Batch()
totem_b.orig = Vector((0, 0, 0))
guide_totems = [
    (Vector((285.0, -155.0, 0.0)), Vector((0.866, -0.5, 0.0))),   # Library Plaza
    (Vector((254.0, -608.0, 0.0)), Vector((0.866, -0.5, 0.0))),   # East Gate Avenue
    (Vector((-469.0, -207.0, 0.0)), Vector((0.866, 0.5, 0.0))),   # Guoxueyuan
    (Vector((-158.0, 22.0, 0.0)), Vector((0.78, 0.62, 0.0))),     # Meiyuan Dorms
]
for gt_pos, gt_n in guide_totems:
    if is_on_road(gt_pos.x, gt_pos.y, margin=0.6):
        gt_pos = gt_pos + gt_n * 2.5
    gt_u = Vector((-gt_n.y, gt_n.x, 0.0)).normalized()
    totem_b.block(gt_pos, gt_u, 1.55, 0.36, 0.14, 0.02, "水岸石")
    totem_b.block(gt_pos - gt_u * 0.62, gt_u, 0.12, 0.16, 2.25, 0.16, "文化红")
    totem_b.block(gt_pos + gt_u * 0.62, gt_u, 0.10, 0.16, 2.25, 0.16, "导览绿")
    sign_batch.add_sign(gt_pos + Vector((0, 0, 1.56)), gt_n, 1.15, 1.38, SIGN_MATS["campus_map_green"], double_sided=True, depth=0.06)
totem_b.finish("校园道路 · 导视立牌", grounds)


# ==============================================================================
# 6 Real #0b4da2 Blue Bilingual Campus Traffic Road Sign Gantries (图09, 20, 24)
# & Collection 10 (迎新报到场景 near welcome=(242,-595))
# ==============================================================================
wf_b = Batch()
wf_b.orig = Vector((0, 0, 0))
wayfinding_spots = [
    # 1. East Gate / Zhuke Avenue main intersection (图20 style: 珠科大路 / 丹桂路 / 紫薇路)
    (Vector((266.0, -579.0, 0.0)), Vector((0.866, -0.5, 0.0)), "road_sign_dangui"),
    # 2. Yefeng Lu / Cuirong Lu / Zijing Lu T-junction near Zhishan & Bowen (图09 style)
    (Vector((210.0, -250.0, 0.0)), Vector((0.866, -0.5, 0.0)), "road_sign_yefeng"),
    # 3. Bowen / Library Avenue junction (图20 style)
    (Vector((185.0, -72.0, 0.0)), Vector((-0.866, 0.5, 0.0)), "road_sign_dangui"),
    # 4. Mingde / Zhuke Dalu / Cuirong Lu junction (图24 style)
    (Vector((70.0, -325.0, 0.0)), Vector((-0.5, 0.866, 0.0)), "road_sign_cuirong"),
    # 5. West campus / Meiyuan junction (图09 style)
    (Vector((-335.0, -210.0, 0.0)), Vector((0.866, 0.5, 0.0)), "road_sign_yefeng"),
    # 6. Lanyuan / Canteen 1 junction (图24 style)
    (Vector((-312.0, -820.0, 0.0)), Vector((0.5, 0.866, 0.0)), "road_sign_cuirong"),
]
for wf_pos, wf_n, wf_mat_key in wayfinding_spots:
    if is_on_road(wf_pos.x, wf_pos.y, margin=0.6):
        wf_pos = wf_pos + wf_n * 3.0
    wf_u = Vector((-wf_n.y, wf_n.x, 0.0)).normalized()
    # Heavy galvanized steel cantilever traffic gantry (post on right, truss bars mounted behind signboard)
    post_p = wf_pos + wf_u * 1.95 - wf_n * 0.14
    wf_b.circular(post_p, 0.16, 0.02, 0.36, "混凝土路缘", 10)
    wf_b.circular(post_p, 0.11, 0.36, 4.45, "冷灰金属", 10)
    # Upper & lower horizontal cantilever truss bars behind the signboard (zero front-face clipping)
    wf_b.block(wf_pos + wf_u * 0.25 - wf_n * 0.14, wf_u, 3.65, 0.10, 0.12, 4.18, "冷灰金属")
    wf_b.block(wf_pos + wf_u * 0.25 - wf_n * 0.14, wf_u, 3.65, 0.09, 0.10, 2.98, "冷灰金属")
    # Blue-background bilingual highway-style signboard (2.85m x 1.78m)
    sign_batch.add_sign(
        wf_pos - wf_u * 0.15 + Vector((0, 0, 3.58)),
        wf_n,
        2.85,
        1.78,
        SIGN_MATS[wf_mat_key],
        double_sided=True,
        depth=0.07,
    )
wf_b.finish("校园路口 · 蓝底双语交通路牌龙门架", grounds)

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
def south_gate():
    gate=Batch()
    gate.orig=Vector((-751,-1198,0))
    axis=Vector((.993,-.116)).normalized()
    inward=Vector((-axis.y,axis.x))
    def loc(x,y):return Vector((-750.67,-1200.07))+axis*x+inward*y
    def box(x,y,w,d,z,h,m):gate.block(loc(x,y),axis,w,d,h,z,m)
    for k,rgb in [('碑红',(.58,.012,.028)),('碑绿',(.021,.41,.19)),('古铜',(.154,.071,.034)),('膜白',(.88,.89,.82))]:
        M[k]=bpy.data.materials.new(k)
        wire_pbr(M[k],None,tint=rgb,metal_val=.32 if k=='古铜' else .05)
    box(-6.35,-.8,1.78,.71,.16,5.96,'碑绿')
    box(-6.35,-.99,1.55,.6,.16,5.96,'碑红')
    sign_batch.add_sign((*loc(-6.35,-1.32),3.14),-inward,1.54,5.93,gate_graphics['south'],depth=0)
    box(-6.35,-.8,2.08,1.27,.12,.26,'古铜')
    # Walk-through canopy, axis parallel to the drive.
    for x in (-13.5,-7.9):
        for y in (-1.5,2.8):
            gate.circular(loc(x,y),.107,.15,3.58,'石灰白',16)
    for j in range(19):
        x=-14.1+j*.38
        z=3.54+.87*(1-((x+10.68)/3.61)**2)
        box(x,.58,.39,6.12,z,.105,'膜白')
        if j%3==0:box(x,.58,.09,6.19,z-.115,.12,'冷灰金属')
        if j:
            for y in (-2.46,3.62):
                gate.slanted_column((*loc(x-.38,y),prev),(*loc(x,y),z),inward,.14,.2,'石灰白')
        prev=z
    for j in range(6):
        x=-13.36+1.06*j
        box(x,.34,.27,1.42,.15,.95,'冷灰金属')
        box(x,.34,.29,1.39,1.1,.07,'黑灰立柱')
        box(x,-.09,.16,.25,1.18,.02,'碑绿')
        if j:box(x-.36,.34,.46,.046,.32,.54,'通透蓝玻璃')
    for x in (-14.35,-4.5,4.5,11):
        q=loc(x,1.32)
        gate.circular(q,.46,.12,2.18,'深砖',20)
        gate.circular(q,.53,2.3,.15,'米白',20)
        for j in range(10):
            gate.circular(q,.34*(1-((j-4.5)/5)**2)**.5,2.45+j*.066,.068,'古铜',20)
    for s,start in [(-1,-14.35),(1,4.5)]:
        def wall(j):return loc(start+s*j*1.55,1.32+.027*j*j)
        for j in range(16):
            a,b=wall(j),wall(j+1)
            u=(b-a).normalized()
            for z,h,w,m in ((.08,.69,.42,'红砖'),(.77,.12,.49,'米白'),(1.91,.06,.09,'黑灰立柱')):
                gate.block((a+b)*.5,u,(b-a).length+.015,w,h,z,m)
            if j%3==0:gate.circular(a,.235,.14,2.05,'深砖',12)
            for k in range(8):gate.block(a.lerp(b,k/8),u,.047,.05,1.05,.88,'黑灰立柱')
    box(-22,-1.68,4.52,3.8,.16,2.97,'浅灰')
    box(-22,-1.68,4.61,3.89,1.03,1.57,'玻璃')
    for x in (-24.26,-22,-19.74):
        for y in (-3.6,.24):box(x,y,.12,.14,.16,2.94,'石灰白')
    box(-22,-1.68,5.23,4.29,3.08,.22,'石灰白')
    for j in range(11):gate.circular(loc(-18+1.33*j,-5.25),.145,.14,.6,'水岸石',12)
    for j,x in enumerate((-27,-18,9,16)):
        q=loc(x,-1.9)
        spawn_instance('南一门_大王椰_'+str(j),proto_palm,grp_palm,(*q,.12),(1.12,1.12,1.16),j*1.6,veg_col)
    # Asphalt infill between the offset OSM ribbons. Markings are the only overlay.
    M['南门柏油']=bpy.data.materials['沥青 · 校道']
    box(0,-7.12,6.48,14.26,.02,.139,'南门柏油')
    for j in range(9):box(-2.79+j*.69,-4.15,.41,3.15,.17,.014,'标线白')
    for side in (-1,1):
        for k in range(-5,6):
            mid=k*1.14
            dx=min(3,3.05-abs(mid)/2)
            if dx>.02:gate.strip(loc(mid*.5-dx,-9.85+side*(mid*.5+dx)),loc(mid*.5+dx,-9.85+side*(mid*.5-dx)),.083,.182,'标线黄')
    gate.finish('南一门 · 红碑弧棚与门卫广场',grounds)
south_gate()

sign_batch.finish("校园标识与迎新展板 · 精建贴图", entrances)


# ==============================================================================
# Phase 3-3: Waterfronts, Bridges, Sports Fences, Campus Wall, Street Props & Lawn Variation
# ==============================================================================
env_b = Batch()
env_b.orig = Vector((0, 0, 0))
col_01 = next((c for c in campus.children if c.name.startswith("01 ·")), None)
col_04 = next((c for c in campus.children if c.name.startswith("04 ·")), None)

# 1) Stone seawalls (水岸石), 5 waterfront decks, 3 arched footbridges & lakeside benches
water_objs = [o for o in col_01.objects if o.type == "MESH" and o.name.startswith("水体 ·")] if col_01 else []
deck_count = 0
bridge_count = 0
bench_count = 0
stone_bench_count = 0

for w_ob in water_objs:
    bm_w = bmesh.new()
    bm_w.from_mesh(w_ob.data)
    bm_w.edges.ensure_lookup_table()
    mw = w_ob.matrix_world
    b_edges = []
    for ed in bm_w.edges:
        if ed.is_boundary:
            p0 = (mw @ ed.verts[0].co).xy
            p1 = (mw @ ed.verts[1].co).xy
            if (p1 - p0).length > 1.2:
                b_edges.append((p0, p1))
    bm_w.free()

    # Continuous stone seawall along lake boundary
    for p0, p1 in b_edges:
        mid = (p0 + p1) * 0.5
        d_vec = p1 - p0
        seg_l = d_vec.length
        u = d_vec.normalized()
        n = Vector((-u.y, u.x))
        # Ensure normal points outward from water
        test_out = mid + n * 1.2
        if clearance.water.contains(test_out.x, test_out.y, margin=0.0):
            n = -n
        env_b.block(mid + n * 0.25, u, seg_l + 0.35, 0.55, 0.42, 0.02, "水岸石")
        # Red-brick permeable lakeside sidewalk + raised light-grey curbs along clean shore corridors (11.jpg, 31.jpg)
        if seg_l >= 3.5 and any(k in w_ob.name for k in ("天鹅湖", "莲花湖", "水滴湖", "165468928")):
            sw_c = mid + n * 2.25
            if (
                not clearance.water.contains(sw_c.x, sw_c.y, margin=1.15)
                and not clearance.roads.contains(sw_c.x, sw_c.y, margin=0.95)
                and not clearance.buildings.contains(sw_c.x, sw_c.y, margin=1.2)
                and not clearance.sports.contains(sw_c.x, sw_c.y, margin=1.0)
            ):
                env_b.block(sw_c, u, seg_l + 0.45, 2.2, 0.04, 0.02, "红砖")
                env_b.block(mid + n * 1.12, u, seg_l + 0.45, 0.16, 0.075, 0.02, "混凝土路缘")
                env_b.block(mid + n * 3.38, u, seg_l + 0.45, 0.16, 0.075, 0.02, "混凝土路缘")

    # Waterfront viewing decks (5 total across main lakes)
    if any(k in w_ob.name for k in ("天鹅湖", "莲花湖", "水滴湖", "165468928")):
        for idx_e, (p0, p1) in enumerate(b_edges):
            if deck_count >= 5:
                break
            d_vec = p1 - p0
            if d_vec.length < 9.0 or idx_e % 3 != 0:
                continue
            mid = (p0 + p1) * 0.5
            u = d_vec.normalized()
            n = Vector((-u.y, u.x))
            if clearance.water.contains((mid + n * 1.2).x, (mid + n * 1.2).y, margin=0.0):
                n = -n
            # Check landward side is clear of roads/buildings
            land_pt = mid + n * 4.0
            if clearance.roads.contains(land_pt.x, land_pt.y, margin=1.5) or clearance.buildings.contains(land_pt.x, land_pt.y, margin=1.5):
                continue
            deck_c = mid - n * 1.2
            env_b.block(deck_c, u, 8.2, 5.2, 0.32, 0.04, "水岸石")
            env_b.block(deck_c, u, 7.8, 4.8, 0.10, 0.36, "木栈道")
            # Guardrails on waterward edge
            rail_p = deck_c - n * 2.25
            for r_i in range(5):
                rp = rail_p + u * (-3.6 + r_i * 1.8)
                env_b.circular(rp, 0.045, 0.44, 0.95, "铁艺深灰", 6)
            env_b.block(rail_p, u, 7.4, 0.08, 0.06, 1.38, "木栈道")
            for end_s in (-1.0, 1.0):
                env_b.circular(rail_p + u * (end_s * 3.75), 0.14, 0.40, 1.10, "水岸石", 8)
            # Place a bench on deck
            spawn_instance(f"亲水平台长椅_{bench_count:02d}", proto_bench, grp_benches, (deck_c.x + n.x * 1.4, deck_c.y + n.y * 1.4, 0.46), (1.0, 1.0, 1.0), atan2(u.y, u.x), grounds)
            bench_count += 1
            deck_count += 1
            break

    # Lakeside benches along clear shore segments
    for idx_e, (p0, p1) in enumerate(b_edges):
        if idx_e % 4 != 1 or (p1 - p0).length < 5.0:
            continue
        mid = (p0 + p1) * 0.5
        u = (p1 - p0).normalized()
        n = Vector((-u.y, u.x))
        if clearance.water.contains((mid + n * 1.2).x, (mid + n * 1.2).y, margin=0.0):
            n = -n
        bp = mid + n * 1.4
        if not clearance.is_veg_blocked(bp.x, bp.y, margin=0.8):
            spawn_instance(f"湖岸长椅_{bench_count:02d}", proto_bench, grp_benches, (bp.x, bp.y, 0.02), (1.0, 1.0, 1.0), atan2(u.y, u.x), grounds)
            bench_count += 1
        if stone_bench_count < 18 and idx_e % 6 == 3 and any(k in w_ob.name for k in ("天鹅湖", "水滴湖", "莲花湖")):
            sp = mid + n * 2.0
            if (
                not clearance.roads.contains(sp.x, sp.y, margin=1.5)
                and not clearance.buildings.contains(sp.x, sp.y, margin=1.5)
                and not clearance.is_veg_blocked(sp.x, sp.y, margin=0.8)
            ):
                env_b.block(sp - u * 0.7, u, 0.28, 0.42, 0.40, 0.02, "水岸石")
                env_b.block(sp + u * 0.7, u, 0.28, 0.42, 0.40, 0.02, "水岸石")
                env_b.block(sp, u, 1.8, 0.48, 0.10, 0.42, "水岸石")
                stone_bench_count += 1

    # Bridges across narrow necks of 莲花湖, 水滴湖 (天鹅湖 uses dedicated 1:1 水云间 lotus-finial bridge & pavilions below)
    if bridge_count < 2 and any(k in w_ob.name for k in ("莲花湖", "水滴湖")):
        vs_w = [mw @ v.co for v in w_ob.data.vertices]
        min_x, max_x = min(v.x for v in vs_w), max(v.x for v in vs_w)
        min_y, max_y = min(v.y for v in vs_w), max(v.y for v in vs_w)
        best_span = None
        for sy in [min_y + (max_y - min_y) * t for t in (0.20, 0.32, 0.45, 0.58, 0.72, 0.84)]:
            in_w = False
            seg_start = None
            for sx in [min_x - 4 + k * 2.0 for k in range(int((max_x - min_x + 8) / 2.0))]:
                is_w = clearance.water.contains(sx, sy, margin=0.0)
                if is_w and not in_w:
                    seg_start = sx
                    in_w = True
                elif not is_w and in_w:
                    span_l = sx - seg_start
                    if 10.0 <= span_l <= 75.0:
                        a_br = Vector((seg_start - 2.5, sy))
                        b_br = Vector((sx + 2.5, sy))
                        if not clearance.buildings.contains(a_br.x, a_br.y, margin=1.5) and not clearance.buildings.contains(b_br.x, b_br.y, margin=1.5):
                            if best_span is None or span_l < best_span[0]:
                                best_span = (span_l, a_br, b_br)
                    in_w = False
        for sx in [min_x + (max_x - min_x) * t for t in (0.22, 0.38, 0.55, 0.72, 0.85)]:
            in_w = False
            seg_start = None
            for sy in [min_y - 4 + k * 2.0 for k in range(int((max_y - min_y + 8) / 2.0))]:
                is_w = clearance.water.contains(sx, sy, margin=0.0)
                if is_w and not in_w:
                    seg_start = sy
                    in_w = True
                elif not is_w and in_w:
                    span_l = sy - seg_start
                    if 10.0 <= span_l <= 75.0:
                        a_br = Vector((sx, seg_start - 2.5))
                        b_br = Vector((sx, sy + 2.5))
                        if not clearance.buildings.contains(a_br.x, a_br.y, margin=1.5) and not clearance.buildings.contains(b_br.x, b_br.y, margin=1.5):
                            if best_span is None or span_l < best_span[0]:
                                best_span = (span_l, a_br, b_br)
                    in_w = False
        if best_span:
            _, a_br, b_br = best_span
            u_br = (b_br - a_br).normalized()
            n_br = Vector((-u_br.y, u_br.x))
            total_l = (b_br - a_br).length
            n_bays = max(6, int(round(total_l / 2.4)))
            bay_l = total_l / n_bays
            for s_i in range(n_bays):
                tm = (s_i + 0.5) / n_bays
                p_seg = a_br.lerp(b_br, tm)
                z_deck = 0.44 + 0.24 * sin(pi * tm)
                env_b.block(p_seg, u_br, bay_l + 0.08, 3.2, 0.16, z_deck, "陶红步砖")
                for side_b in (-1.45, 1.45):
                    env_b.block(p_seg + n_br * side_b, u_br, bay_l + 0.08, 0.34, 0.17, z_deck, "米白")
                if s_i % 3 == 0 or s_i == n_bays - 1:
                    for side_p in (-1.15, 1.15):
                        env_b.block(p_seg + n_br * side_p, u_br, 0.38, 0.38, z_deck + 0.35, -0.30, "水岸石")
                for side_r in (-1.52, 1.52):
                    pa = a_br.lerp(b_br, s_i / n_bays) + n_br * side_r
                    pb = a_br.lerp(b_br, (s_i + 1) / n_bays) + n_br * side_r
                    za = 0.44 + 0.24 * sin(pi * (s_i / n_bays)) + 0.16
                    zb = 0.44 + 0.24 * sin(pi * ((s_i + 1) / n_bays)) + 0.16
                    # White X-cross railing bay
                    env_b.block((pa + pb) * 0.5, u_br, bay_l + 0.02, 0.08, 0.08, (za + zb) * 0.5 + 0.88, "石灰涂白")
                    env_b.block((pa + pb) * 0.5, u_br, bay_l + 0.02, 0.08, 0.07, (za + zb) * 0.5 + 0.12, "石灰涂白")
                    env_b.slanted_column((*pa, za + 0.14), (*pb, zb + 0.86), u_br, 0.06, 0.06, "石灰涂白")
                    env_b.slanted_column((*pa, za + 0.86), (*pb, zb + 0.14), u_br, 0.06, 0.06, "石灰涂白")
            for k_p in range(n_bays + 1):
                tk = k_p / n_bays
                zp = 0.44 + 0.24 * sin(pi * tk) + 0.16
                for side_r in (-1.52, 1.52):
                    pp = a_br.lerp(b_br, tk) + n_br * side_r
                    env_b.block(pp, u_br, 0.16, 0.16, 1.02, zp, "石灰涂白")
                    env_b.block(pp, u_br, 0.21, 0.21, 0.06, zp + 1.02, "石灰涂白")
                    env_b.circular(pp, 0.095, zp + 1.08, 0.09, "石灰涂白", 8)
                    env_b.circular(pp, 0.065, zp + 1.17, 0.08, "石灰涂白", 8)
                    env_b.circular(pp, 0.028, zp + 1.25, 0.05, "石灰涂白", 6)
            bridge_count += 1

# 2) Sports court transparent perimeter fences & high-mast floodlights
light_count = 0
if col_04:
    for s_ob in col_04.objects:
        if s_ob.type != "MESH" or not s_ob.name.startswith("场地 ·"):
            continue
        if '泳池净空范围' in s_ob.name:continue
        vs_s = [s_ob.matrix_world @ v.co for v in s_ob.data.vertices]
        xs_s, ys_s = [v.x for v in vs_s], [v.y for v in vs_s]
        min_x, max_x = min(xs_s), max(xs_s)
        min_y, max_y = min(ys_s), max(ys_s)
        w_s, h_s = max_x - min_x, max_y - min_y
        if -780 < (min_x+max_x)/2 < -597 and -845 < (min_y+max_y)/2 < -642:continue
        # Skip tiny fragments or the huge golf field
        if w_s < 15.0 or h_s < 15.0 or w_s > 200.0:
            continue
        # Remove obsolete axis-aligned cages before baking the sports batch.
        # Includes two former basketball parcels now occupied by the planters.
        if -665 < (min_x+max_x)/2 < -590 and -850 < (min_y+max_y)/2 < -637 and w_s<32 and h_s<45:
            continue
        # Perimeter fence 1.2m outside bounding box (skipping open gates on midpoints)
        pad = 1.2
        corners = [
            Vector((min_x - pad, min_y - pad)),
            Vector((max_x + pad, min_y - pad)),
            Vector((max_x + pad, max_y + pad)),
            Vector((min_x - pad, max_y + pad)),
        ]
        fence_h = 3.2 if w_s < 40.0 else 2.2
        # Obsolete SW court fences. Match all four padded edges, keep lights.
        bounds = (min_x-pad, max_x+pad, min_y-pad, max_y+pad)
        obsolete = any(all(abs(a-b) < 0.03 for a,b in zip(bounds, ref)) for ref in (
            (-367.95, -234.39, -1154.64, -1001.08),
            (-290.01, -172.52, -1172.78, -1044.11),
        ))
        if obsolete:
            print("[FenceFilter]", s_ob.name, bounds)
        for ci in range(0 if obsolete else 4):
            ca, cb = corners[ci], corners[(ci + 1) % 4]
            edge_l = (cb - ca).length
            u_f = (cb - ca).normalized()
            spans=[(ca,cb)]
            if ci==3 and abs(ca.x+702.8)<.12 and cb.y<-884<ca.y:
                spans=[(ca,Vector((ca.x,-879.5))),(Vector((ca.x,-883.55)),cb)]
            for start,end in spans:
                edge_l=(end-start).length
                n_posts=max(2,int(edge_l//5)+1)
                for pi_f in range(n_posts):
                    pp=start.lerp(end,pi_f/(n_posts-1))
                    env_b.circular(pp,.045,.02,fence_h,"冷灰金属",6)
                mid_f=(start+end)*.5
                for z in (fence_h,fence_h*.5):
                    env_b.block(mid_f,u_f,edge_l,.05,.05,z,"冷灰金属")
                env_b.block(mid_f,u_f,edge_l,.14,.16,.02,"混凝土路缘")
        # 4 corner high-mast floodlights for main courts (skip obsolete tilted SE parcels rebuilt with oriented masts)
        if not obsolete:
            for lc in corners:
                yaw_l = atan2((min_y + max_y) * 0.5 - lc.y, (min_x + max_x) * 0.5 - lc.x) - pi * 0.5
                spawn_instance(f"球场高杆灯_{light_count:03d}", proto_sport_light, grp_lights, (lc.x, lc.y, 0.02), (1.0, 1.0, 1.0), yaw_l, grounds)
                light_count += 1

# 3) Campus perimeter fence/wall along 公开地图校区边界内地面 (skipping road entrances)
bnd_ob = next((o for o in col_01.objects if o.type == "MESH" and o.name.startswith("公开地图校区边界")), None) if col_01 else None
if bnd_ob:
    bm_b = bmesh.new()
    bm_b.from_mesh(bnd_ob.data)
    bm_b.edges.ensure_lookup_table()
    mw_b = bnd_ob.matrix_world
    for ed in bm_b.edges:
        if not ed.is_boundary:
            continue
        p0 = (mw_b @ ed.verts[0].co).xy
        p1 = (mw_b @ ed.verts[1].co).xy
        seg_l = (p1 - p0).length
        if seg_l < 2.0:
            continue
        u_w = (p1 - p0).normalized()
        n_sub = max(1, int(seg_l // 8.0))
        sub_l = seg_l / n_sub
        for si in range(n_sub):
            sa = p0 + u_w * (si * sub_l)
            sb = p0 + u_w * ((si + 1) * sub_l)
            smid = (sa + sb) * 0.5
            # Skip road crossings & East Gate area
            if -793<smid.x<-617 and -1230<smid.y<-1155:continue
            if clearance.roads.contains(smid.x, smid.y, margin=7.5) or clearance.is_in_east_gate_sightline(smid.x, smid.y):
                continue
            env_b.block(smid, u_w, sub_l + 0.15, 0.34, 0.75, 0.02, "水岸石")
            env_b.block(sa, u_w, 0.42, 0.42, 2.15, 0.02, "红砖")
            env_b.block(smid, u_w, sub_l - 0.3, 0.06, 0.06, 2.05, "铁艺深灰")
            env_b.block(smid, u_w, sub_l - 0.3, 0.06, 0.06, 1.35, "铁艺深灰")
    bm_b.free()

# 4) Roadside notice boards (宣传栏), bus shelters (候车亭) & waste sorting stations (垃圾分类亭)
prop_rng = random.Random(7788)
road_prop_spots = []
for s_pt, s_n in clearance.road_edge_samples[::12]:
    if len(road_prop_spots) >= 40:
        break
    cand = s_pt + s_n * 7.6
    if clearance.is_inside_campus(cand.x, cand.y) and not clearance.is_veg_blocked(cand.x, cand.y, margin=2.0):
        if all((cand - prev[0]).length > 55.0 for prev in road_prop_spots):
            road_prop_spots.append((cand, s_n))

for idx_p, (p_loc, p_n) in enumerate(road_prop_spots[:15]):
    u_p = Vector((-p_n.y, p_n.x)).normalized()
    if clearance.roads.contains(p_loc.x,p_loc.y,margin=4.6):continue
    if idx_p < 6:
        # Campus notice board / showcase (宣传栏)
        env_b.block(p_loc, u_p, 3.6, 0.55, 0.12, 0.02, "水泥台基")
        env_b.circular(p_loc - u_p * 1.5, 0.06, 0.14, 2.25, "冷灰金属", 8)
        env_b.circular(p_loc + u_p * 1.5, 0.06, 0.14, 2.25, "冷灰金属", 8)
        env_b.block(p_loc, u_p, 2.9, 0.18, 1.35, 0.90, "玻璃")
        env_b.hip_roof(p_loc, u_p, 3.8, 0.85, 2.35, 0.42, 0.10, "冷灰金属", "迎新棚蓝")
    else:
        # Waste sorting pavilion (垃圾分类亭)
        env_b.block(p_loc, u_p, 3.4, 1.5, 0.06, 0.02, "水泥台基")
        for sx in (-1.45, 1.45):
            for sy in (-0.55, 0.55):
                env_b.circular(p_loc + u_p * sx + p_n * sy, 0.05, 0.08, 2.15, "冷灰金属", 6)
        env_b.hip_roof(p_loc, u_p, 3.6, 1.7, 2.22, 0.45, 0.10, "冷灰金属", "绿篱青")
        for bi, bmat in enumerate(("迎新棚蓝", "绿篱青", "红砖", "黑灰立柱")):
            env_b.block(p_loc + u_p * (-1.05 + bi * 0.70), u_p, 0.55, 0.52, 0.85, 0.08, bmat)

# 6 Smart Campus Shuttle Bus Shelters (珠科智慧校园巴士候车亭) at core landmarks
bus_stop_targets = [
    ("东门站", Vector((245.0, -582.0))),
    ("明德博文站", Vector((-42.0, -295.0))),
    ("图书馆站", Vector((-108.0, -195.0))),
    ("知味园一饭站", Vector((-318.0, -720.0))),
    ("膳香园新饭站", Vector((285.0, 480.0))),
    ("五环体育馆站", Vector((-205.0, -915.0))),
]
bus_sign_batch = SignBatch()
placed_bs_pts = []
for bs_name, bs_target in bus_stop_targets:
    near_samples = sorted(clearance.road_edge_samples, key=lambda sn: (sn[0] - bs_target).length)[:60]
    placed_bs = None
    for s_pt, s_n in near_samples:
        for dist_off in (8.5, 10.5, 12.5, -8.5, -10.5, -12.5, 15.0, -15.0):
            cand = s_pt + s_n * dist_off
            if (
                clearance.is_inside_campus(cand.x, cand.y)
                and not clearance.roads.contains(cand.x, cand.y, margin=0.85)
                and not clearance.buildings.contains(cand.x, cand.y, margin=1.5)
                and not clearance.water.contains(cand.x, cand.y, margin=1.2)
                and not clearance.sports.contains(cand.x, cand.y, margin=1.0)
                and all((cand - prev).length > 35.0 for prev in placed_bs_pts)
            ):
                placed_bs = (cand, s_n if dist_off > 0 else -s_n)
                break
        if placed_bs is not None:
            break
    if placed_bs is None:
        continue
    placed_bs_pts.append(placed_bs[0])
    bs_pos, bs_n = placed_bs
    bs_u = Vector((-bs_n.y, bs_n.x)).normalized()
    # Base plinth + dark-grey metal columns & cantilevered canopy + transparent glass back/sides + bench + PIL route board
    env_b.block(bs_pos, bs_u, 5.0, 2.1, 0.08, 0.02, "水磨石")
    for sx in (-2.2, 0.0, 2.2):
        env_b.block(bs_pos + bs_u * sx - bs_n * 0.78, bs_u, 0.14, 0.14, 2.55, 0.10, "黑灰立柱")
    env_b.block(bs_pos - bs_n * 0.80, bs_u, 4.3, 0.06, 2.15, 0.28, "通透蓝玻璃")
    for sx in (-2.25, 2.25):
        env_b.block(bs_pos + bs_u * sx - bs_n * 0.15, bs_u, 0.06, 1.25, 2.15, 0.28, "通透蓝玻璃")
    env_b.block(bs_pos + bs_n * 0.05, bs_u, 5.2, 2.25, 0.14, 2.62, "黑灰立柱")
    env_b.block(bs_pos + bs_n * 0.05, bs_u, 4.9, 1.95, 0.06, 2.74, "奥运蓝")
    spawn_instance(f"智慧校巴候车长椅_{bs_name}", proto_bench, grp_benches, (bs_pos.x, bs_pos.y, 0.10), (1.0, 1.0, 1.0), atan2(bs_u.y, bs_u.x), grounds)
    # High-res《珠科智慧校园巴士站点牌》lightbox on shelter side
    sign_xy = bs_pos + bs_u * 1.95 - bs_n * 0.15
    sign_p = Vector((sign_xy.x, sign_xy.y, 1.48))
    env_b.block(sign_xy, bs_u, 1.28, 0.14, 1.95, 0.10, "黑灰立柱")
    bus_sign_batch.add_sign(sign_p, bs_u, 1.18, 0.74, SIGN_MATS["bus_stop_board"], double_sided=True, depth=0.16)
bus_sign_batch.finish("智慧校园巴士站点牌 · 精建贴图", grounds)

crossing_targets = [
    Vector((242.0, -575.0)),   # 东门大道 (16.jpg)
    Vector((190.0, -545.0)),   # 东门大道中段
    Vector((-45.0, -295.0)),   # 明德/博文楼前
    Vector((-84.0, -210.0)),   # 图书馆路口
    Vector((-318.0, -710.0)),  # 知味园(一饭)路口
    Vector((285.0, 470.0)),    # 膳香园(新饭)路口
    Vector((-205.0, -895.0)),  # 五环体育馆路口
    Vector((-420.0, -450.0)),  # 宿舍区主干道
    Vector((-140.0, -450.0)),  # 至善楼/教学区路口
    Vector((110.0, 120.0)),    # 校园北段路口
]
# Anchor the nearest approach to each junction, not the nearest polygon centroid.
paint=Batch()
placed_crossings=[]
audit=[]
def obstructed(q):
    return any(mask.contains(q.x,q.y,margin=.35) for mask in (clearance.buildings,clearance.water,clearance.sports))
def lane_clear(p,seg):
    return all(not obstructed(p+seg[2]*side*seg[4]*.46) for side in (-1,0,1))
def near_other(p,seg,pad):
    for road in street_segments:
        if road is seg:continue
        a,u,n,L,w,z,name=road
        v=p-a
        if -.35<=v.dot(u)<=L+.35 and abs(v.dot(n))<w*.5+pad:return True
    return False
targets=crossing_targets+[Vector(q) for q in [(-298,-680),(-600,-730),(-505,-1050),(490,655),(190,440),(-180,-120),(-430,-555),(350,-355)]]
for target in targets:
    options=[]
    for seg in street_segments:
        a,u,n,L,w,z,name=seg
        if w<3.5 or L<17:continue
        t=min(L-8,max(8,(target-a).dot(u)))
        p=a+t*u
        options.append(((target-p).length,p,t,seg))
    for dist,p,t,seg in sorted(options,key=lambda e:e[0]):
        a,u,n,L,w,z,name=seg
        if dist>105:break
        if any((q-p).length<23 for q in placed_crossings):continue
        if not all(lane_clear(p+u*dx,seg) and not near_other(p+u*dx,seg,.6) for dx in (-5,0,5)):continue
        placed_crossings.append(p)
        count=max(4,round((w-.6)/.72))
        pitch=(w-.6)/count
        for k in range(count):
            c=p+n*((k+.5-count/2)*pitch)
            paint.strip(c-u*1.65,c+u*1.65,pitch*.57,z+.016,"标线白")
        for side in (-1,1):
            c=p+u*side*2.65
            paint.strip(c+n*side*.18,c+n*side*(w/2-.28),.25,z+.015,"标线白")
        if w<7:
            for k in range(count):
                c=p+u*5+n*((k+.5-count/2)*pitch)
                paint.block(c,n,pitch-.01,.36,.052,z,"标线黄" if k%2 else "黑灰立柱")
        audit.append(dict(road=name,center=list(p),width=w,z=z,stripes=count))
        break

# Construct the landing footprints outside Blender with the same Shapely
# interpreter as the standalone clearance checks. Clip against actual road faces.
def build_landings():
    import subprocess,shutil
    program=r'''
import sys,json,math
import shapely as sh
from shapely.ops import nearest_points
roads,water=json.load(sys.stdin)
road=sh.union_all([sh.Polygon(t) for t in roads]).buffer(0)
pond=sh.union_all([sh.Polygon(t) for t in water])
def site(x,y):
    return (255.774+.5*x+.8660254*y,-125.566+.8660254*x-.5*y)
def strip(coords,w):
    return sh.LineString(coords).buffer(w*.5,quad_segs=5)
def outlet(p,w):
    q=nearest_points(sh.Point(p),road)[1]
    return sh.union_all([strip([p,q.coords[0]],w),q.buffer(w*.71,quad_segs=6)])
parts={}
parts['south_plaza']=sh.union_all([
    sh.Polygon([(-795,-1180),(-755,-1188),(-754,-1200),(-755.6,-1213.1),(-795,-1203.3)]),
    sh.Polygon([(-746,-1188),(-730,-1161),(-624,-1195),(-629,-1209),(-722,-1181),(-728,-1199),(-745.7,-1214),(-747.4,-1200)])])
for side in (-1,1):
    parts['west'+str(side)]=outlet(site(26.5 if side>0 else -39.5,-84.4),10)
# Twin wings and inner passage, forecourt between parallel lanes.
parts['dining']=sh.union_all([sh.Polygon([(-445,-821),(-458.9,-684.8),(-435,-678),(-419,-815)]),
    sh.Polygon([(-491,-768),(-447,-763),(-450,-740),(-493,-745)]),
    strip([(-485,-686),(-451,-681)],9)])
parts['gym']=sh.union_all([strip([(-232,-1023),(-172,-1057)],10),
    strip([(-159,-1061),(-134,-1016)],8),outlet((-204,-1037),15),outlet((-146,-1038),14)])
# Enter north of the spectator rows, through the gate at the west edge.
parts['north_annex']=sh.union_all([sh.box(-682,-862.6,-642,-855),strip([(-682,-859),(-697,-860),(-710,-872),(-709,-881)],4)])
parts['pool']=outlet((-700.8,-881.48),3.45)
parts['axis']=sh.union_all([strip([(286,-232),(309,-288),(317,-344)],15),
    strip([(310,-288),(292,-302),(263,-319),(238,-330)],7),
    strip([(278,-190),(292,-156),(305,-133)],15),
    strip([(245,-590),(265,-567),(277,-594)],11),
    strip([(303,-421),(264,-410),(224,-389)],7)])
parts['parking']=outlet((331.7,441.3),9)
parts['courts']=sh.union_all([strip([(261,377),(292,405)],3.8),outlet((276,391),4.5)])
parts['hongyi']=outlet((327,396),5)
# Concave road corners only. Exclude long narrow medians by area and aspect.
corners=road.buffer(2.1,quad_segs=4).buffer(-2.1,quad_segs=4).difference(road)
fillets=[x for x in sh.get_parts(corners) if .43<x.area<7 and x.length<15]
parts['returns']=sh.union_all(fillets)
out={}
for k,g in parts.items():
    if k!='returns':
        g=g.buffer(3,quad_segs=4).buffer(-3,quad_segs=4).buffer(-.62).buffer(.62,quad_segs=3)
    g=g.difference(road.buffer(.001,quad_segs=2)).difference(pond).simplify(.0002)
    g=sh.make_valid(g)
    triangles=[];edges=[]
    def height(x,y):
        d=sh.Point(x,y).distance(road)
        level={'west1':.145,'west-1':.145,'dining':.115,'gym':.128,'parking':.05,'axis':.09,'courts':.105}.get(k,.14)
        if k=='pool':return .167-.105*max(0,min(1,(x+712)/10.4))
        return .167+(level-.167)*min(1,d/2.8)
    for poly in sh.get_parts(g):
        if poly.area<(.04 if k=='returns' else 25):continue
        if k=='gym' and poly.area<100:continue
        if k=='dining' and poly.area<150:continue
        for tri in sh.get_parts(sh.constrained_delaunay_triangles(poly)):
            triangles.append([(x,y,height(x,y)) for x,y in sh.orient_polygons(tri).exterior.coords[:3]])
        for a,b in zip(poly.exterior.coords,list(poly.exterior.coords)[1:]):
            line=sh.LineString([a,b])
            if k in ('south_plaza','north_annex'):continue
            if line.length<.15 or k=='returns' or line.distance(road)<.32:continue
            if k.startswith('west') and line.distance(sh.Point(site(26.5 if k=='west1' else -39.5,-84.4)))<6:continue
            if k=='dining' and (line.length<2 or abs(a[0]-b[0])>abs(a[1]-b[1])):continue
            if k=='dining' and (a[0]<-458 or abs(a[0]+445+(a[1]+821)*.096)<2):continue
            if k=='gym' and line.distance(sh.Polygon([(-253,-1008),(-159,-1062),(-133,-1015),(-227,-961)]))<1:continue
            if k in ('parking','hongyi','courts','pool','axis') and line.length<3:continue
            edges.append([[x,y,height(x,y)] for x,y in (a,b)])
    out[k]=dict(triangles=triangles,edges=edges)
json.dump(out,sys.stdout)
'''
    inputs=[clearance.roads.tris,clearance.water.tris]
    result=subprocess.run([shutil.which('python') or 'python','-B','-c',program],
                          input=json.dumps(inputs),text=True,capture_output=True)
    if result.returncode:raise RuntimeError(result.stderr)
    parts=json.loads(result.stdout)
    (ROOT/'renders_stage4_10c_fix'/'landings.json').write_text(result.stdout,'utf8')
    mask=_TriGrid2D()
    paving=Batch()
    paving.orig=Vector((0,0,0))
    for key,part in parts.items():
        for tri in part['triangles']:
            mask.add_tri(*(v[:2] for v in tri))
            paving.append(tri,[(0,1,2)],'暖灰方砖' if key=='returns' else '广场浅灰板')
        for a,b in part['edges']:
            p,q=Vector(a),Vector(b)
            u=(q-p).xy.normalized()
            outside=Vector((-u.y,u.x))
            mid=(p+q).xy*.5
            if mask.contains(*(mid+outside*.25)):outside=-outside
            if obstructed(mid) or clearance.roads.contains(*mid,margin=.45):continue
            length=(p-q).xy.length
            edge_course(paving,mid,u,outside,length,(a[2]+b[2])*.5,1)
    # Open-ended edges keep the stair run, footpaths and parking mouths accessible.
    for sign in (-1,1):
        def lib(x,y):return axis_c+axis_u*(sign*x)+axis_s*y
        for lo,hi in ((8,19),(34,75)) if sign>0 else ((8,32),(47,75)):
            edge_course(paving,lib((lo+hi)/2,-93.2),axis_u,-axis_s,hi-lo,.145,1)
        edge_course(paving,lib(76,-69),axis_s,axis_u*sign,39,.145,1)
        edge_course(paving,lib(31,60),axis_s,axis_u*sign,12,.16,1)
    # Flush tree wells around retained avenue trees, without moving fixed stakes.
    for tree in veg_col.objects:
        if tree.type!='MESH' or not tree.parent or not any(s in tree.name for s in ('大王椰','榕树','椰树')):continue
        p=tree.location.xy
        if not mask.contains(*p) or clearance.roads.contains(*p,margin=.9):continue
        surface=.09
        for part in parts.values():
            for tri in part['triangles']:
                if _pt_in_tri(*p,*tri):
                    surface=max(q[2] for q in tri)
                    break
        paving.circular(p,.82,surface-.065,.075,'缘侧',16)
        paving.circular(p,.72,surface+.01,.009,'土缝',16)
    paving.finish('步道 · 广场接驳与圆角落坡',grounds)
    return mask

def edge_course(batch,c,u,outside,length,z,scale):
    # Paired end heights form a dropped kerb at pedestrian crossings.
    def profile(offset):
        if scale==1:return z+.15
        p=c+u*offset
        d=min(((p-q).length for q in placed_crossings),default=99)
        if approach(p,3.1):d=0
        return z+.018+.132*min(1,max(0,(d-3.5)/2.85))
    def course(w,h,mat):
        for sign in (-1,1):
            x=sign*length*.5
            top=profile(x)
            bottom=max(.003,top-h)
            q=c+u*x
            if sign<0:v=[]
            v.extend([(p.x,p.y,k) for p in (q-Vector((-u.y,u.x))*w/2,q+Vector((-u.y,u.x))*w/2) for k in (bottom,top)])
        batch.append(v,[(0,2,6,4),(1,5,7,3),(0,4,5,1),(2,3,7,6),(0,1,3,2),(4,6,7,5)],mat)
    course(.235,.5,'缘侧')
    # Reassign the horizontal face instead of stacking coincident caps.
    batch.materials[-5]='缘顶'
    # Keep the exposed soil surface and grass-facing edge only.
    soil_edge(batch,c,u,outside,length,.226,.212,.080)

def soil_edge(batch,c,u,outside,length,offset,width,top):
    a=c+outside*offset-u*(length/2)
    b=a+u*length
    batch.strip(a,b,width,top,'土缝')
    a+=outside*(width/2)
    b+=outside*(width/2)
    if u.x*outside.y-u.y*outside.x>0:a,b=b,a
    batch.quad((*a,.002),(*b,.002),(*b,top),(*a,top),'土缝')

def continuous_walk(q):
    return (295<q.x<592 and 185<q.y<508 or -694<q.x<-395 and -623<q.y<-250
            or -388<q.x<-246 and -385<q.y<-205 or -261<q.x<90 and -631<q.y<-610)
landing_mask=build_landings()
def approach(c,margin):
    return landing_mask.contains(c.x,c.y,margin=margin)

for seg in street_segments:
    a,u,n,L,w,z,name=seg
    if L<2:continue
    dual=w>=7.8
    for j in range(0,int(L+.999),3):
        b=min(j+3,L)
        if b-j<.05:continue
        p=a+u*((j+b)/2)
        if near_other(p,seg,1.5) or not lane_clear(p,seg):continue
        gap=min(((q-p).length for q in placed_crossings),default=999)
        def stripe(offset,width,mat):
            paint.strip(a+u*j+n*offset,a+u*b+n*offset,width,z+.011,mat)
        if gap>4.8:
            if dual:
                for side in (-1,1):stripe(.125*side,.10,"标线黄")
            elif w>=5 and j%6==0:stripe(0,.105,"标线黄")
            if w>=4:
                for side in (-1,1):stripe(side*(w/2-.18),.10,"标线白")
            if 4.1<w<4.6 and j%6==0 and ('吉林大路' in name or '椰风路' in name):
                stripe(-w/2+1.13,.09,"标线白")
            if w>=8.8:
                for side in (-1,1):stripe(side*(w/2-1.55),.11,"标线白")
            if w>=4.1 and j%45==12 and b-j>=2.9 and gap>9:
                for side in ((1,) if w<5 else (-1,1)):
                    c=p-n*(side*w*.22 if w>=5 else .48)
                    paint.strip(c-u*side*1.35,c+u*side*.95,.16,z+.014,"标线白")
                    for d in (-1,1):paint.strip(c+u*side*1.28,c+u*side*.44+n*d*.39,.16,z+.014,"标线白")
        for side in (-1,1):
            c=p+n*side*(w/2+.13)
            if continuous_walk(c):continue
            if gap<4 or near_other(c,seg,1.8) or obstructed(c):continue
            if clearance.roads.contains(c.x,c.y,margin=0):continue
            if -760<c.x<-743 and -1218<c.y<-1196:continue
            if approach(c,1.56) or any(clearance.roads.contains(*q,margin=.116) for q in (c-u*(b-j)*.5,c+u*(b-j)*.5)):continue
            scale=.32 if approach(c,4.6) or gap<7 else 1
            edge_course(paint,c,u,n*side,b-j-.012,z,scale)
            foot=c+n*side*.87
            if not obstructed(foot) and not near_other(foot,seg,1.1) and not approach(foot,1.62) and not any(
                    clearance.roads.contains(*(foot+u*dx+n*side*.75),margin=.25) for dx in (-(b-j)*.5,0,(b-j)*.5)):
                red_walk=(foot.x < -315 or foot.y>510 or (-290<foot.x<70 and -280<foot.y<190)) and "吉林大路" not in name
                paint.block(foot,u,b-j-.018,1.5,z+.117*scale-.02,.02,"陶红步砖" if red_walk else "暖灰方砖")
                soil_edge(paint,foot,u,n*side,b-j-.018,.858,.216,.087)
# Paved returns and short pedestrian guard rails beside approaches.
props=[]
for seg in street_segments:
    a,u,n,L,w,z,name=seg
    if L<18 or w<4:continue
    for side in (-1,1):
        for t in range(9,int(L)-4,31):
            c=a+u*t+n*side*(w/2+2.15)
            if -790<c.x<-718 and -1222<c.y<-1180:continue
            if approach(c,.7) or not clearance.is_inside_campus(c.x,c.y) or obstructed(c) or near_other(c,seg,2):continue
            if any((c-q).length<7 for q in props+placed_bs_pts+placed_crossings):continue
            if any((c-o.location.to_2d()).length<1.65 for o in veg_col.objects if o.parent):continue
            props.append(c)
            paint.circular(c,.19,.02,.46,"水岸石",8)
            paint.circular(c,.075,.45,5.45,"黑灰立柱",8)
            paint.block(c-n*side*.46,n,1.12,.13,.1,5.83,"黑灰立柱")
            paint.block(c-n*side*.9,n,.64,.28,.10,5.75,"标线白")
        for t in (4,L-4):
            c=a+u*t+n*side*(w/2+.25)
            if continuous_walk(c):continue
            if approach(c,2) or obstructed(c) or near_other(c,seg,1.6) or clearance.roads.contains(c.x,c.y):continue
            if any((c-q).length<6 for q in placed_crossings):continue
            # Round off the end of each pavement at the approach.
            toe=c+n*side*.75
            if not near_other(toe,seg,1) and not obstructed(toe):
                paint.circular(toe,.77,.04,.179,"暖灰方砖",20)
            paint.circular(c,.22,.04,.24,"水岸石",12)
            if w>=6 and all(not obstructed(c+u*d) and not near_other(c+u*d,seg,.7) for d in (-1.45,1.45)):
                for dx in (-1.5,0,1.5):paint.circular(c+u*dx,.04,.15,.94,'冷灰金属',8)
                for h in (.57,1.04):paint.block(c,u,3.05,.06,.06,h,'冷灰金属')
print('[RoadDetail]',len(audit),len(props))
median=Batch()
axis=Vector((-.8660254,.5))
across=Vector((.5,.8660254))
for j in range(91):
    q=e+axis*(23+2*j)
    if any(abs((q-p).dot(axis))<3.6 and abs((q-p).dot(across))<14 for p in placed_crossings):continue
    if any(clearance.roads.contains(*(q+across*y),margin=.14) for y in (-2.14,0,2.14)):continue
    median.block(q,axis,2.01,4.04,.64,.029,'花坛草')
    for sign in (-1,1):
        median.block(q+across*sign*2.1,axis,1.995,.18,.24,.035,'升旗台红石' if j%2 else '水岸石')
    if j%5==0:
        clipped_shrub(median,q,1.05,.85,.77,"嫩叶球")
median.finish('东门大道 · 修剪中分带',grounds)
paint.finish("步道 · 花岗岩道缘与分级交通设施",grounds)
(ROOT/'renders_stage4_10c_fix'/'crossings.json').write_text(json.dumps(audit,ensure_ascii=False,indent=2),'utf8')

# GPU-Instanced Outdoor Canteen Umbrella Tables (外摆遮阳伞餐桌椅) & Smart Insulated Food Lockers (智能保温外卖柜)
def build_proto_dining_umbrella():
    me = bpy.data.meshes.new("Proto_DiningUmbrella")
    bm = bmesh.new()
    uv_layer = bm.loops.layers.uv.new("UVMap")

    def add_cyl(cx, cy, r, z0, z1, segs, mat_idx):
        res = bmesh.ops.create_cone(bm, cap_ends=True, cap_tris=False, segments=segs, radius1=r, radius2=r, depth=z1 - z0, matrix=Matrix.Translation((cx, cy, 0.5 * (z0 + z1))))
        for v in res["verts"]:
            for f in v.link_faces:
                f.material_index = mat_idx
                f.smooth = segs >= 8
                for lp in f.loops:
                    lp[uv_layer].uv = (0.5 + lp.vert.co.x, 0.5 + lp.vert.co.y)

    # Table top + pedestal + 4 stools + pole + octagonal umbrella canopy
    add_cyl(0.0, 0.0, 0.05, 0.0, 0.74, 8, 0)
    add_cyl(0.0, 0.0, 0.56, 0.72, 0.78, 12, 1)
    for ang in (0.0, pi * 0.5, pi, 1.5 * pi):
        sx, sy = cos(ang) * 0.82, sin(ang) * 0.82
        add_cyl(sx, sy, 0.04, 0.0, 0.44, 6, 0)
        add_cyl(sx, sy, 0.22, 0.44, 0.48, 8, 1)
    add_cyl(0.0, 0.0, 0.032, 0.78, 2.35, 8, 0)
    res_u = bmesh.ops.create_cone(bm, cap_ends=True, cap_tris=False, segments=8, radius1=1.35, radius2=0.06, depth=0.48, matrix=Matrix.Translation((0.0, 0.0, 2.38)))
    for v in res_u["verts"]:
        for f in v.link_faces:
            f.material_index = 2
            for lp in f.loops:
                lp[uv_layer].uv = (0.5 + lp.vert.co.x * 0.3, 0.5 + lp.vert.co.y * 0.3)
    bm.normal_update()
    bm.to_mesh(me)
    bm.free()
    me.materials.append(M["黑灰立柱"])
    me.materials.append(M["木栈道"])
    me.materials.append(M["暖木橙"])
    return me

def build_proto_food_locker():
    me = bpy.data.meshes.new("Proto_FoodLocker")
    bm = bmesh.new()
    uv_layer = bm.loops.layers.uv.new("UVMap")

    def add_box(x0, x1, y0, y1, z0, z1, mat_idx):
        res = bmesh.ops.create_cube(bm, size=1.0, matrix=Matrix.Translation((0.5 * (x0 + x1), 0.5 * (y0 + y1), 0.5 * (z0 + z1))) @ Matrix.Diagonal((x1 - x0, y1 - y0, z1 - z0, 1.0)))
        for v in res["verts"]:
            for f in v.link_faces:
                f.material_index = mat_idx
                for lp in f.loops:
                    lp[uv_layer].uv = (lp.vert.co.x, lp.vert.co.z)

    # Cabinet body + blue insulated doors + canopy header
    add_box(-1.2, 1.2, -0.32, 0.32, 0.0, 1.85, 0)
    add_box(-1.12, 1.12, 0.30, 0.35, 0.16, 1.56, 1)
    add_box(-1.24, 1.24, -0.36, 0.48, 1.85, 2.02, 2)
    bm.normal_update()
    bm.to_mesh(me)
    bm.free()
    me.materials.append(M["黑灰立柱"])
    me.materials.append(M["迎新棚蓝"])
    me.materials.append(M["标线白"])
    return me

proto_dining_umbrella = build_proto_dining_umbrella()
proto_food_locker = build_proto_food_locker()
grp_canteen_props = make_instance_group("设施实例 · 食堂外摆与外卖柜", grounds)

# 膳香园 (1306711848) outdoor umbrella tables & insulated food-delivery lockers (facing 六教)
wa_sx = Vector((360.9, 480.0))
wq_sx = Vector((415.7, 572.5))
wu_sx = (wq_sx - wa_sx).normalized()
wn_sx = Vector((0.860, -0.510)).normalized()
wm_sx = (wa_sx + wq_sx) * 0.5
yaw_sx = atan2(wu_sx.y, wu_sx.x)
for ti, off_u in enumerate((-36.0, -28.0, -20.0, 20.0, 28.0, 36.0)):
    tp = wm_sx + wu_sx * off_u + wn_sx * 12.6
    spawn_instance(f"膳香园外摆桌椅_{ti:02d}", proto_dining_umbrella, grp_canteen_props, (tp.x, tp.y, 0.04), (1.0, 1.0, 1.0), yaw_sx, grounds)
for li, off_u in enumerate((-44.0, -41.0)):
    lp = wm_sx + wu_sx * off_u + wn_sx * 11.4
    spawn_instance(f"膳香园保温外卖柜_{li:02d}", proto_food_locker, grp_canteen_props, (lp.x, lp.y, 0.04), (1.0, 1.0, 1.0), yaw_sx, grounds)

# 知味园 (170640776) outdoor umbrella tables & insulated food-delivery lockers
cn_zw = Vector((0.996, 0.09)).normalized()
cu_zw = Vector((-0.09, 0.996)).normalized()
yaw_zw = atan2(cu_zw.y, cu_zw.x)
for ti, zy in enumerate((-705.0, -714.0, -723.0, -775.0, -784.0)):
    tp = Vector((-446.0, zy)) + cn_zw * 14.5
    spawn_instance(f"知味园外摆桌椅_{ti:02d}", proto_dining_umbrella, grp_canteen_props, (tp.x, tp.y, 0.04), (1.0, 1.0, 1.0), yaw_zw, grounds)
for li, zy in enumerate((-755.0, -758.0)):
    lp = Vector((-449.5, zy)) + cn_zw * 12.0
    spawn_instance(f"知味园保温外卖柜_{li:02d}", proto_food_locker, grp_canteen_props, (lp.x, lp.y, 0.04), (1.0, 1.0, 1.0), yaw_zw, grounds)

# 5) Gentle grass mound micro-islands (绿地微岛) on open lawns
mound_count = 0
for _ in range(180):
    if mound_count >= 16:
        break
    mx = prop_rng.uniform(-760, 760)
    my = prop_rng.uniform(-1250, 820)
    rad_m = prop_rng.uniform(9.0, 16.0)
    if not clearance.is_area_clear(mx, my, r=rad_m + 3.0):
        continue
    # Build low smooth dome (0.35-0.55m high)
    h_m = prop_rng.uniform(0.35, 0.55)
    n_seg_m = 14
    c_v = (mx, my, h_m)
    ring1 = [(mx + cos(i * 2 * pi / n_seg_m) * rad_m * 0.55, my + sin(i * 2 * pi / n_seg_m) * rad_m * 0.55, h_m * 0.55) for i in range(n_seg_m)]
    ring2 = [(mx + cos(i * 2 * pi / n_seg_m) * rad_m, my + sin(i * 2 * pi / n_seg_m) * rad_m, 0.0) for i in range(n_seg_m)]
    v_all = [c_v] + ring1 + ring2
    f_all = []
    for i in range(n_seg_m):
        j = (i + 1) % n_seg_m
        f_all.append((0, 1 + j, 1 + i))
        f_all.append((1 + i, 1 + j, 1 + n_seg_m + j, 1 + n_seg_m + i))
    env_b.append(v_all, f_all, "花坛草")
    mound_count += 1

env_b.finish("湖岸驳岸观景平台小桥围网围墙与路边设施", grounds)

# 6) Subdivide campus lawn & base ground and bake smooth multi-scale natural Vertex Color (Col -> glTF COLOR_0)
# Keep narrow contact shadows local by adding vertices around actual stems
# and alongside the outer curb, rather than darkening whole lawn triangles.
from mathutils import kdtree, geometry
tree_xy=[ob.location.xy.copy() for ob in veg_col.objects if ob.type=='MESH'
         and any(k in ob.name for k in ('大王椰','榕树','椰树'))]
edge_xy=[]
ao_points=[]
for q in tree_xy:
    ao_points.append(q)
    for j in range(6):
        ao_points.append(q+Vector((cos(j*pi/3),sin(j*pi/3)))*2.65)
for road in street_segments:
    a,u,n,L,w,z,name=road
    if w<3:continue
    for side in (-1,1):
        for j in range(0,int(L),5):
            q=a+u*j+n*side*(w/2+1.83)
            edge_xy.append(q)
            ao_points.extend((q,q+n*side*.94,q-n*side*.88))
def nearest_index(points):
    tree=kdtree.KDTree(len(points))
    for i,q in enumerate(points):tree.insert(q.to_3d(),i)
    tree.balance()
    return tree
tree_index=nearest_index(tree_xy)
edge_index=nearest_index(edge_xy)
def contact_mesh(obj):
    me=obj.data
    inv=obj.matrix_world.inverted()
    vertices=[v.co.xy for v in me.vertices]
    z=me.vertices[0].co.z
    if any(abs(v.co.z-z)>.001 for v in me.vertices):return
    faces=[list(f.vertices) for f in me.polygons]
    vertices.extend((inv@q.to_3d()).xy for q in ao_points)
    vs,_,fs,_,_,ids=geometry.delaunay_2d_cdt(vertices,[],faces,1,.002)
    keep=[f for f,src in zip(fs,ids) if src]
    assert keep
    me.clear_geometry()
    me.from_pydata([(v.x,v.y,z) for v in vs],[],keep)
    me.update()

def apply_lawn_vertex_colors(ob, subdiv_cuts=2, base_tint=(0.90, 0.92, 0.82)):
    if ob is None or ob.type != "MESH":
        return
    bm = bmesh.new()
    bm.from_mesh(ob.data)
    for _ in range(subdiv_cuts):
        long_edges = [e for e in bm.edges if (e.verts[0].co - e.verts[1].co).length > 20.0]
        if not long_edges:
            break
        bmesh.ops.subdivide_edges(bm, edges=long_edges, cuts=1, use_grid_fill=True)
    bm.to_mesh(ob.data)
    bm.free()
    me = ob.data
    col_attr = me.color_attributes.get("Col") or me.color_attributes.new(name="Col", type="BYTE_COLOR", domain="CORNER")
    me.color_attributes.active_color = col_attr
    mw = ob.matrix_world
    for poly in me.polygons:
        for li in poly.loop_indices:
            vi = me.loops[li].vertex_index
            wp = mw @ me.vertices[vi].co
            # Multi-scale organic macro patches: luminance + warm-dry / cool-shaded subtropical groundcover shift
            n_macro = sin(wp.x * 0.0085 + wp.y * 0.0062) * cos(wp.y * 0.0105 - wp.x * 0.0053)
            n_mid = sin(wp.x * 0.023 - wp.y * 0.019 + 1.2) * cos(wp.x * 0.017 + wp.y * 0.026)
            n_fine = sin(wp.x * 0.058 + wp.y * 0.049) * 0.5
            shade = 0.85 + 0.16 * (0.50 * n_macro + 0.35 * n_mid + 0.15 * n_fine)
            warm_shift = 0.06 * (0.6 * n_mid - 0.4 * n_macro)
            r = max(0.45, min(1.0, (base_tint[0] + warm_shift) * shade))
            g = max(0.50, min(1.0, (base_tint[1] - warm_shift * 0.25) * shade))
            b = max(0.38, min(1.0, (base_tint[2] - warm_shift * 0.65) * shade))
            pos=wp.xy.to_3d()
            contact=max(0,1-tree_index.find(pos)[2]/2.65,1-edge_index.find(pos)[2]/.94)
            ao=1-.165*contact
            col_attr.data[li].color = (r*ao, g*ao, b*ao, 1.0)
    me.update()


if bnd_ob:
    contact_mesh(bnd_ob)
    apply_lawn_vertex_colors(bnd_ob, subdiv_cuts=0, base_tint=(0.90, 0.92, 0.82))
ground_base_ob = next((o for o in col_01.objects if o.type == "MESH" and o.name.startswith("场景底座")), None) if col_01 else None
if ground_base_ob:
    apply_lawn_vertex_colors(ground_base_ob, subdiv_cuts=3, base_tint=(0.88, 0.90, 0.80))


# 7) Subtle macro weathering & ground-base dampness Vertex Color (Col -> glTF COLOR_0) on building walls & facades
def apply_facade_weathering(ob):
    if ob is None or ob.type != "MESH" or not ob.data.polygons:
        return
    me = ob.data
    col_attr = me.color_attributes.get("Col") or me.color_attributes.new(name="Col", type="BYTE_COLOR", domain="CORNER")
    me.color_attributes.active_color = col_attr
    mw = ob.matrix_world
    for poly in me.polygons:
        for li in poly.loop_indices:
            vi = me.loops[li].vertex_index
            wp = mw @ me.vertices[vi].co
            # Subtle ground-level dampness/splash darkening in z in [0, 1.4m]
            base_damp = 0.86 + 0.14 * min(1.0, max(0.0, wp.z / 1.45))
            # Subtle macro horizontal & floor-to-floor weathering breaks up 100m repeating walls
            h_var = 0.96 + 0.045 * sin(wp.x * 0.048 + wp.y * 0.041) * cos(wp.x * 0.029 - wp.y * 0.053)
            z_var = 0.98 + 0.025 * sin(wp.z * 0.82 + wp.x * 0.03)
            f = max(0.76, min(1.0, base_damp * h_var * z_var))
            # Slight warm-cool micro shift along wall
            w_sh = 0.015 * sin(wp.x * 0.035 - wp.y * 0.028)
            col_attr.data[li].color = (
                max(0.72, min(1.0, f + w_sh)),
                max(0.72, min(1.0, f)),
                max(0.70, min(1.0, f - w_sh * 0.8)),
                1.0,
            )
    me.update()


weathered_count = 0
for col_w in (facades, entrances):
    for ob_w in col_w.objects:
        if ob_w.type == "MESH":
            apply_facade_weathering(ob_w)
            weathered_count += 1
col_03 = next((c for c in campus.children if c.name.startswith("03 ·")), None)
if col_03:
    for ob_w in col_03.objects:
        if ob_w.type == "MESH":
            apply_facade_weathering(ob_w)
            weathered_count += 1

print(f"[Phase3 Env] decks={deck_count}, bridges={bridge_count}, benches={bench_count}, sport_lights={light_count}, mounds={mound_count}, treepits={treepit_count}")
print(f"[StepC MicroArch] ac_louvers={len(ac_louver_anchors)}, hvac={len(hvac_anchors)}, cooling_towers={len(cooling_tower_anchors)}, weathered_meshes={weathered_count}")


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
    # Natural subtropical Jinwan mountain tint palette (multiplied with forest+rock texture)
    c_low = Vector((0.88, 0.92, 0.78))
    c_mid = Vector((0.76, 0.84, 0.72))
    c_high = Vector((0.64, 0.72, 0.62))
    c_rock = Vector((0.84, 0.81, 0.75))
    cell_step = max(1.0, (half * 2.0) / max(1, count - 1))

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
            # Local slope estimate for exposed rock outcrops on steeper ridges
            dz_x = (smoothed[j][min(count - 1, i + 1)] - smoothed[j][max(0, i - 1)]) / (2.0 * cell_step)
            dz_y = (smoothed[min(count - 1, j + 1)][i] - smoothed[max(0, j - 1)][i]) / (2.0 * cell_step)
            slope = hypot(dz_x, dz_y) * mix_f
            if h_eff <= 24.0:
                t_col = c_low.lerp(c_mid, max(0.0, min(1.0, h_eff / 24.0)))
            else:
                t_col = c_mid.lerp(c_high, max(0.0, min(1.0, (h_eff - 24.0) / 52.0)))
            rock_blend = max(0.0, min(0.62, (slope - 0.22) * 1.85))
            t_col = t_col.lerp(c_rock, rock_blend)
            ridge_var = 0.90 + 0.14 * sin(x * 0.0045 + y * 0.0038) * cos(x * 0.0031 - y * 0.0052)
            vert_tints.append((
                max(0.35, min(1.0, t_col.x * ridge_var)),
                max(0.38, min(1.0, t_col.y * ridge_var)),
                max(0.35, min(1.0, t_col.z * ridge_var)),
                1.0,
            ))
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


def _point_in_poly_2d(px, py, poly):
    inside = False
    n = len(poly)
    j = n - 1
    for i in range(n):
        xi, yi = poly[i]
        xj, yj = poly[j]
        if ((yi > py) != (yj > py)) and (px < (xj - xi) * (py - yi) / ((yj - yi) or 1e-12) + xi):
            inside = not inside
        j = i
    return inside


def clamp_buildings_off_roads(min_edge_clearance: float = 0.55):
    """Push any building/addition vertex that intrudes onto an OSM road cleanly back outside the road edge."""
    _lon0, _lat0 = scene["origin_lon"], scene["origin_lat"]
    _sx = 111319.49 * cos(radians(_lat0))
    r_segs = []
    for rec in way_info:
        tg = rec.get("tags", {})
        hw = tg.get("highway")
        if rec["type"] != "way" or hw not in {"residential", "secondary", "primary", "unclassified"}:
            continue
        half_w = 4.5 if hw in {"primary", "secondary"} else 3.5
        pts = [Vector(((geo[nid]["lon"] - _lon0) * _sx, (geo[nid]["lat"] - _lat0) * 110747.0)) for nid in rec["nodes"] if nid in geo]
        for a_pt, b_pt in zip(pts, pts[1:]):
            r_segs.append((half_w + min_edge_clearance, a_pt, b_pt))

    bpy.context.view_layer.update()
    grid=defaultdict(list)
    for req,a,b in r_segs:
        for ix in range(int((min(a.x,b.x)-req-.01)//24),int((max(a.x,b.x)+req+.01)//24)+1):
            for iy in range(int((min(a.y,b.y)-req-.01)//24),int((max(a.y,b.y)+req+.01)//24)+1):
                grid[ix,iy].append((req,a,b))
    fixed_verts = 0
    for col_prefix in ("03 ·", "06 ·", "07 ·", "08 ·"):
        col = next((c for c in bpy.data.collections if c.name.startswith(col_prefix)), None)
        if not col:
            continue
        for ob in col.objects:
            if ob.type != "MESH" or ob.name.startswith(("东门地球仪", "东门广场 ·", "校园标识与迎新展板")):
                continue
            if any(kw in ob.name for kw in ("环岛", "天桥", "跨路桥")):
                continue
            mw = ob.matrix_world.copy()
            mw_inv = mw.inverted()
            bm_c = bmesh.new()
            bm_c.from_mesh(ob.data)
            changed = 0
            for v in bm_c.verts:
                wp = mw @ v.co
                p2 = Vector((wp.x, wp.y))
                for _pass in range(12):
                    worst_pen = 0.0
                    worst_closest = None
                    worst_ab = None
                    worst_req = 0.0
                    for req_d, a_pt, b_pt in grid.get((int(p2.x//24),int(p2.y//24)),()):
                        ab = b_pt - a_pt
                        l2 = ab.length_squared
                        t = max(0.0, min(1.0, (p2 - a_pt).dot(ab) / l2)) if l2 > 1e-9 else 0.0
                        closest = a_pt + ab * t
                        dist = (p2 - closest).length
                        if req_d - dist > worst_pen:
                            worst_pen = req_d - dist
                            worst_closest = closest
                            worst_ab = ab
                            worst_req = req_d
                    if worst_pen <= 0.0:
                        break
                    diff = p2 - worst_closest
                    nrm = diff.normalized() if diff.length > 1e-6 else Vector((-worst_ab.y, worst_ab.x)).normalized()
                    p2 = worst_closest + nrm * worst_req
                if (p2 - Vector((wp.x, wp.y))).length_squared > 1e-8:
                    v.co = mw_inv @ Vector((p2.x, p2.y, wp.z))
                    fixed_verts += 1
                    changed += 1
            if changed:
                bm_c.normal_update()
                bm_c.to_mesh(ob.data)
                ob.data.update()
                print(f"  [RoadClearance] {ob.name}: clamped {changed} verts")
            bm_c.free()
    print(f"[RoadClearance] Clamped {fixed_verts} building vertices cleanly off OSM roads (min_edge_clearance={min_edge_clearance}m)")


def trim_roads_inside_buildings():
    b_polys = []
    for ob in build:
        bm = bmesh.new()
        bm.from_mesh(ob.data)
        mw = ob.matrix_world
        polys_for_ob = []
        for f in bm.faces:
            if f.normal.z < -0.7 and all((mw @ v.co).z < 0.8 for v in f.verts):
                pts = [((mw @ v.co).x, (mw @ v.co).y) for v in f.verts]
                if len(pts) >= 3:
                    xs = [p[0] for p in pts]
                    ys = [p[1] for p in pts]
                    polys_for_ob.append((min(xs), min(ys), max(xs), max(ys), pts))
        bm.free()
        b_polys.extend(polys_for_ob)

    trimmed_faces = 0
    for col_prefix in ("02 ·", "04 ·"):
        col = next((c for c in campus.children if c.name.startswith(col_prefix)), None)
        if not col:
            continue
        for ob in list(col.objects):
            if ob.type != "MESH" or not ob.name.startswith(("道路 ·", "路肩 ·", "步道 ·")):
                continue
            bm = bmesh.new()
            bm.from_mesh(ob.data)
            mw = ob.matrix_world
            to_del = []
            for f in bm.faces:
                ctr = mw @ f.calc_center_median()
                cx, cy = ctr.x, ctr.y
                hit = False
                for x0, y0, x1, y1, pts in b_polys:
                    if x0 <= cx <= x1 and y0 <= cy <= y1 and _point_in_poly_2d(cx, cy, pts):
                        hit = True
                        break
                if hit:
                    to_del.append(f)
            if to_del:
                bmesh.ops.delete(bm, geom=to_del, context="FACES")
                bm.to_mesh(ob.data)
                ob.data.update()
                trimmed_faces += len(to_del)
            bm.free()
    print(f"[RoadTrim] Removed {trimmed_faces} road/curb faces overlapping building footprints")


# ==============================================================================
# West stand: all dimensions are in the surveyed campus XY frame.
track_y=-744.75
track_x=-714.4
east=Vector((1.,0.))
north=Vector((0.,1.))
def field_material(key,rgb,rough=.78):
    mat=bpy.data.materials.new(key)
    wire_pbr(mat,None,tint=rgb,rough_val=rough)
    M[key]=mat
for key,rgb in [('皇家蓝席',(.013,.093,.65)),('绛红席',(.42,.046,.034)),
                ('看台白',(.81,.84,.84)),('拱内衬',(.064,.073,.09)),
                ('体育场路灯',(.94,.97,1)),('跑道胶',(.493,.106,.071)),
                ('场区青蓝',(.047,.34,.55)),('内圈胶',(.117,.235,.306)),
                ('场草深',(.068,.238,.019)),('场草亮',(.245,.466,.034)),
                ('横场黄',(.99,.677,.009)),('运动砖',(.41,.175,.113)),
                ('细沙',(.71,.53,.31))]:
    field_material(key,rgb)

def tubular(batch,a,b,r,mat='看台白',sides=8):
    a,b=Vector(a),Vector(b)
    direction=(b-a).normalized()
    normal=direction.cross(Vector((0,0,1)) if abs(direction.z)<.9 else Vector((1,0,0))).normalized()
    tangent=direction.cross(normal)
    ring=[r*(normal*cos(2*pi*i/sides)+tangent*sin(2*pi*i/sides)) for i in range(sides)]
    faces=[(i,(i+1)%sides,sides+(i+1)%sides,sides+i) for i in range(sides)]
    faces.extend([tuple(reversed(range(sides))),tuple(range(sides,2*sides))])
    batch.append([p+v for p in (a,b) for v in ring],faces,mat)

def arena_lights(batch,x,y,h,side):
    p=Vector((x,y))
    batch.circular(p,.59,.015,.84,'水岸石',12)
    batch.circular(p,.24,.65,h-.76,'看台白',12)
    for dy in (-1.82,0,1.82):
        batch.circular(p+north*dy,.055,h-2.22,2.47,'看台白',8)
    for row in range(3):
        z=h-1.96+row*.73
        batch.block(p,north,4.94,.16,.125,z,'看台白')
        for j in range(6):
            center=p+north*((j-2.5)*.79)+east*(.2*side)
            batch.block(center,north,.706,.32,.55,z-.2,'黑灰立柱')
            batch.block(center+east*(side*.175),north,.62,.055,.46,z-.16,'体育场路灯')
    for d in (-1,1):
        tubular(batch,(x,y,h-3.75),(x,y+d*1.81,h-2),.067)

def build_grandstand():
    S=Batch()
    S.orig=Vector((-770,track_y,0))
    def box(x,y,length,depth,z,h,m):
        S.block(Vector((x,y+track_y)),north,length,depth,h,z,m)
    def guard(x,lo,hi,z):
        count=round((hi-lo)/2)
        for j in range(count+1):
            S.circular(Vector((x,track_y+lo+(hi-lo)*j/count)),.048,z,1.03,'看台白',6)
        for h in (.49,.99):box(x,(lo+hi)/2,hi-lo,.068,z+h,.073,'看台白')
    for sign in (-1,1):
        for lo,hi,mat in [(18.5,38.2,'皇家蓝席'),(39.6,58.7,'绛红席'),(60.1,78,'石灰白')]:
            for k in range(12):
                top=1.38+k*.38
                box(-762.5-(k+.5)*.67,sign*(lo+hi)/2,hi-lo,.67,.04,top-.04,mat)
            box(-761.82,sign*(lo+hi)/2,hi-lo,.37,.04,1.1,'红砖')
            box(-761.82,sign*(lo+hi)/2,hi-lo,.44,1.14,.095,'石灰白')
            guard(-761.82,*(sorted((sign*lo,sign*hi))),1.235)
        for y in (38.9,59.4,78.7):
            for k in range(27):
                top=.14+5.42*(k+1)/27
                box(-761.54-(k+.5)*.334,sign*y,1.4,.334,.03,top-.03,'浅灰')
                box(-761.54-k*.334-.025,sign*y,1.4,.05,top,.012,'踢石')
        guard(-779.1,*sorted((sign*18.5,sign*78)),5.56)
        for offset in (21.4,67.2):
            arena_lights(S,-781.05,track_y+sign*offset,24.8,1)
            arena_lights(S,-665.7,track_y+sign*min(offset,54.8),23.4,-1)
    # Gallery and glazed control room behind the central dais.
    box(-766.48,0,36.92,8.14,.025,1.19,'红砖')
    box(-766.48,0,36.92,8.14,1.215,.13,'石灰白')
    box(-770.4,0,25.1,.28,1.35,4.83,'拱内衬')
    box(-770.23,0,22.2,.086,2.44,2.92,'玻璃')
    for j in range(-8,9):box(-770.14,j*1.38,.074,.125,2.36,3.13,'冷灰金属')
    for k in range(7):
        box(-760.85-(k+.5)*.22,0,13,.22,.04,.13+.167*k,'水岸石')
    for sign in (-1,1):
        guard(-762.18,*sorted((sign*6.6,sign*16.95)),1.34)
        box(-768.1,sign*15.42,5.5,4.9,1.35,4.21,'红砖')
        box(-765.65,sign*15.42,5.5,.22,2.49,2.22,'玻璃')
        box(-766,sign*17.55,1.84,9,1.34,1.1,'浅灰')
    # Elliptical double chord truss with alternating diagonals between planes.
    def joint(i,k,inner):
        a=pi*i/32
        return Vector((-762.23-2.04*k,track_y+(18.22-inner*1.33)*cos(a),2.44+(12.16-inner*1.61)*sin(a)))
    for k in range(5):
        for j in range(33):
            outer,lower=joint(j,k,0),joint(j,k,1)
            tubular(S,outer,lower,.073)
            if j<32:
                for level in (0,1):
                    tubular(S,joint(j,k,level),joint(j+1,k,level),.142 if k==0 else .1)
                tubular(S,joint(j,k,j%2),joint(j+1,k,1-j%2),.079)
                if k<4:
                    tubular(S,lower,joint(j+1,k+1,0),.068)
                    tubular(S,outer,joint(j+1,k+1,1),.061)
                    # Both sides of the curved liner remain visible from the track.
                    if k>0:
                        corners=[joint(i,r,1)-Vector((0,0,.056)) for i,r in ((j,k),(j+1,k),(j+1,k+1),(j,k+1))]
                        S.append(corners,[(0,1,2,3),(3,2,1,0)],'拱内衬')
            if k<4:
                for level in (0,1):tubular(S,joint(j,k,level),joint(j,k+1,level),.083)
    S.finish('田径场看台 · 中央张拉膜主席台',entrances)
build_grandstand()

# 全校运动场地 1:1 精准复刻（足球场+蓝D区、东侧篮球场群、六教西南球场、研究生院球场、游泳馆双泳池）
# ==============================================================================
col_04_sp = next((c for c in campus.children if c.name.startswith("04 ·")), None)
if col_04_sp:
    for ob in list(col_04_sp.objects):
        if ob.type != "MESH":
            continue
        if ob.name.startswith(("场地边线 ·", "场地中线 ·","跑道线 · 170277503")):
            bpy.data.objects.remove(ob, do_unlink=True)
            continue
        if not ob.name.startswith("场地 ·"):
            continue
        # Keep the red running track (170277503), remove flat green court/pitch/pool blocks to avoid z-fighting
        if ob.data.materials and ob.data.materials[0] == M["场道红"]:
            continue
        bpy.data.objects.remove(ob, do_unlink=True)

sports_b = Batch()
sports_b.orig = Vector((0.0, 0.0, 0.0))

def court_material(key,rgb,alpha=1):
    m=bpy.data.materials.new(key)
    m.use_nodes=True
    bs=next(n for n in m.node_tree.nodes if n.type=='BSDF_PRINCIPLED')
    bs.inputs['Base Color'].default_value=(*rgb,1)
    bs.inputs['Alpha'].default_value=alpha
    bs.inputs['Roughness'].default_value=.23 if alpha<1 else .59
    m.diffuse_color=(*rgb,alpha)
    if alpha<1:m.surface_render_method='BLENDED'
    M[key]=m
court_material('篮板钢化玻璃',(.52,.8,.87),.29)
court_material('包塑墨绿',(.016,.126,.081))
court_material('橙筐',(.98,.106,.009))
court_material('软垫',(.016,.108,.27))
court_material('网纱',(.015,.102,.059),.16)
B=sports_b
def cage(c,u,v,x,y):
    for side in (-1,1):
        def span(p,q):
            direction=(q-p).normalized()
            length=(q-p).length
            for h in (.24,1.88,3.67):
                B.block((p+q)/2,direction,length,.064,.064,h,'包塑墨绿')
            for k in range(int(length/3)+2):
                B.circular(p.lerp(q,k/(int(length/3)+1)),.052,.1,3.62,'包塑墨绿',8)
            def pt(a,z):return (*a,z)
            B.quad(pt(p,.3),pt(q,.3),pt(q,3.67),pt(p,3.67),'网纱')
            # Open lattice with a translucent backing to preserve density at distance.
            for k in range(1,int(length/.19)):
                a=p+direction*(k*.19)
                b=a+direction*.015
                B.quad(pt(a,.3),pt(b,.3),pt(b,3.67),pt(a,3.67),'包塑墨绿')
            for k in range(1,17):
                z=.3+.19*k
                B.quad(pt(p,z),pt(q,z),pt(q,z+.014),pt(p,z+.014),'包塑墨绿')
        span(c+v*side*y-u*x,c+v*side*y+u*x)
        for sign in (-1,1):
            span(c+u*side*x+v*sign*.98,c+u*side*x+v*sign*y)
            pole=c+u*side*(x-.13)+v*sign*(y-1.4)
            B.circular(pole,.107,.12,8.4,'冷灰金属',10)
            B.block(pole,u,1.28,.18,.12,8.36,'冷灰金属')
            for d in (-.36,.36):
                B.block(pole+u*d,u,.58,.43,.17,8.48,'黑灰立柱')
                B.block(pole+u*(d-side*.06),u,.52,.39,.06,8.41,'标线白')
        if x>8.35:
            bench=c+u*side*(x-.44)+v*3
            for delta in (-.12,.12):B.block(bench+u*delta,v,2.1,.21,.075,.55,'暖木橙')
            for delta in (-.8,.8):B.block(bench+v*delta,v,.12,.4,.42,.13,'冷灰金属')

def add_basketball_court(ctr_2d,u_dir,outer_mat="场道红",inner_mat="球场绿"):
    from math import asin
    u=u_dir.normalized()
    v=Vector((-u.y,u.x))
    def p(x,y):return ctr_2d+u*x+v*y
    tight=-800<ctr_2d.y<-790
    x=8.04 if inner_mat=="场区青蓝" else (7.79 if tight else 8.94)
    y=14.34 if tight or abs(ctr_2d.y+823.6)<.2 else 15.9
    B.block(ctr_2d,u,2*x,2*y,.08,.05,outer_mat)
    B.block(ctr_2d,u,15,28,.045,.09,inner_mat)
    def line(a,b):B.strip(a,b,.05,.143,'标线白')
    def arc(c,r,start=0,end=2*pi):
        count=max(32,int(r*21))
        points=[c+u*(r*cos(t))+v*(r*sin(t)) for t in (start+(end-start)*j/count for j in range(count+1))]
        for a,b in zip(points,points[1:]):line(a,b)
    line(p(-7.65,0),p(7.65,0))
    arc(ctr_2d,1.775)
    for s in (-1,1):
        line(p(s*7.525,-14),p(s*7.525,14))
        line(p(-7.55,s*14.025),p(7.55,s*14.025))
        t=asin(6.575/6.725)
        arc(p(0,s*12.425),6.725,-s*pi/2-t,-s*pi/2+t)
        for d in (-1,1):
            line(p(d*6.575,14*s),p(d*6.575,s*(12.425-6.725*cos(t))))
            line(p(d*2.425,14*s),p(d*2.425,s*8.225))
        line(p(-2.45,s*8.225),p(2.45,s*8.225))
        arc(p(0,s*8.225),1.775)
        arc(p(0,s*12.425),1.275,-s*pi/2-pi/2,-s*pi/2+pi/2)
        base=p(0,s*(y-.67))
        B.block(base,u,1.29,.98,.76,.13,'软垫')
        B.block(base,u,.41,.42,1.49,.86,'软垫')
        B.slanted_column((*base,2.05),(*p(0,s*12.94),3.61),u,.22,.25,'冷灰金属')
        B.block(p(0,s*12.83),u,1.8,.05,1.05,3.035,'篮板钢化玻璃')
        for half,lo,hi in ((.89,3.035,4.085),(.27,3.17,3.59)):
            for d in (-1,1):B.block(p(d*half,s*12.79),u,.045,.04,hi-lo,lo,'标线白')
            for z in (lo,hi):B.block(p(0,s*12.79),u,half*2,.045,.04,z,'标线白')
        rim=p(0,s*12.425)
        B.block(p(0,s*12.72),v,.2,.14,.045,3.15,'橙筐')
        for j in range(32):
            a,b=[rim+.235*(cos(t)*u+sin(t)*v) for t in (j*pi/16,(j+1)*pi/16)]
            B.block((a+b)/2,b-a,(b-a).length+.004,.022,.022,3.164,'橙筐')
            if j%2==0:
                for turn in (-.39,.39):
                    q=rim+.147*(cos(j*pi/16+turn)*u+sin(j*pi/16+turn)*v)
                    B.slanted_column((*q,2.755),(*a,3.17),u,.009,.009,'标线白')
    cage(ctr_2d,u,v,x-.06,y-.06)

def add_tennis_court(c,u):
    v=Vector((-u.y,u.x))
    B.block(c,u,16.6,33.4,.085,.05,'球场绿')
    B.block(c,u,10.97,23.77,.05,.09,'奥运蓝')
    for d in (-1,1):
        for x in (4.115,5.485):B.strip(c+u*x*d-v*11.885,c+u*x*d+v*11.885,.05,.148,'标线白')
        for y,x in ((6.4,4.115),(11.885,5.485)):B.strip(c+v*d*y-u*x,c+v*d*y+u*x,.05,.148,'标线白')
        B.circular(c+u*d*6.4,.045,.14,1.07,'包塑墨绿')
    B.strip(c-v*6.4,c+v*6.4,.05,.148,'标线白')
    B.block(c,u,12.8,.026,.92,.14,'网纱')
    B.block(c,u,12.8,.04,.047,1.06,'标线白')
    cage(c,u,v,8.22,16.6)

# Keep the two historical teaching-side parcels out of the Hongyi reconstruction.
for rec in way_info:
    if rec['type']=='way' and rec['id']==170278526:
        points=[pos(i) for i in rec['nodes'][:-1]]
        tc=sum(points,Vector((0,0)))/len(points)
        if clearance.is_inside_campus(tc.x,tc.y) and not clearance.buildings.contains(tc.x,tc.y,margin=8):
            print("[Tennis]",tc)
            add_tennis_court(tc,(points[1]-points[0]).normalized())

# 170277503: regularise the old faceted outline around the 84.39 m straights.
def rebuild_track():
    from math import acos
    c=Vector((track_x,track_y))
    def pt(x,y):return c+east*x+north*y
    def loop(r):
        return [pt(r*cos(a),s*42.195+r*sin(a)) for s in (1,-1)
                for a in [(0 if s==1 else pi)+pi*j/96 for j in range(97)]]
    track=next(o for o in col_04_sp.objects if o.name=='场地 · 170277503')
    edge=loop(46.55)
    inverse=track.matrix_world.inverted()
    mesh=track.data
    mesh.clear_geometry()
    mesh.from_pydata([inverse@Vector((*p,.101)) for p in [c]+edge],[],
                     [(0,j+1,(j+1)%len(edge)+1) for j in range(len(edge))])
    mesh.materials[0]=M['跑道胶']
    mesh.update()
    apply_metric_tangent_uv(track)
    court=Batch()
    court.orig=Vector((*c,0))
    inner=loop(36.39)
    court.append([(*p,.114) for p in [c]+inner],[(0,j+1,(j+1)%len(inner)+1) for j in range(len(inner))],'内圈胶')
    for lane in range(9):
        r=36.5+1.22*lane
        width=.22 if lane==0 else .087
        lo,hi=loop(r-width/2),loop(r+width/2)
        count=len(lo)
        # Reuse both seam vertices, including the transition from arc to straight.
        court.append([(*p,.147 if lane==0 else .123) for p in lo+hi],
                     [(k,count+k,count+(k+1)%count,(k+1)%count) for k in range(count)],'标线白')
        if lane==0:
            for k,p in enumerate(lo):
                q=lo[(k+1)%count]
                court.quad((*p,.114),(*p,.147),(*q,.147),(*q,.114),'石灰白')
    # West straight extension and start/finish 100 m apart.
    court.block(pt(-41.38,50.0),north,16.,10.34,.085,.025,'跑道胶')
    for k in range(9):
        x=-36.5-1.22*k
        court.strip(pt(x,42.195),pt(x,58),.087,.139,'标线白')
    for y in (-42.1,57.9):
        court.strip(pt(-46.26,y),pt(-36.5,y),.139,.155,'标线白')
    for k in range(14):
        court.block(pt(0,-52.5+(k+.5)*7.5),east,68,7.5,.056,.084,'场草深' if k%2 else '场草亮')
    def paint(a,b,yellow=False):
        court.strip(a,b,.117 if not yellow else .092,.161 if not yellow else .15,'横场黄' if yellow else '标线白')
    def arc(p,r,a=0,b=2*pi,yellow=False):
        N=max(12,round((b-a)*r*1.9))
        def sample(j):
            angle=a+(b-a)*j/N
            return p+Vector((r*cos(angle),r*sin(angle)))
        for j in range(N):paint(sample(j),sample(j+1),yellow)
    arc(c,9.15)
    paint(pt(-34,0),pt(34,0))
    court.circular(c,.145,.145,.025,'标线白',16)
    for side in (-1,1):
        paint(pt(34*side,-52.5),pt(34*side,52.5))
        goal=pt(0,side*52.5)
        def gp(x,y):return goal+east*x-north*(side*y)
        paint(gp(-34,0),gp(34,0))
        for depth,w in ((16.5,20.16),(5.5,9.16)):
            paint(gp(-w,depth),gp(w,depth))
            for end in (-w,w):paint(gp(end,0),gp(end,depth))
        half=acos(5.5/9.15)
        arc(gp(0,11),9.15,-side*pi/2-half,-side*pi/2+half)
        court.circular(gp(0,11),.16,.144,.023,'标线白',16)
        for end in (-1,1):
            start=(0 if end<0 else pi) - (pi/2 if end==-side else 0)
            arc(gp(end*34,0),1,start,start+pi/2)
            q=gp(end*3.66,0)
            court.circular(q,.063,.14,2.44,'标线白',12)
            tubular(court,(*gp(end*3.66,-2),.13),(*gp(end*3.66,-1.28),2.57),.038)
            tubular(court,(*q,2.58),(*gp(end*3.66,-1.28),2.57),.042)
            for k in range(1,13):
                z=.14+k*.19
                tubular(court,(*q,z),(*gp(end*3.66,-2+.28*z),z),.011,'标线白',4)
        tubular(court,(*gp(-3.66,0),2.58),(*gp(3.66,0),2.58),.062)
        for k in range(38):
            x=-3.66+7.32*k/37
            tubular(court,(*gp(x,-2),.14),(*gp(x,-1.28),2.57),.011,'标线白',4)
            tubular(court,(*gp(x,-1.28),2.57),(*gp(x,0),2.58),.011,'标线白',4)
        for k in range(13):
            z=.14+k*.202
            tubular(court,(*gp(-3.66,-2+.28*z),z),(*gp(3.66,-2+.28*z),z),.011,'标线白',4)
        # Two cross-field seven-a-side layouts and technical areas.
        def small(x,y):return pt(x,side*26+y)
        for x in (-32,0,32):paint(small(x,-21),small(x,21),True)
        for sign in (-1,1):
            paint(small(-32,sign*21),small(32,sign*21),True)
            paint(small(22*sign,-12),small(22*sign,12),True)
            for y in (-12,12):paint(small(sign*32,y),small(sign*22,y),True)
        arc(small(0,0),6,yellow=True)
        if side>0:
            court.block(gp(2,-10),east,39,1.65,.021,.11,'跑道胶')
            court.block(gp(-19,-10),east,6.5,2.95,.031,.112,'细沙')
        else:
            court.block(gp(0,-13),east,6,3.9,.73,.114,'场区青蓝')
            for x in (-3.2,3.2):court.circular(gp(x,-11),.046,.114,2.26,'看台白')
    court.finish('场地 · 八道田径与风雨足球场',grounds)
rebuild_track()

# Eastern recreation terraces. Leave through aisles between independent cages.
ns_u=east
def recreation_zone():
    global B
    B=Batch()
    B.orig=Vector((-630,-744,0))
    # Graduated heights keep the joint grid below the linework.
    for x,y,w,d in [(-630,-698,61,110.9),(-622,-759,46,10.9),(-631.7,-784,65.6,34),(-632,-820,72,35)]:
        B.block(Vector((x,y)),east,w,d,.049,.026,'运动砖')
    for x in (-642,-619):
        B.block(Vector((x,-639.25)),north,6.9,6,.057,.024,'运动砖')
    for y in (-703,-728,-748):
        B.block(Vector((-598.45,y)),east,2.6,5,.059,.024,'运动砖')
    # Keep the asphalt-side lip beneath the court apron.
    for y in (-747,-734,-721):
        q=Vector((-630,y))
        B.block(q,east,40,4.4,.25,.079,'缘侧')
        B.block(q,east,40.3,4.52,.083,.329,'缘顶')
        B.block(q,east,39.5,3.75,.071,.41,'花坛草')
        for x in (-646,-638,-630,-622,-614):
            if x==-630 and y==-734:continue
            for v in (-1,1):
                B.block(Vector((x,y+v*.83)),east,1.76,.093,.1,.48,'石灰白')
                B.block(Vector((x+v*.83,y)),north,1.6,.093,.1,.48,'石灰白')
            B.block(Vector((x,y)),east,1.58,1.58,.017,.482,'树池泥土')
            spawn_instance('运动广场树阵_大王椰',proto_palm,grp_palm,(x,y,.49),(.78,.78,.96),.16*x,veg_col)
    for x in (-649,-632,-615):
        c=Vector((x,-670))
        B.block(c,east,15.8,25,.046,.08,'跑道胶')
        B.block(c,east,9,18,.033,.112,'场区青蓝')
        for sign in (-1,1):
            for y in (9,3):B.strip(c+north*sign*y-east*4.5,c+north*sign*y+east*4.5,.068,.16,'标线白')
            B.strip(c+east*sign*4.5-north*9,c+east*sign*4.5+north*9,.068,.16,'标线白')
            B.circular(c+east*sign*5.1,.056,.15,2.57,'看台白')
        B.block(c,east,10.2,.025,1,.15+1.43,'网纱')
        for j in range(11):B.block(c,east,10.2,.021,.018,1.58+j*.10,'包塑墨绿')
        for j in range(101):B.block(c+east*(j*.1-5),east,.017,.022,1,1.58,'包塑墨绿')
        B.block(c,east,10.2,.043,.065,2.55,'标线白')
        cage(c,east,north,7.77,12.35)
    for x in (-624.1,-606.6):add_basketball_court(Vector((x,-784.7)),east,'跑道胶','场区青蓝')
    for x in (-659.1,-641.6,-624.1,-606.6):add_basketball_court(Vector((x,-819.3)),east,'跑道胶','场区青蓝')
    # Three access breaks plus two open ends on the back straight.
    for a,b in [(-801,-788),(-784,-752),(-747,-712),(-708,-680)]:
        x=-666.35
        for z in (.25,1.96,3.94):B.block(Vector((x,(a+b)/2)),north,b-a,.082,.083,z,'包塑墨绿')
        for j in range(1+(b-a)*5):
            q=Vector((x,a+j*.2))
            B.block(q,north,.018,.028,3.74,.25,'包塑墨绿')
        for j in range(20):B.block(Vector((x,(a+b)/2)),north,b-a,.019,.015,.25+j*.19,'包塑墨绿')
        for j in range(0,b-a+1,3):B.circular(Vector((x,a+j)),.067,.025,4,'包塑墨绿',8)
    B.finish('场地 · 东区运动广场篮球排球与围网',grounds)
    B=sports_b
recreation_zone()

# 3) 新饭东南 / 敏学楼东北侧沿路区域（吉林大路西北侧）：严格按最新高德卫星图仅保留 3 片并排蓝色篮球全场（彻底移出六教侧）
sw_u = Vector((0.740, 0.673)).normalized()
for cx, cy in ((248.0, 390.0), (263.5, 404.0), (279.0, 418.0)):
    add_basketball_court(Vector((cx, cy)), sw_u, outer_mat="球场绿", inner_mat="奥运蓝")

# 4) 吉林大学研究生院 (1306711839) 东侧弧形小广场（按最新高德卫星图，不再虚构红蓝大球场）
grad_u = Vector((0.866, -0.500)).normalized()
sports_b.block(Vector((568.0, 214.0)), grad_u, 38.0, 14.0, 0.08, 0.02, "水岸石")
sports_b.circular(Vector((568.0, 214.0)), 11.0, 0.02, 0.085, "水岸石", 20)

# 5) 游泳馆南侧两座亮蓝标准 50m 泳池 (170277507 / 170277512) 已由 1469350849 露天双泳池专建生成（含水体着色器网格）

# 6) Stage 4.10c — 东南运动大区（五环西南 2 网+6 篮+3 足）、高尔夫 16 打位与肾形白沙坑、南二门与快递站围院、东门假山跌水、天鹅湖水云间莲花望柱石桥与青瓦重檐亭
def _register_stage410c_materials():
    for key, rgb, rough in (
        ("深红石柱", (0.28, 0.055, 0.055), 0.36),
        ("假山黑石", (0.095, 0.105, 0.115), 0.72),
        ("假山深岩", (0.145, 0.155, 0.162), 0.78),
        ("跌水水幕", (0.68, 0.84, 0.94), 0.12),
        ("白浪沫", (0.92, 0.96, 0.98), 0.28),
        ("暖黄镶边砖", (0.76, 0.62, 0.36), 0.76),
        ("水云青瓦", (0.14, 0.44, 0.48), 0.42),
        ("水云木壁", (0.42, 0.25, 0.14), 0.72),
        ("水云白栏", (0.91, 0.91, 0.88), 0.52),
        ("乌木", (0.116, 0.053, 0.026), 0.78),
        ("高尔夫暖杏", (0.84, 0.61, 0.43), 0.72),
        ("高尔夫米檐", (0.90, 0.79, 0.56), 0.66),
        ("高尔夫白沙", (.78,.68,.49), .96),
        ("沙缘", (.45,.49,.19), .91),
        ("装卸混凝土",(.57,.548,.496),.88),("桂叶",(.255,.434,.094),.87),("茶绿",(.088,.242,.063),.87),("车棚靛蓝", (.026,.122,.42),.55),
        ("脊瓦", (.066,.23,.24),.43),
        ("快递蓝棚", (0.12, 0.38, 0.76), 0.55),
        ("快递橙条", (0.90, 0.40, 0.08), 0.48),
    ):
        if key not in M:
            field_material(key, rgb, rough)


def _clear_veg_in_oriented_box(ctr, u, v, half_u, half_v):
    """Remove stray vegetation instances inside new sports courts, courier yard, or gate thresholds."""
    removed = 0
    for ob in list(veg_col.objects):
        if ob.type != "MESH" or ob.parent is None:
            continue
        rel = Vector((ob.location.x - ctr.x, ob.location.y - ctr.y))
        if abs(rel.dot(u)) <= half_u and abs(rel.dot(v)) <= half_v:
            bpy.data.objects.remove(ob, do_unlink=True)
            removed += 1
    return removed


def _se_cage(batch, c, u, v, hx, hy, height=3.7, add_lights=True, gate_on_v=True):
    """Lightweight high-clarity dark-green wire fence + twin-head high-mast floodlights."""
    def span(p, q):
        d = (q - p).normalized()
        L = (q - p).length
        if L < 0.2:
            return
        for h in (0.24, height * 0.52, height):
            batch.block((p + q) * 0.5, d, L, 0.065, 0.065, h, "包塑墨绿")
        n_posts = max(2, int(round(L / 4.2)))
        for k in range(n_posts + 1):
            batch.circular(p.lerp(q, k / n_posts), 0.052, 0.08, height, "包塑墨绿", 6)
        # Translucent dark-green mesh backing + crisp vertical ribs (1.6m spacing keeps GLB lean)
        batch.quad((*p, 0.28), (*q, 0.28), (*q, height), (*p, height), "网纱")
        n_ribs = max(1, int(L / 1.6))
        for k in range(1, n_ribs):
            a = p + d * (L * k / n_ribs)
            b = a + d * 0.022
            batch.quad((*a, 0.28), (*b, 0.28), (*b, height), (*a, height), "包塑墨绿")

    for side in (-1, 1):
        span(c + v * (side * hy) - u * hx, c + v * (side * hy) + u * hx)
        if gate_on_v:
            for sign in (-1, 1):
                span(c + u * (side * hx) + v * (sign * 1.1), c + u * (side * hx) + v * (sign * hy))
        else:
            span(c + u * (side * hx) - v * hy, c + u * (side * hx) + v * hy)
        if add_lights:
            for sign in (-1, 1):
                pole = c + u * (side * (hx - 0.18)) + v * (sign * (hy - 1.8))
                batch.circular(pole, 0.11, 0.10, 8.8, "冷灰金属", 8)
                batch.block(pole, u, 1.35, 0.18, 0.12, 8.75, "冷灰金属")
                for dx in (-0.42, 0.42):
                    batch.block(pole + u * dx, u, 0.52, 0.36, 0.16, 8.88, "黑灰立柱")
                    batch.block(pole + u * dx, u, 0.46, 0.32, 0.05, 8.82, "标线白")


def _se_basketball_court(batch, ctr, u, v):
    """Brick-red border + grass-green inner + red 3pt/paint/center circle + FIBA lines + glass backboards."""
    from math import asin
    def p(x, y):
        return ctr + u * x + v * y
    hx, hy = 9.7, 15.4
    batch.block(ctr, u, 2 * hx, 2 * hy, 0.075, 0.04, "场道红")
    batch.block(ctr, u, 15.0, 28.0, 0.042, 0.085, "球场绿")
    # Red center circle + red paint/key rectangles + red 3-point semi-disk accents (matching aerial 09)
    batch.circular(ctr, 1.78, 0.128, 0.008, "场道红", 20)
    for s_end in (-1, 1):
        batch.block(p(0, s_end * 11.1), u, 4.9, 5.8, 0.009, 0.128, "场道红")
        batch.circular(p(0, s_end * 8.22), 1.78, 0.128, 0.008, "场道红", 16)
    def line(a, b):
        batch.strip(a, b, 0.055, 0.145, "标线白")
    def arc(c0, r, start=0, end=2 * pi, steps=22):
        pts = [c0 + u * (r * cos(start + (end - start) * j / steps)) + v * (r * sin(start + (end - start) * j / steps)) for j in range(steps + 1)]
        for a, b in zip(pts, pts[1:]):
            line(a, b)
    line(p(-7.55, 0), p(7.55, 0))
    arc(ctr, 1.78, steps=22)
    t_ang = asin(6.575 / 6.725)
    for s_end in (-1, 1):
        line(p(s_end * 7.52, -14.0), p(s_end * 7.52, 14.0))
        line(p(-7.55, s_end * 14.02), p(7.55, s_end * 14.02))
        arc(p(0, s_end * 12.42), 6.725, -s_end * pi / 2 - t_ang, -s_end * pi / 2 + t_ang, steps=20)
        for d in (-1, 1):
            line(p(d * 6.575, 14.0 * s_end), p(d * 6.575, s_end * (12.42 - 6.725 * cos(t_ang))))
            line(p(d * 2.45, 14.0 * s_end), p(d * 2.45, s_end * 8.22))
        line(p(-2.45, s_end * 8.22), p(2.45, s_end * 8.22))
        arc(p(0, s_end * 8.22), 1.78, steps=16)
        # Basketball hoop stanchion + tempered glass backboard + orange rim
        base = p(0, s_end * (hy - 0.65))
        batch.block(base, u, 1.25, 0.95, 0.72, 0.12, "软垫")
        batch.block(base, u, 0.40, 0.40, 1.45, 0.84, "软垫")
        batch.slanted_column((*base, 2.02), (*p(0, s_end * 12.94), 3.58), u, 0.20, 0.22, "冷灰金属")
        batch.block(p(0, s_end * 12.83), u, 1.80, 0.05, 1.05, 3.04, "篮板钢化玻璃")
        for half, lo, hi in ((0.89, 3.04, 4.09), (0.28, 3.18, 3.60)):
            for d in (-1, 1):
                batch.block(p(d * half, s_end * 12.79), u, 0.045, 0.04, hi - lo, lo, "标线白")
            for z0 in (lo, hi):
                batch.block(p(0, s_end * 12.79), u, half * 2, 0.045, 0.04, z0, "标线白")
        rim = p(0, s_end * 12.42)
        batch.block(p(0, s_end * 12.72), v, 0.20, 0.14, 0.045, 3.15, "橙筐")
        batch.torus_ring(Vector((rim.x, rim.y, 3.16)), Vector((0, 0, 1)), 0.23, 0.018, "橙筐", seg_u=14, seg_v=5)


def _se_blue_tennis_court(batch, ctr, u, v):
    """Bright-blue inner court + green surround + white lines + net + blue posts (photo 08 & aerial 09)."""
    batch.block(ctr, u, 33.6, 18.2, 0.08, 0.045, "球场绿")
    batch.block(ctr, u, 23.77, 10.97, 0.048, 0.088, "奥运蓝")
    for s_end in (-1, 1):
        for y0 in (4.115, 5.485):
            batch.strip(ctr + v * (s_end * y0) - u * 11.885, ctr + v * (s_end * y0) + u * 11.885, 0.055, 0.146, "标线白")
        for x0, y0 in ((6.4, 4.115), (11.885, 5.485)):
            batch.strip(ctr + u * (s_end * x0) - v * y0, ctr + u * (s_end * x0) + v * y0, 0.055, 0.146, "标线白")
        batch.circular(ctr + v * (s_end * 6.4), 0.055, 0.14, 1.95, "奥运蓝", 8)
    batch.strip(ctr - u * 6.4, ctr + u * 6.4, 0.055, 0.146, "标线白")
    batch.block(ctr, v, 12.8, 0.03, 1.05, 0.85, "网纱")
    batch.block(ctr, v, 12.8, 0.045, 0.055, 1.90, "标线白")
    _se_cage(batch, ctr, u, v, 16.75, 9.05, height=3.8, add_lights=True)


def _se_soccer_pitch(batch, ctr, u, v, pitch_w, pitch_l, n_stripes=10, is_large=True):
    """Two-tone striped artificial turf soccer pitch + FIFA lines + goals + fence + floodlights."""
    def p(x, y):
        return ctr + u * x + v * y
    batch.block(ctr, u, pitch_w + 3.0, pitch_l + 3.0, 0.055, 0.03, "球场绿")
    stripe_l = pitch_l / n_stripes
    for k in range(n_stripes):
        cy = -pitch_l * 0.5 + (k + 0.5) * stripe_l
        batch.block(p(0, cy), u, pitch_w, stripe_l + 0.04, 0.048, 0.075, "场草深" if k % 2 else "场草亮")
    hw, hl = pitch_w * 0.5 - 1.2, pitch_l * 0.5 - 1.5
    lw = 0.11 if is_large else 0.07
    def line(a, b, mat="标线白"):
        batch.strip(a, b, lw, 0.138, mat)
    def arc(c0, r, steps=24, mat="标线白"):
        pts = [c0 + u * (r * cos(2 * pi * j / steps)) + v * (r * sin(2 * pi * j / steps)) for j in range(steps + 1)]
        for a, b in zip(pts, pts[1:]):
            line(a, b, mat)
    line(p(-hw, 0), p(hw, 0))
    arc(ctr, 8.2 if is_large else 3.2)
    for s_end in (-1, 1):
        line(p(s_end * hw, -hl), p(s_end * hw, hl))
        line(p(-hw, s_end * hl), p(hw, s_end * hl))
        box_w = 18.0 if is_large else 6.0
        box_d = 14.5 if is_large else 4.2
        line(p(-box_w, s_end * (hl - box_d)), p(box_w, s_end * (hl - box_d)))
        for d in (-1, 1):
            line(p(d * box_w, s_end * hl), p(d * box_w, s_end * (hl - box_d)))
        # White tubular goal + net backing
        gw, gh, gd = (3.66, 2.44, 1.8) if is_large else (1.8, 1.95, 1.2)
        for d in (-1, 1):
            batch.circular(p(d * gw, s_end * hl), 0.055, 0.12, gh, "标线白", 8)
            batch.slanted_column((*p(d * gw, s_end * (hl + gd)), 0.12), (*p(d * gw, s_end * hl), gh + 0.12), u, 0.045, 0.045, "标线白")
        batch.block(p(0, s_end * hl), u, gw * 2 + 0.1, 0.09, 0.09, gh + 0.08, "标线白")
        batch.quad((*p(-gw, s_end * (hl + gd)), 0.14), (*p(gw, s_end * (hl + gd)), 0.14), (*p(gw, s_end * hl), gh + 0.1), (*p(-gw, s_end * hl), gh + 0.1), "网纱")
    if is_large:
        # Cross-pitch yellow 7-a-side markings (matching aerial 09)
        for s_end in (-1, 1):
            cy = s_end * hl * 0.5
            line(p(-hw + 1.0, cy - hl * 0.42), p(hw - 1.0, cy - hl * 0.42), "横场黄")
            line(p(-hw + 1.0, cy + hl * 0.42), p(hw - 1.0, cy + hl * 0.42), "横场黄")
            line(p(0, cy - hl * 0.42), p(0, cy + hl * 0.42), "横场黄")
        _se_cage(batch, ctr, u, v, pitch_w * 0.5 + 1.2, pitch_l * 0.5 + 1.2, height=3.8, add_lights=False)
        for side in (-1, 1):
            for vy in (-pitch_l * 0.36, 0.0, pitch_l * 0.36):
                pole = ctr + u * (side * (pitch_w * 0.5 + 1.35)) + v * vy
                batch.circular(pole, 0.15, 0.08, 13.5, "冷灰金属", 8)
                batch.block(pole, v, 2.2, 0.22, 0.14, 13.45, "冷灰金属")
                for dy in (-0.7, 0.0, 0.7):
                    batch.block(pole + v * dy, v, 0.52, 0.38, 0.22, 13.62, "黑灰立柱")
                    batch.block(pole + v * dy - u * (side * 0.15), v, 0.46, 0.12, 0.18, 13.62, "标线白")
    else:
        _se_cage(batch, ctr, u, v, pitch_w * 0.5 + 0.9, pitch_l * 0.5 + 0.9, height=3.6, add_lights=True)


def build_stage4_10c_all():
    _register_stage410c_materials()
    wire_pbr(M["高尔夫白沙"],"fine_sand.jpg",rough_val=.96)
    se_u = Vector((0.8678, -0.4970)).normalized()
    se_v = Vector((0.4970, 0.8678)).normalized()
    O_w = Vector((-366.8, -1115.4))
    O_e = Vector((-288.8, -1134.1))
    def pw(u0, v0):
        return O_w + se_u * u0 + se_v * v0
    def pe(u0, v0):
        return O_e + se_u * u0 + se_v * v0

    # Clear stray trees inside new SE sports parcels, golf fairway, courier compound, South Gate 2, and East Gate rockery
    cleared_veg = 0
    cleared_veg += _clear_veg_in_oriented_box(pw(38.6, 65.0), se_u, se_v, 40.0, 66.0)
    cleared_veg += _clear_veg_in_oriented_box(pe(36.0, 52.0), se_u, se_v, 36.5, 53.0)
    gu = Vector((0.858, -0.514)).normalized()
    gv = Vector((0.514, 0.858)).normalized()
    gm = Vector((-68.8, -1078.0))
    def pg(u0, v0):
        return gm + gu * u0 + gv * v0
    cleared_veg += _clear_veg_in_oriented_box(pg(0.0, -4.0), gu, gv, 64.0, 124.0)
    s2_in = Vector((0.493, 0.870)).normalized()
    s2_r = Vector((0.870, -0.493)).normalized()
    s2_o = Vector((-489.0, -1279.0))
    def ps2(r0, i0):
        return s2_o + s2_r * r0 + s2_in * i0
    cleared_veg += _clear_veg_in_oriented_box(Vector((-405.0, -1282.0)), s2_r, s2_in, 38.0, 22.0)
    cleared_veg += _clear_veg_in_oriented_box(ps2(0.0, -1.0), s2_r, s2_in, 18.0, 10.0)
    cleared_veg += _clear_veg_in_oriented_box(Vector((67.5, -472.5)), Vector((1, 0)), Vector((0, 1)), 12.5, 10.5)
    print("[Stage4.10c] Cleared stray vegetation inside new sites:", cleared_veg)

    # 1) Five-Rings SW Sports Complex (2 blue tennis + 2 small cage soccer + 6 2x3 basketball + 1 large soccer)
    se_b = Batch()
    se_b.orig = Vector((-280.0, -1090.0, 0.0))
    # Continuous concrete base apron beneath the 6 basketball courts (zero gap)
    se_b.block(pw(38.6, 38.0), se_u, 69.0, 68.0, 0.032, 0.015, "水岸石")
    for u0 in (20.0, 57.2):
        _se_blue_tennis_court(se_b, pw(u0, 113.5), se_u, se_v)
        _se_soccer_pitch(se_b, pw(u0, 87.5), se_u, se_v, 31.6, 19.6, n_stripes=6, is_large=False)
    for r_v in (20.5, 55.5):
        for c_u in (16.0, 38.6, 61.2):
            _se_basketball_court(se_b, pw(c_u, r_v), se_u, se_v)
    # Perimeter cage enclosing the 2x3 basketball complex + 4 aisle high-mast lights (matching aerial 09)
    _se_cage(se_b, pw(38.6, 38.0), se_u, se_v, 33.8, 33.6, height=3.8, add_lights=True)
    for c_u in (27.3, 49.9):
        pole = pw(c_u, 38.0)
        se_b.circular(pole, 0.11, 0.08, 9.2, "冷灰金属", 8)
        se_b.block(pole, se_u, 1.4, 0.2, 0.14, 9.15, "冷灰金属")
        for dx in (-0.45, 0.45):
            se_b.block(pole + se_u * dx, se_u, 0.52, 0.36, 0.16, 9.28, "黑灰立柱")
            se_b.block(pole + se_u * dx, se_u, 0.46, 0.32, 0.05, 9.22, "标线白")
    _se_soccer_pitch(se_b, pe(36.0, 52.0), se_u, se_v, 61.0, 93.0, n_stripes=12, is_large=True)
    se_b.finish("场地 · 五环西南运动大区网球篮球与足球场群", col_04)

    # 2) Golf Driving Range: 1:1 OSM fairway + 16 hitting bays (17 green dividers + green-sleeved columns + eaves lights) + 2 kidney white sand bunkers
    golf_b = Batch()
    golf_b.orig = Vector((-85.0, -1100.0, 0.0))
    for g_i in range(12):
        gy = -108.0 + (g_i + 0.5) * 19.0
        golf_b.block(pg(0.0, gy), gu, 122.0, 19.05, 0.06, 0.03, "花坛草" if g_i % 2 == 0 else "华南草坪")
    # 2 sunken kidney-shaped white sand bunkers with grassy berm lips (matching 05 panorama & 07 satellite)
    for b_u, b_v, rx, ry, rot_a in ((16.0, -68.0, 9.2, 4.6, 0.22), (-18.0, -18.0, 8.2, 4.1, -0.35)):
        bc = pg(b_u, b_v)
        ca, sa = cos(rot_a), sin(rot_a)
        bu = gu * ca + gv * sa
        bv = -gu * sa + gv * ca
        # Eased depression: the rim crests 39 cm above the sand floor.
        N=48
        ring=[]
        for f,z,material in ((.24,.112,'高尔夫白沙'),(.54,.132,'高尔夫白沙'),(.81,.21,'高尔夫白沙'),(.97,.365,'高尔夫白沙'),(1.04,.46,'沙缘'),(1.12,.51,'花坛草'),(1.27,.36,'华南草坪'),(1.55,.086,'华南草坪')):
            prev=ring
            ring=[]
            for k in range(N):
                t=2*pi*k/N
                r=f*(1+.065*sin(3*t)+.058*cos(5*t))
                xy=bc+bu*(rx*r*cos(t))+bv*(ry*r*(sin(t)+.41*cos(2*t)-.09))
                ring.append((*xy,z+.024*sin(4*t)*sin(f*pi/1.55)))
            if prev:
                golf_b.append(prev+ring,[(k,N+k,N+(k+1)%N,(k+1)%N) for k in range(N)],material)
            else:golf_b.append([(*bc,.108)]+ring,[(0,k+1,(k+1)%N+1) for k in range(N)],material)
    # 3 yellow fairway distance marker boards (50 / 100 / 150 yards, matching 05 panorama)
    for dy, dx in ((-62.0, -12.0), (-14.0, 8.0), (34.0, -4.0)):
        mp = pg(dx, dy)
        golf_b.block(mp, gu, 2.2, 0.16, 1.15, 0.25, "奥运黄")
        for sx in (-0.75, 0.75):
            golf_b.circular(mp + gu * sx, 0.045, 0.08, 0.9, "石灰白", 6)
    # 16-Bay Driving Range Pavilion along SW baseline (matching 06 panorama)
    tee_c = pg(0.0, -114.0)
    golf_b.block(tee_c - gv * 2.2, gu, 68.0, 12.6, 0.16, 0.03, "水岸石")
    # Main rear building: warm apricot stucco + white lower wainscot + dark-green framed windows + stainless doors + roller shutter
    rear_c = tee_c - gv * 5.6
    golf_b.block(rear_c, gu, 66.0, 6.2, 1.15, 0.19, "水云白栏")
    golf_b.block(rear_c, gu, 66.0, 6.2, 2.85, 1.34, "高尔夫暖杏")
    front_wall = rear_c + gv * 3.12
    for wx in (-24.0, -12.0, 0.0, 18.0):
        golf_b.block(front_wall + gu * wx, gu, 5.2, 0.12, 2.15, 1.32, "玻璃")
        for mx in (-2.6, 0.0, 2.6):
            golf_b.block(front_wall + gu * (wx + mx) + gv * 0.05, gu, 0.10, 0.12, 2.20, 1.30, "包塑墨绿")
        for mz in (1.30, 2.38, 3.45):
            golf_b.block(front_wall + gu * wx + gv * 0.05, gu, 5.3, 0.12, 0.09, mz, "包塑墨绿")
    for dx in (-18.5, -5.5, 24.5, 27.5):
        golf_b.block(front_wall + gu * dx + gv * 0.04, gu, 1.45, 0.10, 2.25, 0.20, "冷灰金属")
    golf_b.block(front_wall + gu * 9.5 + gv * 0.04, gu, 3.6, 0.12, 2.95, 0.20, "黑灰立柱")
    # Cantilevered warm-cream overhanging roof eaves + fascia floodlights
    eave_c = tee_c - gv * 3.0
    golf_b.block(eave_c, gu, 69.2, 11.8, 0.42, 4.18, "高尔夫米檐")
    golf_b.block(eave_c + gv * 5.88, gu, 69.4, 0.16, 0.48, 4.15, "高尔夫暖杏")
    for lx in (-28.0, -14.0, 0.0, 14.0, 28.0):
        lp = eave_c + gu * lx + gv * 6.02
        golf_b.block(lp, gu, 0.56, 0.34, 0.22, 4.56, "黑灰立柱")
        golf_b.block(lp + gv * 0.16, gu, 0.48, 0.06, 0.18, 4.56, "标线白")
    # 9 Green-Sleeved Warm-Apricot Square Columns along canopy front (绿袖方柱, photo 06)
    col_line = tee_c + gv * 1.4
    for k in range(9):
        cx = -31.2 + k * 7.8
        cp = col_line + gu * cx
        golf_b.block(cp, gu, 0.42, 0.42, 1.00, 0.19, "水云白栏")
        golf_b.block(cp, gu, 0.44, 0.44, 1.25, 1.19, "包塑墨绿")
        golf_b.block(cp, gu, 0.42, 0.42, 1.78, 2.44, "高尔夫暖杏")
    # 16 Standard Hitting Bays separated by 17 low deep-green trapezoidal dividers + hitting mats
    bay_w = 3.9
    for di in range(17):
        dx = -31.2 + di * bay_w
        dp = tee_c + gu * dx + gv * 1.45
        # Low green angled divider panel + vertical frame post
        golf_b.block(dp, gv, 1.45, 0.08, 0.72, 0.22, "包塑墨绿")
        golf_b.block(dp + gv * 0.48, gv, 0.48, 0.09, 0.28, 0.94, "包塑墨绿")
        golf_b.block(dp + gv * 0.72, gu, 0.12, 0.10, 1.04, 0.19, "冷灰金属")
    for bi in range(16):
        bx = -31.2 + (bi + 0.5) * bay_w
        bp = tee_c + gu * bx + gv * 1.45
        golf_b.block(bp, gu, 1.55, 1.55, 0.035, 0.19, "球场绿")
        golf_b.block(bp - gv * 0.95, gu, 0.55, 0.32, 0.08, 0.19, "黑灰立柱")
    golf_b.finish("场地 · 高尔夫练习场16打位与肾形白沙坑", col_04)

    # 3) South Gate 2 + Courier Station Compound (matching satellite 07 & street view 08)
    s2_b = Batch()
    s2_b.orig = Vector((-450.0, -1280.0, 0.0))
    # Wide white zebra crosswalk across South Gate 2 entrance lanes (strictly above z=0.15 asphalt)
    for k in range(14):
        s2_b.block(ps2(-8.1 + k * 1.25, -8.2), s2_r, 0.55, 3.8, 0.015, 0.165, "标线白")
    # Red-and-white lift barrier gates + grey housings on median tip & outer shoulders
    for side in (-1, 1):
        h_in = ps2(side * 1.2, 0.6)
        h_out = ps2(side * 10.1, 0.6)
        for hp in (h_in, h_out):
            s2_b.block(hp, s2_r, 0.52, 0.44, 1.12, 0.16, "冷灰金属")
            s2_b.block(hp, s2_r, 0.56, 0.48, 0.12, 1.28, "黑灰立柱")
        # Striped barrier arm hovering across the carriageway at z=1.08m
        for seg_k in range(10):
            ap = ps2(side * (1.8 + seg_k * 0.72), 0.6)
            s2_b.block(ap, s2_r, 0.70, 0.08, 0.10, 1.08, "标线白" if seg_k % 2 else "碑红")
    # 4 Symmetric deep-red stone gate piers + spherical ball finials (photo 08)
    for r_pos in (-15.2, -10.8, 10.8, 15.2):
        pp = ps2(r_pos, -2.0)
        s2_b.block(pp, s2_r, 1.05, 1.05, 0.35, 0.16, "水岸石")
        s2_b.block(pp, s2_r, 0.92, 0.92, 2.55, 0.51, "深红石柱")
        s2_b.block(pp, s2_r, 1.06, 1.06, 0.16, 3.06, "水岸石")
        # Sculpted spherical ball finial on top of pier
        for j in range(7):
            frac = (j + 0.5) / 7.0
            rad = 0.34 * max(0.18, (1.0 - (2 * frac - 1.0) ** 2) ** 0.5)
            s2_b.circular(pp, rad, 3.22 + j * 0.092, 0.095, "深红石柱", 12)
    # Wrought iron grille fence & grey stone perimeter wall flanking South Gate 2 along Anji East Road
    for r0, r1 in ((-36.0, -15.6), (15.6, 86.0)):
        seg_n = max(4, int((r1 - r0) / 3.5))
        for k in range(seg_n):
            ra = r0 + (r1 - r0) * k / seg_n
            rb = r0 + (r1 - r0) * (k + 1) / seg_n
            rm = (ra + rb) * 0.5
            wl = rb - ra
            s2_b.block(ps2(rm, -2.0), s2_r, wl + 0.04, 0.34, 1.15, 0.12, "浅灰")
            s2_b.block(ps2(rm, -2.0), s2_r, wl + 0.06, 0.42, 0.12, 1.27, "水岸石")
            s2_b.block(ps2(rm, -2.0), s2_r, wl, 0.07, 0.07, 2.35, "铁艺深灰")
            s2_b.block(ps2(ra, -2.0), s2_r, 0.42, 0.42, 2.48, 0.12, "浅灰")
            for pk in range(1, 5):
                s2_b.block(ps2(ra + wl * pk / 5.0, -2.0), s2_r, 0.04, 0.04, 1.06, 1.34, "铁艺深灰")
    # Central palm & trimmed-hedge median strip entering campus along Jilin Great Road (photo 08)
    s2_b.block(ps2(0.0, 29.5), s2_r, 3.0, 56.0, 0.32, 0.03, "花坛草")
    for side in (-1, 1):
        s2_b.block(ps2(side * 1.56, 29.5), s2_r, 0.16, 56.2, 0.28, 0.03, "水岸石")
    for k in range(11):
        mp = ps2(0.0, 4.0 + k * 5.0)
        clipped_shrub(s2_b, mp, 0.58, 0.85, 0.62, "嫩叶球")
    for k in range(7):
        pp = ps2(0.0, 6.5 + k * 8.0)
        spawn_instance(f"南二门中分带_大王椰_{k:02d}", proto_palm, grp_palm, (pp.x, pp.y, 0.34), (0.92, 0.92, 1.05), k * 1.9, veg_col)

    # Courier Station Compound east of South Gate 2 (satellite 07)
    cs_c = Vector((-405.0, -1282.0))
    def pcs(u0, v0):
        return cs_c + s2_r * u0 + s2_in * v0
    for j in range(-5,6):
        s2_b.strip(pcs(6*j,-20),pcs(6*j,20),.032,.199,'缘侧')
    for j in range(-3,4):
        s2_b.strip(pcs(-36,6*j),pcs(36,6*j),.032,.199,'缘侧')
    # Compound perimeter grey low wall + iron fence (leaving entrance break on NW side)
    for pa, pb in (
        (pcs(-36.5, -20.5), pcs(36.5, -20.5)),
        (pcs(36.5, -20.5), pcs(36.5, 20.5)),
        (pcs(36.5, 20.5), pcs(-36.5, 20.5)),
        (pcs(-36.5, 20.5), pcs(-36.5, 4.5)),
        (pcs(-36.5, -4.5), pcs(-36.5, -20.5)),
    ):
        du = (pb - pa).normalized()
        L = (pb - pa).length
        s2_b.block((pa + pb) * 0.5, du, L, 0.28, 1.35, 0.18, "浅灰")
        s2_b.block((pa + pb) * 0.5, du, L, 0.08, 0.08, 2.25, "铁艺深灰")
        for pk in range(max(2, int(L / 4.5)) + 1):
            s2_b.block(pa.lerp(pb, pk / max(2, int(L / 4.5))), du, 0.34, 0.34, 2.35, 0.18, "浅灰")
    # West dispatch lanes, east bus shelters. Keep the NW gate lane unobstructed.
    signs=SignBatch()
    for i,(x,y,side) in enumerate([(-20,16,-1),(-20,6.8,-1),(-20,-6.8,1),(-20,-16,1)]):
        q=pcs(x,y)
        front=s2_in*side
        right=s2_r*(-side)
        p=q+front*2.54
        color=['铁艺深灰','快递蓝棚','快递橙条','文化红'][i]
        s2_b.block(q,s2_r,24,5,3.48,.19,'水云白栏')
        for k in (-1,1):
            a=q+s2_in*k*3.0
            s2_b.quad((* (a-s2_r*12.4),3.7),(*(a+s2_r*12.4),3.7),(*(q+s2_r*12.4),4.37),(*(q-s2_r*12.4),4.37),'冷灰金属')
            s2_b.block(a,s2_r,24.8,.11,.18,3.56,'铁艺深灰')
        for j in range(-12,13):
            s2_b.block(p+right*j,right,.056,.055,3.42,.2,'冷灰金属')
        for j in (-9,-5,5,9):
            win=p+right*j+front*.07
            if abs(j)==9:
                s2_b.block(win,right,3.5,.12,2.43,.2,'浅灰')
                for n in range(16):s2_b.block(win+front*.07,right,3.5,.04,.026,.3+n*.15,'冷灰金属')
            else:
                s2_b.block(win,right,3.43,.1,1.36,.98,'通透蓝玻璃')
                s2_b.block(win+front*.2,right,3.65,.58,.09,.94,'石灰白')
                for off in (-1.72,0,1.72):s2_b.block(win+right*off+front*.08,right,.09,.08,1.42,.98,'铁艺深灰')
        s2_b.block(p+front*.12,right,4.9,.16,2.6,.19,'黑灰立柱')
        for off in (-2.4,-1.2,1.2,2.4):s2_b.block(p+right*off+front*.22,right,.08,.12,2.56,.19,'石灰白')
        s2_b.block(p+front*.78,right,23.8,1.64,.14,2.8,'快递蓝棚')
        s2_b.block(p+front*1.61,right,23.9,.16,.78,2.77,color)
        for off in (-11.6,-6,6,11.6):s2_b.block(p+front*1.5+right*off,right,.13,.13,2.65,.19,'冷灰金属')
        signs.add_sign((*(p+front*1.73),3.16),front,5.1,.74,wire_signage('快递站招牌'+str(i),'parcel_'+str(i)+'.png'))
    signs.finish('快递站 · 取件窗口招牌',grounds)
    for x in (5,23):
        for j in range(9):
            y=-9+j*3.25
            s2_b.strip(pcs(x-4,y),pcs(x+4,y),.1,.228,'标线白')
            if j%2==0:
                for dx in (-3.7,3.7):
                    s2_b.block(pcs(x+dx,y),s2_r,.16,.16,3.35,.19,'冷灰金属')
                s2_b.block(pcs(x,y),s2_r,8.4,.15,.22,3.47,'石灰白')
        s2_b.block(pcs(x,4),s2_in,27,8.5,.14,3.7,'车棚靛蓝')
        for j in range(41):s2_b.block(pcs(x,j*.66-9),s2_r,8.5,.054,.05,3.84,'快递蓝棚')
    s2_b.block(pcs(25,-15),s2_r,20,7,.09,.19,'花坛草')
    for j in range(11):
        s2_b.circular(pcs(15+2*j,-11.5),.05,.19,1.6,'包塑墨绿',6)
    for h in (.47,1,1.71):s2_b.block(pcs(25,-11.5),s2_r,20,.05,.06,h,'包塑墨绿')
    s2_b.finish("南二门与快递站 · 门柱道闸围墙及驿站棚房", grounds)

    # 4) East Gate Avenue West-Corner Rockery & Multi-Tier Waterfall (photo 04 — NO white colonnade frame!)
    rk_b = Batch()
    rk_c = Vector((67.5, -472.5))
    rk_b.orig = Vector((rk_c.x, rk_c.y, 0.0))
    rk_u = Vector((cos(-0.44), sin(-0.44))).normalized()
    rk_v = Vector((-rk_u.y, rk_u.x))
    def prk(x, y):
        return rk_c + rk_u * x + rk_v * y
    def rock_blob(p2, z0, rx, ry, rz, mat, seg=7):
        pts = []
        rings = 4
        for j in range(rings + 1):
            a = pi * 0.46 * (2 * j / rings - 1)
            for k in range(seg):
                h = k * 2 * pi / seg + 0.27 * j
                jitter = 0.86 + 0.24 * ((k * 3 + j * 5) % 4) / 3.0
                pts.append((p2.x + rx * jitter * cos(a) * cos(h), p2.y + ry * jitter * cos(a) * sin(h), z0 + rz * sin(a)))
        rk_b.append(pts, [(i * seg + k, i * seg + (k + 1) % seg, (i + 1) * seg + (k + 1) % seg, (i + 1) * seg + k) for i in range(rings) for k in range(seg)], mat)
    # Deep grey-black stacked natural stone rockery mass (tiered left, center-back, right peaks)
    rock_specs = [
        (-3.2, 0.4, 1.05, 1.9, 1.4, 1.15, "假山黑石"),
        (-1.8, 0.8, 1.65, 1.7, 1.4, 1.35, "假山深岩"),
        (0.0, 1.2, 2.05, 2.0, 1.5, 1.55, "假山黑石"),
        (1.9, 0.7, 1.55, 1.8, 1.4, 1.30, "假山深岩"),
        (3.3, 0.2, 0.95, 1.7, 1.3, 1.05, "假山黑石"),
        (-2.2, -0.6, 0.78, 1.4, 1.1, 0.82, "假山黑石"),
        (2.3, -0.7, 0.82, 1.5, 1.1, 0.88, "假山黑石"),
        (-0.8, 0.1, 1.35, 1.1, 1.0, 0.95, "假山深岩"),
        (0.9, 0.1, 1.25, 1.1, 1.0, 0.92, "假山黑石"),
        (0.0, -0.4, 0.65, 1.4, 0.9, 0.55, "假山黑石"),
    ]
    for rx0, ry0, z0, sx0, sy0, sz0, mat in rock_specs:
        rock_blob(prk(rx0, ry0), z0, sx0, sy0, sz0, mat)
    # Tall standing dark carved landscape stele stone behind rockery (photo 04)
    st_p = prk(-0.8, 1.9)
    rk_b.block(st_p, rk_u, 2.6, 0.62, 4.4, 0.45, "假山深岩")
    rock_blob(st_p,4.48,1.47,.61,.86,"假山黑石",11)
    rk_b.block(st_p - rk_v * 0.32, rk_u, 1.8, 0.04, 1.4, 2.75, "假山黑石")
    # Central multi-tier cascading waterfall + white foaming splash pool (facing SE toward East Gate Avenue)
    rk_b.circular(prk(0.0, -2.35), 2.4, 0.28, 0.18, "假山黑石", 16)
    rk_b.circular(prk(0.0, -2.35), 2.18, 0.46, 0.065, "通透蓝玻璃", 32)
    for tier_i, (ty, z_lo, z_hi, tw) in enumerate(((-0.7, 1.55, 2.55, 1.85), (-1.35, 0.92, 1.65, 2.15), (-1.95, 0.48, 1.02, 2.45))):
        rk_b.block(prk(0.0, ty), rk_u, tw, 0.26, z_hi - z_lo, z_lo, "跌水水幕")
        rk_b.block(prk(0.0, ty - 0.16), rk_u, tw * 0.92, 0.16, 0.22, z_lo, "白浪沫")
    # Draped bonsai pines over boulders + manicured shrubs & flower border (photo 04)
    for px0, py0, pz0, r0, h0 in (
        (-2.6, -0.3, 1.85, 1.55, 0.55),
        (-1.4, 0.4, 2.35, 1.35, 0.48),
        (2.1, 0.2, 2.45, 1.65, 0.62),
        (3.1, -0.5, 1.65, 1.35, 0.52),
    ):
        rock_blob(prk(px0, py0), pz0, r0, r0 * 0.82, h0, "榕树叶", seg=8)
    rng=random.Random(129)
    for i in range(49):
        a=rng.uniform(-.52,3.9)
        x=cos(a)*rng.uniform(2.8,6.3);y=sin(a)*rng.uniform(2,4)
        rock_blob(prk(x,y),rng.uniform(.36,1.36),rng.uniform(.42,1.5),rng.uniform(.46,1.28),rng.uniform(.38,1.23),'假山深岩' if i%4 else '假山黑石')
    for i in range(6):
        x,y=[(-7,1),(-4,4),(2,4.8),(5,3),(7,.7),(-6,-3)][i]
        p=prk(x,y)
        spawn_instance(f'假山林缘_榕树_{i}',proto_banyan,grp_banyan,(*p,.12),(.84,.9,1+i*.04),i,veg_col)
    leafy=make_instance_group('设施实例 · 叠石花境',grounds)
    for i in range(168):
        a=rng.uniform(-1.15,4.38)
        p=prk(rng.uniform(4.3,9.1)*cos(a),rng.uniform(3.3,5.7)*sin(a))
        w=rng.uniform(.52,1.13)
        spawn_instance(f'岩隙常绿灌木_{i}',proto_shrub,leafy,(*p,.026),(w,1.1*w,w*.87),i*.82,grounds)
        if i%4==0:rock_blob(p,.24,.6,.5,.28,'假山深岩',7)
    for j in range(3):
        w=1.82+j*.42
        for i in range(24):
            x=w*(i/23-.5)
            p=prk(x,-1.28-j*.71+rng.uniform(-.12,.12))
            rk_b.slanted_column((*p,2.68-j*.68+rng.uniform(-.09,.15)),(*(p-rk_v*.66),1.91-j*.68),rk_u,.035+rng.random()*.068,.048,'白浪沫' if i%4 else '跌水水幕')
            rock_blob(p-rk_v*.65,1.91-j*.68,.16,.14,.096,'白浪沫',5)
    rk_b.finish("东门大道 · 西转角假山跌水与花境绿岛", grounds)

    # 5) Swan Lake Shuiyunjian Lotus-Finial White-X-Railing Brick Bridge + Wood Decks + Twin Cyan-Tile Double-Eave Pavilions (photos 07 & 08)
    sw_b = Batch()
    sw_b.orig = Vector((-2.0, -43.0, 0.0))
    def add_lotus_post(p2, z_base):
        sw_b.block(p2, Vector((1, 0)), 0.17, 0.17, 1.04, z_base, "水云白栏")
        sw_b.block(p2, Vector((1, 0)), 0.23, 0.23, 0.065, z_base + 1.04, "水云白栏")
        # 3D sculpted lotus-bud finial (collar + bulbous lotus petals + pointed tip)
        sw_b.circular(p2, 0.078, z_base + 1.105, 0.045, "水云白栏", 8)
        sw_b.circular(p2, 0.115, z_base + 1.15, 0.095, "水云白栏", 8)
        sw_b.circular(p2, 0.088, z_base + 1.245, 0.075, "水云白栏", 8)
        sw_b.circular(p2, 0.042, z_base + 1.32, 0.055, "水云白栏", 6)

    def add_white_x_rail(pa, pb, z_base, add_start_post=True, add_end_post=True, lifebuoy=False):
        du = (pb - pa).normalized()
        dn = Vector((-du.y, du.x))
        L = (pb - pa).length
        n_bays = max(1, int(round(L / 2.25)))
        for k in range(n_bays):
            q0 = pa.lerp(pb, k / n_bays)
            q1 = pa.lerp(pb, (k + 1) / n_bays)
            qm = (q0 + q1) * 0.5
            bl = (q1 - q0).length
            sw_b.block(qm, du, bl + 0.02, 0.085, 0.085, z_base + 0.90, "水云白栏")
            sw_b.block(qm, du, bl + 0.02, 0.085, 0.075, z_base + 0.12, "水云白栏")
            sw_b.slanted_column((*q0, z_base + 0.15), (*q1, z_base + 0.88), du, 0.065, 0.065, "水云白栏")
            sw_b.slanted_column((*q0, z_base + 0.88), (*q1, z_base + 0.15), du, 0.065, 0.065, "水云白栏")
            if k > 0 or add_start_post:
                add_lotus_post(q0, z_base)
            if lifebuoy and k == n_bays // 2:
                sw_b.torus_ring(Vector((qm.x + dn.x * 0.14, qm.y + dn.y * 0.14, z_base + 0.55)), Vector((dn.x, dn.y, 0.0)), 0.34, 0.085, "橙筐", seg_u=14, seg_v=5)
        if add_end_post:
            add_lotus_post(pb, z_base)

    # Main 42m Swan Lake bridge at y=-43 (x=-23..+19): warm terracotta brick center + warm yellow border strips + piers
    br_a, br_b = Vector((-23.0, -43.0)), Vector((19.0, -43.0))
    br_u = Vector((1.0, 0.0))
    br_n = Vector((0.0, 1.0))
    br_mid = (br_a + br_b) * 0.5
    br_l = (br_b - br_a).length
    sw_b.block(br_mid, br_u, br_l, 4.5, 0.24, 0.28, "水岸石")
    sw_b.block(br_mid, br_u, br_l, 3.45, 0.06, 0.52, "陶红步砖")
    for side_y in (-1.95, 1.95):
        sw_b.block(br_mid + br_n * side_y, br_u, br_l, 0.46, 0.065, 0.52, "暖黄镶边砖")
    for k in range(7):
        px = br_a.x + br_l * k / 6.0
        for py in (-1.55, 1.55):
            sw_b.block(Vector((px, -43.0 + py)), br_u, 0.45, 0.45, 0.72, -0.35, "水岸石")
    add_white_x_rail(br_a + br_n * 2.12, br_b + br_n * 2.12, 0.56, lifebuoy=True)
    add_white_x_rail(br_a - br_n * 2.12, br_b - br_n * 2.12, 0.56, lifebuoy=True)

    # Twin lakeside wood boardwalk decks + cyan-green glazed-tile double-eave wooden pavilions (photos 07 & 08)
    for pav_c, dir_y in ((Vector((14.0, -34.2)), 1.0), (Vector((-17.5, -51.8)), -1.0)):
        # Wood plank waterfront deck extending out from bridge + submerged pilings
        deck_c = pav_c - Vector((0.0, dir_y * 0.8))
        sw_b.block(deck_c, br_u, 11.2, 8.8, 0.22, 0.30, "乌木")
        sw_b.block(deck_c, br_u, 11.0, 8.6, 0.06, 0.52, "木栈道")
        for sx in (-4.8, 0.0, 4.8):
            for sy in (-3.6, 3.6):
                sw_b.circular(deck_c + Vector((sx, sy)), 0.14, -0.35, 0.75, "乌木", 8)
        # White X-cross railing with lotus finials along exposed water edges of deck
        c_nw = deck_c + Vector((-5.4, dir_y * 4.2))
        c_ne = deck_c + Vector((5.4, dir_y * 4.2))
        c_sw = deck_c + Vector((-5.4, -dir_y * 4.2))
        c_se = deck_c + Vector((5.4, -dir_y * 4.2))
        add_white_x_rail(c_nw, c_ne, 0.56, lifebuoy=True)
        add_white_x_rail(c_sw, c_nw, 0.56, add_end_post=False)
        add_white_x_rail(c_se, c_ne, 0.56, add_end_post=False)
        # Set back joints between the individual plank courses.
        sw_b.block(pav_c,br_u,7.52,5.5,2.85,.57,'乌木')
        for i in range(17):
            z=.59+i*.166
            for side in (-1,1):
                sw_b.block(pav_c+br_n*side*2.78,br_u,7.6,.1,.154,z,'水云木壁' if i%4 else '木栈道')
                sw_b.block(pav_c+br_u*side*3.78,br_n,5.68,.12,.154,z,'水云木壁')
        for u,n,offset,centers in [(br_u,-br_n*dir_y,2.89,(-2.38,2.38)),(br_u,br_n*dir_y,2.89,(-2,0,2)),(br_n,br_u,3.9,(-1.18,1.18)),(br_n,-br_u,3.9,(-1.18,1.18))]:
            for x in centers:
                c=pav_c+n*offset+u*x
                sw_b.block(c,u,1.62,.09,1.62,1.1,'玻璃')
                for k in range(7):
                    sw_b.block(c+u*(k*.27-.81)+n*.06,u,.043,.09,1.68,1.07,'乌木')
                for k in range(5):
                    sw_b.block(c+n*.07,u,1.72,.10,.055,1.1+k*.405,'乌木')
        for side in (-1,1):
            door=pav_c-br_n*dir_y*2.94+br_u*.45*side
            sw_b.block(door,br_u,.88,.16,2.54,.58,'文化红')
            face=door-br_n*dir_y*.1
            sw_b.block(face,br_u,.69,.05,1.55,1.36,'乌木')
            for k in range(7):
                sw_b.block(face+br_u*(k-3)*.11-br_n*dir_y*.04,br_u,.036,.06,1.54,1.37,'文化红')
            for k in range(6):
                sw_b.block(face-br_n*dir_y*.053,br_u,.73,.04,.036,1.39+.298*k,'文化红')
            for k in range(3):
                c=face-br_n*dir_y*.084
                for d in (-1,1):
                    for h in (-1,1):
                        sw_b.slanted_column((*(c+br_u*d*.28),1.65+.49*k),(*c,1.65+.49*k+h*.23),br_u,.037,.04,'文化红')
            sw_b.circular(face-br_n*dir_y*.13-br_u*.32*side,.044,1.5,.2,'暖黄镶边砖',10)
        sw_b.block(pav_c,br_u,6.25,4.7,1.16,3.2,'乌木')
        for z,w,d,rise in [(3.33,10,7.7,1.05),(4.43,7.55,5.9,1.32)]:
            sw_b.hip_roof(pav_c,br_u,w,d,z,rise,.14,'乌木','水云青瓦')
            for u,n,L,D in [(br_u,br_n,w,d),(br_n,br_u,d,w)]:
                for side in (-1,1):
                    def eave(t):return (*(pav_c+n*side*D/2+u*t*L/2),z+.13+.39*abs(t)**6)
                    for k in range(38):
                        t=k/19-1
                        p=Vector(eave(t));q=Vector(eave(t+1/19))
                        a=Vector((*(p.xy-n*side*.93),z+.43+.15*abs(t)**6))
                        b=Vector((*(q.xy-n*side*.93),z+.43+.15*abs(t+1/19)**6))
                        sw_b.quad(p,q,b,a,'水云青瓦')
                        tubular(sw_b,p,a,.048,'脊瓦',6)
                        if k%2==0:tubular(sw_b,p-Vector((0,0,.12)),a-Vector((0,0,.16)),.074,'乌木',4)
        sw_b.block(pav_c,br_u,3.7,.24,.2,5.82,'脊瓦')
        for k in range(9):
            sw_b.circular(pav_c,.075+.18*sin(pi*k/9),5.98+.059*k,.061,'水云白栏',14)
        for x in range(-14,15):
            sw_b.block(pav_c+br_u*x*.21-br_n*dir_y*2.39,br_u,.064,.1,.48,3.98,'水云木壁')
        for k in range(26):
            sw_b.block(deck_c+br_n*(k*.32-4),br_u,10.95,.303,.018,.58,'木栈道' if k%3 else '水云木壁')
        # Short deck link to the bridge.
        for k in range(9):sw_b.block(pav_c-br_n*dir_y*(5+k*.21),br_u,2.32,.201,.13,.45,'木栈道')
    sw_b.finish("天鹅湖水云间 · 莲花望柱白X石桥与青瓦重檐亭", grounds)


sports_b.finish("场地 · 全校运动场地精建", next(c for c in campus.children if c.name.startswith("04 ·")))
build_stage4_10c_all()

# ==============================================================================
# Surveyed garden and missing pavement infill. Compute the union first,
# then cut road and building masks once instead of discarding whole 3 m tiles.
def garden_plan():
    import subprocess,shutil
    folder=ROOT/'renders_stage4_10c_fix'
    program=r'''
import json,sys,math,random
from pathlib import Path
import shapely as s
from shapely.ops import nearest_points
D=Path(sys.argv[1])
roads=s.union_all([s.Polygon(t) for t in json.load(sys.stdin)])
lots=json.loads((D/'lots.json').read_text('utf8'))
def area(ts):return s.union_all(s.polygons(ts)).buffer(0)
water=area(next(ts for n,ts in lots.items() if '1469350842' in n))
hero=s.from_wkb((D/'guoxue.wkb').read_bytes())
buildings=s.union_all([area(ts) for name,ts in lots.items() if ts and '水体' not in name])
def curve(coords):
    pts=coords
    for _ in range(3):
        pts=[pts[0]]+[(p[0]*(1-t)+q[0]*t,p[1]*(1-t)+q[1]*t) for p,q in zip(pts,pts[1:]) for t in (.25,.75)]+[pts[-1]]
    return s.LineString(pts)
def path(coords,w):return curve(coords).buffer(w*.5,quad_segs=4)
def plaza(pts):return s.Polygon(pts).buffer(-.6).buffer(.6,quad_segs=3)
def join(p,w):return path([p,nearest_points(s.Point(p),roads)[1].coords[0]],w)
def porch(x,y):return (-479.74+.8307*x-.5567*y,-238.07+.5567*x+.8307*y)
# 20125186: the built portal and steps face NW, the road is on the east.
zones=[plaza([porch(-31,-2),porch(31,-2),porch(34,28),porch(-35,28)]),
       s.box(-487,-306,-430,-267),s.box(-513,-239,-486,-206),
       s.box(-602,-562,-559,-507),s.box(-682,-521,-600,-509),
       s.box(-594,-626,-568,-554),s.box(-534,-423,-481,-368),path([(-516,-382),(-514,-361),(-532,-331)],9),
       s.box(-345,-165,-312,-134),s.box(-591,-301,-558,-268),
       plaza([(422,450),(450,400),(493,408),(488,462),(449,480)]),
       plaza([(328,426),(362,443),(385,423),(352,406)]),
       plaza([(463,296),(481,272),(523,322),(482,352),(465,345)]),
       plaza([(527,216),(566,198),(590,224),(564,254)]),
       plaza([(-315,-1276),(-302,-1292),(-259,-1263),(-274,-1238)])]
# Satellite courtyard has three open bays. Preserve the roofs of the locked asset.
for x0,x1 in [(-707,-691),(-687,-661),(-657,-624)]:
    zones.append(s.box(x0,-544.8,x1,-532.2))
paths=[
 [(-572,-286),(-545,-259),(-521,-244),(-497,-224)],
 [(-496,-220),(-452,-205),(-440,-194),(-420,-176),(-380,-165),(-342,-154)],
 [(-439,-193),(-448,-226),(-460,-215),(-493,-219)],
 [(-434,-275),(-425,-261),(-427,-237),(-439,-221),(-450,-209)],
 [(-450,-283),(-421,-292),(-406,-289)],
 [(-508,-230),(-523,-269),(-506,-301),(-475,-301)],
 [(-576,-284),(-576,-331),(-553,-364),(-528,-378),(-505,-393)],
 [(-500,-393),(-491,-424),(-514,-458),(-541,-508),(-568,-523),(-585,-545)],
 [(-529,-373),(-562,-392),(-583,-455),(-594,-498),(-600,-516)],
 [(-511,-409),(-501,-434),(-521,-460),(-540,-500)],
 [(-585,-538),(-576,-562),(-580,-623)],
 [(-590,-516),(-603,-493),(-632,-496),(-674,-514)],
 [(-454,-197),(-408,-152),(-365,-146),(-332,-143)],
 [(-349,-159),(-391,-203),(-400,-234),(-413,-258)],
 [(481,337),(471,318),(454,301)],[(468,429),(480,421)],[(568,214),(571,246),(553,273)],
 [(-305,-1270),(-281,-1276),(-267,-1266)]]
zones.extend(path(q,3.35 if i<14 else 5) for i,q in enumerate(paths))
zones.extend(join(p,w) for p,w in [((-456,-276),7),((-582,-540),10),((-505,-402),7),((-324,-151),4),((489,329),8),((469,422),10),((555,211),6),((-277,-1250),6),((-571,-285),5)])
# Branch to the existing northern parking lot stays off the pond and links both ends.
zones.append(path([(-583,-293),(-567,-323),(-532,-331),(-495,-319),(-447,-302)],6))
zones.append(path([(-637,-514),(-642,-477),(-615,-461),(-592,-469),(-566,-516)],3.1))
zones.append(path([(-582,-542),(-581,-574),(-588,-601),(-585,-635)],5.3))
# Stage 4.10c: Courier Station paved courtyard (east of South Gate 2)
def _rbox(cx,cy,ux,uy,w,d):
    vx,vy=-uy,ux
    return s.Polygon([(cx-ux*w/2-vx*d/2,cy-uy*w/2-vy*d/2),(cx+ux*w/2-vx*d/2,cy+uy*w/2-vy*d/2),(cx+ux*w/2+vx*d/2,cy+uy*w/2+vy*d/2),(cx-ux*w/2+vx*d/2,cy-uy*w/2+vy*d/2)])
zones.append(_rbox(-405.0,-1282.0,0.870,-0.493,74.0,42.0))
zones.append(path([(-442.0,-1262.0),(-470.0,-1248.0)],6.0))
roadcut=roads.buffer(.018,quad_segs=3)
skip=s.union_all([water.buffer(.08),buildings.buffer(.055),roadcut])
lot=s.Polygon([(-575+.5*x-.866*y,-285+.866*x+.5*y) for x,y in ((-13,-7.75),(13,-7.75),(13,7.75),(-13,7.75))])
# Stage 4.10c warm red-brick plazas: Music & Dance College (Yayun) square plaza (with central tree island cutout), South Gate 2 pedestrian walks, East Gate rockery red-brick ring
yayun_plaza=plaza([(-424,-1175),(-396,-1128),(-368,-1118),(-298,-1156),(-256,-1220),(-265,-1232),(-345,-1180),(-398,-1188)])
yayun_island=_rbox(-355.0,-1158.0,0.8678,-0.4970,18.2,4.8)
s2_walks=[_rbox(-489.0+0.870*r+0.493*24.0,-1279.0-0.493*r+0.870*24.0,0.870,-0.493,4.2,58.0) for r in (-12.7,12.7)]
red_plaza=s.union_all([yayun_plaza.difference(yayun_island)]+s2_walks).difference(skip)
# Cut the inlay against the same red surface so it cannot cross a vehicle lane.
def local(x,y,w,d):
    return _rbox(-355+.8678*x+.497*y,-1158-.497*x+.8678*y,.8678,-.497,w,d)
tiles=yayun_plaza.intersection(red_plaza)
grid=tiles.intersection(s.union_all([local(x,0,.16,120) for x in range(-54,120,6)]+[local(32,y,180,.16) for y in range(-54,36,6)]))
border=tiles.difference(tiles.buffer(-.16)).difference(roads.buffer(.48))
hard=s.union_all(zones).difference(skip).difference(lot).difference(red_plaza)
concrete=hard.intersection(_rbox(-405,-1282,.870,-.493,74,42))
hard=hard.difference(concrete)
regions=s.union_all([s.box(295,185,592,508),s.box(-694,-623,-395,-250),s.box(-388,-385,-246,-205),s.box(-261,-631,90,-610)])
street=roads.intersection(regions.buffer(6))
walk=street.buffer(2.27,quad_segs=6).intersection(regions).difference(skip)
cross=json.loads((D/'crossings.json').read_text('utf8'))
mouth=s.union_all([s.Point(*x['center'][:2]).buffer(x['width']/2+2.7) for x in cross]+[hard.buffer(.36),red_plaza.buffer(.36)])
curbs=street.buffer(.27,quad_segs=6).intersection(walk).difference(mouth)
walk=walk.difference(hard).difference(red_plaza).difference(curbs)
planks=[(-442,-197),(-434,-202),(-430,-217),(-425,-228),(-414,-237),(-405,-231),(-400,-217),(-402,-206),(-395,-199)]
bridge=s.LineString(planks).buffer(1.57).union(s.box(-432,-222,-422,-214))
assert bridge.distance(hero)>.6
def polys(g):
    for poly in s.get_parts(s.make_valid(g.simplify(.004))):
        if poly.area>.01:
            for t in s.get_parts(s.constrained_delaunay_triangles(poly)):
                yield list(s.orient_polygons(t).exterior.coords)[:3]
def sample(line,step):
    for k in range(int(line.length/step)):
        p=line.interpolate(k*step)
        q=line.interpolate(k*step+.05)
        yield p.x,p.y,math.atan2(q.y-p.y,q.x-p.x)
def clear(x,y,r):
    pt=s.Point(x,y)
    return pt.distance(forbidden)>r
forbidden=s.union_all([hard,walk,bridge,roads,hero,buildings,water])
s.prepare(forbidden)
stepping=[]
for coords in [[(-519,-237),(-505,-187),(-450,-174),(-420,-176)],[(-559,-360),(-550,-330),(-527,-311),(-506,-300)],[(-570,-397),(-596,-423),(-606,-461),(-595,-498)],[(-506,-388),(-528,-356),(-549,-353),(-557,-363)],[(-365,-145),(-351,-124),(-324,-144)]]:
 for x,y,a in sample(curve(coords),.94):
    if clear(x,y,.51):stepping.append((x,y,a))
stones=s.union_all([s.Point(x,y).buffer(.47) for x,y,_ in stepping])
rng=random.Random(713)
bamboo=[]
for line in paths[:4]+paths[5:10]+[paths[12]]:
 for x,y,a in sample(curve(line),2.15):
    for sign in (1,-1):
        d=sign*rng.uniform(3.8,7)
        u=x-math.sin(a)*d;v=y+math.cos(a)*d
        if clear(u,v,1.95) and s.Point(u,v).distance(stones)>1.8 and all((u-i)**2+(v-j)**2>3 for i,j in bamboo):bamboo.append((u,v))
rocks=[]
for x,y,a in sample(water.exterior,1.14):
 if min(s.Point(x,y).distance(g) for g in [hero,hard,bridge,roads])>1.45:rocks.append((x,y,a))
guards=[]
for line in [paths[1],paths[6],paths[8],paths[12]]:
 for x,y,a in sample(curve(line),2.5):
    u=x-1.88*math.sin(a);v=y+1.88*math.cos(a)
    if min(s.Point(u,v).distance(g) for g in [roads,hero,bridge,stones])>1.5 and not hard.contains(s.Point(u,v)):guards.append((u,v,a))
# Continuous rails along the long exposed outer branch edges only, with access breaks.
rails=[]
for curve0 in s.get_parts(street.buffer(2.11).boundary.intersection(regions).difference(mouth.buffer(1.3))):
 if curve0.length<8 or curve0.bounds[0]<300:continue
 for x,y,a in sample(curve0,2.1):
    if s.Point(x,y).distance(roads)>1.96:rails.append((x,y,a))
data=dict(inlay=list(polys(grid)),rim=list(polys(border)),hard=list(polys(hard)),concrete=list(polys(concrete)),red_plaza=list(polys(red_plaza)),walk=list(polys(walk)),curb=list(polys(curbs)),trim=list(polys(hard.difference(hard.buffer(-.14)))),
 stones=stepping,bamboo=bamboo,rocks=rocks,guards=guards,rails=rails,planks=planks,gap=hero.distance(bridge))
(D/'layout.json').write_text(json.dumps(data))
'''
    result=subprocess.run([shutil.which('python') or 'python','-B','-c',program,str(folder)],
                          input=json.dumps(clearance.roads.tris),text=True,capture_output=True)
    if result.returncode:raise RuntimeError(result.stderr)
    return json.loads((folder/'layout.json').read_text())

def build_gardens(plan):
    rng=random.Random(19186)
    X,Y=Vector((1,0)),Vector((0,1))
    B=Batch()
    B.orig=Vector((-440,-302,0))
    def ball(batch,q,z,rx,ry,rz,m,N=9):
        pts=[]
        rings=24 if N==48 else 5
        for j in range(rings+1):
            a=pi*(.4999 if N==48 else .497)*(2*j/rings-1)
            for k in range(N):
                h=k*2*pi/N
                pts.append((q.x+rx*cos(a)*cos(h),q.y+ry*cos(a)*sin(h),z+rz*sin(a)))
        batch.append(pts,[(i*N+k,i*N+(k+1)%N,(i+1)*N+(k+1)%N,(i+1)*N+k) for i in range(rings) for k in range(N)],m)
    for name,rgb in [('湘妃竹',(.123,.221,.046)),('竹叶',(.08,.245,.043)),('竹梢',(.256,.41,.068)),
                     ('池岸岩',(.234,.218,.192)),('乌木',(.116,.053,.026)),('花瓣胭脂',(.84,.163,.235)),
                     ('花瓣浅粉',(1,.52,.52)),('明珠_emissive_night',(1,.92,.72)),('迎宾蓝',(.036,.155,.53))]:
        field_material(name,rgb)
    pearl=next(n for n in M['明珠_emissive_night'].node_tree.nodes if n.type=='BSDF_PRINCIPLED')
    pearl.inputs['Emission Color'].default_value=(1,.78,.5,1)
    pearl.inputs['Emission Strength'].default_value=.36
    # Each shared edge has exactly the same vertex elevation.
    for key,z,m in [('hard',.188,'广场浅灰板'),('concrete',.188,'装卸混凝土'),('red_plaza',.188,'陶红步砖'),('walk',.279,'暖灰方砖'),('trim',.196,'缘侧'),('curb',.315,'缘顶')]:
        for tri in plan[key]:
            B.append([(*p,z) for p in tri],[(0,1,2)],m)
            if key in ('walk','curb'):
                for a,b in zip(tri,tri[1:]+tri[:1]):
                    edge=tuple(sorted((tuple(a),tuple(b))))
                    if edge in rims:rims.pop(edge)
                    else:rims[edge]=(a,b,z)
        for a,b,top in rims.values():
            B.quad((*a,.012),(*b,.012),(*b,top),(*a,top),'缘侧')
        rims.clear()
    # Stage 4.10c: Music & Dance College (Yayun) central granite-curbed tree island planter & parking bay lines (photo 07 & satellite 07)
    yu=Vector((0.8678,-0.4970)).normalized()
    yv=Vector((-yu.y,yu.x))
    yi=Vector((-355.0,-1158.0))
    B.block(yi,yu,18.0,4.6,.22,.04,'水岸石')
    B.block(yi,yu,17.4,4.0,.14,.26,'花坛草')
    for k,dx in enumerate((-5.6,0.0,5.6)):
        tp=yi+yu*dx
        spawn_instance(f'音乐广场绿岛_榕树_{k:02d}',proto_banyan,grp_banyan,(tp.x,tp.y,.39),(.88,.88,.94),k*2.1,veg_col)
    grid=Batch()
    grid.orig=Vector((*yi,0))
    for key,z in [('inlay',.211),('rim',.242)]:
        for t in plan[key]:
            grid.append([(*q,z) for q in t],[(0,1,2)],'水云白栏' if key=='inlay' else '缘顶')
    for k in range(20):
        pk=yi+yu*(-25+2.65*k)+yv*21
        grid.strip(pk-yv*2.55,pk+yv*2.55,.106,.226,'标线白')
        if k<19:
            grid.strip(pk+yv*2.55,pk+yv*2.55+yu*2.65,.1,.226,'标线白')
            grid.block(pk+yv*2.09+yu*1.325,yu,1.36,.19,.12,.194,'黑灰立柱')
    grid.finish('音乐广场 · 六米花岗岩分格与十九车位',grounds)
    for i in range(21):
        clipped_shrub(B,yi+yu*(i*.79-7.9)+yv*(.72 if i%2 else -.72),.62,.77,.47,'茶绿' if i%3 else '桂叶')
    for i in range(12):
        q=yi+yu*(-28+i*5.6)+yv*26
        spawn_instance(f'音乐广场林带_榕树_{i}',proto_banyan,grp_banyan,(*q,.19),(1.08,1.01,1.14+.04*(i%3)),i*1.9,veg_col)
    leaves=make_instance_group('设施实例 · 细叶榄仁枝层',grounds)
    for i in range(12):
        q=yi+yu*(22+6.6*i)-yv*8.4
        spawn_instance(f'音乐广场细叶榄仁_榕树_{i}',proto_banyan,grp_banyan,(*q,.18),(.67,.73,.89),i*1.76,veg_col)
        for j in range(3):
            for k in range(6):
                a=k*pi/3+j*.51+i*.34
                p=q+Vector((cos(a),sin(a)))*(1.52-.33*j)
                spawn_instance(f'榄仁枝叶_{i}_{j}_{k}',proto_shrub,leaves,(*p,3.6+.89*j+.14*cos(a*3)),(1.18-.14*j,.92,.49),a,grounds)
                tubular(B,(*q,3.2+j*.92),(*p,3.86+j*.89),.045,'乌木',5)
    for x,y,a in plan['stones']:
        B.block(Vector((x,y)),Vector((cos(a),sin(a))),.73,.76,.036,.014,'踏石')
    for key in ('guards',):
        rail=key=='rails'
        for x,y,a in plan[key]:
            u=Vector((cos(a),sin(a)))
            p=Vector((x,y))
            m='石灰涂白' if rail else '湘妃竹'
            width=2.105 if rail else 2.52
            z=.27 if rail else .025
            for h in (.28,.81):B.block(p,u,width,.063,.058,z+h,m)
            for k in range(10 if rail else 3):
                q=p+u*width*(k/(10 if rail else 3)-.5)
                B.circular(q,.048 if not k else .023,z if not k else z+.28,.9 if not k else .54,m,6)
    B.finish('步道 · 外围连续石板与岭南汀步',grounds)
    B=Batch()
    B.orig=Vector((-410,-211,0))
    for x,y,a in plan['rocks']:
        for j in range(3):
            q=Vector((x,y))+Vector((-sin(a),cos(a)))*rng.uniform(-.6,.6)
            ball(B,q,.24+j*.15,rng.uniform(.35,.84),rng.uniform(.31,.69),rng.uniform(.22,.46),('池岸岩','缘侧','浅灰')[j])
    for k in range(63):
        q=Vector((-455+.23*k+1.6*sin(k*.18),-183-.245*k))
        B.circular(q,.65,.011,.037,'水岸石',8)
        for side in (-1,1):
            ball(B,q+X*side*rng.uniform(.41,.77),.089,.19,.15,.1,'池岸岩' if k%2 else '浅灰',6)
    B.finish('国学院 · 池岸叠石与卵石浅溪',grounds)
    B=Batch()
    B.orig=Vector((-418,-214,0))
    pts=list(map(Vector,plan['planks']))
    for i,(p,q) in enumerate(zip(pts,pts[1:])):
        axis=(q-p).normalized()
        n=Vector((-axis.y,axis.x))
        L=(q-p).length
        B.block((p+q)*.5,axis,L+.1,2.94,.27,.18,'乌木')
        B.circular(p,1.48,.17,.283,'乌木',16)
        cnt=round(L/.23)
        for j in range(cnt):
            B.block(p.lerp(q,(j+.5)/cnt),axis,L/cnt-.013,2.92,.046,.455+i*.001,'木栈道' if j%4 else '乌木')
        for sign in (-1,1):
            if i in (1,2) and sign==1:continue
            a,b=p+n*sign*1.38,q+n*sign*1.38
            for h in (.84,1.37):B.block((a+b)/2,axis,L,.09,.082,h,'乌木')
            cnt=round(L/1.6)
            for j in range(cnt+1):
                B.circular(a.lerp(b,j/cnt),.079,.014,1.47,'乌木',8)
    c=Vector((-427,-218))
    B.block(c,X,10,8,.4,.12,'乌木')
    for j in range(40):B.block(c+X*(j*.25-4.875),X,.237,8,.051,.521,'木栈道')
    for sign in (-1,1):
        for j in range(6):B.circular(c+Y*(sign*3.88)+X*(j*1.1-.9),.07,.04,1.51,'乌木',8)
        B.block(c+Y*(sign*3.88)+X*1.85,X,5.5,.09,.11,1.42,'乌木')
    # Stage 4.10c (4.10b loose end): west-end transition landing & 3 granite/wood steps connecting boardwalk flush to stone garden path
    w_dir=(pts[0]-pts[1]).normalized()
    w_n=Vector((-w_dir.y,w_dir.x))
    for st_i,st_z in enumerate((0.40,0.31,0.22)):
        sp=pts[0]+w_dir*(0.45+st_i*0.52)
        B.block(sp,w_dir,0.54,3.05,st_z-0.16,0.16,'踏石' if st_i==2 else '木栈道')
    B.block(pts[0]+w_dir*2.05,w_dir,0.85,3.15,0.032,0.188,'踏石')
    B.finish('国学院 · 折线亲水栈桥与观景平台',grounds)
    B=Batch()
    B.orig=Vector((-416,-215,0))
    c=Vector((-415,-216))
    for r,z,h,m in [(4.48,.03,.36,'水岸石'),(4.2,.39,.14,'米白'),(3.96,.53,.16,'乌木'),(1.88,.69,.88,'花瓣胭脂')]:
        B.circular(c,r,z,h,m,48)
    for layer,(count,r,h) in enumerate(((16,3.9,1.23),(13,3.07,1.89),(10,2.22,2.43))):
        for j in range(count):
            a=2*pi*j/count+.37*layer
            u=Vector((cos(a),sin(a)))
            n=Vector((-u.y,u.x))
            vs=[]
            for k in range(10):
                f=k/9
                for l in range(-3,4):
                    w=l/3
                    q=c+u*(.33+f*(r-.33))+n*w*(.026+sin(pi*f)**.84*.88)
                    vs.append((*q,.73+h*(.24*f+.76*f**2)+.24*w*w*sin(pi*f)))
            faces=[(i,i+7,i+8,i+1) for i in range(63) if i%7!=6]
            B.append(vs,faces,'花瓣浅粉' if layer==1 else '花瓣胭脂')
    B.finish('莲花明珠 · 水景雕塑',grounds)
    # A dedicated luminous shell keeps the night accent independent of petal slots.
    orb=Batch()
    ball(orb,c,3.55,1.55,1.55,1.55,'明珠_emissive_night',48)
    sphere=orb.finish('莲花明珠 · 月白珠芯',grounds)
    for face in sphere.data.polygons:face.use_smooth=True
    # Segmented culms carry narrow, pointed leaf sprays at staggered nodes.
    B=Batch()
    B.orig=Vector((0,0,0))
    for j in range(6):
        a=j*2.4
        u=Vector((cos(a),sin(a)))
        height=rng.uniform(4.1,6.85)
        q=u*rng.uniform(.12,.56)
        B.slanted_column((*q,0),(*(q+u*.48),height),u,.082,.082,'湘妃竹')
        for k in range(1,12):
            z=height*k/12
            p=q+u*(.48*k/12)
            B.circular(p,.064,z,.04,'竹梢',6)
            if k<5:continue
            v=Vector((cos(a+k*2.4),sin(a+k*2.4)))
            tip=p+v*.74
            B.slanted_column((*p,z),(*tip,z+.42),v,.028,.029,'湘妃竹')
            for f in range(8):
                b=a+k*2.4+(-1)**f*.82
                d=Vector((cos(b),sin(b)))
                side=Vector((-d.y,d.x))
                root=p.lerp(tip,f/8)
                m=root+d*.22
                level=z+.42*f/8
                B.append([(*root,level),(*(m+side*.054),level+.093),(*(root+d*.48),level-.046),(*(m-side*.054),level+.093)],[(0,1,2,3),(3,2,1,0)],'竹叶' if f%3 else '竹梢')
    B.circular(Vector((0,0)),.93,-.015,.106,'树池泥土',12)
    B.circular(Vector((0,0)),1.04,-.02,.078,'池岸岩',12)
    group=make_instance_group('植被实例 · 国学院竹林')
    proto=B.finish('竹丛源',veg_col)
    mesh=proto.data
    bpy.data.objects.remove(proto,do_unlink=True)
    for j,(x,y) in enumerate(rng.sample(plan['bamboo'],min(135,len(plan['bamboo'])))):
        sc=rng.uniform(.78,.95)
        spawn_instance('国学院翠竹_%03d'%j,mesh,group,(x,y,.02),(sc,sc,rng.uniform(.86,1.18)),j*2.4,veg_col)
    B=Batch()
    B.orig=Vector((-515,-288,0))
    u=Vector((.8307,.5567)).normalized()
    n=Vector((-u.y,u.x))
    origin=Vector((-479.74,-238.07))
    def at(x,y):return origin+u*x+n*y
    for off,width in ((8,.16),(9.1,1.55),(10.2,.16)):
        B.block(at(0,off),u,54,width,.018,.193,'红砖')
    # The seven existing portal treads are part of the locked Hero.
    # Fit a thin stone nosing and carpet to their exposed upper faces.
    for j in range(6):
        h=.72-.094*j
        q=at(0,-.69+.48*j)
        B.block(q,u,16,.477,.028,h+.002,'踏石')
        B.block(q+n*.245,u,16,.023,.089,h-.07,'踢石')
        B.block(q,u,3.84,.484,.024,h+.032,'迎宾蓝')
        B.block(q+n*.255,u,3.84,.024,.116,h-.075,'迎宾蓝')
    B.block(at(0,4.56),u,3.84,5.2,.023,.193,'迎宾蓝')
    for side in (-1,1):
        c=at(side*11.96,4.4)
        B.block(c,u,6.48,4.25,.49,.18,'水岸石')
        B.block(c,u,6.56,4.3,.09,.67,'浅灰')
        B.block(c,u,6.04,3.81,.08,.76,'树池泥土')
        for j in range(3):
            q=c+u*((j-1)*1.08)
            z=2.05+j*.51
            B.slanted_column((*c,.78),(*q,z),u,.21,.18,'乌木')
            ball(B,q,z,1.47,1.25,.59,'花坛草',14)
        for j in range(15):
            ball(B,c+n*1.46+u*(j-7)*.36,1.03,.23,.19,.18,'花瓣胭脂' if j%3 else '花瓣浅粉')
    def parking(x,y,count):
        c=Vector((x,y))
        for j in range(count+1):
            q=c+X*j*2.65
            B.strip(q-Y*2.55,q+Y*2.55,.10,.214,'标线白')
            if j<count:
                B.block(q+X*1.33+Y*1.95,X,1.52,.13,.13,.19,'浅灰')
        B.strip(c+Y*2.55,c+Y*2.55+X*(count*2.65),.1,.213,'标线白')
    parking(-480,-300,12)
    parking(-674,-514,21)
    parking(-589,-512,8)
    parking(-580,-553,4)
    # 19-level ortho shows the open hotel courts west of the eastern apron.
    for x1,x2 in [(-707,-691),(-687,-661),(-657,-624)]:
        for x in (x1+4,x2-4):
            c=Vector((x,-538.5))
            B.circular(c,.054,.18,3.21,'乌木',10)
            B.circular(c,1.24,.86,.104,'暖木橙',20)
            B.circular(c,.25,.18,.71,'水岸石',10)
            for k in range(12):
                d=Vector((cos(k*pi/6),sin(k*pi/6)))
                e=Vector((cos((k+1)*pi/6),sin((k+1)*pi/6)))
                B.append([(*c,3.54),(*(c+2.76*d),2.84),(*(c+2.76*e),2.84)],[(0,1,2),(2,1,0)],'米白' if k%2 else '石灰白')
                tubular(B,(*c,3.51),(*(c+2.76*d),2.8),.028,'暖木橙')
                if k%2:continue
                a=c+d*1.73
                B.block(a,d,.58,.62,.12,.58,'暖木橙')
                B.block(a+d*.28,d,.09,.63,.64,.59,'暖木橙')
                for sign in (-1,1):B.circular(a+Vector((-d.y,d.x))*sign*.22,.046,.19,.43,'乌木',6)
        for j in range(4):
            q=Vector((x1+(x2-x1)*(j+.5)/4,-543.9))
            B.block(q,X,2.6,.89,.69,.18,'水岸石')
            for k in range(7):
                a=q+X*(k-3)*.32
                B.circular(a,.047,.83,1.65,'湘妃竹',6)
                ball(B,a,2.14,.29,.38,.86,'竹叶')
    B.finish('交流中心 · 蓝毯花岗岩广场与休闲内庭',grounds)
    B=Batch()
    B.orig=Vector((-585,-612,0))
    c=Vector((-590,-614))
    for w,d,h,z,m in [(4.2,3.4,1.04,.18,'浅灰'),(4.1,3.31,1.55,1.22,'玻璃'),(4.7,3.95,.31,2.77,'石灰白')]:
        B.block(c,X,w,d,h,z,m)
    for dx in (-2,0,2):
        for dy in (-1.65,1.65):B.block(c+X*dx+Y*dy,X,.14,.14,2.63,.17,'石灰白')
    for j in range(5):
        q=Vector((-593,-621+3.55*j))
        B.block(q,X,.68,.68,1.68,.18,'红砖')
        B.block(q,X,.82,.82,.15,1.86,'石灰白')
        if j<4:B.block(q+Y*1.77,Y,3.54,.28,.82,.18,'红砖')
    for x in (-587,-584.6):
        q=Vector((x,-612))
        B.block(q,Y,.62,.42,1.08,.18,'黑灰立柱')
        for k in range(9):
            B.block(q+Y*(k*.39+.26),Y,.39,.12,.14,1.13,'标线白' if k%2 else '碑红')
    B.finish('西门 · 岗亭道闸与人行过街',grounds)
    B=Batch()
    B.orig=Vector((-578,-604,0))
    for j in range(8):
        c=Vector((-578.2,-604))+Vector((.248,.969))*(j-3.5)*.65
        B.block(c,Vector((.969,-.248)),3.25,.36,.014,.191,'标线白')
    B.finish('斑马线 · 西门',grounds)
    # Separate approach steps butt against each existing threshold.
    B=Batch()
    B.orig=Vector((433,403,0))
    for p,u,n,w in [(Vector((487,286)),Vector((.48,.877)),Vector((-.877,.48)),16),
                    (Vector((547.8,258)),Vector((.47,.883)),Vector((.883,-.47)),12),
                    (Vector((-287,-1266)),Vector((.875,-.484)),Vector((-.484,-.875)),9)]:
        for j in range(4):B.step(p+n*(.27+j*.54),u,n,w,.54,.683-j*.122,.16)
    B.finish('外围入口 · 花岗岩踏步',grounds)

rims={}
build_gardens(garden_plan())
# 1:1 新建第六教学楼（弘毅楼）— 完整 ~170m x 106m 街区尺度 E 型双庭院重建 (23.jpg & 实验楼看向六教)
# ==============================================================================
liujiao_b = Batch()
lj_ctr = Vector((388.0, 386.0))
lj_u = Vector((0.737, 0.676)).normalized()   # SW -> NE (parallel to 吉林大路)
lj_n = Vector((0.676, -0.737)).normalized()   # NW -> SE (into the 3 courtyard wings)

# Ground-floor granite plinth (~168m x 104m) + NE red permeable-brick sidewalk along 165468929
liujiao_b.block(lj_ctr, lj_u, 168.0, 104.0, 0.35, 0.02, "水岸石")
liujiao_b.block(lj_ctr + lj_u * 87.0 + lj_n * 4.0, lj_n, 98.0, 5.2, 0.16, 0.03, "红砖")

# 1. NW Long Main Facade along 吉林大路 (166m x 18m x 19.6m) facing 膳香园 & 敏学楼侧3片篮球场
nw_spine = lj_ctr - lj_n * 38.0
liujiao_b.block(nw_spine, lj_u, 166.0, 18.0, 19.6, 0.35, "红砖")
liujiao_b.block(nw_spine, lj_u, 166.4, 18.4, 0.32, 19.6, "石灰白")
# NW roof double-layer white steel pergola frame
for px in (-6.0, 0.0, 6.0):
    liujiao_b.block(nw_spine + lj_n * px, lj_u, 158.0, 0.42, 2.0, 19.92, "石灰白")
for py in range(-72, 73, 18):
    liujiao_b.block(nw_spine + lj_u * float(py), lj_n, 14.0, 0.40, 0.34, 21.92, "石灰白")
# Central 5-story recessed glass atrium (高德「六教大厅」+ 23.jpg) + ground-floor through-passage
liujiao_b.block(nw_spine - lj_n * 9.1, lj_u, 28.0, 0.24, 3.9, 0.35, "通透蓝玻璃")
for step_k, (sw_w, sw_h) in enumerate(((32.0, 21.0), (26.6, 18.8), (21.2, 16.6))):
    liujiao_b.block(nw_spine - lj_n * (9.2 + step_k * 0.45), lj_u, sw_w, 0.75, 1.2, sw_h - 1.2, "红砖")
liujiao_b.block(nw_spine - lj_n * 9.3, lj_u, 22.0, 0.18, 15.2, 4.3, "通透蓝玻璃")
for ax in (-8.0, -4.0, 0.0, 4.0, 8.0):
    liujiao_b.block(nw_spine + lj_u * ax - lj_n * 9.4, lj_u, 0.18, 0.24, 15.2, 4.3, "石灰白")
for az in (8.0, 11.8, 15.6):
    liujiao_b.block(nw_spine - lj_n * 9.4, lj_u, 22.0, 0.24, 0.20, az, "石灰白")
# Flanking brick piers with narrow vertical slit windows + 5-story recessed corridor glass railings
for side_x in (-18.5, 18.5):
    liujiao_b.block(nw_spine + lj_u * side_x - lj_n * 8.6, lj_u, 4.8, 2.6, 20.6, 0.35, "红砖")
    for fl_z in (4.5, 8.2, 11.9, 15.6):
        for sx_off in (-1.1, 0.0, 1.1):
            liujiao_b.block(nw_spine + lj_u * (side_x + sx_off) - lj_n * 9.95, lj_u, 0.45, 0.08, 2.1, fl_z, "玻璃")
for wing_x in (-52.0, 52.0):
    for fl in range(1, 5):
        fz = 0.35 + fl * 3.75
        liujiao_b.block(nw_spine + lj_u * wing_x - lj_n * 9.1, lj_u, 54.0, 1.5, 0.26, fz, "米白")
        liujiao_b.block(nw_spine + lj_u * wing_x - lj_n * 9.8, lj_u, 53.0, 0.06, 0.92, fz + 0.28, "通透蓝玻璃")
        liujiao_b.block(nw_spine + lj_u * wing_x - lj_n * 8.95, lj_u, 52.0, 0.08, 2.4, fz + 0.32, "玻璃")
# NW road-corner 1-story cream utility house
util_p = lj_ctr - lj_u * 62.0 - lj_n * 54.0
liujiao_b.block(util_p, lj_u, 15.0, 9.0, 4.2, 0.04, "米白")
liujiao_b.block(util_p, lj_u, 15.4, 9.4, 0.24, 4.24, "石灰白")

# 2. Three SE Courtyard Wings (SW=-67.0, Mid=0.0, NE=+67.0) forming E-shape + double courtyards
for w_i, wx in enumerate((-67.0, 0.0, 67.0)):
    wc = lj_ctr + lj_u * wx + lj_n * 9.0
    liujiao_b.block(wc, lj_u, 28.0, 76.0, 19.6, 0.35, "红砖")
    liujiao_b.block(wc, lj_u, 28.4, 76.4, 0.32, 19.6, "石灰白")
    for px in (-10.0, 0.0, 10.0):
        liujiao_b.block(wc + lj_u * px, lj_n, 68.0, 0.42, 2.0, 19.92, "石灰白")
    for py in (-28.0, -14.0, 0.0, 14.0, 28.0):
        liujiao_b.block(wc + lj_n * py, lj_u, 22.0, 0.40, 0.34, 21.92, "石灰白")
    for side_s in (-1.0, 1.0):
        if (w_i == 0 and side_s < 0) or (w_i == 2 and side_s > 0):
            continue
        f_u = lj_u * side_s
        for fl in range(5):
            fz = 0.75 + fl * 3.75
            liujiao_b.block(wc + f_u * 14.04, lj_n, 64.0, 0.08, 2.30, fz, "玻璃")
            liujiao_b.block(wc + f_u * 14.08, lj_n, 64.6, 0.14, 0.20, fz - 0.12, "米白")
        for fin_i in range(11):
            fy = -27.5 + fin_i * 5.5
            liujiao_b.block(wc + f_u * 14.18 + lj_n * fy, lj_n, 0.26, 0.36, 17.8, 0.70, "石灰白")
    for fl in range(5):
        fz = 0.75 + fl * 3.75
        liujiao_b.block(wc + lj_n * 38.05, lj_u, 22.0, 0.08, 2.25, fz, "玻璃")

# South enclosed courtyard connecting bar + North open grass courtyard corridor bridge
liujiao_b.block(lj_ctr - lj_u * 33.5 + lj_n * 33.0, lj_u, 39.0, 16.0, 19.6, 0.35, "红砖")
liujiao_b.block(lj_ctr + lj_u * 33.5 - lj_n * 24.0, lj_u, 39.0, 4.5, 15.2, 4.2, "米白")
liujiao_b.block(lj_ctr + lj_u * 33.5 + lj_n * 10.0, lj_u, 36.0, 62.0, 0.06, 0.34, "华南草坪")

# 3. SW Corner & Wing (-lj_u, facing 敏学楼): 7 vertical white louvers at corner + 5-story continuous classroom ribbon windows
sw_face = lj_ctr - lj_u * 81.2 + lj_n * 4.0
for lx_i in range(7):
    liujiao_b.block(nw_spine - lj_u * 83.2 + lj_n * (-6.5 + lx_i * 2.2), lj_n, 0.32, 0.65, 18.0, 0.65, "石灰白")
for fl in range(5):
    fz = 0.75 + fl * 3.75
    liujiao_b.block(sw_face, lj_n, 82.0, 0.10, 2.35, fz, "玻璃")
    liujiao_b.block(sw_face - lj_u * 0.08, lj_n, 83.0, 0.16, 0.22, fz - 0.15, "米白")

# 4. NE Facade (+lj_u, facing 165468929: 2-story protruding cream lobby box + 校徽「弘毅楼」大字)
ne_face = lj_ctr + lj_u * 81.2 + lj_n * 4.0
for fl in range(1, 5):
    fz = 0.35 + fl * 3.75
    liujiao_b.block(ne_face + lj_u * 0.4, lj_n, 82.0, 1.5, 0.26, fz, "米白")
    liujiao_b.block(ne_face + lj_u * 1.0, lj_n, 81.0, 0.06, 0.92, fz + 0.28, "通透蓝玻璃")
lobby_p = ne_face + lj_u * 2.8 - lj_n * 12.0
liujiao_b.block(lobby_p, lj_n, 16.0, 4.8, 7.6, 0.35, "米白")
liujiao_b.block(lobby_p + lj_u * 2.42, lj_n, 11.0, 0.10, 5.8, 0.45, "通透蓝玻璃")
sign_p = ne_face + lj_u * 0.5 + lj_n * 26.0
hongyi_sign_b = SignBatch()
hongyi_sign_b.add_sign(Vector((sign_p.x, sign_p.y, 17.6)), lj_u, 8.6, 3.2, SIGN_MATS["sign_hongyi"], double_sided=False, depth=0.14)
hongyi_sign_b.finish("弘毅楼 · 校徽立体字牌", entrances)

# 5 & 6. Sport courts around 1306711839 and SW Hongyi are now built in sports_b above

liujiao_b.finish("弘毅楼（第六教学楼）· 真实三角地块精建", entrances)

clamp_buildings_off_roads(min_edge_clearance=0.5)
trim_roads_inside_buildings()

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


# Dedicated placements after the seeded vegetation passes keep unrelated trees unchanged.
for j,p in enumerate(axis_palms):
    spawn_instance(f"中轴广场_大王椰_{j:03d}",proto_palm,grp_palm,(p.x,p.y,.04),
                   (.93,.93,.94+.05*(j%4)),(j*2.39996)%(2*pi),veg_col)
print("[Promenade] palms",len(axis_palms))

def align_street_trees():
    # Six stake locations in the locked street mesh missing from the seeded scatter.
    parent=bpy.data.objects["植被实例 · 大王椰"]
    mesh=next(ob.data for ob in parent.children if ob.type=='MESH')
    vegetation=next(col for col in bpy.data.collections if col.name.startswith('05 ·'))
    for j,(x,y) in enumerate([(192.4,261.71),(-562.82,-943.49),(-455.74,-1106.98),
                              (628.27,668.29),(619.12,676.39),(-272.35,-108.88)]):
        if any(ob.type=='MESH' and ob.parent and ob.parent.name in ('植被实例 · 大王椰','植被实例 · 榕树')
               and (ob.location.x-x)**2+(ob.location.y-y)**2<.36 for ob in vegetation.objects):continue
        tree=bpy.data.objects.new(f'护树桩补植_大王椰_{j}',mesh)
        tree.parent=parent
        tree.location=(x,y,.04)
        tree.rotation_euler.z=2.4*j
        vegetation.objects.link(tree)
    # Shared trunk UV ring ends near 1.2 m after instance scaling.
    for vert in mesh.vertices:
        if abs(vert.co.z-1.20)<.001:vert.co.z=1.08
    mesh.update()

align_street_trees()

def finish_paving():
    """Resolve the actual evaluated street footprint after every plaza and tree pass."""
    import shutil,subprocess
    folder=ROOT/'renders_stage4_10c_fix'
    bpy.context.view_layer.update()
    trees=[o for o in veg_col.objects if o.type=='MESH' and o.parent in (grp_banyan,grp_palm)]
    rows=[]
    walls=[]
    base=[]
    for o in list(bpy.context.scene.objects):
        if o.type!='MESH' or o.parent or not o.data.materials:continue
        me=o.data
        names=[m.name for m in me.materials]
        def layer(m):
            if m.startswith('沥青 ·'):return 'road'
            if m in ('广场浅灰板','装卸混凝土'):return 'plaza'
            if m=='walk' or m in ('暖灰方砖','陶红步砖','外景 · 石板路','外景 · 水磨石','外景 · 水泥台基','外景 · 混凝土路缘','缘顶','缘侧'):return 'walk'
            if o.name.startswith(('弘毅楼','图书馆 · 实拍','东门中轴','湖岸驳岸','交流中心 · 蓝毯')) and m in ('外景 · 红砖','外景 · 水岸石'):return 'walk'
        keys=list(map(layer,names))
        if not any(keys):continue
        for f in me.polygons:
            if abs(f.normal.z)<.9:continue
            m=names[f.material_index]
            z=(o.matrix_world@f.center).z
            if o.name.startswith('步道 · 花岗岩道缘') and len(f.vertices)>=6 and abs(z-5.9)<.003:
                base.append(list((o.matrix_world@f.center).xy))
            if o.name.startswith('湖岸驳岸') and .8<z<4 and f.area>.8:
                walls.append([list((o.matrix_world@me.vertices[i].co).xy) for i in f.vertices])
            key=keys[f.material_index]
            if not key or not .001<z<.45:continue
            if f.normal.z<0 and key!='road' and not o.name.startswith(('步道 · 花岗岩道缘','路肩','步道 · 广场接驳')):continue
            rows.append([o.name,f.index,key,round(z,5),[list((o.matrix_world@me.vertices[i].co).xy) for i in f.vertices],f.normal.z<0])
    # Ground slabs belonging to buildings must clear the analytical road
    # corridor as well as the visible road, including every new cut vertex.
    corridors=[]
    for rec in way_info:
        hw=rec.get("tags",{}).get("highway")
        if rec["type"]!="way" or hw not in {"residential","secondary","primary","unclassified"}:continue
        points=[((geo[i]["lon"]-scene["origin_lon"])*111319.49*cos(radians(scene["origin_lat"])),
                 (geo[i]["lat"]-scene["origin_lat"])*110747.) for i in rec['nodes'] if i in geo]
        if len(points)>1:corridors.append((points,5.07 if hw in {"primary","secondary"} else 4.07))
    data=dict(corridors=corridors,rows=rows,base=base,trees=[list(o.location.xy) for o in trees],walls=walls)
    (folder/'source.json').write_text(json.dumps(data),'utf8')
    program=r'''
import shapely as s,json,math,sys
from pathlib import Path
from collections import defaultdict
D=Path(sys.argv[1])
data=json.loads((D/'source.json').read_bytes())
rows=data['rows']
def polygon(pts):
    return s.Polygon(pts).buffer(0)
def triangles(p):
    return [list(s.orient_polygons(t).exterior.coords)[:3] for t in s.get_parts(s.constrained_delaunay_triangles(p)) if t.area>1e-7]
polys=[polygon(r[4]) for r in rows]
asphalt=s.union_all([p for p,r in zip(polys,rows) if r[2]=='road'])
# Dissolve ALL junction boundaries first. Snap before triangulating to the
# exporter's 16-bit position grid, so small slivers cannot flip on decode.
import numpy as np
lo=np.array(asphalt.bounds[:2])
step=max(np.array(asphalt.bounds[2:])-lo)/65535
grid=s.set_precision(s.transform(asphalt,lambda xy:(xy-lo)/step),1.)
sheet=s.transform(grid,lambda xy:xy*step+lo)
sheet=s.set_precision(sheet,0)
road_tris=triangles(sheet)
cut=asphalt.union(sheet).buffer(.041,quad_segs=3)
s.prepare(cut)
structural=s.union_all([cut]+[s.LineString(line).buffer(w,quad_segs=12) for line,w in data['corridors']])
s.prepare(structural)
edit=defaultdict(dict)

panels=[]
elev=[]
levels=defaultdict(list)
sidewalks=[]
for i,(p,(name,index,key,z,pts,down)) in enumerate(zip(polys,rows)):
    if key=='road':
        edit[name][index]=[.15,[]]
        continue
    if down:
        if name.startswith('步道 · 花岗岩道缘') or cut.intersects(p):edit[name][index]=[z,[]]
        continue
    mask=structural if name.startswith('弘毅楼') else cut
    if mask.intersects(p):
        p=p.difference(mask)
        edit[name][index]=[z,triangles(p)]
    if p.area<1e-6:continue
    panels.append(p)
    elev.append(z)
    if key=='walk' and name.startswith(('步道 ·','路肩 ·')) and z>=.11:sidewalks.append(p)
    if key=='plaza':levels[z].append(p)
idx=s.STRtree(panels)
def top(q,dist=0):
    return max((elev[j] for j in idx.query(q,predicate='dwithin',distance=dist)),default=0)
lots=json.loads((D/'lots.json').read_bytes())
blocked=s.union_all([s.union_all(s.polygons(ts)).buffer(0) for ts in lots.values() if ts])
base=s.MultiPoint(data['base'])
trees=data['trees']
points=s.MultiPoint(trees)
pits=[]
moves={}
entrances=s.MultiPoint([(-514,-362.8),(-491,-220),(460,441),(490,320),(-286,-1272),(-584,-603),(-478.4,-1272.0),(-320,-148)])
# Use the complete wall polygons, not the radius of a building centre.
wall_area=s.union_all([s.union_all(s.polygons(ts)).buffer(0) for name,ts in lots.items() if ts and '水体' not in name])
def parcel(x,y,a,b,c,d):
    return s.Polygon([(x+.8678*i+.497*j,y-.497*i+.8678*j) for i,j in [(a,b),(c,b),(c,d),(a,d)]])
se=s.union_all([parcel(-366.8,-1115.4,0,0,78,132),parcel(-288.8,-1134.1,-1,-1,73,106)])
restricted=s.union_all([se.buffer(1),parcel(-405,-1282,-38,-22,38,22),parcel(-68.8,-1078,-69,-132,69,124)])
passage=s.union_all([p for p in sidewalks if p.area>.001])
# Fill short gaps around street corners and cut rounded returns clear of asphalt.
mouths=asphalt.buffer(1.94,quad_segs=6).difference(asphalt.buffer(.08,quad_segs=5))
social=s.union_all([p for group in levels.values() for p in group])
wet=blocked.buffer(.19)
patch=mouths.intersection(passage.buffer(3.2,quad_segs=3)).difference(s.union_all([wet,restricted,social,passage.buffer(.025),asphalt.buffer(.11)]))
patch=s.union_all([v for v in s.get_parts(patch.buffer(-.18,quad_segs=2).buffer(.18,quad_segs=3)) if v.area>1.1]).simplify(.03)
passage=s.union_all([passage,patch])
hazard=s.union_all([wall_area.buffer(2.68),asphalt.buffer(1.28),passage.buffer(.48),restricted,base.buffer(1.38),entrances.buffer(2.9)])
safe=s.union_all([hazard,blocked.buffer(1.2),points.buffer(2.25,quad_segs=4),asphalt.buffer(2.25)])
s.prepare(safe)
s.prepare(hazard)
shrubs=[]
for j,(x,y) in enumerate(trees):
    q=s.Point(x,y)
    z=top(q,.16)
    if hazard.intersects(q) or (z and not top(q)):
        found=False
        for radius in (1.5,2.5,3.5,5,7,9,12,16,22,30,40,52,68,83,101,130):
            for a in range(24):
                t=s.Point(x+radius*math.cos(a*math.pi/12),y+radius*math.sin(a*math.pi/12))
                if not safe.intersects(t) and not top(t,1.02) and all(math.dist(t.coords[0],v)>2.4 for v in moves.values()):
                    moves[j]=list(t.coords[0]);found=True;break
            if found:break
        assert found,(j,x,y)
        continue
    if z:pits.append([x,y,top(q,.18)])
    elif j%5==0 and (asphalt.distance(q)<9 or wall_area.distance(q)<7) and not top(q,2.1) and passage.distance(q)>2.1 and asphalt.distance(q)>2.7 and restricted.distance(q)>2:
        shrubs.append([x,y])
points=s.MultiPoint([moves.get(i,v) for i,v in enumerate(trees)])
# No curb across a flush connection, road return or building threshold.
plaza=s.union_all([p for li in levels.values() for p in li])
s.prepare(plaza)
other=s.union_all([panels[i] for i in idx.query(plaza,predicate='dwithin',distance=.4) if not plaza.covers(panels[i])])
avoid=s.union_all([blocked.buffer(.28),asphalt.buffer(.42),other.buffer(.08)])
edges=[]
for z,ps in levels.items():
    lines=s.union_all(ps).boundary.intersection(plaza.boundary).difference(avoid)
    for line in s.get_parts(lines):
        if line.geom_type!='LineString':continue
        coords=list(line.simplify(.035).coords)
        for a,b in zip(coords,coords[1:]):
            L=math.dist(a,b)
            if L<.08:continue
            nx,ny=(a[1]-b[1])/L,(b[0]-a[0])/L
            x,y=(a[0]+b[0])/2,(a[1]+b[1])/2
            if plaza.contains(s.Point(x+nx*.04,y+ny*.04)):nx,ny=-nx,-ny
            edges.append([a,b,nx,ny,z])
walls=s.union_all([polygon(v) for v in data['walls']])
rails=[]
for x,y,a in json.loads((D/'layout.json').read_bytes())['rails']:
    seg=s.LineString([(x+i*math.cos(a),y+i*math.sin(a)) for i in (-1.06,1.06)])
    if seg.distance(walls)>4 and seg.distance(plaza)>3 and seg.distance(asphalt)>1.85 and seg.distance(base)>1.1 and seg.distance(points)>1 and top(s.Point(x,y))>.24:
        rails.append([x,y,a])
lamps=[]
for d in range(36,203,4):
 for side in (-1,1):
    for w in (15,17,19,21,23,25):
        x=round(287-.866*d+side*.5*w,1);y=round(-601+.5*d+side*.866*w,1)
        q=s.Point(x,y)
        if top(q,1.45) or base.distance(q)<13 or asphalt.distance(q)<3 or blocked.distance(q)<3 or points.distance(q)<2.5:continue
        if all(math.hypot(x-u,y+v)>26 for u,v in lamps):
            lamps.append([x,-y]);break
print('Paving:',len(pits),len(moves),len(edges),len(rails),len(lamps),len(data['base']))
(D/'finish.json').write_text(json.dumps(dict(patch=triangles(patch),shrubs=shrubs,passage=passage.wkb_hex,road=road_tris,edit=edit,pits=pits,moves=moves,edges=edges,rails=rails,lamps=lamps)))
'''
    subprocess.run([shutil.which('python') or 'python','-B','-c',program,str(folder)],check=True)
    result=json.loads((folder/'finish.json').read_bytes())
    asphalt=Batch()
    asphalt.orig=Vector((0,0,.15))
    M['连续沥青']=bpy.data.materials['沥青 · 校道']
    for tri in result['road']:
        asphalt.append([(x,y,.15) for x,y in tri],[(0,1,2)],'连续沥青')
    roads_col=next(o for o in bpy.data.collections if o.name.startswith('02 ·'))
    merged=asphalt.finish('道路 · 全校连续沥青',roads_col)
    merged['source_roads']=json.dumps([k for k in result['edit'] if k.startswith('道路 ·')],ensure_ascii=False)
    for name,changes in result['edit'].items():
        obj=bpy.data.objects[name]
        bm=bmesh.new()
        bm.from_mesh(obj.data)
        bm.faces.ensure_lookup_table()
        inv=obj.matrix_world.inverted()
        old=[(bm.faces[int(i)],v) for i,v in changes.items()]
        for face,(z,tris) in old:
            for tri in tris:
                f=bm.faces.new([bm.verts.new(inv@Vector((x,y,z))) for x,y in tri])
                f.material_index=face.material_index
        bmesh.ops.delete(bm,geom=[f for f,_ in old],context='FACES')
        bm.to_mesh(obj.data)
        bm.free()
        obj.data.update()
        if not obj.data.polygons:
            bpy.data.objects.remove(obj,do_unlink=True)
        else:
            apply_metric_tangent_uv(obj)
    for i,(x,y) in result['moves'].items():
        o=trees[int(i)]
        o.location.x=x
        o.location.y=y
    B=Batch()
    rng=random.Random(93702)
    for i,tree in enumerate(trees):
        if i in set(map(int,result['moves'])):tree.location.z=.02
        if tree.parent!=grp_banyan or '音乐广场' in tree.name:continue
        tree.scale.x*=rng.uniform(.81,1.17)
        tree.scale.y*=rng.uniform(.85,1.15)
        tree.scale.z*=rng.uniform(.89,1.12)
        tree.rotation_euler.z+=rng.uniform(-pi,pi)
    beds=Batch()
    garden_beds=make_instance_group("设施实例 · 林缘地被",grounds)
    for j,(x,y) in enumerate(result['shrubs']):
        for k in range(2):
            t=rng.uniform(.55,.92)
            spawn_instance(f'林缘小灌_{j}_{k}',proto_shrub,garden_beds,(x+(-1)**k*.83,y+rng.uniform(-.61,.61),.025),(t,t*.87,t*.6),rng.random()*pi,grounds)
        beds.circular(Vector((x,y)),.67,.018,.014,'土缝',10)
    beds.finish('林缘 · 低矮灌丛与树下暗土',grounds)
    border=Batch()
    for tri in result['patch']:
        border.append([(*p,.211) for p in tri],[(0,1,2)],'陶红步砖' if tri[0][1]>300 or tri[0][0]<-315 else '暖灰方砖')
    border.finish('步道 · 路口圆角与支路接缝',grounds)
    for x,y,z in result['pits']:
        q=Vector((x,y))
        u=Vector((1,0))
        B.block(q,u,1.47,1.47,.047,z-.006,'土缝')
        for side in (-1,1):
            B.block(q+Vector((0,.80*side)),u,1.74,.14,.12,z-.04,'缘顶')
            B.block(q+Vector((.80*side,0)),u,.14,1.46,.12,z-.04,'缘顶')
    B.finish('树池 · 花岗岩方框与露土',grounds)
    B=Batch()
    for a,b,nx,ny,z in result['edges']:
        a,b=Vector(a),Vector(b)
        u=(b-a).normalized()
        n=Vector((nx,ny))
        B.block((a+b)/2-n*.075,u,(b-a).length,.15,z+.03,.001,'缘顶')
        B.block((a+b)/2+n*.09,u,(b-a).length,.18,max(.04,z-.018),.001,'土缝')
    B.finish('步道 · 广场收边与排水土缝',grounds)
    B=Batch()
    for x,y,a in result['rails']:
        u=Vector((cos(a),sin(a)))
        p=Vector((x,y))
        for z in (.55,1.08):B.block(p,u,2.105,.063,.058,z,'石灰涂白')
        for k in range(10):
            B.block(p+u*2.105*(k/10-.5),u,.075 if not k else .037,.044,.89 if not k else .54,.27 if not k else .55,'石灰涂白')
    B.finish('步道 · 临路隔离栏',grounds)
    anchor=next(o for o in bpy.context.scene.objects if o.name.startswith('东门大道 · 修剪中分带'))
    anchor['ceremonialSites']=json.dumps(result['lamps'])

finish_paving()

def roadside_paint():
    # Paint only the trunk base. Share each mesh between similarly scaled trees.
    cache={}
    stats=Counter()
    for ob in list(veg_col.objects):
        if ob.type!='MESH' or ob.parent not in (grp_banyan,grp_palm):continue
        palm=ob.parent==grp_palm
        roadside=clearance.roads.contains(ob.location.x,ob.location.y,margin=8.5)
        if ob.name.startswith(('东门大道','南一门','护树桩','音乐广场')):roadside=True
        if not roadside and not palm:continue
        scale=ob.scale.z
        cut=round(1.15/scale*20)/20 if roadside else 0
        key=(palm,cut)
        if key not in cache:
            mesh=ob.data.copy()
            mesh.name=('椰树' if palm else '榕树')+('涂白' if cut else '林地原木')+str(cut)
            if palm:
                for v in mesh.vertices:
                    if abs(v.co.z-1.08)<.002:v.co.z=cut or 1.08
                if not cut:
                    for f in mesh.polygons:
                        if f.material_index==2:f.material_index=0
            else:
                mesh.materials.append(M['石灰涂白'])
                bm=bmesh.new()
                bm.from_mesh(mesh)
                bmesh.ops.bisect_plane(bm,geom=list(bm.verts)+list(bm.edges)+list(bm.faces),
                    plane_co=(0,0,cut),plane_no=(0,0,1),dist=.0001)
                for f in bm.faces:
                    if f.material_index==0 and f.calc_center_median().z<cut:f.material_index=len(mesh.materials)-1
                bm.to_mesh(mesh)
                bm.free()
            mesh.update()
            cache[key]=mesh
        ob.data=cache[key]
        stats[('palm' if palm else 'banyan') if roadside else 'natural']+=1
    (ROOT/'renders_stage4_10c_fix'/'paint.json').write_text(json.dumps(stats))
roadside_paint()

# Export actual spawned tree coordinates so build_street_furniture.py only places stakes on existing trees
_tree_pts = [
    [round(ob.location.x, 2), round(ob.location.y, 2)]
    for ob in veg_col.objects
    if ob.type == "MESH" and any(k in ob.name for k in ("大王椰", "榕树", "椰树"))
]
(ROOT / "renders_stage4_10c_fix/tree_positions.json").write_text(json.dumps(_tree_pts, ensure_ascii=False), encoding="utf-8")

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

camera("P3_01_东门两侧与大道平视", (250, -582, 5.5), (92, -48, 12.0), 26)
camera("P3_02_宿舍生活区", (-395, -905, 8.0), (135, 85, 46), 30)
camera("P3_03_教学楼周边", (75, -340, 8.0), (165, -145, 58), 30)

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
(ROOT / "renders_stage4_10c_fix/逐栋外景核对.json").write_text(json.dumps(refs, ensure_ascii=False, indent=2), encoding="utf-8")
prefs = bpy.context.preferences.filepaths
save_version = prefs.save_version
try:
    prefs.save_version = 0
    bpy.ops.wm.save_as_mainfile(filepath=str(OUT), compress=True)
finally:
    prefs.save_version = save_version
print("Campus exterior Phase 2", dict(course_stats), len(scene.objects))
