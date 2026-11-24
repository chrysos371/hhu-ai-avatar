"""Author a distinct face/hair study from v46; preserve hands, skeleton and clothing.

Guide coordinates are individually designed in Blender metres, front -Y, up +Z.
They are editable art controls, not an image-to-3D reconstruction algorithm.
Native packed textures are newly authored here; review renders are never edited.
"""
import bpy, bmesh, sys, pathlib, json, math
import numpy as np
from mathutils import Vector
from mathutils.bvhtree import BVHTree
from mathutils.kdtree import KDTree

r = pathlib.Path('/data/Users/zyyh/runtime/blender-avatar')
name = sys.argv[sys.argv.index('--')+1]
out = r/'runs'/name
out.mkdir(exist_ok=False)
sys.path.insert(0, str(r/'addons'))
bpy.ops.preferences.addon_enable(module='io_scene_vrm')
bpy.ops.wm.open_mainfile(filepath=str(r/'runs/motion-v46/character.blend'))
rig, face, oldhair = (bpy.data.objects[n] for n in ['Armature','Face','Hair001'])
inv = face.matrix_world.inverted()
basis = face.data.shape_keys.key_blocks[0]
before = np.array([v.co[:] for v in basis.data])

def bell(x, c, w): return math.exp(-((x-c)/w)**4)
def smooth(t):
    t=max(0.,min(1.,t)); return t*t*(3-2*t)

# One continuous shape map, including lid skin, eyeballs, line layers and every key.
# Preserve coincidence at eye closure, and keep the temporal/ear/neck boundary fixed.
for key in face.data.shape_keys.key_blocks:
    for v in key.data:
        p=face.matrix_world@v.co; x,y,z=p
        front=smooth((-y-.015)/.025)
        orbital=bell(abs(x),.045,.040)*bell(z,1.445,.037)*front
        z += orbital*(-.19*(z-1.445)+.155*(abs(x)-.045)-.001)
        x += math.copysign(.0023*orbital*bell(abs(x),.052,.025),x)
        # Nasal bridge, tip, alar return, muzzle and chin: smooth independent volumes.
        y -= front*(.0024*bell(x,0,.010)*bell(z,1.433,.021)
                    +.0032*bell(x,0,.012)*bell(z,1.414,.010))
        cheek=front*bell(z,1.408,.026)*bell(abs(x),.071,.027)
        x *= 1-.052*cheek
        lower=front*bell(z,1.380,.022)*bell(x,0,.065)
        z -= .0028*lower
        y -= .0010*front*bell(x,0,.019)*bell(z,1.385,.005)
        chin=front*bell(z,1.355,.014)
        x*=1-.045*chin
        v.co=inv@Vector((x,y,z))

# More deliberate brows: lower inner end, rising outer third, tapered end.
brow_slot=next(i for i,m in enumerate(face.data.materials) if m.name=='N00_Art_Brow_FACE')
brow_ids={i for p in face.data.polygons if p.material_index==brow_slot for i in p.vertices}
for key in face.data.shape_keys.key_blocks:
    for i in brow_ids:
        p=face.matrix_world@key.data[i].co
        t=max(0,min(1,(abs(p.x)-.022)/.047))
        p.z += -.0015-.002*t-.0015*math.sin(math.pi*t)
        key.data[i].co=inv@p
for v,p in zip(face.data.vertices,basis.data):v.co=p.co
face.data.update()

def packed(name, pixels):
    h,w,_=pixels.shape
    im=bpy.data.images.new(name,width=w,height=h,alpha=True)
    im.pixels.foreach_set(pixels.astype(np.float32).ravel()); im.pack(); return im

