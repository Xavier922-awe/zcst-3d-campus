"""System Python: python verify_hero_clearance.py path.glb [more.glb ...]
Reads compressed/uncompressed glTF with Blender. Requires numpy, scipy and shapely 2.
"""
from pathlib import Path
import json, sys, math, tempfile, subprocess, os
import numpy as np

ROOT=Path(__file__).resolve().parent
OUT=ROOT/'renders_stage3'
BLENDER=os.environ.get('BLENDER_EXE',r'D:\华为长征星火\Blender准备\blender-4.5.16-windows-x64\blender.exe')


def extract(path,tmp):
    import bpy
    bpy.ops.wm.read_factory_settings(use_empty=True)
    bpy.ops.import_scene.gltf(filepath=path)
    verts,faces,normals,uv,missing=[],[],[],[],[]
    roof_material=[]
    owners=[]
    caps=[]
    offset=0
    for obj in bpy.context.scene.objects:
        if obj.type!='MESH': continue
        mesh=obj.data
        mat=np.array(obj.matrix_world)
        v=np.empty(len(mesh.vertices)*3,'f')
        mesh.vertices.foreach_get('co',v)
        verts.append(v.reshape(-1,3)@mat[:3,:3].T+mat[:3,3])
        if not mesh.uv_layers: missing.append(obj.name)
        m=np.linalg.inv(mat[:3,:3])
        for t in mesh.loop_triangles:
            name=mesh.materials[t.material_index].name if mesh.materials else ''
            owners.append(int(obj.get("osm_id",0)))
            caps.append(name[7:].split('.')[0] if name.startswith('S3_Cap_') else '')
            roof_material.append(bool(mesh.materials) and "退台屋面" in mesh.materials[t.material_index].name)
            faces.append([offset+i for i in t.vertices])
            normals.append(np.array(t.split_normals)@m)
            uv.append([list(mesh.uv_layers.active.data[j].uv) for j in t.loops] if mesh.uv_layers else [[0,0]]*3)
        offset+=len(mesh.vertices)
    np.savez(tmp,v=np.vstack(verts),f=faces,n=normals,uv=uv,missing=missing,roof=roof_material,caps=caps,owners=owners)


def roads(service=False):
    import shapely as sh
    data=json.loads((ROOT.parent/'珠科校园3D初版/campus-osm.json').read_text('utf8'))['elements']
    lon,lat=113.39896452439022,22.055417480487804
    sx=111319.49*math.cos(math.radians(lat))
    nodes={r['id']:((r['lon']-lon)*sx,(r['lat']-lat)*110747) for r in data if r['type']=='node'}
    for r in data:
        hw=r.get('tags',{}).get('highway')
        if service and r['type']=='way' and hw in ('service','track','tertiary','primary_link','secondary_link'):
            pts=[nodes[n] for n in r['nodes'] if n in nodes]
            if len(pts)>1:
                yield r['id'],{'service':1.8,'track':1.4,'tertiary':3.4}.get(hw,2.25),sh.LineString(pts)
        if r['type']=='way' and hw in ('primary','secondary','residential','unclassified'):
            pts=[nodes[n] for n in r['nodes'] if n in nodes]
            if len(pts)>1:
                yield r['id'],4.5 if hw in ('primary','secondary') else 3.5,sh.LineString(pts)


def winding(v,f):
    # Weld UV/normal splits. Test edge orientation and signed volumes component by component.
    from scipy.sparse import coo_matrix
    from scipy.sparse.csgraph import connected_components
    points,idx=np.unique(v,axis=0,return_inverse=True)
    t=idx.reshape(-1)[f]
    edges=np.vstack([t[:,[i,(i+1)%3]] for i in range(3)])
    ordered=np.sort(edges,axis=1)
    key=ordered[:,0]*len(points)+ordered[:,1]
    _,group=np.unique(key,return_inverse=True)
    bad=np.count_nonzero(np.bincount(group,weights=np.sign(edges[:,1]-edges[:,0])))
    graph=coo_matrix((np.ones(len(edges)),edges.T),shape=(len(points),len(points)))
    count,labels=connected_components(graph,directed=False)
    c=labels[t[:,0]]
    xyz=points[t]-points[t[:,0]][np.unique(c,return_index=True)[1]][c,None,:]
    vol=np.bincount(c,weights=np.einsum('ij,ij->i',xyz[:,0],np.cross(xyz[:,1],xyz[:,2]))/6)
    return dict(components=count,unbalanced_edges=int(bad),inverted_components=int((vol<=0).sum()))


