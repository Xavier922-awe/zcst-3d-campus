"""Run with system Python. Native-pixel rectifications + repeatable metric PBR sheets.
Blender imports only materials() and export_glb(); no third-party Blender add-ons.
"""
from pathlib import Path
import json
import numpy as np

ROOT = Path(__file__).resolve().parent
OUT = ROOT / 'renders_stage1' / 'facades'
REF = ROOT / '参考资料'
SCALE = {'library': (2.4, 1.6), 'brick': (2.4, 1.6), 'tile': (2.4, 1.6)}


def rectify(image, quad, repairs=()):
    """Clockwise original pixels after EXIF. Repair tuples are dst x,y,w,h and donor x,y."""
    from PIL import Image
    q = np.array(quad, float)
    edges = np.linalg.norm(q-np.roll(q, -1, axis=0), axis=1)
    w, h = np.ceil(np.maximum(edges[:2], edges[2:])).astype(int)
    system = []
    for (x,y), (u,v) in zip([(0,0),(w,0),(w,h),(0,h)], q):
        system.extend([[x,y,1,0,0,0,-u*x,-u*y],[0,0,0,x,y,1,-v*x,-v*y]])
    transform = np.linalg.solve(system, q.ravel())
    out = image.transform((w,h), Image.Transform.PERSPECTIVE, transform, Image.Resampling.BICUBIC)
    for x,y,dx,dy,s,t in repairs:
        out.paste(out.crop((s,t,s+dx,t+dy)), (x,y))
    return out, transform.tolist()


def sheet(key, patch, gain, seed, folder=OUT, size=(1536,1024)):
    """Rebuild mortar below source resolution. Values are visual estimates, not scans."""
    from PIL import Image
    from scipy.ndimage import gaussian_filter
    rng = np.random.default_rng(seed)
    w,h = size
    source = np.array(patch, dtype=float)
    tone = np.median(source, axis=(0,1))*gain
    if key=='mingde':
        # Neutralize the low sun in 18.jpg against the diffuse terracotta sample.
        tone=.42*tone+.58*np.array([176,98,76])
    # Mirror clean local material samples to avoid a seam or repeated full windows.
    residual = source - gaussian_filter(source,(5,5,0))
    mirror = np.concatenate([residual,residual[::-1]],axis=0)
    mirror = np.concatenate([mirror,mirror[:,::-1]],axis=1)
    repeats = np.ceil(np.array([h,w])/np.array(mirror.shape[:2])).astype(int)
    tex = np.tile(mirror,(*repeats,1))[:h,:w]
    y,x = np.indices((h,w))
    cols,rows = (40,32) if key=='tile' else (10,20)
    fy = y*rows/h
    fx = x*cols/w + (0 if key=='tile' else (fy.astype(int)%2)*.5)
    joint = np.minimum(np.abs((fx+.5)%1-.5)*w/cols,np.abs((fy+.5)%1-.5)*h/rows)
    edge = np.clip((joint-.7)/2.5,0,1)
    variation = rng.normal(0,4,(rows,cols))[fy.astype(int),fx.astype(int)%cols]
    detail = np.clip(tex,-22,22)+rng.normal(0,1.6,(h,w,1))
    color = tone + detail + variation[...,None]
    color += (1-edge[...,None]) * (-19 if key=='tile' else 15)
    height = gaussian_filter(edge*.52+detail.mean(2)*.006,.9,mode='wrap')
    dy,dx = np.gradient(height)
    normals = np.stack([-dx,dy,np.ones_like(dx)],axis=2)
    normals /= np.linalg.norm(normals,axis=2,keepdims=True)
    rough = np.clip((.58 if key=='tile' else .81)+variation*.005+detail.mean(2)*.002,.3,.98)
    ao = .8+.2*edge
    for name,arr in {'BaseColor':color,'Normal':(normals+1)*127.5,
                     'Roughness':rough*255,'AO':ao*255,
                     'ORM':np.stack([ao,rough,np.zeros_like(ao)],2)*255}.items():
        Image.fromarray(np.clip(arr,0,255).round().astype('uint8')).save(folder/f'{key}_{name}.png')


def main():
    from PIL import Image,ImageOps,ImageDraw,ImageFont
    OUT.mkdir(parents=True,exist_ok=True)
    # Source coordinates are in the actual archive, never resized preview pixels.
    specs = {
        'wing': ('05.jpg',[(1408,2032),(2028,2051),(2028,2207),(1408,2185)],[]),
        'tower': ('05.jpg',[(2208,1648),(2593,1648),(2595,2150),(2209,2150)],[]),
        'entrance': ('*正面广场与台阶.jpg',[(292,235),(904,193),(919,498),(290,495)],[]),
        'canopy': ('停车场看向新饭大门.jpg',[(3361,2251),(4280,2195),(4280,2327),(3361,2361)],[]),
        'bay': ('停车场看向新饭大门.jpg',[(3491,2551),(4034,2551),(4017,2764),(3479,2747)],[(20,166,78,38,165,166)]),
        'porch': ('*斜柱门廊*.jpg',[(20,448),(904,202),(913,265),(20,462)],[]),
    }
    cache, rect, meta = {},{},{}
    for name,(pattern,quad,repairs) in specs.items():
        p=next(REF.rglob(pattern))
        if p not in cache:
            cache[p]=ImageOps.exif_transpose(Image.open(p)).convert('RGB')
        im=cache[p]
        if quad is None:
            quad=[(0,0),(im.width,0),(im.width,im.height),(0,im.height)]
        rect[name],matrix=rectify(im,quad,repairs)
        rect[name].save(OUT/f'{name}_rectified.png')
        meta[name]=dict(source=str(p.relative_to(ROOT)),quad=quad,inverse_h=matrix,repairs=repairs)
    # Isolate opaque strips. Keep reflected sky, glazing, cars and people out of albedo.
    sheet('library',rect['wing'].crop((3,4,46,145)),.96,11)
    sheet('brick',rect['bay'].crop((253,9,300,183)),2.10,12)
    sheet('tile',rect['canopy'].crop((8,7,907,111)),1.05,13)
    # Preserve the photographed banding and tile pattern on the actual exposed faces.
    rect['wing'].crop((4,3,44,145)).save(OUT/'pier_BaseColor.png')
    rect['canopy'].crop((7,7,908,110)).save(OUT/'fascia_BaseColor.png')
    sign=Image.new('RGB',(2048,384),(117,23,29))
    draw=ImageDraw.Draw(sign)
    font=ImageFont.truetype('C:/Windows/Fonts/msyhbd.ttc',290)
    for i,char in enumerate('膳香园'):
        draw.text((560+i*464,178),char,font=font,fill=(255,237,189),anchor='mm')
    sign.save(OUT/'sign.png')
    (OUT/'calibration.json').write_text(json.dumps(dict(planes=meta,repeat_m=SCALE,
        color_space='BaseColor sRGB, all data maps linear',sign='重排字样，非原字体复刻'),ensure_ascii=False,indent=2),'utf8')


