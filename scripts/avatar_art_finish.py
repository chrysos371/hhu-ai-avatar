"""Fit hair to the skull, add a continuous underlayer, and author expressive geometric brows."""
import bpy,bmesh,sys,pathlib,json,math,numpy as np
from mathutils import Vector
from mathutils.bvhtree import BVHTree
from mathutils.kdtree import KDTree
r=pathlib.Path('/data/Users/zyyh/runtime/blender-avatar');name=sys.argv[sys.argv.index('--')+1] if '--' in sys.argv else 'motion-v41';out=r/'runs'/name;out.mkdir(exist_ok=False);sys.path.insert(0,str(r/'addons'));bpy.ops.preferences.addon_enable(module='io_scene_vrm');bpy.ops.wm.open_mainfile(filepath=str(r/'runs/motion-v39/character.blend'));rig=bpy.data.objects['Armature'];face=bpy.data.objects['Face'];report={}
if 'HairFlower_Core' in bpy.data.objects:bpy.data.objects.remove(bpy.data.objects['HairFlower_Core'],do_unlink=True)
points=[face.matrix_world@v.co for v in face.data.shape_keys.key_blocks[0].data];skin_slots={i for i,m in enumerate(face.data.materials) if 'Face_00_SKIN' in m.name};skin_faces=[tuple(p.vertices) for p in face.data.polygons if p.material_index in skin_slots];skin=BVHTree.FromPolygons(points,skin_faces)
def front_y(x,z):
 p,n,i,d=skin.ray_cast(Vector((x,-2,z)),Vector((0,1,0)));return p.y if p is not None else None
fringe=bpy.data.objects['Art_Fringe'];uv=fringe.data.uv_layers.active;value={}
for p in fringe.data.polygons:
 for li in p.loop_indices:value[fringe.data.loops[li].vertex_index]=round(uv.data[li].uv.y,5)
neighbors=[[] for _ in fringe.data.vertices]
for e in fringe.data.edges:a,b=e.vertices;neighbors[a].append(b);neighbors[b].append(a)
seen=set();moved=0
for seed in range(len(neighbors)):
 if seed in seen:continue
 stack=[seed];seen.add(seed);part=[]
 while stack:
  i=stack.pop();part.append(i)
  for j in neighbors[i]:
   if j not in seen:seen.add(j);stack.append(j)
 rings={}
 for i in part:rings.setdefault(value[i],[]).append(i)
 for ids in rings.values():
  center=sum((fringe.data.vertices[i].co for i in ids),Vector())/len(ids);x,y,z=center;sy=front_y(x,z);term=1-(x/.129)**2-((z-1.495)/.130)**2;cap=.01-.130*math.sqrt(max(0,term));blend=max(0,min(1,(z-1.525)/.038));blend=blend*blend*(3-2*blend)
  target=cap-.003 if sy is None else (sy-.009)*(1-blend)+(cap-.003)*blend
  if z>1.606:target=max(target,y) # roots stay buried in the scalp
  for i in ids:fringe.data.vertices[i].co.y+=target-y;moved+=1
bm=bmesh.new();bm.from_mesh(fringe.data);bmesh.ops.recalc_face_normals(bm,faces=list(bm.faces));bm.to_mesh(fringe.data);bm.free();report['fringe_fitted_vertices']=moved
# Front locks flow toward the waist instead of standing far in front of the chest.
hair=bpy.data.objects['Hair001'];nb=[[] for _ in hair.data.vertices]
for e in hair.data.edges:a,b=e.vertices;nb[a].append(b);nb[b].append(a)
seen=set()
for seed in range(len(nb)):
 if seed in seen:continue
 stack=[seed];seen.add(seed);part=[]
 while stack:
  i=stack.pop();part.append(i)
  for j in nb[i]:
   if j not in seen:seen.add(j);stack.append(j)
 q=np.array([hair.data.vertices[i].co[:] for i in part])
 if q[:,1].mean()<0 and q[:,2].min()<1.2 and q[:,2].max()>1.5:
  for i in part:
   p=hair.data.vertices[i].co;t=max(0,min(1,(1.25-p.z)/.34));p.x-=math.copysign(.035*t*math.sin(t*math.pi*.5),p.x);p.y+=.025*t;root=max(0,min(1,(p.z-1.49)/.065));root=root*root*(3-2*root);p.x-=math.copysign(.014*root,p.x);p.y+=.015*root
 elif q[:,1].mean()>=0 and q[:,2].min()<1.0:
  for i in part:
   p=hair.data.vertices[i].co;t=max(0,min(1,(1.22-p.z)/.56));p.x+=math.copysign(.034*math.sin(math.pi*.95*t)*t+.014*math.sin(math.pi*1.8*t)*t,p.x);p.y+=.025*t*t
