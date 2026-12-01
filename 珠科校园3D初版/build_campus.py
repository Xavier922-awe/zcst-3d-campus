from __future__ import annotations

from collections import Counter
from math import atan2, cos, hypot, pi, radians, sin
from pathlib import Path
import json
import random
import re

import bpy
from mathutils import Vector
from mathutils.geometry import delaunay_2d_cdt

ROOT = Path(__file__).parent
SOURCE = ROOT / "campus-osm.json"
SCENE_NAME = "ZCST · 珠海科技学院"
MAP_ID = 170564706
rng = random.Random(20261130)
data = json.loads(SOURCE.read_text(encoding="utf-8"))["elements"]
nodes = {el["id"]: el for el in data if el["type"] == "node"}
ways = {el["id"]: el for el in data if el["type"] == "way"}

boundary_ids = ways[MAP_ID]["nodes"][:-1]
lon0 = sum(nodes[i]["lon"] for i in boundary_ids) / len(boundary_ids)
lat0 = sum(nodes[i]["lat"] for i in boundary_ids) / len(boundary_ids)
lon_scale = 111319.49 * cos(radians(lat0))
lat_scale = 110747.0

def geo(node):
    return Vector(((node["lon"] - lon0) * lon_scale, (node["lat"] - lat0) * lat_scale))

def outline(node_ids):
    points = []
    for node_id in node_ids:
        if node_id not in nodes:
            return []
        p = geo(nodes[node_id])
        if not points or (p - points[-1]).length > 0.002:
            points.append(p)
    return points

boundary = outline(boundary_ids)
min_x, max_x = min(p.x for p in boundary), max(p.x for p in boundary)
min_y, max_y = min(p.y for p in boundary), max(p.y for p in boundary)
center = Vector(((min_x + max_x) / 2, (min_y + max_y) / 2))
east = Vector((287, -601))

def inside(p, polygon):
    if not polygon:
        return False
    match = False
    for a, b in zip(polygon, polygon[1:] + polygon[:1]):
        if (a.y > p.y) != (b.y > p.y) and p.x < (b.x - a.x) * (p.y - a.y) / (b.y - a.y) + a.x:
            match = not match
    return match

def centroid(points):
    return sum(points, Vector((0, 0))) / len(points)

def winding(points):
    return sum(a.x * b.y - a.y * b.x for a, b in zip(points, points[1:] + points[:1])) / 2

def as_ring(ids):
    if not ids or len(ids) < 4 or ids[0] != ids[-1]:
        return []
    return outline(ids[:-1])

def linked_rings(relation, role):
    pending = [list(ways[m["ref"]]["nodes"]) for m in relation["members"]
               if m["role"] == role and m["type"] == "way" and m["ref"] in ways]
    output = []
    while pending:
        chain = pending.pop()
        while chain[0] != chain[-1]:
            match = next((idx for idx, row in enumerate(pending) if chain[-1] in (row[0], row[-1])), None)
            if match is None:
                break
            part = pending.pop(match)
            if part[-1] == chain[-1]:
                part.reverse()
            chain.extend(part[1:])
        p = as_ring(chain)
        if p:
            output.append(p)
    return output

scene = bpy.context.scene
old = bpy.data.collections.get(SCENE_NAME)
if old:
    for col in [*old.children, old]:
        for ob in list(col.objects):
            bpy.data.objects.remove(ob, do_unlink=True)
        bpy.data.collections.remove(col)
elif bpy.data.filepath or any(ob.name not in {"Cube", "Camera", "Light"} for ob in scene.objects):
    raise RuntimeError("Open an empty unsaved Blender scene before building the campus.")
else:
    for ob in list(scene.objects):
        bpy.data.objects.remove(ob, do_unlink=True)

def collection(name, parent=None):
    col = bpy.data.collections.new(name)
    (parent or scene.collection).children.link(col)
    return col

root = collection(SCENE_NAME)
land = collection("01 · 地面与水系", root)
roads = collection("02 · 道路与步道", root)
buildings = collection("03 · 楼栋与院落", root)
sports = collection("04 · 运动场", root)
trees = collection("05 · 植被", root)
entry = collection("06 · 东门地球仪", root)
cameras = collection("90 · 相机与灯光", root)

