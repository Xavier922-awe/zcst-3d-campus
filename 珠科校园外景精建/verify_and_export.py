from collections import Counter
from pathlib import Path
import json
import math
import struct

import bpy
import bmesh
from bpy_extras.object_utils import world_to_camera_view
from mathutils import Vector

ROOT = Path(__file__).parent
scene = bpy.context.scene
bpy.context.view_layer.update()

buildings = [ob for ob in scene.objects if ob.get("osm_id")]
stats = json.loads(scene["campus_stats"])
issues = []
for ob in buildings:
    bm = bmesh.new()
    bm.from_mesh(ob.data)
    bad = sum(not edge.is_manifold for edge in bm.edges)
    volume = bm.calc_volume(signed=True)
    bm.free()
    if bad or volume <= 0 or not math.isfinite(volume):
        issues.append((ob.name, bad, round(volume, 3)))
assert not issues, issues
assert len(buildings) == stats["buildings"] and len(buildings) >= 80, len(buildings)
assert any("明德楼" in ob.name and ob["courtyards"] for ob in buildings)
assert any("图书馆" in ob.name for ob in buildings)
assert {"东门地球仪 · 蓝色球体", "东门地球仪 · 外环"}.issubset(scene.objects.keys())

no_uv = [ob.name for ob in scene.objects if ob.type == "MESH" and not ob.data.uv_layers]
assert not no_uv, f"Meshes missing UVs: {no_uv[:10]} (total {len(no_uv)})"

overview = bpy.data.objects["全校鸟瞰"]
for ob in buildings:
    points = [world_to_camera_view(scene, overview, ob.matrix_world @ Vector(corner)) for corner in ob.bound_box]
    assert all(0.014 < p.x < 0.986 and 0.014 < p.y < 0.986 for p in points), (ob.name, [tuple(p) for p in points])

# Preserve multi-material UVs and GPU-instanced vegetation via Empty parent groups (EXT_mesh_gpu_instancing)
veg_col = next(c for c in bpy.data.collections if c.name.startswith("05 ·"))
veg_empties = {ob.name for ob in veg_col.objects if ob.type == "EMPTY"}
veg_instance_count = sum(1 for ob in veg_col.objects if ob.type == "MESH")
assert veg_empties and veg_instance_count > 100, (veg_empties, veg_instance_count)

bpy.context.view_layer.update()
for ob in scene.objects:
    ob.select_set(ob.type == "MESH" or ob.name in veg_empties)

glb = ROOT / "珠海科技学院全校园外景精建.glb"
params = bpy.ops.export_scene.gltf.get_rna_type().properties
options = dict(
    filepath=str(glb),
    export_format="GLB",
    export_extras=True,
    export_cameras=False,
    export_lights=False,
    export_animations=False,
    export_apply=False,
    use_selection=True,
)
if "export_gpu_instances" in params:
    options["export_gpu_instances"] = True
if "export_image_format" in params:
    options["export_image_format"] = "AUTO"
if "export_draco_mesh_compression_enable" in params:
    options["export_draco_mesh_compression_enable"] = False

assert bpy.ops.export_scene.gltf(**options) == {"FINISHED"}

with glb.open("rb") as f:
    magic, version, total = struct.unpack("<4sII", f.read(12))
    n, typ = struct.unpack("<II", f.read(8))
    gltf = json.loads(f.read(n))

assert (magic, version, total) == (b"glTF", 2, glb.stat().st_size) and typ == 0x4E4F534A
assert all("primitives" in obj and obj["primitives"] for obj in gltf["meshes"])
glb_buildings = [node for node in gltf["nodes"] if (node.get("extras") or {}).get("osm_id")]
assert len(glb_buildings) == len(buildings), (len(glb_buildings), len(buildings))

node_names = [node.get("name", "") for node in gltf["nodes"]]
assert any("场景底座" in name for name in node_names), "Missing 场景底座 in GLB nodes"
water_nodes = [name for name in node_names if "水体" in name]
assert len(water_nodes) >= 6, f"Expected >=6 水体 nodes, got {water_nodes}"