TEACH_DIR = ROOT/'renders_stage2'/'facades'
TEACH = {'mingde':(9241371,6), 'bowen':(633679400,5),
         'zhishan':(1306620026,4), 'minxue':(1306620025,5)}


def footprint(key):
    """Exact projected outer ring and OSM courtyards, without centroid shifts."""
    import shapely as sh
    import math
    osm_id,_=TEACH[key]
    data=json.loads((ROOT.parent/'珠科校园3D初版/campus-osm.json').read_text('utf8'))['elements']
    sx=111319.49*math.cos(math.radians(22.055417480487804))
    nodes={e['id']:((e['lon']-113.39896452439022)*sx,(e['lat']-22.055417480487804)*110747)
           for e in data if e['type']=='node'}
    ways={e['id']:e for e in data if e['type']=='way'}
    obj=next(e for e in data if e['id']==osm_id and e['type']!='node')
    rings={'outer':[], 'inner':[]}
    for member in obj.get('members',[dict(role='outer',ref=osm_id)]):
        ring=[nodes[i] for i in ways[member['ref']]['nodes']]
        assert ring[0]==ring[-1]
        rings[member['role']].append(ring)
    assert len(rings['outer'])==1
    polygon=sh.Polygon(rings['outer'][0],rings['inner'])
    assert polygon.is_valid
    return sh.orient_polygons(polygon)


def prepare_teaching():
    from PIL import Image,ImageOps
    import shapely as sh
    TEACH_DIR.mkdir(parents=True,exist_ok=True)
    # (projected view, opaque donor area, neutral daylight gain). No glazing in the donors.
    samples={
        'mingde':('18.jpg',[(112,201),(355,184),(355,225),(112,231)],[(310,188),(341,188),(341,192),(310,192)],1.04),
        'bowen':('19.jpg',[(251,105),(287,102),(287,184),(251,186)],[(268,104),(286,106),(286,125),(268,124)],.96),
        'zhishan':('20.jpg',[(52,215),(278,181),(278,245),(52,251)],[(351,194),(362,195),(361,226),(351,225)],.94),
        'minxue':('22.jpg',[(103,213),(227,209),(225,268),(102,279)],[(303,217),(324,216),(324,245),(303,246)],1.12),
        'ivory':('18.jpg',[(376,166),(580,175),(580,218),(377,221)],[(378,172),(406,172),(406,211),(378,211)],1.12),
        'tower':('02.jpg',[(3379,1189),(3554,1183),(3554,1517),(3379,1517)],[(3494,1191),(3550,1188),(3550,1293),(3494,1296)],.93),
    }
    log={}
    # The east-facing identification walls are legible in the paired stills.
    # Coordinates refer to native 1706 x 1279 frames after EXIF correction.
    field=ROOT.parent/'实地图片'
    panels={
        'mingde':('微信图片_20261202180237_94_387.jpg',[(392,415),(1184,254),(1159,913),(335,1013)]),
        'bowen':('微信图片_20261202180232_90_387.jpg',[(216,420),(1470,446),(1512,668),(198,651)]),
        'zhishan':('微信图片_20261202180230_87_387.jpg',[(962,411),(1302,416),(1341,625),(969,621)])}
    for key,(filename,rect) in panels.items():
        panel,inv=rectify(ImageOps.exif_transpose(Image.open(field/filename)).convert('RGB'),rect)
        panel.save(TEACH_DIR/(key+'_sign.png'))
        log[key+'_sign']=dict(source=filename,quad=rect,inverse_h=inv)
    # Overcast 70bfd2 frame 3_10: clear solid brick pier left of the stair openings.
    frame=TEACH_DIR.parent/'video_frames'/'3_10.png'
    if frame.exists():
        samples['bowen']=(str(frame),[(217,6),(571,43),(611,628),(219,661)],
                          [(230,133),(278,137),(281,313),(230,310)],1.08)
    for seed,(name,(file,quad,src,gain)) in enumerate(samples.items()):
        im=ImageOps.exif_transpose(Image.open(REF/file)).convert('RGB')
        view,transform=rectify(im,quad)
        view.save(TEACH_DIR/(name+'_rectified.png'))
        patch,_=rectify(im,src)
        sheet(name,patch,gain,seed+31,TEACH_DIR)
        log[name]=dict(source=file,quad=quad,donor=src,inverse_h=transform)
    for key in TEACH:
        poly=footprint(key)
        rings=[list(r.coords)[:-1] for r in [poly.exterior,*poly.interiors]]
        triangles=sh.constrained_delaunay_triangles(poly)
        assert sh.symmetric_difference(sh.union_all(list(triangles.geoms)),poly).area<1e-6
        tris=[list(sh.orient_polygons(t).exterior.coords)[:-1] for t in triangles.geoms]
        (TEACH_DIR/(key+'.json')).write_text(json.dumps(dict(rings=rings,triangles=tris)),encoding='utf8')
    (TEACH_DIR/'sources.json').write_text(json.dumps(log,indent=2),encoding='utf8')