def make_material(name, color, roughness=0.8, metallic=0.0):
    mat = bpy.data.materials.get(name) or bpy.data.materials.new(name)
    mat.diffuse_color = (*color, 1)
    mat.use_nodes = True
    bsdf = next(n for n in mat.node_tree.nodes if n.type == "BSDF_PRINCIPLED")
    bsdf.inputs["Base Color"].default_value = (*color, 1)
    bsdf.inputs["Roughness"].default_value = roughness
    bsdf.inputs["Metallic"].default_value = metallic
    return mat

palette = {
    "base": (0.38, 0.45, 0.36), "edge": (0.21, 0.30, 0.24),
    "campus": (0.34, 0.50, 0.32), "grass": (0.38, 0.54, 0.32), "wood": (0.24, 0.38, 0.23),
    "walk": (0.66, 0.62, 0.51), "road": (0.21, 0.25, 0.27), "ring": (0.78, 0.75, 0.61),
    "court": (0.35, 0.53, 0.48), "track": (0.58, 0.26, 0.19), "turf": (0.22, 0.42, 0.25),
    "stripe": (0.83, 0.81, 0.64), "water": (0.12, 0.35, 0.44), "shore": (0.28, 0.48, 0.47),
    "cream": (0.77, 0.70, 0.56), "sand": (0.73, 0.57, 0.43), "brick": (0.51, 0.31, 0.21),
    "concrete": (0.70, 0.72, 0.65), "roof": (0.56, 0.43, 0.31), "roof2": (0.37, 0.40, 0.35),
    "tile": (0.36, 0.28, 0.22), "glass": (0.21, 0.34, 0.39), "trim": (0.86, 0.77, 0.61),
    "trunk": (0.31, 0.21, 0.12), "tree1": (0.19, 0.39, 0.21), "tree2": (0.26, 0.47, 0.25),
    "tree3": (0.34, 0.50, 0.28), "steel": (0.51, 0.61, 0.65), "gold": (0.64, 0.43, 0.12),
    "globe": (0.038, 0.24, 0.60), "globeLand": (0.25, 0.61, 0.35), "globeWarm": (0.78, 0.46, 0.18),
    "globeRing": (0.11, 0.39, 0.72),
}
mats = {k: make_material(k, rgb, 0.42 if k in {"water","glass","globe","steel","globeRing"} else 0.83,
                         0.45 if k == "steel" else 0) for k, rgb in palette.items()}

def mesh(name, vertices, faces, col, material):
    me = bpy.data.meshes.new(name)
    me.from_pydata([tuple(v) for v in vertices], [], faces)
    me.validate()
    me.update()
    ob = bpy.data.objects.new(name, me)
    col.objects.link(ob)
    for item in material if isinstance(material, tuple) else (material,):
        me.materials.append(mats[item])
    return ob

def polygon_mesh(name, outer, inner, z, height, col, material):
    rings = [outer if winding(outer) > 0 else outer[::-1]]
    rings.extend(r if winding(r) < 0 else r[::-1] for r in inner)
    coords, constraints = [], []
    for r in rings:
        offset = len(coords)
        coords.extend(r)
        constraints.extend((offset + i, offset + (i + 1) % len(r)) for i in range(len(r)))
    verts, _, faces, orig_vert, _, _ = delaunay_2d_cdt(coords, constraints, [], 0, 0.0005)
    caps = []
    for face in faces:
        mid = centroid([verts[i] for i in face])
        if inside(mid, outer) and not any(inside(mid, hole) for hole in inner):
            p = [verts[i] for i in face]
            caps.append(tuple(face) if winding(p) > 0 else tuple(reversed(face)))
    if not caps:
        return None
    offset = len(verts)
    pos = centroid(outer)
    all_pos = [(v.x-pos.x, v.y-pos.y, z+height) for v in verts]
    if height:
        all_pos += [(v.x-pos.x, v.y-pos.y, z) for v in verts]
        wall_edges = Counter(tuple(sorted((a,b))) for f in caps for a,b in zip(f, f[1:] + f[:1]))
        walls = [(a+offset,b+offset,b,a) for f in caps for a,b in zip(f,f[1:] + f[:1])
                 if wall_edges[tuple(sorted((a,b)))] == 1]
        all_faces = caps + [tuple(i+offset for i in reversed(face)) for face in caps] + walls
    else:
        all_faces = caps
    ob = mesh(name, all_pos, all_faces, col, material)
    ob.location = (pos.x, pos.y, 0)
    if isinstance(material, tuple):
        for f in ob.data.polygons[:len(caps)]:
            f.material_index = 1
    return ob

