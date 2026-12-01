from pathlib import Path
from math import sin, cos, pi, radians
import bpy
from mathutils import Vector

ROOT=Path(__file__).parent
window=bpy.context.window
previous=window.scene
hero_scene=bpy.data.scenes.new("珠小科 · 角色母版")
window.scene=hero_scene
model=bpy.data.collections.new("珠小科 · 角色")
hero_scene.collection.children.link(model)

def material(name,color,rough=.46,metal=0):
    m=bpy.data.materials.new(name)
    m.diffuse_color=(*color,1)
    m.use_nodes=True
    n=next(n for n in m.node_tree.nodes if n.type=="BSDF_PRINCIPLED")
    n.inputs["Base Color"].default_value=(*color,1)
    n.inputs["Roughness"].default_value=rough
    n.inputs["Metallic"].default_value=metal
    return m
colors={
 "pink":((.93,.39,.40),.5,0),"peach":((1.0,.63,.56),.49,0),"blush":((.94,.19,.28),.53,0),
 "inner":((.73,.16,.20),.64,0),"rose":((.68,.20,.29),.42,0),"softRose":((.88,.31,.41),.52,0),
 "blue":((.022,.25,.60),.42,0),"blueEdge":((.052,.40,.75),.43,0),"blueDark":((.025,.10,.27),.51,0),
 "gold":((.97,.55,.12),.32,.26),"white":((.95,.95,1),.38,0),"cream":((1,.77,.64),.5,0),
 "iris":((.46,.21,.06),.21,0),"ink":((.065,.024,.03),.32,0),"tongue":((.95,.24,.34),.55,0),
}
mats={name:material(name,*params) for name,params in colors.items()}

def add_to_model(obj,name,mat,parent=None):
    obj.name=name
    for c in list(obj.users_collection):
        c.objects.unlink(obj)
    model.objects.link(obj)
    if mat:
        obj.data.materials.append(mats[mat])
    if parent:
        world=obj.matrix_world.copy()
        obj.parent=parent
        obj.matrix_world=world
    return obj

def pivot(name,p):
    obj=bpy.data.objects.new(name,None)
    model.objects.link(obj)
    obj.location=p
    bpy.context.view_layer.update()
    return obj

def uv(name,p,size,mat,parent=None,rotation=(0,0,0),detail=32):
    bpy.ops.mesh.primitive_uv_sphere_add(segments=detail,ring_count=16,location=p)
    obj=bpy.context.object
    obj.scale=size
    obj.rotation_euler=rotation
    bpy.context.view_layer.update()
    for face in obj.data.polygons:
        face.use_smooth=True
    return add_to_model(obj,name,mat,parent)

def box(name,p,size,mat,angle=0,bevel=.035):
    bpy.ops.mesh.primitive_cube_add(size=1,location=p)
    obj=bpy.context.object
    obj.dimensions=size
    bpy.ops.object.transform_apply(location=False,rotation=False,scale=True)
    obj.rotation_euler.z=angle
    modifier=obj.modifiers.new("Rounded edges","BEVEL")
    modifier.width=bevel
    modifier.segments=3
    bpy.ops.object.modifier_apply(modifier=modifier.name)
    obj.modifiers.new("Weighted normals","WEIGHTED_NORMAL")
    bpy.ops.object.modifier_apply(modifier=obj.modifiers[-1].name)
    return add_to_model(obj,name,mat)

def spline(name,points,r,mat):
    data=bpy.data.curves.new(name,"CURVE")
    data.dimensions="3D"
    data.resolution_u=16
    data.bevel_depth=r
    data.bevel_resolution=3
    data.use_fill_caps=True
    path=data.splines.new("BEZIER")
    path.bezier_points.add(len(points)-1)
    for ctrl,co in zip(path.bezier_points,points):
        ctrl.co=co
        ctrl.handle_left_type="AUTO"
        ctrl.handle_right_type="AUTO"
    obj=bpy.data.objects.new(name,data)
    model.objects.link(obj)
    obj.data.materials.append(mats[mat])
    bpy.ops.object.select_all(action="DESELECT")
    obj.select_set(True)
    bpy.context.view_layer.objects.active=obj
    bpy.ops.object.convert(target="MESH")
    return bpy.context.object

