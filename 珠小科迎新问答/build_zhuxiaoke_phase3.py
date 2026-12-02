from pathlib import Path
import json
import math
import struct
import numpy as np
import bpy
import bmesh
from mathutils import Vector, Matrix

PROJECT_ROOT = Path(r"D:\珠海科技学院\人工智能导论")
QA_ROOT = PROJECT_ROOT / "珠小科迎新问答"
ASSETS = QA_ROOT / "game" / "assets"
RAW_GLB = ASSETS / "raw_zhuxiaoke.glb"
OUT_GLB = ASSETS / "zhuxiaoke.glb"
OUT_BLEND = PROJECT_ROOT / "珠小科3D角色精修.blend"
TEX_DIR = QA_ROOT / "textures_zhuxiaoke"
TEX_DIR.mkdir(parents=True, exist_ok=True)
RENDER_DIR = QA_ROOT / "renders_phase3"
RENDER_DIR.mkdir(parents=True, exist_ok=True)

TARGET_HEIGHT = 1.52  # meters (spec: 1.48–1.55 m)
TARGET_TRIS = 20000   # spec: 15,000–25,000 tris
BAKE_SIZE = 1024


def clear_scene():
    bpy.ops.wm.read_factory_settings(use_empty=True)


def world_bbox(ob):
    mn = Vector((1e9, 1e9, 1e9))
    mx = Vector((-1e9, -1e9, -1e9))
    for c in ob.bound_box:
        w = ob.matrix_world @ Vector(c)
        mn.x = min(mn.x, w.x); mn.y = min(mn.y, w.y); mn.z = min(mn.z, w.z)
        mx.x = max(mx.x, w.x); mx.y = max(mx.y, w.y); mx.z = max(mx.z, w.z)
    return mn, mx


def smoothstep(edge0, edge1, x):
    if edge1 == edge0:
        return 1.0 if x >= edge1 else 0.0
    t = max(0.0, min(1.0, (x - edge0) / (edge1 - edge0)))
    return t * t * (3.0 - 2.0 * t)


def load_img_rgba_np(path: Path):
    im = bpy.data.images.load(str(path), check_existing=False)
    w, h = im.size[0], im.size[1]
    arr = np.array(im.pixels[:], dtype=np.float32).reshape((h, w, 4))
    bpy.data.images.remove(im)
    return arr


def save_img_rgba_np(arr: np.ndarray, path: Path, is_data=False):
    h, w, _ = arr.shape
    im = bpy.data.images.new(name="tmp_save", width=w, height=h, alpha=True, is_data=is_data)
    im.pixels.foreach_set(np.clip(arr, 0.0, 1.0).ravel())
    im.filepath_raw = str(path)
    im.file_format = "PNG"
    im.save()
    bpy.data.images.remove(im)