def box(name, loc, sizes, col, mat, angle=0.0):
    x,y,z = (s/2 for s in sizes)
    v = [(-x,-y,-z),(x,-y,-z),(x,y,-z),(-x,y,-z),
         (-x,-y,z),(x,-y,z),(x,y,z),(-x,y,z)]
    ob = mesh(name, v, [(3,2,1,0),(4,5,6,7),(0,1,5,4),(1,2,6,5),(2,3,7,6),(3,0,4,7)], col, mat)
    ob.location = loc
    ob.rotation_euler.z = angle
    return ob

def ribbon(name, points, width, z, col, mat):
    if len(points) < 2:
        return None
    vertices, faces = [], []
    for i,p in enumerate(points):
        before = (p-points[i-1]).normalized() if i else (points[1]-p).normalized()
        after = (points[i+1]-p).normalized() if i+1 < len(points) else before
        na, nb = Vector((-before.y,before.x)), Vector((-after.y,after.x))
        normal = (na+nb).normalized()
        if normal.length < 0.1:
            normal = na
        length = width/2 / max(0.55,normal.dot(na))
        vertices.extend([(p.x+normal.x*length,p.y+normal.y*length,z),(p.x-normal.x*length,p.y-normal.y*length,z)])
        if i:
            k=i*2
            faces.append((k-2,k-1,k+1,k))
    return mesh(name, vertices, faces, col, mat)

def disk(name, at, radius, depth, col, mat, segments=40):
    ring = [Vector((at[0]+cos(a*2*pi/segments)*radius,at[1]+sin(a*2*pi/segments)*radius)) for a in range(segments)]
    return polygon_mesh(name, ring, [], at[2], depth, col, mat)

def ellipse_track(name, p):
    if len(p) < 4:
        return
    mid=centroid(p)
    for fraction in (0.80,0.855,0.91,0.965):
        ring=[mid+(v-mid)*fraction for v in p]
        ribbon(name, ring + [ring[0]], .14, .171, sports, "stripe")

span_x, span_y = max_x-min_x, max_y-min_y
points_center = centroid(boundary)
cov_x = sum((p.x-points_center.x)**2 for p in boundary)
cov_y = sum((p.y-points_center.y)**2 for p in boundary)
cov_xy = sum((p.x-points_center.x)*(p.y-points_center.y) for p in boundary)
axis_angle = .5*atan2(2*cov_xy,cov_x-cov_y)
along = Vector((cos(axis_angle),sin(axis_angle)))
across = Vector((-along.y,along.x))
limits = [(min(p.dot(axis) for p in boundary),max(p.dot(axis) for p in boundary))
          for axis in (along,across)]
center = along*((limits[0][0]+limits[0][1])/2)+across*((limits[1][0]+limits[1][1])/2)
board_x = limits[0][1]-limits[0][0]+550
board_y = limits[1][1]-limits[1][0]+530
box("场景底座 · 局部平地", (center.x,center.y,-6), (board_x,board_y,12), land, "base",axis_angle)
polygon_mesh("公开地图校区边界内地面", boundary, [], 0.015, 0, land, "campus")

