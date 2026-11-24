"""Final visual refinement from oblique/back inspection: calm expression, rooted hair, soft cloth ruffles."""
import bpy,bmesh,sys,pathlib,math,json,numpy as np
from mathutils import Vector
from mathutils.bvhtree import BVHTree
r=pathlib.Path('/data/Users/zyyh/runtime/blender-avatar');out=r/'runs/motion-v45';out.mkdir(exist_ok=False);sys.path.insert(0,str(r/'addons'));bpy.ops.preferences.addon_enable(module='io_scene_vrm');bpy.ops.wm.open_mainfile(filepath=str(r/'runs/motion-v44/character.blend'));rig=bpy.data.objects['Armature'];face=bpy.data.objects['Face'];hair=bpy.data.objects['Hair001'];report={}
# Keep the quiet reference expression; apply the lip map to every key and synchronize mesh Basis data.
inverse=face.matrix_world.inverted();brow_slot=next(i for i,m in enumerate(face.data.materials) if m.name=='N00_Art_Brow_FACE');brows=sorted({i for p in face.data.polygons if p.material_index==brow_slot for i in p.vertices});skin_slots={i for i,m in enumerate(face.data.materials) if 'Face_00_SKIN' in m.name};basis=face.data.shape_keys.key_blocks[0];skin=BVHTree.FromPolygons([face.matrix_world@v.co for v in basis.data],[tuple(p.vertices) for p in face.data.polygons if p.material_index in skin_slots]);brow_shift={}
for i in brows:
 p=face.matrix_world@basis.data[i].co;p.z-=.004;q,n,j,d=skin.ray_cast(Vector((p.x,-2,p.z)),Vector((0,1,0)));brow_shift[i]=min(0,q.y-.0018-p.y) if q is not None else 0
for key in face.data.shape_keys.key_blocks:
 for v in key.data:
  p=face.matrix_world@v.co;mask=math.exp(-((p.z-1.386)/.009)**4-(p.x/.027)**8)
  if p.y<-.035:p.z-=.0012*mask*min(1,(abs(p.x)/.019)**1.4)
  v.co=inverse@p
 for i in brows:
  p=face.matrix_world@key.data[i].co;p.z-=.004;p.y+=brow_shift[i];key.data[i].co=inverse@p
for v,p in zip(face.data.vertices,face.data.shape_keys.key_blocks[0].data):v.co=p.co
face.data.update();report['face']='slightly lower expressive brows and quieter lip corners; every key updated, Basis synchronized'
# Fit rear lock roots to the actual saved scalp surface, rather than an approximate ellipsoid.
nb=[[] for _ in hair.data.vertices]
for e in hair.data.edges:a,b=e.vertices;nb[a].append(b);nb[b].append(a)
seen=set();parts=[]
for seed in range(len(nb)):
 if seed in seen:continue
 seen.add(seed);stack=[seed];part=[]
 while stack:
  i=stack.pop();part.append(i)
  for j in nb[i]:
   if j not in seen:seen.add(j);stack.append(j)
 parts.append(part)
cap=set(max(parts,key=len));hair.data.calc_loop_triangles();surface=BVHTree.FromPolygons([v.co for v in hair.data.vertices],[tuple(t.vertices) for t in hair.data.loop_triangles if all(i in cap for i in t.vertices)],all_triangles=True);count=0
for ids in parts:
 if set(ids)==cap:continue
 points=np.array([hair.data.vertices[i].co[:] for i in ids])
 if points[:,1].mean()<0 or points[:,2].min()>1.0:continue
 for i in ids:
  p=hair.data.vertices[i].co;t=max(0,min(1,(p.z-1.485)/.065))
  if t<=0:continue
  q,n,j,d=surface.ray_cast(Vector((p.x,2,p.z)),Vector((0,-1,0)))
  if q is not None:p.y=min(p.y,q.y-.003*t);count+=1
report['rear_root_fitted_vertices']=count
# Corrugated cloth strips give the jabot a flowing edge instead of stacked triangular plates.
if 'Art_SoftJabot' in bpy.data.objects:bpy.data.objects.remove(bpy.data.objects['Art_SoftJabot'],do_unlink=True)
verts=[];faces=[];uvs=[];segments=48
for tier in range(4):
 top=1.222-tier*.021;width=.034-tier*.0035;start=len(verts)
 for k in range(4):
  t=k/3
  for j in range(segments+1):
   u=-1+2*j/segments;wave=math.cos(u*math.pi*4.5);verts.append((u*width*(1+.12*t),-.148-.003*(1-u*u)-.003*t+.0015*wave*t,top-.006*(1-u*u)-.017*t-.0025*wave*t));uvs.append((j/segments,t))
 for k in range(3):
  for j in range(segments):a=start+k*(segments+1)+j;faces.append((a,a+segments+1,a+segments+2,a+1))
mesh=bpy.data.meshes.new('Art_FlowingJabot');mesh.from_pydata(verts,[],faces);mesh.update();o=bpy.data.objects.new('Art_SoftJabot',mesh);bpy.context.scene.collection.objects.link(o);o.parent=rig;mesh.materials.append(bpy.data.materials['Art_WarmSilk']);uv=mesh.uv_layers.new(name='UVMap')
for p in mesh.polygons:
 p.use_smooth=True
 for li in p.loop_indices:uv.data[li].uv=uvs[mesh.loops[li].vertex_index]
o.vertex_groups.new(name='J_Bip_C_UpperChest').add(list(range(len(verts))),1,'REPLACE');o.modifiers.new('Armature','ARMATURE').object=rig;bpy.context.view_layer.objects.active=o;mod=o.modifiers.new('Silk thickness','SOLIDIFY');mod.thickness=.0008;bpy.ops.object.modifier_apply(modifier=mod.name)
hem=bpy.data.objects['Dress_ArtPetticoat']
for v in hem.data.vertices:
 t=max(0,min(1,(.15-v.co.z)/.055));a=math.atan2(v.co.x,-v.co.y);gain=1+.008*t*math.cos(48*a);v.co.x*=gain;v.co.y*=gain
for obj in [hair,o,hem]:
 bm=bmesh.new();bm.from_mesh(obj.data);bmesh.ops.recalc_face_normals(bm,faces=list(bm.faces));bm.to_mesh(obj.data);bm.free();obj.data.update()
rig.data.vrm_addon_extension.vrm0.meta.version='motion-v45';bpy.ops.wm.save_as_mainfile(filepath=str(out/'character.blend'));(out/'humanoid-map.json').write_bytes((r/'runs/motion-v44/humanoid-map.json').read_bytes());(out/'art-changes.json').write_text(json.dumps(report,indent=2));print(json.dumps(report),flush=True)
