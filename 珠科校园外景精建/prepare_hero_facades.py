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


def sheet(key, patch, gain, seed):
    """Rebuild mortar below source resolution. Values are visual estimates, not scans."""
    from PIL import Image
    from scipy.ndimage import gaussian_filter
    rng = np.random.default_rng(seed)
    w,h = 1536,1024
    source = np.array(patch, dtype=float)
    tone = np.median(source, axis=(0,1))*gain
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
        Image.fromarray(np.clip(arr,0,255).round().astype('uint8')).save(OUT/f'{key}_{name}.png')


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


def materials():
    import bpy
    result={}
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
        node.image=bpy.data.images.load(str(OUT/(name+'.png')),check_existing=True)
        if data:
            node.image.colorspace_settings.name='Non-Color'
        return node.outputs['Color']

    for key in [*SCALE,'pier','fascia']:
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
    result['图馆_红砖PBR']=result.pop('library')
    return result


def export_glb(path):
    import bpy
    assert bpy.ops.export_scene.gltf(filepath=str(path),export_format='GLB',export_apply=True,
        export_image_format='AUTO',export_draco_mesh_compression_enable=False,
        export_animations=False,export_extras=True,export_tangents=True)=={'FINISHED'}


if __name__=='__main__':
    main()