areas = []
roads_info = []
building_regions = []
stats = Counter()
for way in ways.values():
    tags = way.get("tags", {})
    ids = way.get("nodes", [])
    if not tags or len(ids)<2:
        continue
    points = outline(ids)
    if not points or not any(min_x-110<p.x<max_x+110 and min_y-100<p.y<max_y+100 for p in points):
        continue
    closed = ids[0]==ids[-1] and len(points)>3
    region = points[:-1] if closed else []
    name = tags.get("name",str(way["id"]))
    if region and tags.get("natural") == "water" and inside(centroid(region),boundary):
        polygon_mesh("水体 · "+name,region,[],.057,0,land,"water")
        ribbon("湖岸 · "+name, region+[region[0]],1.4,.062,land,"shore")
        areas.append((region, "water"))
        stats["water"] += 1
    elif region and tags.get("leisure") in {"pitch","track","swimming_pool","golf_course"} and inside(centroid(region),boundary):
        leisure = tags["leisure"]
        sporting = tags.get("sport")
        mat = "track" if leisure=="track" else "water" if leisure=="swimming_pool" else "turf" if sporting=="soccer" or leisure=="golf_course" else "court"
        h = .18 if sporting=="soccer" else .10 if leisure=="track" else .16
        polygon_mesh("场地 · "+name,region,[],h,0,sports,mat)
        if leisure=="track":
            ellipse_track("跑道线 · "+name,region)
        if sporting in {"soccer","tennis","basketball"}:
            mid = centroid(region)
            border = [mid+(p-mid)*.86 for p in region]
            ribbon("场地边线 · "+name,border+[border[0]],.19,h+.027,sports,"stripe")
            if len(border)==4:
                pts = [(border[0]+border[3])/2,(border[1]+border[2])/2]
                ribbon("场地中线 · "+name,pts,.17,h+.028,sports,"stripe")
        areas.append((region,"sports"))
        stats["sports"] += 1
    elif region and (tags.get("landuse") in {"grass","forest"} or tags.get("natural")=="wood") and inside(centroid(region),boundary):
        mat = "grass" if tags.get("landuse")=="grass" else "wood"
        polygon_mesh("树地 · "+name,region,[],.039,0,land,mat)
    highway=tags.get("highway","")
    if highway not in {"residential","service","unclassified","footway","cycleway","path","steps","secondary","primary","primary_link","secondary_link","tertiary","track","pedestrian"}:
        continue
    if not any(inside(p,boundary) or (p-east).length<190 or (min_x-50<p.x<max_x+50 and min_y-35<p.y<min_y+120) for p in points):
        continue
    nominal = {"primary":12,"secondary":8.0,"tertiary":6.8,"primary_link":4.5,"secondary_link":4.5,
               "residential":6.5,"unclassified":5.4,"service":3.6,"pedestrian":4.5,"footway":1.55,
               "cycleway":1.65,"steps":1.6,"path":1.32,"track":2.8}
    pedestrian= highway in {"footway","cycleway","path","steps","pedestrian"}
    lane = tags.get("lanes")
    width = int(lane)*3.1 if lane and lane.isdigit() and not pedestrian else nominal[highway]
    if tags.get("oneway")=="yes" and not lane and highway in {"residential","unclassified"}:
        width *= .66
    way_id=way["id"]
    z=.23+ (way_id%127)*.00015 if pedestrian else .155+(way_id%127)*.00017
    segments=[]
    line=[]
    for p in points:
        if min_x-130<=p.x<=max_x+130 and min_y-120<=p.y<=max_y+125:
            line.append(p)
        elif line:
            segments.append(line)
            line=[]
    if line:
        segments.append(line)
    for segment in segments:
        if len(segment)<2:
            continue
        if tags.get("footway") == "crossing":
            begin,end=segment[0],segment[-1]
            delta=end-begin
            count=max(2,int(delta.length/1.1))
            heading=atan2(delta.y,delta.x)
            for step in range(count):
                q=begin+delta*((step+.5)/count)
                box("斑马线 · "+name,(q.x,q.y,z),(.47,2.45,.018),roads,"stripe",heading)
        elif pedestrian:
            ribbon("步道 · "+name,segment,width,z,roads,"walk")
        else:
            ribbon("路肩 · "+name,segment,width+1.6,.115+(way_id%127)*.0001,roads,"walk")
            ribbon("道路 · "+name,segment,width,z,roads,"road")
        roads_info.append((segment,width,pedestrian))
    stats["roads"]+=1

relation_build = [e for e in data if e["type"]=="relation" and e.get("tags",{}).get("building")]
member_ways = {m["ref"] for rel in relation_build for m in rel["members"] if m["type"]=="way"}
features=[]
for rel in relation_build:
    holes = linked_rings(rel,"inner")
    for outer in linked_rings(rel,"outer"):
        if inside(centroid(outer),boundary):
            features.append((rel,outer,[h for h in holes if inside(centroid(h),outer)]))
for w in ways.values():
    if not w.get("tags",{}).get("building") or w["id"] in member_ways:
        continue
    r=as_ring(w["nodes"])
    if r and inside(centroid(r),boundary):
        features.append((w,r,[]))