# Iris atlas: two original UV islands. Real warm pigment, radial fibres,
# limbal ring, nonuniform amber lower light, pupil and restrained glints.
w,h=1024,512
u,v=np.meshgrid((np.arange(w)+.5)/w,(np.arange(h)+.5)/h)
pixels=np.ones((h,w,4)); pixels[:,:,:3]=(.12,.055,.028)
for cx in [.25,.75]:
    xx=(u-cx)/.107; yy=(v-.5)/.248; radius=np.sqrt(xx*xx+yy*yy)
    angle=np.arctan2(yy,xx)
    fibres=.05*np.sin(angle*67+radius*18)+.025*np.sin(angle*113-radius*9)
    light=np.clip(.50-.38*yy,0,1)
    rgb=np.stack([.36+.40*light,.15+.34*light,.045+.15*light],axis=-1)
    rgb+=fibres[:,:,None]*np.array([1,.75,.32])
    rim=np.clip((radius-.81)/.18,0,1)[:,:,None]
    rgb=rgb*(1-rim)+np.array([.17,.065,.025])*rim
    pupil=np.clip((.39-np.sqrt((xx/.82)**2+(yy/1.08)**2))/.075,0,1)[:,:,None]
    rgb=rgb*(1-pupil)+np.array([.065,.027,.018])*pupil
    for px,py,sx,sy,power in [(-.29,.39,.15,.13,.70),(.28,-.38,.07,.10,.45)]:
        shine=np.exp(-(((xx-px)/sx)**2+((yy-py)/sy)**2)*2)*power
        rgb=rgb*(1-shine[:,:,None])+np.array([1,.93,.73])*shine[:,:,None]
    mask=radius<1.04; pixels[:,:,:3][mask]=np.clip(rgb,0,1)[mask]
iris=packed('HeadStudy_AmberIris',pixels)
mat=bpy.data.materials['N00_000_00_EyeIris_00_EYE'];mt=mat.vrm_addon_extension.mtoon1
mt.pbr_metallic_roughness.base_color_texture.index.source=iris
mt.pbr_metallic_roughness.base_color_factor=(1,1,1,1)
mt.extensions.vrmc_materials_mtoon.shade_multiply_texture.index.source=iris
mt.extensions.vrmc_materials_mtoon.shade_color_factor=(.85,.75,.63)
for n in ['N00_000_00_FaceEyelash_00_FACE','N00_000_00_FaceEyeline_00_FACE']:
    mt=bpy.data.materials[n].vrm_addon_extension.mtoon1
    mt.pbr_metallic_roughness.base_color_factor=(.40,.20,.12,1)
    mt.extensions.vrmc_materials_mtoon.shade_color_factor=(.12,.035,.018)

# New native hair texture: broad brushed pigment with a grouped sheen,
# thin fibre detail and dark outer edges, rather than evenly spaced stripes.
w,h=512,1024;u,v=np.meshgrid((np.arange(w)+.5)/w,(np.arange(h)+.5)/h)
base=np.array([.83,.405,.22]);gain=.84+.12*np.cos((u-.35)*math.tau)
fibre=.015*np.sin(u*math.tau*37+np.sin(v*8))+.008*np.sin(u*math.tau*83+v*12)
sheen=np.exp(-((u-.32)/.24)**2)*(.035+.09*np.exp(-((v-.69)/.17)**2))
rgb=base[None,None,:]*(gain+fibre)[:,:,None]+sheen[:,:,None]*np.array([.9,.8,.55])
pixels=np.ones((h,w,4));pixels[:,:,:3]=np.clip(rgb,0,1)
hair_image=packed('HeadStudy_BrushedCopper',pixels)
hair_mat=oldhair.data.materials[0].copy();hair_mat.name='HeadStudy_Copper'
mt=hair_mat.vrm_addon_extension.mtoon1
mt.pbr_metallic_roughness.base_color_texture.index.source=hair_image
mt.pbr_metallic_roughness.base_color_factor=(1,1,1,1)
mt.extensions.vrmc_materials_mtoon.shade_multiply_texture.index.source=hair_image
mt.extensions.vrmc_materials_mtoon.shade_color_factor=(.67,.54,.48)
mt.extensions.vrmc_materials_mtoon.outline_width_factor=.00015

def crown_project(p,clearance=0):
    center=Vector((0,.01,1.50));radii=Vector((.119,.115,.128));d=p-center
    divisor=math.sqrt(sum((d[i]/radii[i])**2 for i in range(3)))
    q=center+d/max(divisor,1e-6)
    n=Vector(tuple((q[i]-center[i])/(radii[i]**2) for i in range(3))).normalized()
    return q+n*clearance,n