# Continuous rear hair foundation closes the gaps left by the stock short-hair removal.
profiles=[(1.54,.118,.113,.010),(1.48,.132,.112,.030),(1.38,.155,.095,.092),(1.22,.170,.055,.138),(.99,.185,.037,.162),(.81,.193,.025,.177)];verts=[];faces=[];uvs=[];n=72
for k,(z,rx,ry,cy) in enumerate(profiles):
 for j in range(n+1):
  a=1.10+(math.tau-2.20)*j/n;wave=.0025*math.sin(a*9)*(k/(len(profiles)-1));verts.append((math.sin(a)*rx,cy-math.cos(a)*ry+wave,z));uvs.append((j/n,1-k/(len(profiles)-1)))
for k in range(len(profiles)-1):
 for j in range(n):a=k*(n+1)+j;faces.append((a,a+1,a+n+2,a+n+1))
data=bpy.data.meshes.new('Art_HairFoundation');data.from_pydata(verts,[],faces);data.update();o=bpy.data.objects.new('Hair001_ArtUnderlayer',data);bpy.context.scene.collection.objects.link(o);o.parent=rig;mat=hair.data.materials[0].copy();mat.name='Art_InnerCopperHair';mat.vrm_addon_extension.mtoon1.pbr_metallic_roughness.base_color_factor=(.88,.82,.78,1);data.materials.append(mat);layer=data.uv_layers.new(name='UVMap')
for p in data.polygons:
 p.use_smooth=True
 for li in p.loop_indices:layer.data[li].uv=uvs[data.loops[li].vertex_index]
tree=KDTree(len(hair.data.vertices))
for v in hair.data.vertices:tree.insert(v.co,v.index)
tree.balance()
for g in hair.vertex_groups:o.vertex_groups.new(name=g.name)
for v in data.vertices:
 amounts={}
 for co,index,distance in tree.find_n(v.co,4):
  for g in hair.data.vertices[index].groups:amounts[g.group]=amounts.get(g.group,0)+g.weight/max(distance,.002)**2
 selected=sorted(amounts.items(),key=lambda row:row[1],reverse=True)[:4];total=sum(w for _,w in selected)
 for group,weight in selected:o.vertex_groups[group].add([v.index],weight/total,'REPLACE')
o.modifiers.new('Armature','ARMATURE').object=rig;bpy.context.view_layer.objects.active=o;solid=o.modifiers.new('Hair foundation thickness','SOLIDIFY');solid.thickness=.001;bpy.ops.object.modifier_apply(modifier=solid.name);bm=bmesh.new();bm.from_mesh(o.data);bmesh.ops.recalc_face_normals(bm,faces=list(bm.faces));bm.to_mesh(o.data);bm.free();report['foundation_vertices']=len(o.data.vertices)
# Make brows actual expressive geometry. Preserve all original keys, UVs and skinning for other parts.
old=face.data;group_names=[g.name for g in face.vertex_groups];old_mats=list(old.materials);brow_slots={i for i,m in enumerate(old_mats) if 'FaceBrow' in m.name};brow_ids=sorted({i for p in old.polygons if p.material_index in brow_slots for i in p.vertices});kept_polys=[p for p in old.polygons if p.material_index not in brow_slots];keep=sorted({i for p in kept_polys for i in p.vertices});remap={old:new for new,old in enumerate(keep)}
key_data=[{'name':k.name,'co':np.array([v.co[:] for v in k.data]),'relative':k.relative_key.name,'min':k.slider_min,'max':k.slider_max} for k in old.shape_keys.key_blocks];basis=key_data[0]['co'];weights=[[(g.group,g.weight) for g in v.groups] for v in old.vertices];vertices=[tuple(basis[i]) for i in keep];polygons=[tuple(remap[i] for i in p.vertices) for p in kept_polys];material_ids=[p.material_index for p in kept_polys];uv_layers={layer.name:[tuple(layer.data[li].uv) for p in kept_polys for li in p.loop_indices] for layer in old.uv_layers};original_polys=len(polygons);inverse=face.matrix_world.inverted();new_points=[];new_faces=[]
for sign in [-1,1]:
 start=len(new_points);steps=20
 for j in range(steps+1):
  t=j/steps;x=sign*(.022+.047*t);z=1.477+.004*t+.002*math.sin(math.pi*t);width=max(.00015,.0034*math.sin(math.pi*(.13+.86*t))**.6*(1-.45*t));y=front_y(x,z)-.0012
  for dy,dz in [(-.0004,-width/2),(-.0004,width/2),(.0004,width/2),(.0004,-width/2)]:new_points.append(inverse@Vector((x,y+dy,z+dz)))
 for j in range(steps):
  for k in range(4):a=start+j*4+k;b=start+j*4+(k+1)%4;new_faces.append((a,b,b+4,a+4))
 new_faces.extend([(start+3,start+2,start+1,start),tuple(start+steps*4+k for k in range(4))])
offset=len(vertices);vertices.extend(tuple(v) for v in new_points);polygons.extend(tuple(i+offset for i in p) for p in new_faces);material_ids.extend([len(old_mats)]*len(new_faces));material=bpy.data.materials.new('N00_Art_Brow_FACE');material.use_nodes=True;material.vrm_addon_extension.mtoon1.enabled=True;material.vrm_addon_extension.mtoon1.pbr_metallic_roughness.base_color_factor=(.11,.035,.015,1);material.vrm_addon_extension.mtoon1.extensions.vrmc_materials_mtoon.shade_color_factor=(.07,.02,.009)
mesh=bpy.data.meshes.new('Art_ExpressiveFace');mesh.from_pydata(vertices,[],polygons);mesh.update()
for m in old_mats+[material]:mesh.materials.append(m)
for p,mat_id in zip(mesh.polygons,material_ids):p.material_index=mat_id;p.use_smooth=True
for name,rows in uv_layers.items():
 layer=mesh.uv_layers.new(name=name)
 for i,uv in enumerate(rows):layer.data[i].uv=uv