aliases={9241371:"明德楼",633679400:"博文楼",1306620026:"至善楼",20125290:"弘毅楼"}
for e, p, holes in features:
    tags=e["tags"]
    use=tags["building"]
    kind=use if use in {"dormitory","roof","construction","university"} else "other"
    fid=e["id"]
    original=tags.get("name")
    title=aliases.get(fid) or original or {"dormitory":"宿舍楼","roof":"有顶构筑物","university":"校园楼栋","other":"校园建筑","construction":"建设中楼栋"}[kind]
    direct=re.fullmatch(r"([0-9]+(?:\.[0-9]+)?)\s*m?",tags.get("height",""))
    levels=re.fullmatch(r"\d+",tags.get("building:levels",""))
    if direct:
        h=float(direct.group(1)); basis="OSM height"
    elif fid==20125294:
        h=31; basis="official 8 floors, estimated metres"
    elif fid==170277511:
        h=17; basis="estimated exterior envelope"
    elif levels and int(levels[0])>0:
        h=int(levels[0])*(3.15 if kind=="dormitory" else 3.8)+.55; basis="OSM levels, estimated metres"
    else:
        nominal={"dormitory":17.5,"roof":3.6,"university":15.4,"other":8.5,"construction":15.4}
        h=nominal[kind]; basis="type estimate"
    facade = ("brick" if kind=="dormitory" and fid%4==0 else "sand" if kind=="dormitory" else
              "concrete" if fid in {20125294,170277511} or kind=="construction" else "cream")
    top = "tile" if "国学院" in title else "roof2" if kind=="dormitory" and fid%3==0 else "roof"
    if fid in {20125294,170277511}:
        top="roof2"
    ob = polygon_mesh(title+" · "+str(fid),p,holes,.04,h,buildings,(facade,top))
    if ob is None:
        raise RuntimeError("failed building "+str(fid))
    ob["osm_id"]=fid
    ob["osm_type"]=e["type"]
    ob["height_basis"]=basis
    ob["height_m"]=round(h,2)
    if original:
        ob["osm_name"]=original
    ob["courtyards"]=len(holes)
    building_regions.append(p)
    stats["buildings"]+=1
    stats["relation_blocks"]+= e["type"]=="relation"
    stats["courtyards"]+=len(holes)
    stats[basis]+=1
    if kind!="roof" and h>7:
        bands = []
        loops = [p if winding(p)>0 else p[::-1]]
        # Strip windows on long walls, built as a single mesh per building.
        for loop in loops:
            for a,b in zip(loop,loop[1:]+loop[:1]):
                vec=b-a
                if vec.length<9:
                    continue
                delta=vec.normalized()
                normal=Vector((delta.y,-delta.x))*.055
                nlevels=min(8,max(2,int(h/3.3)))
                for j in range(nlevels):
                    z=1.65+j*(h-2.2)/nlevels
                    if z+1.05>=h-.56:
                        continue
                    for k in range(max(1,int(vec.length/6.3))):
                        count=max(1,int(vec.length/6.3))
                        mid=a+normal+vec*((k+.5)/count)
                        l=mid-delta*1.25;r=mid+delta*1.25
                        bands.append([(l.x,l.y,z),(r.x,r.y,z),(r.x,r.y,z+1.05),(l.x,l.y,z+1.05)])
        if bands:
            mesh(title+" · 窗带 "+str(fid),[v for part in bands for v in part],
                 [tuple(range(i,i+4)) for i in range(0,len(bands)*4,4)],buildings,"glass")

def distance_to_line(p,a,b):
    vec=b-a
    t=max(0.,min(1.,(p-a).dot(vec)/max(.001,vec.length_squared)))
    return (p-a-vec*t).length

obstacles = [(p,(min(v.x for v in p),min(v.y for v in p),max(v.x for v in p),max(v.y for v in p)))
             for p in building_regions+[region for region,kind in areas]]
road_edges=[(a,b,width) for line,width,_ in roads_info for a,b in zip(line,line[1:])]

def free(p, padding=2.0):
    if not inside(p,boundary) or (p-east).length<40:
        return False
    for ring,(x1,y1,x2,y2) in obstacles:
        if x1-padding<p.x<x2+padding and y1-padding<p.y<y2+padding and (
          inside(p,ring) or any(distance_to_line(p,a,b)<padding for a,b in zip(ring,ring[1:]+ring[:1]))):
            return False
    for a,b,width in road_edges:
        d=width/2+padding
        if min(a.x,b.x)-d<p.x<max(a.x,b.x)+d and min(a.y,b.y)-d<p.y<max(a.y,b.y)+d and distance_to_line(p,a,b)<d:
            return False
    return True