def materials(teaching=None,stage3=None,dorm=False,p0=False):
    import bpy
    result={}
    folder=P0/'facades' if p0 else S4/'facades' if dorm else S3/"facades" if stage3 else TEACH_DIR if teaching else OUT
    def flat(key,color,rough=.7,metal=0):
        m=bpy.data.materials.new(key)
        result[key]=m
        m.use_nodes=True
        bs=next(n for n in m.node_tree.nodes if n.type=='BSDF_PRINCIPLED')
        bs.inputs['Base Color'].default_value=(*color,1)
        bs.inputs['Roughness'].default_value=rough
        bs.inputs['Metallic'].default_value=metal
        return m.node_tree,bs

    def texture(tree,name,data=False):
        node=tree.nodes.new('ShaderNodeTexImage')
        p1=(teaching=='mingde' and name=='mingde_BaseColor') or (stage3 and stage3[0]=='huide_east' and name=='clay_BaseColor')
        node.image=bpy.data.images.load(str((P1 if p1 else folder)/(name+'.png')),check_existing=True)
        if data:
            node.image.colorspace_settings.name='Non-Color'
        return node.outputs['Color']

    for key in (stage3[1] if stage3 else [teaching,'ivory','tower'] if teaching else [*SCALE,'pier','fascia']):
        source={'pier':'library','fascia':'tile'}.get(key,key)
        tree,bs=flat(key,(1,1,1))
        link=tree.links.new
        link(texture(tree,key+'_BaseColor'),bs.inputs['Base Color'])
        nm=tree.nodes.new('ShaderNodeNormalMap')
        link(texture(tree,source+'_Normal',True),nm.inputs['Color'])
        link(nm.outputs[0],bs.inputs['Normal'])
        split=tree.nodes.new('ShaderNodeSeparateColor')
        link(texture(tree,source+'_ORM',True),split.inputs[0])
        link(split.outputs[1],bs.inputs['Roughness'])
        link(split.outputs[2],bs.inputs['Metallic'])
        group=bpy.data.node_groups.get('glTF Material Output')
        if not group:
            group=bpy.data.node_groups.new('glTF Material Output','ShaderNodeTree')
            group.interface.new_socket(name='Occlusion',in_out='INPUT',socket_type='NodeSocketFloat')
        g=tree.nodes.new('ShaderNodeGroup')
        g.node_tree=group
        link(split.outputs[0],g.inputs['Occlusion'])
    if stage3:
        if (folder/(stage3[0]+'_sign.png')).exists():
            tree,bs=flat('sign',(1,1,1))
            tree.links.new(texture(tree,stage3[0]+'_sign'),bs.inputs['Base Color'])
        for name,rgb in {'ivory':(.89,.84,.74),'white':(.93,.94,.93),'oak':(.33,.095,.034),
                         'timber':(.17,.052,.024),'green':(.041,.245,.113),'jade':(.049,.14,.14),
                         'gold':(.94,.57,.046),'cobalt':(.016,.24,.72),'black':(.014,.018,.024),
                         'scarlet':(.79,.027,.019),'leaf':(.026,.40,.085),'grey':(.31,.36,.39)}.items():
            flat(name,rgb,.62)
    elif not teaching:
        tree,bs=flat('sign',(1,1,1))
        tree.links.new(texture(tree,'sign'),bs.inputs['Base Color'])
    for key,color,rough,metal in [
        ('图馆_清水混凝土PBR',(.79,.76,.69),.69,0),('图馆_花岗岩台基PBR',(.40,.42,.43),.64,0),
        ('图馆_深灰铝框',(.036,.046,.055),.29,.58),('图馆_银灰幕墙框',(.56,.60,.61),.32,.55),
        ('图馆_室内暗影',(.042,.064,.078),.88,0),('图馆_退台屋面',(.41,.42,.41),.91,0),
        ('图馆_迎新红毯',(.53,.023,.024),.88,0),('bronze',(.47,.32,.14),.26,.72)]:
        flat(key,color,rough,metal)
    _,glass=flat('外景 · 通透蓝幕墙窗_Emissive_Window',(.135,.235,.265),.11,.12)
    glass.inputs['Transmission Weight'].default_value=.45
    glass.inputs['IOR'].default_value=1.48
    if stage3:
        glass.inputs['Transmission Weight'].default_value=.15
    elif teaching:
        glass.inputs['Transmission Weight'].default_value=.13
        glass.inputs['Base Color'].default_value=(.09,.165,.215,1)
        if teaching in ('mingde','bowen','zhishan'):
            tree,bs=flat('sign',(1,1,1))
            tree.links.new(texture(tree,teaching+'_sign'),bs.inputs['Base Color'])
        flat('porcelain',(.88,.835,.734),.68)
        flat('balustrade',(.34,.38,.39),.36,.58)
        flat('stairwell',(.06,.125,.18),.14,.18)
    else:
        result['图馆_红砖PBR']=result.pop('library')
    if stage3 and stage3[0]=='jiufan_canteen':
        flat('mahogany',(.185,.055,.029),.57)
        flat('soffit',(.46,.32,.235),.62)
        _,bs=flat('mint_glass',(.18,.73,.60),.19)
        bs.inputs['Alpha'].default_value=.60
        bs.inputs['Transmission Weight'].default_value=.24
        result['mint_glass'].surface_render_method='BLENDED'
        glass.inputs['Base Color'].default_value=(.046,.188,.205,1)
        tree,bs=flat('shop',(1,1,1))
        tex=tree.nodes.new('ShaderNodeTexImage')
        tex.image=bpy.data.images.load(str(P1/'mcdonalds_sign.png'),check_existing=True)
        tree.links.new(tex.outputs[0],bs.inputs['Base Color'])
    if stage3 and stage3[0]=='youyong_guan':flat('pool_clay',(.48,.109,.064))
    if stage3 and stage3[0]=='huide_east':
        flat('sage',(.28,.68,.48),.68)
    if not teaching and not dorm and (not stage3 or stage3[0]=='jiufan_canteen'):
        flat('踏面',(.61,.576,.51))
        flat('踢面',(.25,.23,.206))
        flat('防滑',(.048,.045,.042))
        flat('拉丝钢',(.6,.63,.65),.27,.78)
    return result