def medallion(name,p,r,mat):
    vertices=[]
    for y in (p[1]-.012,p[1]+.012):
        for i in range(10):
            a=pi/2+i*pi/5
            rr=r if i%2==0 else r*.47
            vertices.append((p[0]+cos(a)*rr,y,p[2]+sin(a)*rr))
    faces=[tuple(range(10)),tuple(range(19,9,-1))]
    faces.extend((i,(i+1)%10,(i+1)%10+10,i+10) for i in range(10))
    me=bpy.data.meshes.new(name)
    me.from_pydata(vertices,[],faces)
    me.update()
    obj=bpy.data.objects.new(name,me)
    model.objects.link(obj)
    obj.data.materials.append(mats[mat])
    return obj

# Body and detachable movement pivots.
uv("身体",(0,0,.78),(.385,.30,.465),"peach")
uv("奶油腹部",(0,-.208,.66),(.30,.12,.30),"cream")
uv("科技蓝马甲",(0,-.006,.91),(.392,.32,.293),"blue")
uv("马甲下缘",(0,-.071,.719),(.375,.275,.115),"blueEdge")
for side,label in [(-1,"L"),(1,"R")]:
    hip=pivot("Leg_"+label,(side*.192,.01,.49))
    uv("大腿"+label,(side*.20,.012,.318),(.141,.14,.229),"peach",hip)
    uv("脚掌"+label,(side*.205,-.086,.115),(.152,.192,.115),"pink",hip)
    for i in range(3):
        uv(f"脚趾{label}{i}",(side*.207+(i-1)*.052,-.228,.063),(.033,.038,.038),"peach",hip,detail=16)
    shoulder=pivot("Arm_"+label,(side*.334,-.005,1.09))
    uv("手臂"+label,(side*.412,-.026,.896),(.115,.126,.249),"peach",shoulder,rotation=(0,side*.25,0))
    uv("手掌"+label,(side*.448,-.058,.722),(.105,.105,.124),"pink",shoulder)
    for i in range(3):
        uv(f"手指{label}{i}",(side*(.42+i*.035),-.10,.665+(i%2)*.02),(.027,.04,.042),"peach",shoulder,detail=16)
    spline("粉色肩带"+label,[(side*.235,.262,1.12),(side*.265,.10,1.181),(side*.264,-.18,1.13),(side*.254,-.285,.96),(side*.248,-.246,.78)],.024,"softRose")
box("粉色小书包",(0,.331,.877),(.474,.232,.48),"softRose",bevel=.085)
box("书包前袋",(0,.456,.83),(.383,.077,.248),"rose",bevel=.049)
spline("书包拉链",[(-.15,.502,.868),(0,.505,.875),(.148,.502,.868)],.007,"gold")

# Pig face with lotus cap, eyes, nose, ears and hand-set badge.
uv("头部",(0,-.038,1.578),(.558,.425,.481),"peach")
for side,label in [(-1,"L"),(1,"R")]:
    uv("猪耳"+label,(side*.485,-.018,1.746),(.218,.132,.137),"pink",rotation=(0,-side*.38,0))
    uv("耳廓"+label,(side*.513,-.118,1.744),(.132,.038,.080),"rose",rotation=(0,-side*.35,0))
    uv("眼白"+label,(side*.205,-.375,1.637),(.152,.102,.169),"white",rotation=(0,side*.05,0))
    uv("金色眼瞳"+label,(side*.202,-.465,1.626),(.114,.061,.129),"iris")
    uv("瞳孔"+label,(side*.201,-.51,1.626),(.076,.030,.086),"ink")
    uv("高光"+label,(side*.202-.031,-.534,1.670),(.028,.013,.034),"white",detail=20)
    medallion("眼中金星"+label,(side*.203+.031,-.536,1.594),.025,"gold")
    spline("眉毛"+label,[(side*.113,-.405,1.833),(side*.20,-.411,1.855),(side*.284,-.365,1.838)],.021,"inner")
    uv("腮红"+label,(side*.339,-.38,1.453),(.105,.036,.065),"blush",rotation=(0,side*.21,0))
uv("微笑",(0,-.406,1.374),(.176,.061,.091),"ink")
uv("舌尖",(0,-.457,1.348),(.093,.019,.038),"tongue")
uv("猪鼻",(0,-.43,1.485),(.206,.151,.121),"pink")
for side in (-1,1):
    uv("鼻孔",(side*.072,-.566,1.496),(.041,.025,.047),"inner",detail=20)