# Snapshot the accepted skinning as a donor before replacing old strand meshes.
sources=[o for o in bpy.data.objects if o.type=='MESH' and o.name.startswith('Hair001')]
donor=[]
for o in sources:
    for q in o.data.vertices:
        donor.append((o.matrix_world@q.co,[(o.vertex_groups[g.group].name,g.weight) for g in q.groups]))
tree=KDTree(len(donor))
for i,(p,_) in enumerate(donor):tree.insert(p,i)
tree.balance()
nb=[[] for _ in oldhair.data.vertices]
for e in oldhair.data.edges:a,b=e.vertices;nb[a].append(b);nb[b].append(a)
seen=set();parts=[]
for seed in range(len(nb)):
    if seed in seen:continue
    seen.add(seed);stack=[seed];part=[]
    while stack:
        i=stack.pop();part.append(i)
        for j in nb[i]:
            if j not in seen:seen.add(j);stack.append(j)
    parts.append(part)
cap=set(max(parts,key=len))
oldhair.data.calc_loop_triangles()
scalp=BVHTree.FromPolygons([q.co for q in oldhair.data.vertices],
    [tuple(t.vertices) for t in oldhair.data.loop_triangles if all(i in cap for i in t.vertices)],all_triangles=True)
bm=bmesh.new();bm.from_mesh(oldhair.data);bm.verts.ensure_lookup_table()
bmesh.ops.delete(bm,geom=[bm.verts[i] for i in range(len(nb)) if i not in cap],context='VERTS')
bm.to_mesh(oldhair.data);bm.free();oldhair.data.materials.clear();oldhair.data.materials.append(hair_mat)
# Replace the faceted cap with a smooth quad crown and a shaped hairline.
vv=[(0,.01,1.628)];ff=[];uu=[(.5,1)];around=96;rows=24
for k in range(1,rows+1):
    for j in range(around):
        phi=j*math.tau/around;theta=(1.10+.97*(1-math.cos(phi))/2)*k/rows
        vv.append((.119*math.sin(theta)*math.sin(phi),.01-.115*math.sin(theta)*math.cos(phi),1.50+.128*math.cos(theta)))
        uu.append((j/around,1-k/rows))
for j in range(around):ff.append((0,1+j,1+(j+1)%around))
for k in range(rows-1):
    for j in range(around):a=1+k*around+j;b=1+k*around+(j+1)%around;ff.append((a,a+around,b+around,b))
cap_mesh=bpy.data.meshes.new('HeadStudy_SmoothCrown');cap_mesh.from_pydata(vv,[],ff);cap_mesh.update();oldhair.data=cap_mesh
oldhair.vertex_groups.clear();oldhair.vertex_groups.new(name='J_Bip_C_Head').add(list(range(len(vv))),1,'REPLACE');cap_mesh.materials.append(hair_mat)
uv=cap_mesh.uv_layers.new(name='UVMap')
for p in cap_mesh.polygons:
    p.use_smooth=True
    for li in p.loop_indices:uv.data[li].uv=uu[cap_mesh.loops[li].vertex_index]
bm=bmesh.new();bm.from_mesh(cap_mesh);bmesh.ops.recalc_face_normals(bm,faces=list(bm.faces));bm.to_mesh(cap_mesh);bm.free()
for n in ['Art_Fringe','Hair001_ArtOuter']:
    if n in bpy.data.objects:bpy.data.objects.remove(bpy.data.objects[n],do_unlink=True)
under=bpy.data.objects['Hair001_ArtUnderlayer']
for q in under.data.vertices:
    t=smooth((1.45-q.co.z)/.45);q.co.x*=1-.18*t
    q.co.z-=.025*t*(.5+.5*math.sin(q.co.x*29))
    tail=smooth((1.01-q.co.z)/.20)
    q.co.x*=1-.30*tail
    q.co.z-=.15*tail
under.data.materials.clear();under.data.materials.append(hair_mat)

# Cubic control guides are deliberately different for each principal silhouette.
guides=[]
def guide(label,width,depth,controls,kind='long',twist=0):
    guides.append(dict(label=label,width=width,depth=depth,controls=controls,kind=kind,twist=twist))

