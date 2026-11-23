"""Refine the actual v1 render: resample the long locks, smooth clearance, improve fabric detail."""
import bpy,bmesh,numpy as np,pathlib,sys,json,math
from mathutils import Vector
r=pathlib.Path('/data/Users/zyyh/runtime/blender-avatar');out=r/'runs/repair-v2';out.mkdir(exist_ok=False);sys.path.insert(0,str(r/'addons'));bpy.ops.preferences.addon_enable(module='io_scene_vrm');bpy.ops.wm.open_mainfile(filepath=str(r/'runs/repair-v1/character.blend'))
rig=bpy.data.objects['Armature'];hair=bpy.data.objects['Hair001'];face=bpy.data.objects['Face'];oldmat=list(hair.data.materials)
with bpy.data.libraries.load(str(r/'runs/outfit-v4/character.blend'),link=False) as (_,dst):dst.objects=['Hair001']
source=dst.objects[0];hair.data=source.data.copy();bpy.data.objects.remove(source,do_unlink=True);hair.data.materials.clear()
for mat in oldmat:hair.data.materials.append(mat)
bm=bmesh.new();bm.from_mesh(hair.data);edges=[e for e in bm.edges if (e.verts[0].co-e.verts[1].co).length>.045];bmesh.ops.subdivide_edges(bm,edges=edges,cuts=3,use_grid_fill=True);bm.to_mesh(hair.data);bm.free()
bpy.context.view_layer.update();deps=bpy.context.evaluated_depsgraph_get();surfaces=[bpy.data.objects[n] for n in ['Body','Blouse','Corset','Dress_Ivory']]
def sy(o,x,z,front):
 inv=o.matrix_world.inverted();ok,p,_,_=o.evaluated_get(deps).ray_cast(inv@Vector((x,-2 if front else 2,z)),inv.to_3x3()@Vector((0,1 if front else -1,0)));return (o.matrix_world@p).y if ok else None
original=np.array([hair.matrix_world@v.co for v in hair.data.vertices]);target=original.copy()
for i,(x,y,z) in enumerate(original):
 t=max(0,min(1,(1.48-z)/.78))
 if z<1.47:
  x+=math.copysign(.022*math.sin(t*math.pi*.8)+.010*t*math.sin(2*math.pi*t),x);y+=.022*t if y>0 else -.006*t
  bound=.163*math.exp(-((z-1.25)/.13)**2);blend=max(0,min(1,(.10-y)/.12));x+=math.copysign(blend*max(0,bound-abs(x)),x)
 target[i]=(x,y,z)
# Smooth the displacement along existing strand connectivity, retaining each strand's cross-section.
neighbours=[set() for _ in original]
for e in hair.data.edges:a,b=e.vertices;neighbours[a].add(b);neighbours[b].add(a)
delta=target-original
for _ in range(5):
 fresh=delta.copy()
 for i,nb in enumerate(neighbours):
  if nb and original[i,2]<1.49:fresh[i]=.65*delta[i]+.35*delta[list(nb)].mean(0)
 delta=fresh
target=original+delta
for i,(x,y,z) in enumerate(target):
 if y<0 and z>1.40:
  v=sy(face,x,z,True)
  if v is not None:y=min(y,v-.004)
 elif y>=0 and z<1.46:
  values=[v for o in surfaces if (v:=sy(o,x,z,False)) is not None]
  if values:y=max(y,max(values)+.013)
 hair.data.vertices[i].co=hair.matrix_world.inverted()@Vector((x,y,z))
centres=[(-.14,-.04),(.14,-.04),(-.14,.095),(.14,.095),(-.06,.16),(.06,.16)];hair.vertex_groups.clear();hair.vertex_groups.new(name='J_Bip_C_Head')
for i in range(6):
 for j in range(3):hair.vertex_groups.new(name=f'HHU_Hair_{i}_{j}')
for v in hair.data.vertices:
 p=hair.matrix_world@v.co;z=p.z;i=min(range(6),key=lambda i:(p.x-centres[i][0])**2+(p.y-centres[i][1])**2)
 if z>=1.46:w={'J_Bip_C_Head':1}
 elif z>=1.24:t=(1.46-z)/.22;w={'J_Bip_C_Head':1-t,f'HHU_Hair_{i}_0':t}
 elif z>=1.01:t=(1.24-z)/.23;w={f'HHU_Hair_{i}_0':1-t,f'HHU_Hair_{i}_1':t}
 else:t=min(1,(1.01-z)/.25);w={f'HHU_Hair_{i}_1':1-t,f'HHU_Hair_{i}_2':t}
 for name,amount in w.items():
  if amount>0:hair.vertex_groups[name].add([v.index],amount,'REPLACE')