def entry_flight(arch,origin,u,n,width,count,run,high,low,carpet=False,ramp=0):
    # Origin is the upper landing edge. Use one rake for parapets and rails.
    import bmesh
    from mathutils import Vector
    box=arch.add_box
    span=count*run
    fall=(high-low)/count
    def rake(p,w,d,z0,z1,h,mat):
        verts=bmesh.ops.create_cube(arch.bm,size=1)['verts']
        for v in verts:
            x,y,z=v.co
            v.co=p+u*(w*x)+n*(d*y)+Vector((0,0,z0+(z1-z0)*(y+.5)+h*(z+.5)))
            for f in v.link_faces:f.material_index=arch.mat_idx[mat]
        if u.cross(n).z<0:
            for f in {f for v in verts for f in v.link_faces}:f.normal_flip()
    for j in range(count):
        z=high-j*fall
        p=origin+n*((j+.5)*run)
        box(p,u,n,width,run,z-.023,0,'踢面')
        box(p,u,n,width,run,.023,z-.023,'踏面')
        box(p+n*(run/2-.0225),u,n,width,.045,.02,z-.013,'防滑',.006)
        if carpet:
            box(p,u,n,6.2,run,.013,z+.008,'图馆_迎新红毯')
            box(p+n*(run/2+.003),u,n,6.2,.008,fall+.002,z-fall+.019,'图馆_迎新红毯')
    for side in (-1,1):
        p=origin+u*(side*(width/2-.16))+n*span/2
        rake(p,.3,span,high-.25,low-.25,.46,'踢面')
        rake(p,.34,span,high+.21,low+.21,.055,'踏面')
        for h in (.68,.99):rake(p,.055,span,high+h,low+h,.05,'拉丝钢')
        num=max(2,int(span/1.25)+1)
        for j in range(num+1):
            t=.04+.92*j/num
            box(p+n*(span*(t-.5)),u,n,.052,.052,.76,high+(low-high)*t+.26,'拉丝钢')
    if ramp:
        # Ramp parallel to the shopfront, inside the surveyed parcel.
        center=origin+u*ramp+n*(span+.94)
        u,n=n,u
        length=max(5,(high-low)*14)
        rake(center,1.82,length,low-.08,high-.08,.08,'踏面')
        # Closed side skirts and a level turning platform back to the doorway.
        for side in (-1,1):
            wall=center+u*side*.87
            verts=bmesh.ops.create_cube(arch.bm,size=1)['verts']
            for v in verts:
                x,y,z=v.co
                level=low+(high-low)*(y+.5)
                v.co=wall+u*(x*.08)+n*(length*y)+Vector((0,0,level*(z+.5)))
                for f in v.link_faces:f.material_index=arch.mat_idx['踢面']
            if u.cross(n).z<0:
                for f in {f for v in verts for f in v.link_faces}:f.normal_flip()
        landing=center+n*(length/2+.93)-u*(span/2+.015)
        box(landing,u,n,span+1.85,1.86,high-.024,0,'踢面')
        box(landing,u,n,span+1.85,1.86,.024,high-.001,'踏面')
        for side in (-1,1):
            p=center+u*side*.86
            rake(p,.09,length,low,high,.08,'防滑')
            for h in (.68,.96):rake(p,.055,length,low+h,high+h,.05,'拉丝钢')
            for j in range(6):
                t=.02+.96*j/5
                box(p+n*(length*(t-.5)),u,n,.05,.05,.98,low+(high-low)*t,'拉丝钢')

def export_glb(path):
    import bpy
    assert bpy.ops.export_scene.gltf(filepath=str(path),export_format='GLB',export_apply=True,
        export_image_format='AUTO',export_draco_mesh_compression_enable=False,
        export_animations=False,export_extras=True,export_tangents=True)=={'FINISHED'}


S3=ROOT/'renders_stage3'
S3_IDS={'wuhuan_gym':170277511,'jiufan_canteen':170640776,'yayun_building':1306711849,
        'huide_west':1469350840,'huide_east':1469350841,'golf_center':0,'youyong_guan':0,
        'zhengxin':20125195,'exchange':20125186,'health':20125182,'pavilion':1469345056}