guide('left outer sweep',.054,.0038,[(-.012,.005,1.632),(-.096,.08,1.565),(-.144,.137,1.43),(-.19,.17,1.20),(-.30,.12,.98),(-.36,.09,.86),(-.325,.08,.81)])
guide('left return curl',.063,.0035,[(-.025,.014,1.629),(-.079,.125,1.545),(-.13,.20,1.34),(-.20,.255,1.10),(-.27,.25,.87),(-.225,.23,.73),(-.15,.20,.78)],twist=.25)
guide('left back primary',.070,.004,[(-.008,.024,1.633),(-.048,.14,1.55),(-.08,.23,1.33),(-.14,.27,1.10),(-.19,.28,.86),(-.165,.26,.65),(-.11,.23,.69)])
guide('centre back drape',.076,.004,[(.005,.022,1.634),(.014,.151,1.54),(.025,.25,1.31),(-.015,.29,1.08),(-.035,.30,.86),(-.015,.265,.66),(.023,.24,.63)])
guide('right back drape',.067,.004,[(.018,.018,1.633),(.075,.133,1.55),(.11,.23,1.33),(.14,.285,1.10),(.16,.29,.88),(.12,.27,.70),(.065,.24,.74)],twist=-.25)
guide('right return curl',.062,.0035,[(.027,.015,1.63),(.108,.10,1.55),(.155,.18,1.36),(.21,.235,1.13),(.285,.23,.91),(.31,.19,.77),(.255,.155,.73)])
guide('right outer flare',.052,.0035,[(.033,.005,1.629),(.125,.066,1.54),(.17,.12,1.36),(.23,.155,1.13),(.29,.16,.95),(.36,.11,.76),(.345,.09,.69)],twist=-.35)
# Offset secondary guides, individually controlled instead of equally spaced clones.
guide('left outer fine',.020,.002,[(-.03,.03,1.62),(-.12,.10,1.53),(-.17,.155,1.32),(-.245,.16,1.12),(-.32,.12,.94),(-.39,.08,.86),(-.35,.07,.83)])
guide('left separation',.026,.0025,[(-.02,.04,1.62),(-.07,.16,1.51),(-.115,.245,1.29),(-.175,.29,1.05),(-.22,.285,.84),(-.21,.27,.70),(-.17,.23,.68)])
guide('back fine right',.024,.0025,[(.01,.035,1.63),(.055,.17,1.52),(.08,.265,1.27),(.10,.31,1.04),(.065,.32,.82),(.06,.28,.63),(.085,.25,.61)])
guide('right outer fine',.018,.002,[(.035,.03,1.62),(.13,.12,1.51),(.18,.18,1.29),(.25,.19,1.05),(.32,.16,.88),(.385,.09,.73),(.36,.07,.70)])
# Face-framing layers: cheek-length tips plus long S curves with turned ends.
guide('left long face frame',.034,.003,[(.015,-.035,1.632),(-.085,-.10,1.57),(-.13,-.085,1.43),(-.17,-.10,1.28),(-.19,-.145,1.10),(-.16,-.17,.94),(-.11,-.17,.91)],twist=.12)
guide('left secondary face frame',.019,.002,[(-.015,-.025,1.625),(-.095,-.08,1.56),(-.14,-.07,1.41),(-.165,-.075,1.23),(-.21,-.11,1.08),(-.23,-.12,.98),(-.20,-.13,.95)],twist=.2)
guide('right long face frame',.028,.003,[(.042,-.02,1.626),(.108,-.06,1.55),(.14,-.055,1.42),(.15,-.11,1.28),(.17,-.15,1.10),(.205,-.16,.98),(.185,-.17,.93)],twist=-.15)
guide('left cheek frame',.027,.0026,[(-.018,-.025,1.628),(-.098,-.085,1.57),(-.108,-.075,1.49),(-.10,-.06,1.43),(-.081,-.050,1.404)],'fringe')
guide('right cheek frame',.023,.0026,[(.04,-.025,1.625),(.098,-.075,1.56),(.105,-.075,1.49),(.10,-.060,1.43),(.081,-.050,1.407)],'fringe')
# A coherent swept fan; adjacent tips intentionally have different lengths.
guide('fringe main centre',.052,.0025,[(.028,-.025,1.632),(.009,-.11,1.60),(-.018,-.132,1.54),(-.032,-.112,1.481),(-.023,-.104,1.458)],'fringe')
guide('fringe main left',.050,.0024,[(.015,-.023,1.632),(-.036,-.117,1.59),(-.066,-.132,1.532),(-.073,-.111,1.476),(-.060,-.102,1.449)],'fringe')
guide('fringe left rim',.027,.0024,[(.003,-.02,1.628),(-.074,-.104,1.583),(-.099,-.111,1.53),(-.098,-.102,1.476),(-.084,-.086,1.447)],'fringe')
guide('fringe main right',.034,.0025,[(.036,-.02,1.631),(.058,-.102,1.598),(.046,-.135,1.548),(.031,-.119,1.501),(.036,-.104,1.479)],'fringe')
guide('fringe right rim',.030,.0024,[(.047,-.018,1.626),(.088,-.087,1.587),(.091,-.117,1.532),(.078,-.109,1.493),(.071,-.097,1.470)],'fringe')

