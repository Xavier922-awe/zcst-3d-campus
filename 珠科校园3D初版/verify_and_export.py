from collections import Counter
from pathlib import Path
import json
import math
import struct

import bpy
import bmesh
from bpy_extras.object_utils import world_to_camera_view
from mathutils import Vector

ROOT=Path(__file__).parent
scene=bpy.context.scene
bpy.context.view_layer.update()
buildings=[ob for ob in scene.objects if ob.get("osm_id")]
stats=json.loads(scene["campus_stats"])
issues=[]
for ob in buildings:
    bm=bmesh.new()
    bm.from_mesh(ob.data)
    bad=sum(not edge.is_manifold for edge in bm.edges)
    volume=bm.calc_volume(signed=True)
    bm.free()
    if bad or volume<=0 or not math.isfinite(volume):
        issues.append((ob.name,bad,round(volume,3)))
assert not issues, issues
assert len(buildings)==stats["buildings"] and len(buildings)>=80, len(buildings)
assert any("明德楼" in ob.name and ob["courtyards"] for ob in buildings)
assert any("图书馆" in ob.name for ob in buildings)
assert {"东门地球仪 · 蓝色球体","东门地球仪 · 外环"}.issubset(scene.objects.keys())

overview=bpy.data.objects["全校鸟瞰"]
for ob in buildings:
    points = [world_to_camera_view(scene,overview,ob.matrix_world @ Vector(corner)) for corner in ob.bound_box]
    assert all(.014<p.x<.986 and .014<p.y<.986 for p in points), (ob.name,[tuple(p) for p in points])

# Keep each tree editable in the .blend; batch vegetation into 220 m tiles for interchange.
from collections import defaultdict
tiles=defaultdict(list)
tree_source=next(c for c in bpy.data.collections if c.name.startswith("05 ·"))
for ob in tree_source.objects:
    mat=ob.data.materials[0]
    tiles[(math.floor(ob.location.x/220),math.floor(ob.location.y/220),mat.name)].append(ob)
batch=bpy.data.collections.new("植被分块 · GLB")
scene.collection.children.link(batch)
for (ix,iy,mat_name), objects in tiles.items():
    origin=Vector((ix*220,iy*220,0))
    vertices=[]
    faces=[]
    for ob in objects:
        start=len(vertices)
        vertices.extend(tuple(ob.matrix_world @ v.co - origin) for v in ob.data.vertices)
        faces.extend(tuple(start+i for i in face.vertices) for face in ob.data.polygons)
    mesh=bpy.data.meshes.new(f"植被 {ix} {iy} {mat_name}")
    mesh.from_pydata(vertices,[],faces)
    mesh.update()
    mesh.materials.append(bpy.data.materials[mat_name])
    entity=bpy.data.objects.new(mesh.name,mesh)
    entity.location=origin
    batch.objects.link(entity)
tree_names={ob.name for ob in tree_source.objects}
bpy.context.view_layer.update()
for ob in scene.objects:
    ob.select_set(ob.type=="MESH" and ob.name not in tree_names)

glb=ROOT/"珠海科技学院全校园初版.glb"
params=bpy.ops.export_scene.gltf.get_rna_type().properties
options=dict(filepath=str(glb),export_format="GLB",export_extras=True,export_cameras=False,
             export_lights=False,export_animations=False,export_apply=False,use_selection=True)
if "export_gpu_instances" in params:
    options["export_gpu_instances"]=False
assert bpy.ops.export_scene.gltf(**options)=={"FINISHED"}
batch_count=len(batch.objects)
for ob in list(batch.objects):
    bpy.data.objects.remove(ob,do_unlink=True)
bpy.data.collections.remove(batch)
with glb.open("rb") as f:
    magic,version,total=struct.unpack("<4sII",f.read(12))
    n,typ=struct.unpack("<II",f.read(8))
    gltf=json.loads(f.read(n))
assert (magic,version,total)==(b"glTF",2,glb.stat().st_size) and typ==0x4E4F534A
assert all("primitives" in obj and obj["primitives"] for obj in gltf["meshes"])
glb_buildings=[node for node in gltf["nodes"] if (node.get("extras") or {}).get("osm_id")]
assert len(glb_buildings)==len(buildings)
primitives=[p for m in gltf["meshes"] for p in m["primitives"]]
triangles=sum(gltf["accessors"][p["indices"]]["count"]//3 for p in primitives if p.get("mode",4)==4)
instanced_triangles=0
for node in gltf["nodes"]:
    if "mesh" not in node:
        continue
    instanced_triangles+=sum(gltf["accessors"][p["indices"]]["count"]//3 for p in gltf["meshes"][node["mesh"]]["primitives"] if p.get("mode",4)==4)

report=dict(stats,blender=bpy.app.version_string,mesh_objects=sum(o.type=="MESH" for o in scene.objects),
            bad_building_solids=issues,height_bases=dict(Counter(ob["height_basis"] for ob in buildings)),
            glb_bytes=total,glb_vegetation_batches=batch_count,glb_nodes=len(gltf["nodes"]),glb_meshes=len(gltf["meshes"]),glb_materials=len(gltf["materials"]),
            glb_triangles_unique=triangles,glb_triangles_with_instances=instanced_triangles)
(ROOT/"模型核验.json").write_text(json.dumps(report,ensure_ascii=False,indent=2),encoding="utf-8")
print("CAMPUS QA",json.dumps(report,ensure_ascii=False))

# Validate the exchange file through Blender import in a temporary scene, then render the saved source scene.
window=bpy.context.window
reimport=bpy.data.scenes.new("glTF reimport check")
window.scene=reimport
assert bpy.ops.import_scene.gltf(filepath=str(glb))=={"FINISHED"}
assert sum(bool(o.get("osm_id")) for o in reimport.objects)==len(buildings)
assert len([o for o in reimport.objects if o.type=="MESH"])>len(buildings)
window.scene=scene
bpy.data.scenes.remove(reimport)
report["blender_glb_reimport"]="passed"
(ROOT/"模型核验.json").write_text(json.dumps(report,ensure_ascii=False,indent=2),encoding="utf-8")

def render(label,cam,width,height):
    scene.camera=cam
    scene.render.resolution_x=width
    scene.render.resolution_y=height
    scene.render.resolution_percentage=100
    scene.render.filepath=str(ROOT/(label+".png"))
    bpy.ops.render.render(write_still=True,scene=scene.name)
    assert (ROOT/(label+".png")).is_file()

render("全校鸟瞰",overview,1920,1120)
render("东门地球仪近景",bpy.data.objects["东门地球仪近景"],1400,960)