CULTURE=('zhengxin','exchange','health','pavilion')

def site_masks():
    import shapely as sh
    data=json.loads((S3/'site.json').read_text())
    return (sh.union_all([sh.Polygon(t) for t in data['walk'] if sh.Polygon(t).area>1e-9]),
            sh.union_all([sh.Point(x,y).buffer(r) for x,y,r in data['bamboo']]))

def s3_ground():
    import shapely as sh,math
    from verify_hero_clearance import roads
    data=json.loads((ROOT.parent/'珠科校园3D初版/campus-osm.json').read_text('utf8'))['elements']
    sx=111319.49*math.cos(math.radians(22.055417480487804))
    nodes={r['id']:((r['lon']-113.39896452439022)*sx,(r['lat']-22.055417480487804)*110747) for r in data if r['type']=='node'}
    ways={r['id']:r for r in data if r['type']=='way'}
    network=list(roads())
    walk,bamboo=site_masks()
    for key,oid in S3_IDS.items():
        def line(i):return sh.LineString([nodes[j] for j in ways[i]['nodes']])
        if key=='youyong_guan':
            p=sh.box(-681.8,-880.1,-642.6,-862.5)
        elif key=='golf_center':
            u=np.array([.94,.34]);u/=np.linalg.norm(u)
            v=np.array([-u[1],u[0]])
            p=sh.Polygon([(-92,-1085)+u*t+v*(104+h) for t,h in [(-8.4,-3.64),(29.4,-3.64),(29.4,4.25),(-8.4,4.25)]])
        elif oid in ways:
            p=sh.Polygon(line(oid))
        else:
            members=next(r for r in data if r['type']=='relation' and r['id']==oid)['members']
            def rings(role):
                joined=sh.line_merge(sh.MultiLineString([line(m['ref']) for m in members if m['role']==role]))
                return [l.coords for l in sh.get_parts(joined)]
            p=sh.Polygon(rings('outer')[0],rings('inner'))
        if key in CULTURE:
            for _,width,road in network:
                if p.distance(road)<width+2.3:
                    p=p.difference(road.buffer(width+2.3,quad_segs=24))
            p=p.difference(walk.buffer(1.45)).difference(bamboo.buffer(1.35))
            p=max(sh.get_parts(p),key=lambda q:q.area).simplify(.07)
        yield key,sh.orient_polygons(p)

def prepare_stage3():
    import shapely as sh
    from PIL import Image,ImageOps,ImageDraw,ImageFont
    out=S3/'facades'
    out.mkdir(exist_ok=True,parents=True)
    golf=REF/'在线补查/高尔夫教学中心'
    sports=REF/'在线补查/体育片区'
    # Native pixels, clockwise. Sample only unobscured portions of the material.
    samples={
        'gym':(REF/'28.jpg',[(223,245),(265,248),(265,268),(223,266)]),
        'orange':(REF/'28.jpg',[(179,252),(198,253),(198,295),(177,296)]),
        'sand':(REF/'27.jpg',[(883,143),(956,162),(955,182),(883,163)]),
        'red':(REF/'25.jpg',[(510,253),(557,250),(557,260),(510,264)]),
        'clay':(REF/'24.jpg',[(103,221),(215,221),(215,234),(103,235)]),
        'cream':(golf/'廊下梁柱与绿裙近景.jpg',[(272,86),(330,87),(330,148),(272,146)]),
        'blue':(sports/'游泳比赛_出发台与池边围网.jpg',[(510,139),(609,129),(609,142),(510,153)]),
        'stone':(REF/'08.jpg',[(828,922),(958,923),(958,1145),(828,1147)]),
        'brick':(REF/'21.jpg',[(1085,360),(1162,383),(1162,534),(1085,511)]),
        'tile':(REF/'07.jpg',[(1671,908),(1998,924),(1958,1005),(1640,984)])}
    sources={}
    for i,(key,(path,quad)) in enumerate(samples.items()):
        patch,h=rectify(ImageOps.exif_transpose(Image.open(path)).convert('RGB'),quad)
        patch.save(out/(key+'_sample.png'))
        # White-balance the shaded golf colonnade and the aerial roof sample.
        if key in ('cream','tile','red'):
            median=np.median(np.asarray(patch),axis=(0,1))
            target={'cream':[229,196,134],'tile':[73,103,105],'red':[156,71,51]}[key]
            patch=Image.fromarray(np.clip(np.asarray(patch)-median+target,0,255).astype('uint8'))
        sheet(key,patch,1.,i+84,out)
        sources[key]=dict(source=str(path.relative_to(REF)),quad=quad,inverse_h=h)
    board=golf/'入口景墙与校徽.jpg'
    quad=[(108,57),(939,46),(939,275),(108,280)]
    panel,h=rectify(Image.open(board).convert('RGB'),quad)
    panel.save(out/'golf_center_sign.png')
    sources['golf_center_sign']=dict(source=str(board.relative_to(REF)),quad=quad,inverse_h=h)
    for key,txt,vertical in [('jiufan_canteen','知味园',False),('yayun_building','音乐舞蹈学院',True)]:
        w,h=(360,2250) if vertical else (1600,436)
        im=Image.new('RGB',(w,h),'#813626' if vertical else '#473026')
        d=ImageDraw.Draw(im)
        font=ImageFont.truetype('C:/Windows/Fonts/msyhbd.ttc',260 if vertical else 310)
        for i,ch in enumerate(txt):
            xy=(w*.5,(i+.5)*h/len(txt)) if vertical else ((i+.5)*w/len(txt),h*.46)
            d.text(xy,ch,anchor='mm',font=font,fill='#ffcf40' if vertical else '#ffe09a')
        im.save(out/(key+'_sign.png'))
        sources[key+'_sign']=dict(text=txt,method='typeset')
    (out/'sources.json').write_text(json.dumps(sources,ensure_ascii=False,indent=2),'utf8')
    plans={}
    for key,p in s3_ground():
        assert p.is_valid
        rings=[list(r.coords)[:-1] for r in [p.exterior,*p.interiors]]
        cells=[p]
        # Cut the cultural roofs into continuous pitched strips before triangulation.
        if key in CULTURE and key!='pavilion':
            dx,dy={'zhengxin':(.43,.903),'exchange':(.55,-.835),'health':(.61,.792)}[key]
            u=np.array([dx,dy]);u/=np.linalg.norm(u)
            v=np.array([-u[1],u[0]])
            bounds=np.array(rings[0])@v
            low,high=min(bounds),max(bounds)
            count=2*{'exchange':3,'zhengxin':3,'health':1}[key]
            div=np.linspace(low,high,count+1)
            cells=[]
            for a,b in zip(div,div[1:]):
                strip=sh.Polygon([u*t+v*s for t,s in [(-2000,a),(2000,a),(2000,b),(-2000,b)]])
                cells.extend(q for q in sh.get_parts(p.intersection(strip)) if q.area>1e-6)
            def rise(x,y):
                t=(np.array([x,y])@v-low)/(high-low)*count
                return round(3.2*(1-abs(t%2-1)),6)
        else:
            def rise(x,y):return 0.
        tris=[]
        for cell in cells:
            for t in sh.constrained_delaunay_triangles(cell).geoms:
                if t.area>1e-6:
                    tris.append([(x,y,rise(x,y)) for x,y in sh.orient_polygons(t).exterior.coords[:-1]])
        assert sh.union_all([sh.Polygon(q) for q in tris]).symmetric_difference(p).area<.001
        plans[key]=dict(rings=rings,triangles=tris)
    (S3/'plans.json').write_text(json.dumps(plans),'utf8')