skin=BVHTree.FromPolygons([face.matrix_world@q.co for q in basis.data],
    [tuple(p.vertices) for p in face.data.polygons if 'Face_00_SKIN' in face.data.materials[p.material_index].name])
# The side rays in rejected v49 hit rear-facing cheek/ear polygons and jumped
# almost 100 mm. Fit a continuous frontal field from only actual front hits.
samples=[];values=[]
def field_terms(x,z):
    dz=z-1.50
    return [1,x*x,dz,dz*dz,x*x*dz,x**4]
for x in np.linspace(-.085,.085,29):
    for z in np.linspace(1.40,1.58,25):
        q,n,_,_=skin.ray_cast(Vector((float(x),-2,float(z))),Vector((0,1,0)))
        if q is not None and q.y<-.025 and n.y<-.25:
            samples.append(field_terms(x,z));values.append(q.y)
field=np.linalg.lstsq(np.array(samples),np.array(values),rcond=None)[0]
def curve(c,t):
    at=t*(len(c)-1);i=min(len(c)-2,int(at));u=at-i
    a,b,cc,d=c[max(0,i-1)],c[i],c[i+1],c[min(len(c)-1,i+2)]
    return .5*((2*b)+(-a+cc)*u+(2*a-5*b+4*cc-d)*u*u+(-a+3*b-3*cc+d)*u*u*u)
def centre(c,t,kind):
    p=curve(c,t)
    if p.z>1.50:
        clearance=-.003+.004*smooth(t/.17)
        q,n=crown_project(p,clearance)
        p=p.lerp(q,smooth((p.z-1.50)/.065))
    if kind=='fringe' or (p.y<0 and p.z>1.41):
        if kind=='fringe':
            target=float(np.dot(field_terms(p.x,p.z),field))-.010
            fit=smooth((1.56-p.z)/.06)*smooth((.11-abs(p.x))/.025)
            p.y=p.y+(target-p.y)*fit
    return p