def primitive(typ,name,loc,col,mat,**kwargs):
    getattr(bpy.ops.mesh,"primitive_"+typ+"_add")(location=loc,**kwargs)
    ob=bpy.context.object
    ob.name=name
    for c in list(ob.users_collection):
        c.objects.unlink(ob)
    col.objects.link(ob)
    ob.data.materials.append(mats[mat])
    return ob

trunks=[]
crowns=[]
trunks.append(primitive("cylinder","行道树模板树干",(0,0,0),trees,"trunk",vertices=6,radius=.21,depth=2.8))
for mat in ("tree1","tree2","tree3"):
    crowns.append(primitive("ico_sphere","行道树模板树冠",(0,0,0),trees,mat,subdivisions=2,radius=1.85))
def instance(name,geometry,position,size):
    o=bpy.data.objects.new(name,geometry)
    trees.objects.link(o)
    o.location=position
    o.scale=size

placed=[]
def tree(p):
    if not free(p) or any((other-p).length_squared<34 for other in placed):
        return
    placed.append(p)
    scale=rng.uniform(.85,1.6)
    index=len(placed)
    instance(f"植被_{index:03d}_干",trunks[0].data,(p.x,p.y,1.4*scale),(scale,)*3)
    instance(f"植被_{index:03d}_冠",rng.choice(crowns).data,(p.x,p.y,3.5*scale),(scale,scale,scale*1.15))

for line,width,ped in roads_info:
    if ped:
        continue
    for a,b in zip(line,line[1:]):
        length=(b-a).length
        if length<15:
            continue
        delta=(b-a).normalized()
        lateral=Vector((-delta.y,delta.x))
        n=max(1,int(length/23))
        for i in range(n):
            q=a+delta*(i+.63)*length/n
            for sign in (-1,1):
                tree(q+lateral*sign*(width/2+4.4))
for i in range(450):
    p=Vector((rng.uniform(min_x,max_x),rng.uniform(min_y,max_y)))
    if p.y>430 or rng.random()>.75:
        tree(p)
for ob in trunks+crowns:
    bpy.data.objects.remove(ob,do_unlink=True)
stats["trees"]=len(placed)

# The east entrance marker is a manual exterior approximation from the school photograph.
disk("东门地球仪 · 圆形花池",(*east,.13),9.7,.28,entry,"trim")
disk("东门地球仪 · 草池",(*east,.41),9.1,.12,entry,"grass")
disk("东门地球仪 · 银色基座",(*east,.53),5.1,2.18,entry,"steel")
disk("东门地球仪 · 顶板",(*east,2.69),5.27,.26,entry,"concrete")
disk("东门地球仪 · 球体支座",(*east,2.95),.78,1.82,entry,"steel",24)
globe_z=7.38
globe_radius=3.32
globe=primitive("uv_sphere","东门地球仪 · 蓝色球体",(*east,globe_z),entry,"globe",
                segments=48,ring_count=24,radius=globe_radius)
for face in globe.data.polygons:
    face.use_smooth=True

# Spherical color patches express the globe at game-asset scale.
def spherical(lon,lat,r):
    lon,lat=radians(lon),radians(lat)
    return (east.x+r*cos(lat)*cos(lon),east.y+r*cos(lat)*sin(lon),globe_z+r*sin(lat))