S4=ROOT/'renders_stage4'
DORM_NAMES={665161078: '梅园1栋', 665161077: '梅园2栋', 665161076: '梅园3栋', 665161075: '梅园4栋', 665161074: '梅园5栋', 665161073: '梅园6栋', 665161072: '桂园1栋', 665161071: '桂园2栋', 665161066: '桂园3栋', 665161065: '桂园4栋', 635574388: '桂园5栋', 665161068: '桂园6栋', 665161069: '桂园7栋', 665161079: '榕园1栋', 665161080: '榕园2栋', 665161081: '榕园3栋', 665161082: '榕园4栋', 20125287: '榕园5栋', 20125286: '榕园6栋', 20125285: '榕园7栋', 20125284: '榕园8栋', 20125283: '榕园9栋', 20125282: '榕园10栋', 665161086: '榕园13栋', 665161087: '榕园12栋', 665161088: '榕园11栋', 665161089: '榕园14栋', 1015267950: '竹园1栋', 1015267951: '竹园2栋', 1469350845: '竹园3栋', 1314976408: '竹园4栋', 1314976407: '竹园5栋', 1314976406: '竹园6栋', 1314976405: '竹园7栋', 1314976404: '竹园8栋', 1314976409: '竹园9栋', 1314976410: '竹园10栋', 1015267948: '康园1栋', 1015267949: '康园2栋'}
def dorm_ground():
    import shapely as sh,math
    data=json.loads((ROOT.parent/'珠科校园3D初版/campus-osm.json').read_text('utf8'))['elements']
    sx=111319.49*math.cos(math.radians(22.055417480487804))
    nodes={r['id']:((r['lon']-113.39896452439022)*sx,(r['lat']-22.055417480487804)*110747) for r in data if r['type']=='node'}
    ways={r['id']:r for r in data if r['type']=='way'}

    for oid in DORM_NAMES:
        def line(i):return sh.LineString([nodes[j] for j in ways[i]['nodes']])
        if oid in ways:
            p=sh.Polygon(line(oid))
        else:
            members=next(r for r in data if r['type']=='relation' and r['id']==oid)['members']
            def rings(role):
                joined=sh.line_merge(sh.MultiLineString([line(m['ref']) for m in members if m['role']==role]))
                return [l.coords for l in sh.get_parts(joined)]
            p=sh.Polygon(rings('outer')[0],rings('inner'))
        yield oid,sh.orient_polygons(p)


DORM_SETBACK = {
    # road-normal affine setbacks, fixed inland edge; service 435018948/9 and canteen spur
    20125284: (.995523779,.024916602,.861303322,-16.226655,90.324643),
    20125283: (.998492519,.009910084,.934851752,-7.112103,46.754507),
    665161089: (.967873822,-.070677591,.844509300,42.281779,93.019913),
}

def dorm_plans():
    from shapely.affinity import affine_transform
    for oid,p in dorm_ground():
        if oid in DORM_SETBACK:
            a,b,c,x,y=DORM_SETBACK[oid]
            p=affine_transform(p,[a,b,b,c,x,y])
        yield oid,p