glb_mat_by_name = {m.get("name", ""): m for m in gltf["materials"]}
for win_mat in ("外景 · 玻璃窗_Emissive_Window", "外景 · 通透蓝幕墙窗_Emissive_Window"):
    assert win_mat in glb_mat_by_name, f"Missing window material {win_mat}"
assert "外景 · 金属格栅" in glb_mat_by_name and "窗" not in "外景 · 金属格栅"
for leaf_mat in ("外景 · 大王椰叶", "外景 · 榕树叶卡", "外景 · 灌木叶卡"):
    mdef = glb_mat_by_name.get(leaf_mat)
    assert mdef, f"Missing foliage material {leaf_mat}"
    assert mdef.get("alphaMode") == "MASK" and mdef.get("doubleSided") is True, (leaf_mat, mdef)

primitives = [p for m in gltf["meshes"] for p in m["primitives"]]
triangles = sum(gltf["accessors"][p["indices"]]["count"] // 3 for p in primitives if p.get("mode", 4) == 4)

instanced_triangles = 0
gpu_instance_groups = 0
for node in gltf["nodes"]:
    if "mesh" not in node:
        continue
    mesh_tris = sum(
        gltf["accessors"][p["indices"]]["count"] // 3
        for p in gltf["meshes"][node["mesh"]]["primitives"]
        if p.get("mode", 4) == 4
    )
    inst_ext = (node.get("extensions") or {}).get("EXT_mesh_gpu_instancing")
    if inst_ext:
        gpu_instance_groups += 1
        pos_acc = inst_ext["attributes"]["TRANSLATION"]
        count = gltf["accessors"][pos_acc]["count"]
        instanced_triangles += mesh_tris * count
    else:
        instanced_triangles += mesh_tris

report = dict(
    stats,
    exterior=json.loads(scene["exterior_counts"]),
    blender=bpy.app.version_string,
    mesh_objects=sum(o.type == "MESH" for o in scene.objects),
    no_uv_meshes=len(no_uv),
    bad_building_solids=issues,
    height_bases=dict(Counter(ob["height_basis"] for ob in buildings)),
    glb_bytes=total,
    glb_gpu_instance_groups=gpu_instance_groups,
    glb_vegetation_instances=veg_instance_count,
    glb_nodes=len(gltf["nodes"]),
    glb_meshes=len(gltf["meshes"]),
    glb_materials=len(gltf["materials"]),
    glb_images=len(gltf.get("images", [])),
    glb_triangles_unique=triangles,
    glb_triangles_with_instances=instanced_triangles,
)
(ROOT / "模型核验.json").write_text(json.dumps(report, ensure_ascii=False, indent=2), encoding="utf-8")
print("CAMPUS QA", json.dumps(report, ensure_ascii=False))

# Validate the exchange file through Blender import in a temporary scene, then render the saved source scene.
window = bpy.context.window
reimport = bpy.data.scenes.new("glTF reimport check")
window.scene = reimport
assert bpy.ops.import_scene.gltf(filepath=str(glb)) == {"FINISHED"}
assert sum(bool(o.get("osm_id")) for o in reimport.objects) == len(buildings)
assert len([o for o in reimport.objects if o.type == "MESH"]) > len(buildings)
window.scene = scene
bpy.data.scenes.remove(reimport)
report["blender_glb_reimport"] = "passed"
(ROOT / "模型核验.json").write_text(json.dumps(report, ensure_ascii=False, indent=2), encoding="utf-8")


def render(label, cam, width, height):
    scene.camera = cam
    scene.render.resolution_x = width
    scene.render.resolution_y = height
    scene.render.resolution_percentage = 100
    scene.render.filepath = str(ROOT / (label + ".png"))
    bpy.ops.render.render(write_still=True, scene=scene.name)
    assert (ROOT / (label + ".png")).is_file()


render("全校外景精建鸟瞰", overview, 1760, 1040)
render("东门外景", bpy.data.objects["东门游玩视角"], 1440, 960)
render("图书馆和临湖教学楼", bpy.data.objects["图书馆与临湖教学楼"], 1440, 960)
render("宿舍区近景", bpy.data.objects["宿舍区近景"], 1440, 960)
print("ALL 4 RENDERS COMPLETED")