landmarks=[
 ("欧亚色块",[(-132,28),(-129,49),(-101,62),(-74,56),(-50,70),(-15,59),(23,47),(38,32),(18,19),(-10,18),(-32,39),(-60,29),(-88,33),(-111,24)],"globeLand"),
 ("非洲色块",[(-111,29),(-88,28),(-67,15),(-71,-3),(-85,-32),(-100,-35),(-111,-17),(-123,5)],"globeWarm"),
 ("澳洲色块",[(0,-13),(17,-6),(40,-15),(46,-27),(29,-42),(8,-42),(-8,-29)],"globeWarm"),
 ("美洲色块",[(75,66),(103,69),(132,58),(132,43),(112,33),(116,19),(102,12),(92,35),(81,43)],"globeLand"),
 ("南美色块",[(110,11),(142,-2),(155,-18),(142,-43),(126,-50),(116,-29),(108,-7)],"globeWarm")
]
for name, shape, mat in landmarks:
    angles=[Vector(v) for v in shape]
    borders=[(j,(j+1)%len(angles)) for j in range(len(angles))]
    uv,_,tri,_,_,_=delaunay_2d_cdt(angles,borders,[],1,.0001)
    verts=[];faces=[]
    for tri_indices in tri:
        a,b,c=(uv[j] for j in tri_indices)
        # Subdivide spherical triangles so each patch follows the sphere, with no long chord.
        cuts=max(3,int(max((a-b).length,(a-c).length,(b-c).length)/5))
        rows=[]
        for i in range(cuts+1):
            row=[]
            for j in range(cuts+1-i):
                q=a+(b-a)*(i/cuts)+(c-a)*(j/cuts)
                row.append(len(verts)); verts.append(spherical(q.x,q.y,globe_radius+.035))
            rows.append(row)
        for i in range(cuts):
            for j in range(cuts-i):
                faces.append((rows[i][j],rows[i+1][j],rows[i][j+1]))
                if j<cuts-i-1:
                    faces.append((rows[i+1][j],rows[i+1][j+1],rows[i][j+1]))
    patch=mesh("东门地球仪 · "+name,verts,faces,entry,mat)
    for f in patch.data.polygons:
        f.use_smooth=True

def globe_band(name,incline,azimuth):
    tilt,yaw=radians(incline),radians(azimuth)
    eu=Vector((cos(yaw),sin(yaw),0))
    ev=Vector((-sin(yaw)*cos(tilt),cos(yaw)*cos(tilt),sin(tilt)))
    n=eu.cross(ev)
    vc=Vector((east.x,east.y,globe_z))
    verts=[]; faces=[]
    for i in range(96):
        a=2*pi*i/96
        radial=eu*cos(a)+ev*sin(a)
        for rad,dz in [(4.50,-.25),(4.68,-.25),(4.68,.25),(4.50,.25)]:
            verts.append(vc+radial*rad+n*dz)
    for i in range(96):
        for j in range(4):
            faces.append((i*4+j,((i+1)%96)*4+j,((i+1)%96)*4+(j+1)%4,i*4+(j+1)%4))
    ob=mesh(name,verts,faces,entry,("steel","globeRing"))
    for i,f in enumerate(ob.data.polygons):
        f.material_index=1 if i%4 in (1,3) else 0
        f.use_smooth=True
globe_band("东门地球仪 · 外环",31,13)
globe_band("东门地球仪 · 斜环",-36,27)
landmark_origin=Vector((east.x,east.y,.12))
for ob in list(entry.objects):
    ratio=.49 if "花池" in ob.name or "草池" in ob.name else .65
    ob.location=landmark_origin+(ob.location-landmark_origin)*ratio
    ob.scale*=ratio

def palm(location, height, seed):
    rnd=random.Random(seed)
    x,y=location
    primitive("cylinder","东门 · 棕榈树干",(x,y,height/2),entry,"trunk",vertices=9,radius=.21,depth=height)
    verts, faces=[],[]
    for i in range(9):
        theta=(i/9)*2*pi+rnd.uniform(-.2,.2)
        length=rnd.uniform(1.9,3.2)
        dx,dy=cos(theta),sin(theta)
        for j in range(7):
            t=j/6
            xx,yy=x+dx*t*length,y+dy*t*length
            hp=height+sin(pi*t)*1.03-t*.67
            wide=.49*sin(pi*t)**.85
            verts.extend([(xx-dy*wide,yy+dx*wide,hp-.13),(xx,yy,hp+.11),(xx+dy*wide,yy-dx*wide,hp-.13)])
            if j:
                k=len(verts)-3
                faces.extend([(k-3,k,k+1,k-2),(k-2,k+1,k+2,k-1)])
    mesh("东门 · 棕榈叶",verts,faces,entry,"tree2")
for idx,(dx,dy) in enumerate([(-19,21),(-28,26),(-39,32),(-47,35),(-23,-9),(-35,-3),(-47,3)]):
    direction=1 if idx<4 else -1
    for step in range(1,5):
        p=east+Vector((dx,dy+direction*step*5))
        if all(distance_to_line(p,a,b)>w/2+2.3 for a,b,w in road_edges):
            palm(p,4.25+idx%3*.6,120+idx)
            break