def verify(path,network,voids):
    import shapely as sh
    with tempfile.TemporaryDirectory() as tmp:
        file=str(Path(tmp)/'mesh.npz')
        subprocess.run([BLENDER,'-b','--factory-startup','--disable-autoexec','--python-exit-code','1',
                        '-P',str(Path(__file__).resolve()),'--',str(path),file],check=True,stdout=subprocess.DEVNULL)
        with np.load(file) as d:
            roof_material=d['roof']
            cap_ids=d['caps']
            owners=d['owners']
            v,f,n,uv,missing=[d[k] for k in ('v','f','n','uv','missing')]
    xyz=v[f]
    cross=np.cross(xyz[:,1]-xyz[:,0],xyz[:,2]-xyz[:,0])
    area=np.linalg.norm(cross,axis=1)/2
    dots=np.einsum('ij,ikj->ik',cross,n)
    uv_area=np.linalg.det(uv[:,1:]-uv[:,0:1])
    tri=sh.polygons(xyz[:,:,:2])
    vp=sh.points(np.unique(v[:,:2],axis=0))
    bounds=sh.box(*v.min(0)[:2],*v.max(0)[:2])
    vertex=best=1e10
    for lower,rid,w,line in sorted((line.distance(bounds)-w,i,w,line) for i,w,line in network):
        if lower>vertex and rid!=665161090:continue
        vertex=min(vertex,float(sh.distance(vp,line).min()-w))
        dist=sh.distance(tri,line)
        gap=float(dist.min()-w)
        if rid==665161090: specified=gap
        if gap<best:
            best=gap
            closest=rid
            xy=list(sh.shortest_line(tri[dist.argmin()],line).coords)[0]
    axis=np.array([.74,.67]);axis/=np.linalg.norm(axis)
    parking=sh.Polygon([(327,446.5)+i*21*axis+j*7.75*np.array([-axis[1],axis[0]])
                         for i,j in [(-1,-1),(1,-1),(1,1),(-1,1)]])
    lot=float(sh.distance(tri,parking).min())
    branches=[((348,452),(300,495),5.4),((300,495),(245,520),4.8),((398,498),(432,545),5.4)]
    side=min(float(sh.distance(tri,sh.LineString([a,b])).min()-w/2) for a,b,w in branches)
    # Physical void masks exclude eaves and parapets. A triangle crossing the clear interior fails.
    if path.stem=='library_building':
        u=np.array([.5,.8660254]);s=np.array([u[1],-u[0]])
        for x in (-57,57):
            voids.append(sh.Polygon([np.array([255.773712,-125.565865])+u*(x+i)+s*j
                          for i,j in [(-9,-17),(9,-17),(9,20),(-9,20)]]))
    high=(xyz[:,:,2].min(1)>3)&(abs(cross[:,2])>.01)
    overlap=sum(float(sh.area(sh.intersection(tri[high],poly)).sum()) for poly in voids)
    # Screening for inverted broad surfaces without assuming every dark soffit is a roof.
    large=np.flatnonzero(high & (area>80) & (cross[:,2]<0))
    # Check the topmost plane against its own winding and the canteen cadastral ring.
    top=np.isclose(xyz[:,:,2].min(1),v[:,2].max(),atol=.001)
    reversed_top=int((top & (cross[:,2]<-1e-5)).sum())
    spill=0.0
    if path.stem=='shanxiang_canteen':
        data=json.loads((ROOT.parent/'珠科校园3D初版/campus-osm.json').read_text('utf8'))['elements']
        nodes={r['id']:r for r in data if r['type']=='node'}
        way=next(r for r in data if r['type']=='way' and r['id']==1306711848)
        sx=111319.49*math.cos(math.radians(22.055417480487804))
        parcel=sh.Polygon([((nodes[i]['lon']-113.39896452439022)*sx,
                            (nodes[i]['lat']-22.055417480487804)*110747) for i in way['nodes']])
        roof=np.isclose(xyz[:,:,2],6.78,atol=.002).all(1)
        assert roof.any(), 'Missing main roof'
        reversed_top+=int((roof & (cross[:,2]<-1e-5)).sum())
        spill=float(sh.area(sh.difference(tri[roof],parcel.buffer(.01))).sum())
    from prepare_hero_facades import TEACH, footprint
    key=path.stem.removesuffix('_building')
    uncovered=0.
    if key in TEACH:
        poly=footprint(key)
        z=5.50+3.70*(TEACH[key][1]-1)
        # Identify the slab separately from parapets. Derive courtyard and notch
        # masks independently from the OSM file, never from the exported cap.
        cap=roof_material & np.isclose(xyz[:,:,2],z,atol=.002).all(1) & (abs(cross[:,2])>1e-7)
        assert cap.any(), 'Missing teaching roof'
        reversed_top+=int((cap & (cross[:,2]<0)).sum())
        cap_union=sh.union_all(tri[cap])
        spill=float(cap_union.difference(poly.buffer(.002)).area)
        uncovered=float(poly.buffer(-.002).difference(cap_union).area)
        gaps=poly.convex_hull.difference(poly).buffer(-.01)
        voids.extend(list(sh.get_parts(gaps)))
        overlap+=float(cap_union.intersection(gaps).area)
    from prepare_hero_facades import S3_IDS,CULTURE,s3_ground,site_masks
    extra={}
    if path.stem in S3_IDS or path.stem=='guoxue_building':
        plans=dict(s3_ground())
        keys=CULTURE if path.stem=='guoxue_building' else (path.stem,)
        details={}
        for part in keys:
            mask=(cap_ids==part)
            assert mask.any(), 'Missing roof '+part
            reversed_top+=int(np.sum(cross[mask,2]<=0))
            union=sh.union_all(tri[mask])
            expected=plans[part]
            if part=='pavilion':
                # Square tower on a smaller footprint within the pavilion parcel.
                expected=sh.box(-335.0,-149.5,-325.0,-139.5)
            gaps=expected.convex_hull.difference(expected).buffer(-.003)
            voids.extend(list(sh.get_parts(gaps)))
            crossarea=union.intersection(gaps).area
            excess=union.difference(expected.buffer(.002)).area
            missing_area=expected.buffer(-.002).difference(union).area
            spill+=excess
            overlap+=crossarea
            uncovered+=missing_area
            details[part]=dict(cap_triangles=int(mask.sum()),area_m2=union.area,spill_m2=excess,
                               uncovered_m2=missing_area,cross_void_area_m2=crossarea)
        extra['roofs']=details
        if path.stem=='youyong_guan':
            pools=[sh.box(x-12.5,-933.7,x+12.5,-883.7) for x in (-681.2,-645.8)]
            projection=sh.union_all(tri[abs(cross[:,2])>1e-9])
            extra['pool_all_m2']=[projection.intersection(pool).area for pool in pools]
            extra['pool_roof_m2']=[union.intersection(pool).area for pool in pools]
            extra['pool_gap_m']=[union.distance(pool) for pool in pools]
            overlap+=sum(extra['pool_all_m2'])
        if path.stem=='guoxue_building':
            walk,bamboo=site_masks()
            extra['boardwalk_gap_m']=float(sh.distance(tri,walk).min())
            extra['bamboo_gap_m']=float(sh.distance(tri,bamboo).min())
        if path.stem=='wuhuan_gym':
            for rid,w,line in network:
                if rid==170646996:
                    extra['road_170646996_m']=float(sh.distance(tri,line).min()-w)
    if path.stem.endswith('_dorms'):
        from prepare_hero_facades import dorm_plans,dorm_ground,DORM_NAMES
        raw=dict(dorm_ground())
        details={}
        ids=list(raw)
        groups=dict(meiyuan=ids[:6],guiyuan=ids[6:13],rongyuan_west=ids[13:23],
                    rongyuan_east=ids[23:27],zhuyuan=ids[27:])
        wanted=groups[path.stem[:-6]]
        assert set(owners)==set(wanted),'Missing or unexpected dormitory'
        for oid,expected in dorm_plans():
            if oid not in wanted:continue
            member=owners==oid
            cap=member & (cap_ids==str(oid))
            assert cap.any(),oid
            reversed_top+=int(np.sum(cross[cap,2]<=0))
            union=sh.union_all(tri[cap])
            gaps=expected.convex_hull.difference(expected).buffer(-.003)
            voids.extend(list(sh.get_parts(gaps)))
            overlap+=union.intersection(gaps).area
            spill+=union.difference(expected.buffer(.002)).area
            uncovered+=expected.buffer(-.002).difference(union).area
            faces=tri[member]
            points=sh.points(np.unique(xyz[member,:,:2].reshape(-1,2),axis=0))
            nearby=sorted((expected.distance(line)-w,i,w,line) for i,w,line in network)
            vgap=tgap=float('inf')
            for lower,i,w,line in nearby:
                if lower>vgap+4:break
                vgap=min(vgap,float(sh.distance(points,line).min()-w))
                g=float(sh.distance(faces,line).min()-w)
                if g<tgap:tgap,road=g,i
            details[oid]=dict(name=DORM_NAMES[oid],vertex_m=vgap,triangle_m=tgap,road=road,
                branch_m=min(float(sh.distance(faces,sh.LineString([a,b])).min()-w/2) for a,b,w in branches),
                parking_m=float(sh.distance(faces,parking).min()),courtyards=len(expected.interiors),
                raw_osm_shift_m=union.centroid.distance(raw[oid].centroid),
                plan_offset_m=union.centroid.distance(expected.centroid))
        extra['members']=details
    if path.stem=='hongyi_building':
        u=np.array([.737,.676]);u/=np.linalg.norm(u)
        n=np.array([u[1],-u[0]])
        c=np.array([388,386])-4*u+2*n
        def rect(l,r,b,t):
            return sh.Polygon([c+u*x+n*y for x,y in [(l,b),(r,b),(r,t),(l,t)]])
        expected=sh.union_all([rect(-75,75,-44,-26)]+[rect(x-9,x+9,-26,45) for x in (-66,0,66)])
        mask=cap_ids=='hongyi'
        cap=tri[mask & (cross[:,2]>0)]
        assert len(cap)
        union=sh.union_all(cap)
        for z in (20,21.5,23.2):
            reversed_top+=int((mask & np.isclose(xyz[:,:,2],z,atol=.001).all(1) & (cross[:,2]<0)).sum())
        spill=union.difference(expected.buffer(.002)).area
        uncovered=expected.buffer(-.002).difference(union).area
        for hole in (rect(-57,-9,-26,45),rect(9,57,-26,45)):
            voids.append(hole)
            overlap+=union.intersection(hole.buffer(-.002)).area
    checks=winding(v,f)
    result=dict(uncovered_m2=uncovered,reversed_roof=reversed_top,roof_spill_m2=spill,file=str(path),bytes=path.stat().st_size,vertices=len(v),triangles=len(f),no_uv_meshes=len(missing),
        missing=missing.tolist(),invalid_uv=int((~np.isfinite(uv)).sum()),zero_uv_triangles=int((abs(uv_area)<1e-12).sum()),
        degenerate=int((area<1e-10).sum()),opposed_normals=int((dots.min(1)<-1e-8).sum()),**checks,
        nearest_road=closest,nearest_xy=xy,vertex_m=vertex,triangle_m=best,road_665161090_m=specified,
        parking_m=lot,branch_m=side,void_masks=len(voids),cross_void_area_m2=overlap,
        large_downward_faces_review=large.tolist(),roof_review='geometry only; inspect top render for material artifacts')
    result.update(extra)
    result['pass']=bool(min(extra.get('boardwalk_gap_m',1),extra.get('bamboo_gap_m',1))>0 and min(vertex,best,lot,side)>=.5 and uncovered<1e-6 and spill<1e-6 and not reversed_top and overlap<1e-6 and not any(result[k] for k in
        ['no_uv_meshes','invalid_uv','zero_uv_triangles','degenerate','opposed_normals','unbalanced_edges','inverted_components']))
    if path.stem=='wuhuan_gym':result['pass'] &= min(vertex,best)>=1.5
    if path.stem=='guoxue_building':result['pass'] &= min(extra['boardwalk_gap_m'],extra['bamboo_gap_m'])>.5
    return result