# Interpolate existing brow expression deltas onto the new stroke, rather than making a static decal.
brow_basis=basis[brow_ids];neighbors=[]
for p in new_points:
 distance=np.linalg.norm(brow_basis-np.array(p),axis=1);ids=np.argsort(distance)[:3];weight=1/np.maximum(distance[ids],.001)**2;weight/=weight.sum();neighbors.append((np.array(brow_ids)[ids],weight))
face.shape_key_clear();face.data=mesh;face.vertex_groups.clear()
for group_name in group_names:face.vertex_groups.new(name=group_name)
head=face.vertex_groups.get('J_Bip_C_Head') or face.vertex_groups.new(name='J_Bip_C_Head')
for new,i in enumerate(keep):
 for group,w in weights[i]:face.vertex_groups[group].add([new],w,'REPLACE')
head.add(list(range(offset,len(vertices))),1,'REPLACE')
for source in key_data:
 key=face.shape_key_add(name=source['name'],from_mix=False);key.slider_min=source['min'];key.slider_max=source['max'];co=list(source['co'][keep]);delta=source['co']-basis
 for p,(ids,w) in zip(new_points,neighbors):co.append(np.array(p)+(delta[ids]*w[:,None]).sum(0))
 for point,value in zip(key.data,co):point.co=value
for source in key_data:face.data.shape_keys.key_blocks[source['name']].relative_key=face.data.shape_keys.key_blocks[source['relative']]
bm=bmesh.new();bm.from_mesh(face.data);bm.faces.ensure_lookup_table();bmesh.ops.recalc_face_normals(bm,faces=list(bm.faces)[original_polys:]);bm.to_mesh(face.data);bm.free();report['brows']={'replaced_material_planes':len(brow_ids),'new_stroke_vertices':len(new_points),'keys_preserved':len(key_data),'morph_motion':'three-neighbor interpolation of original brow displacements'}
error=float(np.linalg.norm(np.array([v.co[:] for v in face.data.shape_keys.key_blocks[0].data])[:offset]-basis[keep],axis=1).max());report['retained_face_basis_max_error_m']=error;assert error<1e-7,error
# Replace the first pass's stiff polygon fans with softly corrugated, curved cloth folds.
for obj in list(bpy.data.objects):
 if obj.name.startswith('Art_Detail_J_Bip_C_UpperChest_Art_WarmSilk'):
  bm=bmesh.new();bm.from_mesh(obj.data);bmesh.ops.delete(bm,geom=[v for v in bm.verts if v.co.z<1.28],context='VERTS');bm.to_mesh(obj.data);bm.free()
verts=[];faces=[]
for tier in range(4):
 top=1.225-tier*.022;width=.037-tier*.004;start=len(verts);verts.append((0,-.149,top))
 for k in range(1,5):
  t=k/4
  for j in range(25):
   a=-1.2+2.4*j/24;verts.append((width*t*math.sin(a),-.149-.006*t*math.cos(a)+.0017*t*math.cos(a*9),top-.025*t*math.cos(a)))
 for j in range(24):faces.append((start,start+1+j,start+2+j))
 for k in range(3):
  for j in range(24):a=start+1+k*25+j;faces.append((a,a+25,a+26,a+1))
data=bpy.data.meshes.new('Art_SoftJabot');data.from_pydata(verts,[],faces);data.update();obj=bpy.data.objects.new('Art_SoftJabot',data);bpy.context.scene.collection.objects.link(obj);obj.parent=rig;data.materials.append(bpy.data.materials['Art_WarmSilk']);obj.vertex_groups.new(name='J_Bip_C_UpperChest').add(list(range(len(verts))),1,'REPLACE');data.uv_layers.new(name='UVMap');obj.modifiers.new('Armature','ARMATURE').object=rig;bpy.context.view_layer.objects.active=obj;mod=obj.modifiers.new('Soft cloth thickness','SOLIDIFY');mod.thickness=.0008;bpy.ops.object.modifier_apply(modifier=mod.name)
bm=bmesh.new();bm.from_mesh(data);bmesh.ops.recalc_face_normals(bm,faces=list(bm.faces));bm.to_mesh(data);bm.free()
for p in data.polygons:p.use_smooth=True
rig.data.vrm_addon_extension.vrm0.meta.version=name;bpy.ops.wm.save_as_mainfile(filepath=str(out/'character.blend'));(out/'humanoid-map.json').write_bytes((r/'runs/motion-v39/humanoid-map.json').read_bytes());(out/'art-changes.json').write_text(json.dumps(report,indent=2));print(json.dumps(report),flush=True)