def camera(name,target,offset,scale):
    data = bpy.data.cameras.new(name)
    obj = bpy.data.objects.new(name,data)
    cameras.objects.link(obj)
    obj.location=Vector(target)+Vector(offset)
    obj.rotation_euler=(Vector(target)-obj.location).to_track_quat("-Z","Y").to_euler()
    data.type="ORTHO"; data.ortho_scale=scale; data.clip_end=16000
    return obj

overview=camera("全校鸟瞰",(center.x,center.y,0),(-across.x*1900,-across.y*1900,3120),board_x*1.06)
detail=camera("东门地球仪近景",(east.x-5,east.y+1,3),(31,-33,18),43)
plan=camera("全校正北俯视",(center.x,center.y,0),(0,0,4900),3680)
plan.rotation_euler=(0,0,0)
scene.camera=overview
sun_data=bpy.data.lights.new("日光","SUN")
sun_data.energy=2.9
sun_data.angle=radians(8)
sun=bpy.data.objects.new("日光",sun_data)
cameras.objects.link(sun)
sun.rotation_euler=(radians(23),radians(-33),radians(-25))
scene.world=bpy.data.worlds.new("浅灰蓝环境")
scene.world.use_nodes=True
bg=next(n for n in scene.world.node_tree.nodes if n.type=="BACKGROUND")
bg.inputs[0].default_value=(.41,.50,.60,1)
bg.inputs[1].default_value=.38
scene.unit_settings.system="METRIC"
scene.unit_settings.length_unit="METERS"
scene.render.engine="BLENDER_EEVEE_NEXT"
scene.render.resolution_x=1920
scene.render.resolution_y=1120
scene.render.resolution_percentage=100
scene.render.image_settings.file_format="PNG"
scene.render.film_transparent=False
scene.render.filepath="//全校鸟瞰.png"
scene.view_settings.view_transform="AgX"
scene["project"]="珠海科技学院校园外景初版"
scene["coordinates"]="Local equirectangular metres, +X east, +Y north"
scene["origin_lon"]=lon0
scene["origin_lat"]=lat0
scene["source"]="© OpenStreetMap contributors · https://www.openstreetmap.org/copyright"
scene["approximation"]="Ground is flat; unverified elevations, facades, vegetation and globe exterior are approximations."
scene["east_globe_basis"]="Approximate position within east entrance median, exterior referenced from https://zsb.zcst.edu.cn/2026/0617/c4470a192688/page.htm"
scene["campus_stats"]=json.dumps(stats,ensure_ascii=False)
txt=bpy.data.texts.get("校园初版 · 数据与说明") or bpy.data.texts.new("校园初版 · 数据与说明")
txt.clear()
txt.write("珠海科技学院校园外景初版\n\n建筑与道路：© OpenStreetMap contributors（ODbL）\nhttps://www.openstreetmap.org/copyright\n\n东门参考：珠海科技学院招生网实拍。\nhttps://zsb.zcst.edu.cn/2026/0617/c4470a192688/page.htm\n\n平地、楼高估算、外立面、植被、道路宽度与地球仪均用于游戏概念原型。\n")
for ob in bpy.context.selected_objects:
    ob.select_set(False)
bpy.context.view_layer.update()
for screen in bpy.data.screens:
    for area in screen.areas:
        if area.type=="VIEW_3D":
            space=area.spaces.active
            space.clip_end=15000
            space.region_3d.view_perspective="ORTHO"
            space.region_3d.view_rotation=overview.rotation_euler.to_quaternion()
            space.region_3d.view_location=(center.x,center.y,0)
            space.region_3d.view_distance=3580
            space.overlay.show_floor=False
            space.overlay.show_axis_x=False
            space.overlay.show_axis_y=False
            space.shading.color_type="MATERIAL"
            space.shading.show_cavity=True
blend=ROOT/"珠海科技学院全校园初版.blend"
prefs=bpy.context.preferences.filepaths
backup_count=prefs.save_version
try:
    prefs.save_version=0
    bpy.ops.wm.save_as_mainfile(filepath=str(blend),compress=True)
finally:
    prefs.save_version=backup_count
print("Campus built through Blender:",json.dumps(stats,ensure_ascii=False))
print("Bounds:",round(span_x),round(span_y),"m")