if __name__=='__main__':
    if 'bpy' in sys.modules or Path(sys.executable).stem.lower()=='blender':
        extract(*sys.argv[sys.argv.index('--')+1:])
    else:
        import argparse,shapely as sh
        args=argparse.ArgumentParser(description=__doc__)
        args.add_argument('files',type=Path,nargs='+')
        args.add_argument('--voids',type=Path,help='JSON array of courtyard XY rings for other buildings')
        opts=args.parse_args()
        OUT.mkdir(exist_ok=True)
        network=list(roads())
        passed=True
        dorm_reports={}
        for p in opts.files:
            polygons=[sh.Polygon(q) for q in json.loads(opts.voids.read_text('utf8'))] if opts.voids else []
            dorm=p.stem.endswith('_dorms')
            p0=p.stem in ('library_building','wuhuan_gym','guoxue_building','hongyi_building')
            target=ROOT/'renders_stage4_6' if p0 else ROOT/'renders_stage4' if dorm else OUT
            target.mkdir(exist_ok=True)
            report=verify(p.resolve(),list(roads(True)) if dorm or p.stem=="hongyi_building" else network,polygons)
            if dorm:
                dorm_reports[p.stem]=report
                if len(dorm_reports)==5:
                    (target/'gates.json').write_text(json.dumps(dorm_reports,ensure_ascii=False,indent=2),'utf8')
            (target/(p.stem+'_gate.json')).write_text(json.dumps(report,ensure_ascii=False,indent=2),'utf8')
            print(json.dumps(report,ensure_ascii=False))
            passed &= report['pass']
        sys.exit(0 if passed else 1)