# A small outer-corner shear, shared by all keys, sharpens the almond eye contour.
for key in face.data.shape_keys.key_blocks:
 for v in key.data:
  x,y,z=v.co;eye=math.exp(-((abs(x)-.043)/.040)**4-((z-1.448)/.034)**4);v.co.z+=.0011*((abs(x)-.043)/.025)*eye
# Increase embroidery sampling and paint subtle fold shading into the cloth's existing UV.
n=2048;u=(np.arange(n)+.5)/n;zz=((np.arange(n)+.5)/n*1.7)[:,None];xx=((u*24)%1-.5)[None,:]*.11;stem=(abs(xx-.006*np.sin((zz-.20)*35))<.001)&(zz>.205)&(zz<.285);rho=np.sqrt(xx*xx+(zz-.286)**2);theta=np.arctan2(zz-.286,xx);petal=(abs(rho-(.010+.003*np.cos(theta*5)))<.001)&(abs(xx)<.02)&(abs(zz-.286)<.018);leaves=np.zeros((n,n),bool)
for sign in [-1,1]:leaves|=(abs(((xx-sign*.008)/.008)**2+((zz-.245-sign*.008)/.013)**2-1)<.20)&(abs(xx)<.023)
pixels=np.empty((n,n,4),np.float32);pixels[:]=(.995,.98,.945,1);gain=.95+.05*np.cos(u*24*math.tau);pixels[:,:,:3]*=gain[None,:,None];pixels[stem|petal|leaves]=(.67,.44,.22,1);image=bpy.data.images['Claude_EmbroideredIvory'];image.scale(n,n);image.pixels.foreach_set(pixels.ravel());image.pack()
# Gold-bound cover and a sun motif, spatial curves attached to the hand.
gold=bpy.data.materials['Claude_Gold'];hand=rig.data.bones['J_Bip_L_Hand'].head_local
paths=[];cx=hand.x+.055;cy=hand.y-.045;cz=hand.z
paths.append([(cx-.071,cy,cz-.047),(cx+.071,cy,cz-.047),(cx+.071,cy,cz+.047),(cx-.071,cy,cz+.047),(cx-.071,cy,cz-.047)])
paths.append([(cx+.022*math.cos(a),cy,cz+.022*math.sin(a)) for a in np.linspace(0,math.tau,33)])
for i in range(12):
 a=i*math.tau/12;paths.append([(cx+.026*math.cos(a),cy,cz+.026*math.sin(a)),(cx+.034*math.cos(a),cy,cz+.034*math.sin(a))])
curve=bpy.data.curves.new('Claude_Book_Gilt','CURVE');curve.dimensions='3D';curve.bevel_depth=.0007;curve.bevel_resolution=0;curve.resolution_u=1
for path in paths:
 s=curve.splines.new('POLY');s.points.add(len(path)-1)
 for p,co in zip(s.points,path):p.co=(*co,1)
o=bpy.data.objects.new('Claude_Book_Gilt',curve);bpy.context.scene.collection.objects.link(o);bpy.ops.object.select_all(action='DESELECT');o.select_set(True);bpy.context.view_layer.objects.active=o;bpy.ops.object.convert(target='MESH');o.data.materials.append(gold);o.parent=rig;mod=o.modifiers.new('Hand skin','ARMATURE');mod.object=rig;o.vertex_groups.new(name='J_Bip_L_Hand').add(list(range(len(o.data.vertices))),1,'REPLACE')
rig.data.vrm_addon_extension.vrm0.meta.version='repair-v2';bpy.ops.wm.save_as_mainfile(filepath=str(out/'character.blend'));(out/'changes.json').write_text(json.dumps({'hair_vertices':len(hair.data.vertices),'hair_long_edges_subdivided':len(edges),'embroidery_resolution':n,'eye_corner_shear_mm':1.1,'book_cover':'bound edges and sun motif','hand_rig':'original rig retained; automatic replacement candidate rejected for more inter-finger crossing'},indent=2))