def main():
    clear_scene()
    assert RAW_GLB.is_file(), f"Missing {RAW_GLB}"

    # 1) Import raw_zhuxiaoke.glb
    bpy.ops.import_scene.gltf(filepath=str(RAW_GLB))
    bpy.context.view_layer.update()

    meshes = [o for o in bpy.context.scene.objects if o.type == "MESH"]
    assert len(meshes) >= 1, "No mesh found in raw_zhuxiaoke.glb"
    hi_ob = meshes[0]
    hi_ob.name = "HighPoly_Ref"

    if hi_ob.parent:
        mw = hi_ob.matrix_world.copy()
        hi_ob.parent = None
        hi_ob.matrix_world = mw
    for o in list(bpy.context.scene.objects):
        if o != hi_ob:
            bpy.data.objects.remove(o, do_unlink=True)

    # 2) Normalize transform: facing +Y, feet at Z=0, height = 1.52 m
    bpy.context.view_layer.objects.active = hi_ob
    hi_ob.select_set(True)
    bpy.ops.object.transform_apply(location=True, rotation=True, scale=True)

    mn, mx = world_bbox(hi_ob)
    raw_h = mx.z - mn.z
    sc = TARGET_HEIGHT / max(raw_h, 1e-4)
    cx = (mn.x + mx.x) * 0.5
    cy = (mn.y + mx.y) * 0.5

    # Rotate 180 deg around Z so character faces +Y in Blender
    mat_norm = (
        Matrix.Scale(sc, 4)
        @ Matrix.Rotation(math.pi, 4, "Z")
        @ Matrix.Translation((-cx, -cy, -mn.z))
    )
    hi_ob.data.transform(mat_norm)
    hi_ob.data.update()
    bpy.context.view_layer.update()

    mn, mx = world_bbox(hi_ob)
    print(f"[Norm] bbox_min={[round(v, 4) for v in mn]}, bbox_max={[round(v, 4) for v in mx]}, height={mx.z - mn.z:.4f} m")

    # 3) Duplicate to LowPoly, WELD seam vertices (raw AI GLB has split UV-island verts!), then Decimate cleanly
    ob = hi_ob.copy()
    ob.data = hi_ob.data.copy()
    ob.name = "Zhuxiaoke_Body"
    bpy.context.scene.collection.objects.link(ob)

    hi_ob.select_set(False)
    ob.select_set(True)
    bpy.context.view_layer.objects.active = ob

    # Weld duplicate UV-seam vertices so Decimate & Smart UV Project operate on a 100% watertight seamless surface!
    bm_w = bmesh.new()
    bm_w.from_mesh(ob.data)
    v_before = len(bm_w.verts)
    bmesh.ops.remove_doubles(bm_w, verts=bm_w.verts[:], dist=0.0006)
    bmesh.ops.recalc_face_normals(bm_w, faces=bm_w.faces[:])
    v_after = len(bm_w.verts)
    bm_w.to_mesh(ob.data)
    bm_w.free()
    ob.data.update()
    print(f"[Weld] Welded vertices {v_before:,} -> {v_after:,}")

    raw_tris = sum(max(0, len(p.vertices) - 2) for p in ob.data.polygons)
    ratio = TARGET_TRIS / max(raw_tris, 1)
    dec = ob.modifiers.new("Decimate", type="DECIMATE")
    dec.decimate_type = "COLLAPSE"
    dec.ratio = ratio
    dec.use_collapse_triangulate = True
    bpy.ops.object.modifier_apply(modifier=dec.name)
    ob.data.update()

    # Final cleanup pass: weld any degenerate edges, recalc outward normals, smooth shading
    bm_c = bmesh.new()
    bm_c.from_mesh(ob.data)
    bmesh.ops.remove_doubles(bm_c, verts=bm_c.verts[:], dist=0.0004)
    bmesh.ops.recalc_face_normals(bm_c, faces=bm_c.faces[:])
    bm_c.to_mesh(ob.data)
    bm_c.free()
    ob.data.validate(verbose=False)
    ob.data.update()

    for p in ob.data.polygons:
        p.use_smooth = True

    dec_tris = sum(max(0, len(p.vertices) - 2) for p in ob.data.polygons)
    print(f"[Decimate] {raw_tris:,} -> {dec_tris:,} tris (ratio={ratio:.5f})")

    # Flatten the old BCSF embossed bump cleanly on LowPoly BEFORE baking so baked surface & normal are smooth
    me = ob.data
    bcsf_verts = [
        v.index for v in me.vertices
        if 0.080 <= v.co.x <= 0.232 and v.co.y >= 0.100 and 0.635 <= v.co.z <= 0.765
    ]
    if bcsf_verts:
        bm = bmesh.new()
        bm.from_mesh(me)
        bm.verts.ensure_lookup_table()
        bv = [bm.verts[vi] for vi in bcsf_verts if vi < len(bm.verts)]
        for _ in range(10):
            bmesh.ops.smooth_vert(bm, verts=bv, factor=0.75, use_axis_x=False, use_axis_y=True, use_axis_z=False)
        bm.to_mesh(me)
        bm.free()
        me.validate(verbose=False)
        me.update()

    # 4) Generate clean continuous Smart UV Project on watertight LowPoly
    bpy.ops.object.mode_set(mode="EDIT")
    bpy.ops.mesh.select_all(action="SELECT")
    bpy.ops.uv.smart_project(angle_limit=math.radians(66.0), island_margin=0.003, area_weight=0.0)
    bpy.ops.object.mode_set(mode="OBJECT")

    # 5) High-to-Low Cycles Bake (Diffuse Color, Roughness, Normal) -> crisp 1024x1024 textures!
    scene = bpy.context.scene
    scene.render.engine = "CYCLES"
    scene.cycles.device = "CPU"
    scene.cycles.samples = 8
    scene.cycles.use_denoising = False
    scene.render.bake.use_selected_to_active = True
    scene.render.bake.cage_extrusion = 0.014
    scene.render.bake.max_ray_distance = 0.035
    scene.render.bake.margin = 8
    scene.render.bake.margin_type = "ADJACENT_FACES"

    # Dedicated low-poly bake material
    low_mat = bpy.data.materials.new("Mat_Zhuxiaoke_Body")
    low_mat.use_nodes = True
    l_nt = low_mat.node_tree
    l_nt.nodes.clear()
    l_out = l_nt.nodes.new("ShaderNodeOutputMaterial")
    l_bsdf = l_nt.nodes.new("ShaderNodeBsdfPrincipled")
    l_nt.links.new(l_bsdf.outputs["BSDF"], l_out.inputs["Surface"])
    ob.data.materials.clear()
    ob.data.materials.append(low_mat)

    def bake_channel(bake_type: str, out_path: Path, colorspace: str = "sRGB"):
        img = bpy.data.images.new(f"Bake_{bake_type}", width=BAKE_SIZE, height=BAKE_SIZE, alpha=False, is_data=(colorspace != "sRGB"))
        img.colorspace_settings.name = colorspace
        tex_n = l_nt.nodes.new("ShaderNodeTexImage")
        tex_n.image = img
        l_nt.nodes.active = tex_n

        for o in scene.objects:
            o.select_set(False)
        hi_ob.select_set(True)
        ob.select_set(True)
        bpy.context.view_layer.objects.active = ob

        if bake_type == "DIFFUSE":
            scene.render.bake.use_pass_direct = False
            scene.render.bake.use_pass_indirect = False
            scene.render.bake.use_pass_color = True
            bpy.ops.object.bake(type="DIFFUSE")
        elif bake_type == "ROUGHNESS":
            bpy.ops.object.bake(type="ROUGHNESS")
        elif bake_type == "NORMAL":
            bpy.ops.object.bake(type="NORMAL")

        img.filepath_raw = str(out_path)
        img.file_format = "PNG"
        img.save()
        l_nt.nodes.remove(tex_n)
        bpy.data.images.remove(img)
        print(f"[Bake] Saved {bake_type} -> {out_path}")

    diff_1k_path = TEX_DIR / "zhuxiaoke_diff_1k.png"
    rough_1k_path = TEX_DIR / "zhuxiaoke_rough_1k.png"
    nor_1k_path = TEX_DIR / "zhuxiaoke_nor_1k.png"

    bake_channel("DIFFUSE", diff_1k_path, "sRGB")
    bake_channel("ROUGHNESS", rough_1k_path, "Non-Color")
    bake_channel("NORMAL", nor_1k_path, "Non-Color")

    # Remove HighPoly_Ref and original 4K images now that baking is complete
    bpy.data.objects.remove(hi_ob, do_unlink=True)
    for im in list(bpy.data.images):
        if im.users == 0:
            bpy.data.images.remove(im)

    # 6) Cleanly paint out old BCSF letters on the freshly baked 1K diffuse + normal maps
    diff_arr = load_img_rgba_np(diff_1k_path)
    H, W, _ = diff_arr.shape
    uv_layer = me.uv_layers.active.data

    clean_blue_samples = []
    bcsf_uv_tris = []
    for poly in me.polygons:
        c = poly.center
        if 0.08 <= c.x <= 0.21 and c.y >= 0.11 and 0.54 <= c.z <= 0.63 and poly.normal.y > 0.35:
            uvs = [uv_layer[li].uv for li in poly.loop_indices]
            u = sum(p.x for p in uvs) / len(uvs)
            v = sum(p.y for p in uvs) / len(uvs)
            px = max(0, min(W - 1, int(u * W)))
            py = max(0, min(H - 1, int(v * H)))
            rgb = diff_arr[py, px, :3]
            if rgb[2] > rgb[0] + 0.10 and rgb[1] > rgb[0] + 0.04:
                clean_blue_samples.append(rgb)

        if 0.080 <= c.x <= 0.236 and c.y >= 0.095 and 0.635 <= c.z <= 0.765 and poly.normal.y > 0.22:
            uvs = [(uv_layer[li].uv.x * W, uv_layer[li].uv.y * H) for li in poly.loop_indices]
            u_m = sum(p[0] for p in uvs) / len(uvs)
            v_m = sum(p[1] for p in uvs) / len(uvs)
            px = max(0, min(W - 1, int(u_m)))
            py = max(0, min(H - 1, int(v_m)))
            r, g, b = float(diff_arr[py, px, 0]), float(diff_arr[py, px, 1]), float(diff_arr[py, px, 2])
            if not (r > b + 0.08 and r > 0.52):
                for k in range(1, len(uvs) - 1):
                    bcsf_uv_tris.append((uvs[0], uvs[k], uvs[k + 1]))

    med_blue = np.median(np.array(clean_blue_samples, dtype=np.float32), axis=0) if clean_blue_samples else np.array([0.28, 0.50, 0.68], dtype=np.float32)
    print(f"[ZCST Patch] Clean vest blue={[round(float(x), 3) for x in med_blue]}, patching {len(bcsf_uv_tris)} UV tris")

    mask = np.zeros((H, W), dtype=bool)
    for (x0, y0), (x1, y1), (x2, y2) in bcsf_uv_tris:
        minx = max(0, int(math.floor(min(x0, x1, x2))) - 1)
        maxx = min(W - 1, int(math.ceil(max(x0, x1, x2))) + 1)
        miny = max(0, int(math.floor(min(y0, y1, y2))) - 1)
        maxy = min(H - 1, int(math.ceil(max(y0, y1, y2))) + 1)
        if minx > maxx or miny > maxy:
            continue
        ys, xs = np.mgrid[miny:maxy + 1, minx:maxx + 1]
        xs = xs.astype(np.float32) + 0.5
        ys = ys.astype(np.float32) + 0.5
        denom = (y1 - y2) * (x0 - x2) + (x2 - x1) * (y0 - y2)
        if abs(denom) < 1e-6:
            continue
        w0 = ((y1 - y2) * (xs - x2) + (x2 - x1) * (ys - y2)) / denom
        w1 = ((y2 - y0) * (xs - x2) + (x0 - x2) * (ys - y2)) / denom
        w2 = 1.0 - w0 - w1
        mask[miny:maxy + 1, minx:maxx + 1] |= (w0 >= -0.04) & (w1 >= -0.04) & (w2 >= -0.04)

    mask_dil = mask.copy()
    for dy in (-2, -1, 0, 1, 2):
        for dx in (-2, -1, 0, 1, 2):
            if dx != 0 or dy != 0:
                mask_dil |= np.roll(np.roll(mask, dy, axis=0), dx, axis=1)
    mask_f = mask_dil.astype(np.float32)

    rng_tex = np.random.default_rng(2026)
    grain = rng_tex.normal(0.0, 0.006, size=(H, W, 3)).astype(np.float32)
    blue_fill = np.clip(med_blue[None, None, :] + grain, 0.0, 1.0)
    diff_arr[..., :3] = diff_arr[..., :3] * (1.0 - mask_f[..., None]) + blue_fill * mask_f[..., None]
    save_img_rgba_np(diff_arr, diff_1k_path, is_data=False)

    nor_arr = load_img_rgba_np(nor_1k_path)
    flat_n = np.array([0.5, 0.5, 1.0], dtype=np.float32)[None, None, :]
    nor_arr[..., :3] = nor_arr[..., :3] * (1.0 - mask_f[..., None]) + flat_n * mask_f[..., None]
    save_img_rgba_np(nor_arr, nor_1k_path, is_data=True)

    # Remap baked Roughness into soft matte vinyl/plush [0.24..0.64] (glossy eyes/star, matte body/vest/hat)
    r_arr = load_img_rgba_np(rough_1k_path)
    r_val = np.clip(0.24 + r_arr[..., 0] * 0.40, 0.24, 0.65)
    r_arr[..., 0] = r_val
    r_arr[..., 1] = r_val
    r_arr[..., 2] = r_val
    save_img_rgba_np(r_arr, rough_1k_path, is_data=True)

    # 7) Wire clean PBR material on Zhuxiaoke_Body (1K diffuse, roughness, normal)
    l_nt.nodes.clear()
    out_n = l_nt.nodes.new("ShaderNodeOutputMaterial")
    out_n.location = (540, 0)
    bsdf = l_nt.nodes.new("ShaderNodeBsdfPrincipled")
    bsdf.location = (220, 0)
    bsdf.inputs["Metallic"].default_value = 0.02
    if "Specular IOR Level" in bsdf.inputs:
        bsdf.inputs["Specular IOR Level"].default_value = 0.38
    l_nt.links.new(bsdf.outputs["BSDF"], out_n.inputs["Surface"])

    tex_coord = l_nt.nodes.new("ShaderNodeTexCoord")
    tex_coord.location = (-680, 0)

    im_d = bpy.data.images.load(str(diff_1k_path), check_existing=False)
    im_d.colorspace_settings.name = "sRGB"
    im_d.pack()
    n_diff = l_nt.nodes.new("ShaderNodeTexImage")
    n_diff.location = (-360, 260)
    n_diff.image = im_d
    l_nt.links.new(tex_coord.outputs["UV"], n_diff.inputs["Vector"])
    l_nt.links.new(n_diff.outputs["Color"], bsdf.inputs["Base Color"])

    im_r = bpy.data.images.load(str(rough_1k_path), check_existing=False)
    im_r.colorspace_settings.name = "Non-Color"
    im_r.pack()
    n_r = l_nt.nodes.new("ShaderNodeTexImage")
    n_r.location = (-360, -40)
    n_r.image = im_r
    l_nt.links.new(tex_coord.outputs["UV"], n_r.inputs["Vector"])
    l_nt.links.new(n_r.outputs["Color"], bsdf.inputs["Roughness"])

    im_n = bpy.data.images.load(str(nor_1k_path), check_existing=False)
    im_n.colorspace_settings.name = "Non-Color"
    im_n.pack()
    n_nor = l_nt.nodes.new("ShaderNodeTexImage")
    n_nor.location = (-360, -340)
    n_nor.image = im_n
    l_nt.links.new(tex_coord.outputs["UV"], n_nor.inputs["Vector"])
    nmap = l_nt.nodes.new("ShaderNodeNormalMap")
    nmap.location = (-80, -340)
    nmap.inputs["Strength"].default_value = 0.72
    l_nt.links.new(n_nor.outputs["Color"], nmap.inputs["Color"])
    l_nt.links.new(nmap.outputs["Normal"], bsdf.inputs["Normal"])

    # 8) Build crisp, undistorted 3D white "ZCST" badge conformed cleanly along vest normal (PROJECT mode!)
    hit, loc_h, norm_h, _ = ob.ray_cast(Vector((0.155, 0.40, 0.702)), Vector((0.0, -1.0, 0.0)))
    if not hit:
        loc_h = Vector((0.155, 0.195, 0.702))
        norm_h = Vector((0.20, 0.97, 0.08)).normalized()
    # Clean horizontal chest tangent normal so letters stand level and wrap smoothly
    n_out = Vector((norm_h.x, max(0.75, norm_h.y), norm_h.z * 0.45)).normalized()
    up_ref = Vector((0.0, 0.0, 1.0))
    right_vec = up_ref.cross(n_out).normalized()
    up_ortho = n_out.cross(right_vec).normalized()
    print(f"[ZCST] Anchor={tuple(round(v, 4) for v in loc_h)}, n_out={tuple(round(v, 4) for v in n_out)}")

    font_curve = bpy.data.curves.new(name="ZCST_TextCurve", type="FONT")
    font_curve.body = "ZCST"
    font_curve.align_x = "CENTER"
    font_curve.align_y = "CENTER"
    font_curve.size = 0.052
    font_curve.space_character = 1.06
    font_curve.resolution_u = 4
    font_curve.extrude = 0.0
    for font_candidate in (
        r"C:\Windows\Fonts\arialbd.ttf",
        r"C:\Windows\Fonts\msyhbd.ttc",
    ):
        if Path(font_candidate).is_file():
            font_curve.font = bpy.data.fonts.load(font_candidate)
            break

    zcst_ob = bpy.data.objects.new("ZCST_Badge", font_curve)
    bpy.context.scene.collection.objects.link(zcst_ob)
    for o in scene.objects:
        o.select_set(False)
    zcst_ob.select_set(True)
    bpy.context.view_layer.objects.active = zcst_ob
    bpy.ops.object.convert(target="MESH")
    zcst_ob = bpy.context.active_object

    rot_m = Matrix((
        (right_vec.x, up_ortho.x, n_out.x, 0.0),
        (right_vec.y, up_ortho.y, n_out.y, 0.0),
        (right_vec.z, up_ortho.z, n_out.z, 0.0),
        (0.0, 0.0, 0.0, 1.0),
    ))
    zcst_ob.matrix_world = Matrix.Translation(loc_h + n_out * 0.035) @ rot_m
    bpy.ops.object.transform_apply(location=True, rotation=True, scale=True)

    # Project each vertex cleanly along -n_out onto Zhuxiaoke_Body with generous clearance so vest never clips letters
    for v in zcst_ob.data.vertices:
        ray_o = v.co + n_out * 0.06
        h_v, l_v, _, _ = ob.ray_cast(ray_o, -n_out)
        if h_v:
            v.co = l_v + n_out * 0.0068
        else:
            v.co = v.co - n_out * 0.028
    zcst_ob.data.update()

    # Extrude outward 4.8 mm along +n_out (plus 2 mm back seating into vest) for crisp zero-clipping 3D vinyl lettering
    bm_z = bmesh.new()
    bm_z.from_mesh(zcst_ob.data)
    res_ex = bmesh.ops.extrude_face_region(bm_z, geom=bm_z.faces[:])
    ex_verts = [g for g in res_ex["geom"] if isinstance(g, bmesh.types.BMVert)]
    bmesh.ops.translate(bm_z, verts=ex_verts, vec=n_out * 0.0048)
    bmesh.ops.recalc_face_normals(bm_z, faces=bm_z.faces[:])
    bm_z.to_mesh(zcst_ob.data)
    bm_z.free()
    zcst_ob.data.update()

    mat_zcst = bpy.data.materials.new("Mat_ZCST_Badge")
    mat_zcst.use_nodes = True
    z_nt = mat_zcst.node_tree
    z_nt.nodes.clear()
    z_out = z_nt.nodes.new("ShaderNodeOutputMaterial")
    z_bsdf = z_nt.nodes.new("ShaderNodeBsdfPrincipled")
    z_bsdf.inputs["Base Color"].default_value = (0.98, 0.99, 1.0, 1.0)
    z_bsdf.inputs["Roughness"].default_value = 0.38
    z_bsdf.inputs["Metallic"].default_value = 0.0
    z_nt.links.new(z_bsdf.outputs["BSDF"], z_out.inputs["Surface"])
    zcst_ob.data.materials.clear()
    zcst_ob.data.materials.append(mat_zcst)
    if not zcst_ob.data.uv_layers:
        zcst_ob.data.uv_layers.new(name="UVMap")

    # 9) Build Humanoid + Dolphin Tail Armature
    arm_data = bpy.data.armatures.new("ZhuxiaokeRig")
    arm_ob = bpy.data.objects.new("ZhuxiaokeRig", arm_data)
    bpy.context.scene.collection.objects.link(arm_ob)
    bpy.context.view_layer.objects.active = arm_ob
    arm_ob.select_set(True)
    bpy.ops.object.mode_set(mode="EDIT")

    eb = arm_data.edit_bones

    def add_bone(name, head, tail, parent=None, connected=False):
        b = eb.new(name)
        b.head = Vector(head)
        b.tail = Vector(tail)
        if parent is not None:
            b.parent = eb[parent]
            b.use_connect = connected
        return b

    add_bone("Root", (0.0, 0.0, 0.0), (0.0, 0.0, 0.18))
    add_bone("Hips", (0.0, 0.0, 0.36), (0.0, 0.0, 0.50), "Root", False)
    add_bone("Spine", (0.0, 0.0, 0.50), (0.0, 0.0, 0.68), "Hips", True)
    add_bone("Chest", (0.0, 0.0, 0.68), (0.0, 0.0, 0.86), "Spine", True)
    add_bone("Neck", (0.0, 0.0, 0.86), (0.0, 0.0, 0.94), "Chest", True)
    add_bone("Head", (0.0, 0.0, 0.94), (0.0, 0.0, 1.46), "Neck", True)

    for side, sx in (("L", -1.0), ("R", 1.0)):
        add_bone(f"UpperArm_{side}", (sx * 0.21, -0.01, 0.77), (sx * 0.33, -0.02, 0.58), "Chest", False)
        add_bone(f"LowerArm_{side}", (sx * 0.33, -0.02, 0.58), (sx * 0.44, -0.02, 0.41), f"UpperArm_{side}", True)

    for side, sx in (("L", -1.0), ("R", 1.0)):
        add_bone(f"Thigh_{side}", (sx * 0.145, 0.01, 0.36), (sx * 0.145, 0.02, 0.17), "Hips", False)
        add_bone(f"Shin_{side}", (sx * 0.145, 0.02, 0.17), (sx * 0.145, 0.06, 0.02), f"Thigh_{side}", True)

    add_bone("Tail_1", (0.0, -0.14, 0.34), (0.0, -0.24, 0.25), "Hips", False)
    add_bone("Tail_2", (0.0, -0.24, 0.25), (0.0, -0.34, 0.16), "Tail_1", True)
    add_bone("Tail_3", (0.0, -0.34, 0.16), (0.0, -0.42, 0.10), "Tail_2", True)

    bpy.ops.object.mode_set(mode="OBJECT")

    # 10) Smooth region-masked vertex weights
    bone_names = [b.name for b in arm_data.bones]
    for target_ob in (ob, zcst_ob):
        target_ob.parent = arm_ob
        mod = target_ob.modifiers.new("Armature", type="ARMATURE")
        mod.object = arm_ob
        for bn in bone_names:
            if bn not in target_ob.vertex_groups:
                target_ob.vertex_groups.new(name=bn)

    zcst_ob.vertex_groups["Chest"].add([v.index for v in zcst_ob.data.vertices], 1.0, "REPLACE")

    vg_map = {bn: ob.vertex_groups[bn] for bn in bone_names}
    for v in ob.data.vertices:
        x, y, z = v.co.x, v.co.y, v.co.z
        w = {}
        if z >= 0.91:
            w["Head"] = 1.0
        elif z >= 0.84:
            t_h = smoothstep(0.84, 0.91, z)
            w["Head"] = t_h
            w["Neck"] = (1.0 - t_h) * 0.55
            w["Chest"] = (1.0 - t_h) * 0.45
        elif y <= -0.145 and 0.37 <= z <= 0.86 and abs(x) <= 0.25:
            t_ch = smoothstep(0.42, 0.58, z)
            w["Chest"] = 0.25 + 0.75 * t_ch
            w["Spine"] = 0.75 * (1.0 - t_ch)
        elif y <= -0.135 and z < 0.38:
            t_tail = max(0.0, min(1.0, (-y - 0.135) / 0.25))
            if t_tail < 0.18:
                u = smoothstep(0.0, 0.18, t_tail)
                w["Hips"] = 1.0 - u; w["Tail_1"] = u
            elif t_tail < 0.55:
                u = smoothstep(0.18, 0.55, t_tail)
                w["Tail_1"] = 1.0 - u; w["Tail_2"] = u
            else:
                u = smoothstep(0.55, 0.90, t_tail)
                w["Tail_2"] = 1.0 - u; w["Tail_3"] = u
        elif abs(x) >= 0.205 and 0.36 <= z <= 0.84 and y > -0.15:
            side = "L" if x < 0 else "R"
            t_arm = smoothstep(0.205, 0.265, abs(x))
            t_low = smoothstep(0.64, 0.52, z)
            w["Chest"] = 1.0 - t_arm
            w[f"UpperArm_{side}"] = t_arm * (1.0 - t_low)
            w[f"LowerArm_{side}"] = t_arm * t_low
        elif z < 0.38:
            side = "L" if x < 0 else "R"
            t_leg = smoothstep(0.38, 0.28, z) * smoothstep(0.01, 0.06, abs(x))
            t_shin = smoothstep(0.21, 0.13, z)
            w["Hips"] = 1.0 - t_leg
            w[f"Thigh_{side}"] = t_leg * (1.0 - t_shin)
            w[f"Shin_{side}"] = t_leg * t_shin
        else:
            if z < 0.52:
                u = smoothstep(0.36, 0.52, z)
                w["Hips"] = 1.0 - u; w["Spine"] = u
            elif z < 0.70:
                u = smoothstep(0.52, 0.70, z)
                w["Spine"] = 1.0 - u; w["Chest"] = u
            else:
                w["Chest"] = 1.0

        total_w = sum(w.values()) or 1.0
        for bn, val in w.items():
            nv = val / total_w
            if nv > 0.001:
                vg_map[bn].add([v.index], nv, "REPLACE")

    # 11) Author 4 smooth looping animations as NLA tracks (Idle, Walk, Run, Wave)
    scene.render.fps = 24
    bpy.context.view_layer.objects.active = arm_ob
    bpy.ops.object.mode_set(mode="POSE")
    pb = arm_ob.pose.bones
    for b in pb:
        b.rotation_mode = "XYZ"

    def reset_pose():
        for b in pb:
            b.location = (0.0, 0.0, 0.0)
            b.rotation_euler = (0.0, 0.0, 0.0)
            b.scale = (1.0, 1.0, 1.0)

    def key_pose(frame, bnames):
        for bn in bnames:
            b = pb[bn]
            b.keyframe_insert(data_path="location", frame=frame)
            b.keyframe_insert(data_path="rotation_euler", frame=frame)

    def build_action(name, n_frames, pose_fn):
        act = bpy.data.actions.new(name=name)
        arm_ob.animation_data_create()
        arm_ob.animation_data.action = act
        animated_bones = [
            "Hips", "Spine", "Chest", "Neck", "Head",
            "UpperArm_L", "LowerArm_L", "UpperArm_R", "LowerArm_R",
            "Thigh_L", "Shin_L", "Thigh_R", "Shin_R",
            "Tail_1", "Tail_2", "Tail_3",
        ]
        step = 2 if n_frames <= 32 else 3
        frames = list(range(1, n_frames + 1, step))
        if frames[-1] != n_frames + 1:
            frames.append(n_frames + 1)
        for fr in frames:
            phase = ((fr - 1) / n_frames) * 2.0 * math.pi
            reset_pose()
            pose_fn(phase)
            key_pose(fr, animated_bones)

        if hasattr(act, "fcurves"):
            for fc in act.fcurves:
                for kp in fc.keyframe_points:
                    kp.interpolation = "BEZIER"
                    kp.handle_left_type = "AUTO_CLAMPED"
                    kp.handle_right_type = "AUTO_CLAMPED"

        track = arm_ob.animation_data.nla_tracks.new()
        track.name = name
        strip = track.strips.new(name, 1, act)
        strip.action_frame_start = 1
        strip.action_frame_end = n_frames + 1
        arm_ob.animation_data.action = None
        return act

    def pose_idle(p):
        breath = math.sin(p)
        pb["Hips"].location.z = 0.010 * breath
        pb["Spine"].rotation_euler.x = 0.025 * breath
        pb["Chest"].rotation_euler.x = 0.030 * breath
        pb["Head"].rotation_euler.x = -0.025 * breath
        pb["Head"].rotation_euler.z = 0.045 * math.sin(p * 0.5)
        pb["UpperArm_L"].rotation_euler.y = -0.05 * breath
        pb["UpperArm_R"].rotation_euler.y = 0.05 * breath
        pb["Tail_1"].rotation_euler.z = 0.14 * math.sin(p)
        pb["Tail_2"].rotation_euler.z = 0.18 * math.sin(p - 0.6)
        pb["Tail_3"].rotation_euler.z = 0.20 * math.sin(p - 1.2)

    def pose_walk(p):
        s = math.sin(p); c = math.cos(p); bounce = abs(math.sin(p))
        pb["Hips"].location.z = 0.028 * bounce - 0.010
        pb["Hips"].rotation_euler.y = 0.055 * s
        pb["Hips"].rotation_euler.z = 0.065 * s
        pb["Spine"].rotation_euler.x = 0.045
        pb["Chest"].rotation_euler.z = -0.055 * s
        pb["Head"].rotation_euler.x = -0.035
        pb["Head"].rotation_euler.z = -0.03 * s
        pb["Thigh_L"].rotation_euler.x = 0.42 * s
        pb["Shin_L"].rotation_euler.x = -0.28 * max(0.0, -c)
        pb["Thigh_R"].rotation_euler.x = -0.42 * s
        pb["Shin_R"].rotation_euler.x = -0.28 * max(0.0, c)
        pb["UpperArm_L"].rotation_euler.x = -0.34 * s
        pb["LowerArm_L"].rotation_euler.x = 0.12 * max(0.0, s)
        pb["UpperArm_R"].rotation_euler.x = 0.34 * s
        pb["LowerArm_R"].rotation_euler.x = 0.12 * max(0.0, -s)
        pb["Tail_1"].rotation_euler.z = -0.24 * s
        pb["Tail_2"].rotation_euler.z = -0.30 * math.sin(p - 0.5)
        pb["Tail_3"].rotation_euler.z = -0.34 * math.sin(p - 1.0)

    def pose_run(p):
        s = math.sin(p); c = math.cos(p); bounce = abs(math.sin(p))
        pb["Hips"].location.z = 0.052 * bounce - 0.018
        pb["Hips"].rotation_euler.x = 0.12
        pb["Hips"].rotation_euler.z = 0.095 * s
        pb["Spine"].rotation_euler.x = 0.10
        pb["Chest"].rotation_euler.z = -0.08 * s
        pb["Head"].rotation_euler.x = -0.14
        pb["Thigh_L"].rotation_euler.x = 0.68 * s
        pb["Shin_L"].rotation_euler.x = -0.48 * max(0.0, -c)
        pb["Thigh_R"].rotation_euler.x = -0.68 * s
        pb["Shin_R"].rotation_euler.x = -0.48 * max(0.0, c)
        pb["UpperArm_L"].rotation_euler.x = -0.56 * s
        pb["UpperArm_L"].rotation_euler.y = -0.12
        pb["LowerArm_L"].rotation_euler.x = 0.25
        pb["UpperArm_R"].rotation_euler.x = 0.56 * s
        pb["UpperArm_R"].rotation_euler.y = 0.12
        pb["LowerArm_R"].rotation_euler.x = 0.25
        pb["Tail_1"].rotation_euler.x = -0.10
        pb["Tail_1"].rotation_euler.z = -0.34 * s
        pb["Tail_2"].rotation_euler.z = -0.40 * math.sin(p - 0.5)
        pb["Tail_3"].rotation_euler.z = -0.44 * math.sin(p - 1.0)

    def pose_wave(p):
        t_norm = p / (2.0 * math.pi)
        env = smoothstep(0.0, 0.18, t_norm) * (1.0 - smoothstep(0.82, 1.0, t_norm))
        wag = math.sin(t_norm * 4.0 * math.pi)
        pb["Hips"].location.z = 0.018 * abs(math.sin(p)) * env
        pb["Chest"].rotation_euler.y = -0.08 * env
        pb["Head"].rotation_euler.y = -0.10 * env
        pb["Head"].rotation_euler.x = -0.05 * env
        pb["UpperArm_R"].rotation_euler.y = -1.65 * env + 0.22 * wag * env
        pb["UpperArm_R"].rotation_euler.x = 0.35 * env
        pb["LowerArm_R"].rotation_euler.y = -0.25 * env + 0.35 * wag * env
        pb["UpperArm_L"].rotation_euler.y = 0.10 * env
        pb["Tail_1"].rotation_euler.z = 0.24 * math.sin(p * 2.0) * env
        pb["Tail_2"].rotation_euler.z = 0.28 * math.sin(p * 2.0 - 0.5) * env
        pb["Tail_3"].rotation_euler.z = 0.32 * math.sin(p * 2.0 - 1.0) * env

    build_action("Idle", 60, pose_idle)
    build_action("Walk", 32, pose_walk)
    build_action("Run", 20, pose_run)
    build_action("Wave", 48, pose_wave)

    reset_pose()
    bpy.ops.object.mode_set(mode="OBJECT")

    # 12) Save source .blend
    bpy.ops.wm.save_as_mainfile(filepath=str(OUT_BLEND))
    print(f"[Blend] Saved {OUT_BLEND}")

    # 13) Export Draco + WebP GLB overwriting zhuxiaoke.glb
    for o in scene.objects:
        o.select_set(o in (arm_ob, ob, zcst_ob))
    bpy.context.view_layer.objects.active = arm_ob

    params = bpy.ops.export_scene.gltf.get_rna_type().properties
    opts = dict(
        filepath=str(OUT_GLB),
        export_format="GLB",
        use_selection=True,
        export_cameras=False,
        export_lights=False,
        export_animations=True,
        export_nla_strips=True,
        export_apply=False,
        export_skins=True,
    )
    if "export_image_format" in params:
        opts["export_image_format"] = "WEBP"
    if "export_image_quality" in params:
        opts["export_image_quality"] = 84
    if "export_image_webp_fallback" in params:
        opts["export_image_webp_fallback"] = False
    if "export_draco_mesh_compression_enable" in params:
        opts["export_draco_mesh_compression_enable"] = True
    if "export_draco_mesh_compression_level" in params:
        opts["export_draco_mesh_compression_level"] = 6

    res = bpy.ops.export_scene.gltf(**opts)
    assert res == {"FINISHED"}, res

    glb_bytes = OUT_GLB.stat().st_size
    with OUT_GLB.open("rb") as f:
        magic, version, total = struct.unpack("<4sII", f.read(12))
        n, typ = struct.unpack("<II", f.read(8))
        gltf = json.loads(f.read(n))

    anim_names = [a.get("name", "") for a in gltf.get("animations", [])]
    total_tris = sum(
        gltf["accessors"][p["indices"]]["count"] // 3
        for m in gltf.get("meshes", [])
        for p in m.get("primitives", [])
        if p.get("mode", 4) == 4
    )
    zcst_tris = sum(max(0, len(p.vertices) - 2) for p in zcst_ob.data.polygons)
    stats = {
        "glb_path": str(OUT_GLB),
        "glb_mb": round(glb_bytes / (1024 * 1024), 2),
        "glb_bytes": glb_bytes,
        "total_tris": total_tris,
        "body_tris": dec_tris,
        "zcst_tris": zcst_tris,
        "animations": anim_names,
        "skins": len(gltf.get("skins", [])),
        "images": len(gltf.get("images", [])),
        "height_m": round(mx.z - mn.z, 3),
        "feet_z": round(mn.z, 4),
    }
    print("PHASE3_GLB_STATS", json.dumps(stats, ensure_ascii=False))

    # 14) Render crisp studio 3-view + ZCST chest close-up (EEVEE Next)
    scene.render.engine = "BLENDER_EEVEE_NEXT" if "BLENDER_EEVEE_NEXT" in [e.identifier for e in bpy.types.RenderSettings.bl_rna.properties["engine"].enum_items] else "BLENDER_EEVEE"
    scene.render.resolution_x = 1024
    scene.render.resolution_y = 1024
    scene.render.image_settings.file_format = "PNG"

    world = bpy.data.worlds.new("StudioWorld")
    scene.world = world
    world.use_nodes = True
    w_nt = world.node_tree
    w_nt.nodes.clear()
    w_out = w_nt.nodes.new("ShaderNodeOutputWorld")
    bg = w_nt.nodes.new("ShaderNodeBackground")
    bg.inputs["Color"].default_value = (0.24, 0.28, 0.34, 1.0)
    bg.inputs["Strength"].default_value = 0.72
    w_nt.links.new(bg.outputs["Background"], w_out.inputs["Surface"])

    def add_light(name, ltype, energy, loc, target):
        ld = bpy.data.lights.new(name, type=ltype)
        ld.energy = energy
        if ltype == "AREA":
            ld.size = 2.0
        lo = bpy.data.objects.new(name, ld)
        scene.collection.objects.link(lo)
        lo.location = Vector(loc)
        lo.rotation_euler = (Vector(target) - lo.location).to_track_quat("-Z", "Y").to_euler()
        return lo

    center = Vector((0.0, 0.0, TARGET_HEIGHT * 0.50))
    add_light("KeyLight", "AREA", 115.0, (1.4, 2.5, 2.2), center)
    add_light("FillLight", "AREA", 52.0, (-2.0, 1.9, 1.5), center)
    add_light("RimLight", "AREA", 85.0, (0.2, -2.5, 2.1), center)

    def render_view(name, cam_loc, cam_target, lens=55.0):
        cd = bpy.data.cameras.new(name)
        cd.lens = lens
        co = bpy.data.objects.new(name, cd)
        scene.collection.objects.link(co)
        co.location = Vector(cam_loc)
        co.rotation_euler = (Vector(cam_target) - co.location).to_track_quat("-Z", "Y").to_euler()
        scene.camera = co
        out_p = RENDER_DIR / f"{name}.png"
        scene.render.filepath = str(out_p)
        bpy.ops.render.render(write_still=True)
        bpy.data.objects.remove(co, do_unlink=True)
        bpy.data.cameras.remove(cd, do_unlink=True)
        print(f"[Render] Saved {out_p}")

    render_view("01_front_view", (0.0, 2.85, 0.80), (0.0, 0.0, 0.76), lens=55.0)
    render_view("02_side_view", (2.85, 0.0, 0.80), (0.0, 0.0, 0.76), lens=55.0)
    render_view("03_back_view", (0.0, -2.85, 0.80), (0.0, 0.0, 0.76), lens=55.0)
    render_view("04_zcst_chest_closeup", (0.14, 1.02, 0.73), (0.06, 0.14, 0.70), lens=75.0)
    print("PHASE3_BUILD_DONE")


if __name__ == "__main__":
    main()