made=[]
for kind,objname in [('long','Hair001_DesignedLocks'),('fringe','Art_Fringe')]:
    verts=[];polys=[];uvs=[];labels=[]
    for g in [g for g in guides if g['kind']==kind]:
        c=list(map(Vector,g['controls']));steps=64 if kind=='long' else 36;cross=12;start=len(verts)
        previous_side=None;previous_direction=None;previous_point=None
        for k in range(steps):
            t=k/steps;p=centre(c,t,kind)
            direction=(centre(c,min(1,t+.005),kind)-centre(c,max(0,t-.005),kind)).normalized()
            front=g['controls'][-1][1]<0
            lower=Vector((p.x*.35,-1 if front else 1,.025)).normalized()
            # Smooth analytical frame avoids the normal discontinuities responsible
            # for the rejected v47's jagged seams. No sign switch across y=0.
            _,radial=crown_project(p)
            normal=lower.lerp(radial,smooth((p.z-1.49)/.105)).normalized()
            if previous_side is None:
                side=direction.cross(normal).normalized()
            else:
                side=previous_direction.rotation_difference(direction)@previous_side
                side=(side-direction*side.dot(direction)).normalized()
            normal=side.cross(direction).normalized()
            if previous_point is not None:
                assert (p-previous_point).length < (.030 if kind=='fringe' else .060),g['label']
                assert previous_side.dot(side)>.25,g['label']
            previous_side=side.copy();previous_direction=direction.copy();previous_point=p.copy()
            twist=g['twist']*math.sin(math.pi*t);ss=side*math.cos(twist)+normal*math.sin(twist);nn=normal*math.cos(twist)-side*math.sin(twist)
            root=.12+.88*smooth(t*5)
            taper=max(.001,(1-t**2.5)**.65)*(1-.98*smooth((t-.65)/.35))
            width=g['width']*root*taper*(.93+.07*math.sin(math.pi*t*1.4))
            depth=g['depth']*root*max(.025,(1-t)**.65)
            for j in range(cross):
                a=j*math.tau/cross
                verts.append(p+ss*(width*.5*math.cos(a))+nn*(depth*math.sin(a)))
                uvs.append((j/cross,1-t));labels.append(g['label'])
        for k in range(steps-1):
            for j in range(cross):
                a=start+k*cross+j;b=start+k*cross+(j+1)%cross;polys.append((a,a+cross,b+cross,b))
        polys.append(tuple(start+j for j in range(cross)))
        tip=len(verts);verts.append(centre(c,1,kind));uvs.append((.5,0));labels.append(g['label'])
        for j in range(cross):polys.append((start+(steps-1)*cross+j,tip,start+(steps-1)*cross+(j+1)%cross))
    mesh=bpy.data.meshes.new(objname);mesh.from_pydata(verts,[],polys);mesh.update()
    obj=bpy.data.objects.new(objname,mesh);bpy.context.scene.collection.objects.link(obj);obj.parent=rig;mesh.materials.append(hair_mat)
    uv=mesh.uv_layers.new(name='UVMap')
    for p in mesh.polygons:
        p.use_smooth=True
        for li in p.loop_indices:uv.data[li].uv=uvs[mesh.loops[li].vertex_index]
    groups={}
    for q in mesh.vertices:
        amounts={}
        if kind=='fringe':amounts={'J_Bip_C_Head':1.}
        else:
            for _,index,distance in tree.find_n(q.co,6):
                for bone,weight in donor[index][1]:amounts[bone]=amounts.get(bone,0)+weight/max(distance,.003)**2
            root=smooth((q.co.z-1.46)/.09)
            amounts={bone:w*(1-root) for bone,w in amounts.items()}
            amounts['J_Bip_C_Head']=amounts.get('J_Bip_C_Head',0)+sum(w for w in amounts.values())*root/max(1e-6,1-root) if root<.999 else 1.
            if root>=.999:amounts={'J_Bip_C_Head':1.}
        rows=sorted(amounts.items(),key=lambda row:row[1],reverse=True)[:4];total=sum(w for _,w in rows)
        for bone,weight in rows:
            if bone not in groups:groups[bone]=obj.vertex_groups.new(name=bone)
            if weight>1e-10:groups[bone].add([q.index],weight/total,'REPLACE')
    obj.modifiers.new('Armature','ARMATURE').object=rig
    # Named art groups remain editable independent of deformation group naming.
    obj['art_guides']=json.dumps([g for g in guides if g['kind']==kind])
    bm=bmesh.new();bm.from_mesh(mesh);bmesh.ops.recalc_face_normals(bm,faces=list(bm.faces));bm.to_mesh(mesh);bm.free();made.append(obj.name)

report={'input':'motion-v46','candidate':name,'paid_services':False,'face_keys':len(face.data.shape_keys.key_blocks),
        'face_basis_max_displacement_m':float(np.linalg.norm(np.array([q.co[:] for q in basis.data])-before,axis=1).max()),
        'hair_guides':guides,'meshes':made,'textures':'new native packed amber iris and brushed copper maps',
        'protected':'hands, skeleton and clothing unchanged; geometry-shape study, not a final art approval'}
rig.data.vrm_addon_extension.vrm0.meta.version=name
bpy.ops.wm.save_as_mainfile(filepath=str(out/'character.blend'))
(out/'humanoid-map.json').write_bytes((r/'runs/motion-v46/humanoid-map.json').read_bytes())
(out/'head-study.json').write_text(json.dumps(report,indent=2))
print('Saved face/hair study',name,'guides',len(guides),flush=True)