uv("学士帽帽座",(0,-.015,1.976),(.368,.28,.13),"rose")
for i in range(8):
    theta=i*pi/4
    uv("莲花瓣",(cos(theta)*.216,sin(theta)*.176,2.072),(.113,.103,.168),"softRose" if i%2 else "pink",
       rotation=(.1*sin(theta),.19*cos(theta),theta))
box("粉色学士方帽",(0,-.012,2.221),(.72,.66,.076),"rose",radians(12),.038)
uv("流苏帽扣",(.034,-.005,2.27),(.049,.049,.02),"gold",detail=20)
spline("帽绳",[(.04,-.01,2.267),(.206,-.12,2.267),(.357,-.14,2.237),(.39,-.14,2.137)],.014,"softRose")
uv("流苏",(.389,-.14,2.102),(.045,.043,.072),"pink",detail=20)
medallion("马甲金星",(.208,-.308,.963),.112,"gold")
bpy.ops.object.text_add(location=(-.252,-.326,.921),rotation=(pi/2,0,0))
label=bpy.context.object
label.data.body="ZCST"
label.data.size=.137
label.data.extrude=.002
label.data.bevel_depth=.001
add_to_model(label,"马甲ZCST","white")
bpy.ops.object.convert(target="MESH")

# One short tail with a two-lobed dolphin fluke, reference C.
uv("粉白尾柄",(0,.261,.493),(.101,.231,.103),"cream",rotation=(.34,0,0))
spline("上扬尾柄",[(0,.328,.502),(0,.46,.547),(0,.595,.615)],.074,"peach")
for side in (-1,1):
    uv("双叉海豚尾鳍",(.109*side,.642,.617),(.169,.077,.06),"softRose",rotation=(.12,side*-.23,side*.61))
    uv("尾鳍尖",(.221*side,.713,.667),(.074,.052,.041),"pink",rotation=(0,side*-.33,side*.53),detail=24)

# Product-view rig is saved in the .blend and excluded from the GLB.
camera_data=bpy.data.cameras.new("角色预览")
camera=bpy.data.objects.new("角色预览",camera_data)
hero_scene.collection.objects.link(camera)
camera.location=(4.25,-6.4,3.1)
camera.rotation_euler=(Vector((0,0,1.17))-camera.location).to_track_quat("-Z","Y").to_euler()
camera_data.type="ORTHO"
camera_data.ortho_scale=3.32
hero_scene.camera=camera
for label,p,power,size in [("主灯",(3,-4,5),480,4),("辅灯",(-3,-3,3),260,4),("背灯",(1,3,4),420,3)]:
    light_data=bpy.data.lights.new(label,"AREA")
    light_data.energy=power
    light_data.shape="DISK"
    light_data.size=size
    light=bpy.data.objects.new(label,light_data)
    hero_scene.collection.objects.link(light)
    light.location=p
    light.rotation_euler=(Vector((0,0,1.3))-light.location).to_track_quat("-Z","Y").to_euler()
hero_scene.world=bpy.data.worlds.new("角色浅灰背景")
hero_scene.world.use_nodes=True
bg=next(n for n in hero_scene.world.node_tree.nodes if n.type=="BACKGROUND")
bg.inputs[0].default_value=(.54,.62,.68,1)
bg.inputs[1].default_value=.56
hero_scene.unit_settings.system="METRIC"
hero_scene.render.resolution_x=1000
hero_scene.render.resolution_y=1000
hero_scene.render.resolution_percentage=100
hero_scene.render.engine="BLENDER_EEVEE_NEXT"
hero_scene.render.filepath="//珠小科预览.png"
hero_scene["project"]="珠小科 · 第三人称游戏角色初版"
hero_scene["reference"]="珠小科角色转面设定 C，手工参数化建模"

try:
    bpy.ops.object.select_all(action="DESELECT")
    for obj in model.objects:
        obj.select_set(True)
    result=bpy.ops.export_scene.gltf(filepath=str(ROOT/"assets"/"zhuxiaoke.glb"),export_format="GLB",
        use_selection=True,export_animations=False,export_cameras=False,export_lights=False,export_apply=False)
    assert result=={"FINISHED"}
    bpy.ops.object.select_all(action="DESELECT")
    bpy.data.libraries.write(str(ROOT/"珠小科3D角色初版.blend"),{hero_scene},fake_user=True,compress=True)
    print("Hero built through Blender MCP",len(model.objects),"objects, GLB and editable Blender source saved.")
finally:
    window.scene=previous

