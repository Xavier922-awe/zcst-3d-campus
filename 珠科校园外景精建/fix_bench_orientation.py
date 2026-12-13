# -*- coding: utf-8 -*-
"""修复 campus-exterior.glb 中 Proto_Bench 长椅方向反了：
每个长椅对象绕自身包围盒中心 Z 轴旋转 180°。"""
import bpy
from pathlib import Path

GLB = Path(r"E:/WPS作业脚本/_campus3d/repo/珠小科迎新问答/game/assets/campus-exterior.glb")

print("[bench] importing", GLB)
bpy.ops.wm.read_factory_settings(use_empty=True)
bpy.ops.import_scene.gltf(filepath=str(GLB))

benches = [ob for ob in bpy.data.objects
           if ob.type == "MESH" and (ob.name or "").startswith("Proto_Bench")]
print(f"[bench] found {len(benches)} bench objects")

rotated = 0
for ob in benches:
    me = ob.data
    # 包围盒中心（局部坐标）
    xs = [v.co.x for v in me.vertices]
    ys = [v.co.y for v in me.vertices]
    cx = (min(xs) + max(xs)) / 2.0
    cy = (min(ys) + max(ys)) / 2.0
    for v in me.vertices:
        v.co.x = 2 * cx - v.co.x
        v.co.y = 2 * cy - v.co.y
    me.update()
    rotated += 1

print(f"[bench] rotated {rotated} benches 180 deg around own center")

props = bpy.ops.export_scene.gltf.get_rna_type().properties
opts = dict(
    filepath=str(GLB),
    export_format="GLB",
    use_selection=False,
    export_apply=True,
    export_extras=True,
    export_cameras=False,
    export_lights=False,
    export_animations=False,
    export_yup=True,
)
if "export_image_format" in props:
    opts["export_image_format"] = "WEBP"
if "export_image_quality" in props:
    opts["export_image_quality"] = 82
if "export_draco_mesh_compression_enable" in props:
    opts["export_draco_mesh_compression_enable"] = True
    opts["export_draco_mesh_compression_level"] = 6
assert bpy.ops.export_scene.gltf(**opts) == {"FINISHED"}
print(f"[bench] exported {GLB} size={GLB.stat().st_size/1e6:.1f}MB")
print("[bench] DONE")