def prepare_stage4():
    import shapely as sh
    from PIL import Image,ImageOps,ImageFont,ImageDraw
    out=S4/'facades'
    out.mkdir(parents=True,exist_ok=True)
    # Common campus finish samples. 10.jpg actually labels Song 3.
    sources={'terrace':('11.jpg',[(2330,1448),(2490,1473),(2490,1555),(2330,1534)]),
             'apricot':('10.jpg',[(896,472),(962,463),(962,648),(896,655)]),
             'limewash':('10.jpg',[(1025,436),(1164,413),(1164,689),(1025,695)]),
             'rose':('官方地图与补充实拍/榕5宿舍楼下创新创业基地.jpg',[(3560,1300),(4030,1160),(4030,1370),(3560,1510)])}
    for k,(file,q) in sources.items():
        if (out/(k+'_ORM.png')).exists():continue
        with Image.open(REF/file) as im:
            tile,_=rectify(ImageOps.exif_transpose(im).convert('RGB'),q)
        tile.save(out/(k+'_source.png'))
        sheet(k,tile,1.,42,out,(768,512))
    def label(key,text,bg,ink):
        im=Image.new('RGB',(1024,256),bg)
        draw=ImageDraw.Draw(im)
        draw.rounded_rectangle((9,9,1014,246),14,outline=ink,width=5)
        font=ImageFont.truetype('C:/Windows/Fonts/msyhbd.ttc',min(181,925//len(text)))
        draw.text((512,118),text,font=font,anchor='mm',fill=ink)
        im.save(out/(str(key)+'_sign.png'))
    label('clinic','卫生服务中心','#fffdf6','#137878')
    plans={}
    for index,(oid,p) in enumerate(dorm_plans()):
        title=DORM_NAMES[oid]
        label(oid,title,'#faf5e9','#16539a' if title[0]!='康' else '#166656')
        if title[0] in '梅榕':
            # Blue stacked characters from Song 3 / Rong 3, not an invented crest.
            tile='terrace' if 665161079<=oid<=665161082 else 'apricot' if title[0]=='梅' else 'rose'
            board=Image.open(out/(tile+'_BaseColor.png')).resize((768,512))
            draw=ImageDraw.Draw(board)
            def glyph(x,y,text,size):
                face=ImageFont.truetype('C:/Windows/Fonts/msyhbd.ttc',size)
                for offset,ink in [(6,'#493933'),(0,'#094ab6')]:
                    draw.text((x+offset,y+offset),text,font=face,anchor='mm',fill=ink)
            glyph(100,117,title[0],132)
            glyph(100,274,'园',132)
            glyph(380,284,title[2:-1],307 if len(title)==4 else 248)
            glyph(668,365,'栋',122)
            board.save(out/(str(oid)+'_tower_sign.png'))
        key=next(k for lim,k in [(6,'meiyuan'),(13,'guiyuan'),(23,'rongyuan_west'),(27,'rongyuan_east'),(39,'zhuyuan')] if index<lim)
        tris=[[(x,y,0) for x,y in sh.orient_polygons(t).exterior.coords[:-1]]
              for t in sh.constrained_delaunay_triangles(p).geoms]
        assert sh.union_all([sh.Polygon(t) for t in tris]).symmetric_difference(p).area<.001
        plans.setdefault(key+'_dorms',{})[oid]=dict(title=title,rings=[list(r.coords[:-1]) for r in [p.exterior,*p.interiors]],triangles=tris,center=list(p.centroid.coords[0]))
    (S4/'plans.json').write_text(json.dumps(plans,ensure_ascii=False),'utf8')

P0=ROOT/'renders_stage4_6'


def prepare_hongyi():
    from PIL import Image,ImageOps,ImageDraw,ImageFont
    folder=P0/'facades'
    folder.mkdir(parents=True,exist_ok=True)
    photo=REF/'官方地图与补充实拍/微信图片_20261207100631_113_387.jpg'
    im=ImageOps.exif_transpose(Image.open(photo)).convert('RGB')
    # Clear brick panel immediately below the bilingual sign.
    patch,H=rectify(im,[(719*2,332*2),(751*2,311*2),(751*2,396*2),(719*2,403*2)])
    patch.save(folder/'hongyi_source.png')
    sheet('hongyi',patch,1.16,46,folder)
    sign=Image.new('RGB',(1536,512),(125,72,61))
    draw=ImageDraw.Draw(sign)
    for title,y,size in [('弘 毅 楼',158,211),('HONGYI BUILDING',385,123)]:
        draw.text((768,y),title,font=ImageFont.truetype('C:/Windows/Fonts/msyhbd.ttc',size),anchor='mm',fill='ivory')
    sign.save(folder/'hongyi_sign.png')


P0B=ROOT/'renders_stage4_6b'

def prepare_gables():
    """Cut cadastral plans into complete ridge-to-eave sections."""
    import shapely as sh
    from PIL import Image,ImageDraw,ImageFont
    P0B.mkdir(exist_ok=True)
    plans={}
    for key,p in s3_ground():
        if key not in ('zhengxin','exchange'):continue
        i=4 if key=='zhengxin' else 25
        q=np.array(p.exterior.coords)
        origin=q[i]
        u=q[i+1]-origin
        u/=np.linalg.norm(u)
        def proj(x,y):return float((np.array([x,y])-origin)@u)
        limits=(q-origin)@u
        low,high=min(limits),max(limits)
        # left, right, storeys, eaves, ridge rise
        sections=([(low,9,4,15.1,4.1),(9,33,3,12.8,3.1),(33,53,5,18.8,4.7),
                   (53,75,4,15.2,4.0),(75,high,3,12.8,3.1)]
                  if key=='zhengxin' else [(low,20.5,4,16.7,5.5),(20.5,38.3,2,8.7,3.2),(38.3,high,3,14.1,4.8)])
        plans[key]=[]
        for j,(left,right,floors,h,rise) in enumerate(sections):
            middle=(left+right)/2
            def point(t,y):return origin+u*t+np.array([u[1],-u[0]])*y
            def clip(a,b):
                region=sh.Polygon([point(t,y) for t,y in ((a,-120),(a,120),(b,120),(b,-120))])
                return [sh.orient_polygons(g) for g in sh.get_parts(region.intersection(p)) if g.area>.001]
            def height(pt):return round(max(0,rise*(1-abs(proj(*pt)-middle)*2/(right-left))),6)
            tris=[]
            for a,b in ((left-.00001,middle),(middle,right+.00001)):
                for g in clip(a,b):
                    for tri in sh.constrained_delaunay_triangles(g).geoms:
                        if tri.area>.000001:
                            tris.append([(*pt,height(pt)) for pt in sh.orient_polygons(tri).exterior.coords[:-1]])
            walls=[]
            for g in clip(left-1e-7,right+1e-7):
                coords=list(g.exterior.coords)
                for a,b in zip(coords,coords[1:]):
                    if sh.Point(a).distance(sh.Point(b))<.05:continue
                    exterior=p.boundary.distance(sh.LineString([a,b]).centroid)<.003
                    walls.append([a,b,exterior])
            plans[key].append(dict(tris=tris,walls=walls,h=h,floors=floors,left=left,right=right,rise=rise,origin=origin.tolist(),axis=u.tolist()))
    (P0B/'gables.json').write_text(json.dumps(plans),'utf8')
    # Crop the official seal and use the inscription visible in 08.jpg.
    board=Image.new('RGB',(256,1600),(220,192,157))
    draw=ImageDraw.Draw(board)
    photo=Image.open(REF/'08.jpg')
    seal=photo.crop((2513,980,2598,1070)).resize((213,220))
    board.paste(seal,(21,16))
    face=ImageFont.truetype('C:/Windows/Fonts/msyhbd.ttc',169)
    for i,char in enumerate('学术交流中心'):
        draw.text((128,342+i*214),char,anchor='mm',fill='#a21e1c',font=face)
    board.save(P0B/'inscription.png')

P1=ROOT/'renders_stage4_7'

def prepare_p1():
    from PIL import Image,ImageDraw,ImageFont
    P1.mkdir(exist_ok=True)
    board=Image.new('RGB',(2048,384),(24,23,22))
    draw=ImageDraw.Draw(board)
    draw.text((1024,166),"McDonald's",anchor='mm',fill='#fffdf6',
              font=ImageFont.truetype('C:/Windows/Fonts/arialbd.ttf',296))
    board.save(P1/'mcdonalds_sign.png')
    # Calibrate the masonry samples in sRGB while retaining the existing joint maps.
    for key,source,target in [('clay',S3/'facades',(174,81,34)),('mingde',TEACH_DIR,(203,76,32))]:
        patch=np.asarray(Image.open(source/(key+'_BaseColor.png')).convert('RGB'),dtype=np.float32)
        patch+=np.array(target)-np.median(patch,axis=(0,1))
        Image.fromarray(np.clip(patch,0,255).astype('uint8')).save(P1/(key+'_BaseColor.png'))

if __name__=='__main__':
    import sys
    prepare_p1() if "--p1" in sys.argv else prepare_gables() if "--gables" in sys.argv else prepare_hongyi() if "--p0" in sys.argv else prepare_stage4() if "--stage4" in sys.argv else prepare_stage3() if '--stage3' in sys.argv else prepare_teaching() if '--teach' in sys.argv else main()


def prepare_south_gate():
    # High-resolution facade graphics based on the south gate street photographs.
    from PIL import Image,ImageDraw,ImageFont
    from math import sin,cos,pi
    dest=ROOT/'renders_stage4_9'
    dest.mkdir(exist_ok=True)
    def font(size):return ImageFont.truetype('C:/Windows/Fonts/msyhbd.ttc',size)
    gold='#ffdf87'
    im=Image.new('RGB',(640,2400),'#bc122a')
    d=ImageDraw.Draw(im)
    for r in (233,222,166):
        d.ellipse((320-r,283-r,320+r,283+r),outline=gold,width=6)
    for j in range(12):
        a=j*pi/6
        d.ellipse((315+194*cos(a),278+194*sin(a),325+194*cos(a),288+194*sin(a)),fill=gold)
    for i in range(-3,4):
        a=i*.41
        pts=[(320+x*cos(a)-y*sin(a),354+x*sin(a)+y*cos(a)) for x,y in [(0,0),(-29,-87),(0,-202),(29,-87),(0,0)]]
        d.line(pts,fill=gold,width=9)
    for i,ch in enumerate('珠海科技学院'):
        d.text((367,696+282*i),ch,font=font(246),anchor='mm',fill=gold)
    label=Image.new('RGB',(1720,85),'#bc122a')
    ImageDraw.Draw(label).text((860,42),'ZHUHAI COLLEGE OF SCIENCE AND TECHNOLOGY',font=font(64),anchor='mm',fill=gold)
    im.paste(label.transpose(Image.Transpose.ROTATE_270),(43,550))
    im.save(dest/'south.png')
    for key,text,bg,colors in [('seven','7-ELEVEN    便利店','#faf9ee',['#ed7f15','#0d885a','#df3325']),('lawson','LAWSON    罗森便利店','#0479ca',['#ffffff','#ee5374']),('zhixing','知行楼    继续教育学院','#60372a',[gold])]:
        im=Image.new('RGB',(2048,256),bg)
        d=ImageDraw.Draw(im)
        for i,c in enumerate(colors):
            for y in (i*13,243-i*13):d.rectangle((0,y,2048,y+12),fill=c)
        d.text((1024,122),text,font=font(146),fill='#00784b' if key=='seven' else gold if key=='zhixing' else 'white',anchor='mm')
        im.save(dest/(key+'.png'))
