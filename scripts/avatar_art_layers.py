"""Refine real render findings: hide strand cut roots, layer fringe, fit rear foundation, add skirt frill."""
import bpy,bmesh,sys,pathlib,math,json,numpy as np
from mathutils import Vector
from mathutils.kdtree import KDTree
from mathutils.bvhtree import BVHTree
r=pathlib.Path('/data/Users/zyyh/runtime/blender-avatar');out=r/'runs/motion-v43';out.mkdir(exist_ok=False);sys.path.insert(0,str(r/'addons'));bpy.ops.preferences.addon_enable(module='io_scene_vrm');bpy.ops.wm.open_mainfile(filepath=str(r/'runs/motion-v42/character.blend'));rig=bpy.data.objects['Armature'];hair=bpy.data.objects['Hair001'];fringe=bpy.data.objects['Art_Fringe'];report={}
def components(o):
 nb=[[] for _ in o.data.vertices]
 for e in o.data.edges:a,b=e.vertices;nb[a].append(b);nb[b].append(a)
 seen=set();parts=[]
 for seed in range(len(nb)):
  if seed in seen:continue
  seen.add(seed);stack=[seed];ids=[]
  while stack:
   i=stack.pop();ids.append(i)
   for j in nb[i]:
    if j not in seen:seen.add(j);stack.append(j)
  parts.append(ids)
 return parts
def uv_v(o):
 result={};layer=o.data.uv_layers.active
 for p in o.data.polygons:
  for li in p.loop_indices:result[o.data.loops[li].vertex_index]=round(layer.data[li].uv.y,5)
 return result
values=uv_v(fringe);offsets=[-.008,0,.002,-.003,.001,-.014]
for c,ids in enumerate(components(fringe)):
 rings={}
 for i in ids:rings.setdefault(values[i],[]).append(i)
 for row in rings.values():
  center=sum((fringe.data.vertices[i].co for i in row),Vector())/len(row);fade=max(0,min(1,(1.606-center.z)/.055))
  for i in row:
   p=fringe.data.vertices[i].co;p.y=center.y+(p.y-center.y)*.60+offsets[c]*fade
values=uv_v(hair)
for ids in components(hair):
 points=np.array([hair.data.vertices[i].co[:] for i in ids]);lo=points.min(0);hi=points.max(0)
 if lo[2]<1.0 and hi[2]>1.5 and points[:,1].mean()>=0:
  for i in ids:
   p=hair.data.vertices[i].co;t=max(0,min(1,(p.z-1.48)/.075));p.x*=1-.025*t;term=1-(p.x/.129)**2-((p.z-1.495)/.130)**2;cap=.01+.130*math.sqrt(max(0,term));p.y=min(p.y,p.y*(1-t)+(cap-.003)*t)
 elif lo[2]<1.2 and hi[2]>1.5 and points[:,1].mean()<0:
  rings={}
  for i in ids:rings.setdefault(values[i],[]).append(i)
  for row in rings.values():
   center=sum((hair.data.vertices[i].co for i in row),Vector())/len(row)
   for i in row:hair.data.vertices[i].co.x=center.x+(hair.data.vertices[i].co.x-center.x)*.76
# Fit the underlayer inside the actual strand envelope instead of letting it cover the strands in a belt.
tree=KDTree(len(hair.data.vertices));n=0
for v in hair.data.vertices:
 if v.co.y>.045:tree.insert((v.co.x,v.co.z,0),v.index);n+=1
tree.balance();surface_points=[];surface_faces=[]
for name in ['Blouse','Corset','ShoulderYoke','HighCollar']:
 obj=bpy.data.objects[name];obj.data.calc_loop_triangles();offset=len(surface_points);surface_points.extend(obj.matrix_world@v.co for v in obj.data.vertices);surface_faces.extend(tuple(offset+i for i in t.vertices) for t in obj.data.loop_triangles)
surface=BVHTree.FromPolygons(surface_points,surface_faces,all_triangles=True);o=bpy.data.objects['Hair001_ArtUnderlayer']
for v in o.data.vertices:
 p=v.co;near=tree.find_n((p.x,p.z,0),12);target=float(np.quantile([hair.data.vertices[i].co.y for co,i,d in near],.35))-.009;point,normal,index,distance=surface.ray_cast(Vector((p.x,2,p.z)),Vector((0,-1,0)))
 if point is not None:target=max(target,point.y+.009)
 p.y=min(p.y,target)
 t=max(0,min(1,(.94-p.z)/.13));p.z-=.018*t**4*(.55+.45*math.sin(p.x*78))
report['hair']='layer separation and thinner fringe sections; buried rear roots; continuous underlayer kept inside actual outer strands'
# Pleated ivory petticoat covers the heavy dark bottom edge without changing accepted skirt weights.
source=bpy.data.objects['Dress_Ivory'];tree=KDTree(len(source.data.vertices))
for v in source.data.vertices:tree.insert(v.co,v.index)
tree.balance();verts=[];faces=[];uvs=[];n=192
for k,(z,rx,ry) in enumerate([(.149,.437,.321),(.132,.444,.327),(.112,.448,.331),(.095,.450,.333)]):
 t=k/3
 for j in range(n+1):
  a=j*math.tau/n;pleat=1+.012*t*math.cos(48*a);verts.append((math.sin(a)*rx*pleat,-math.cos(a)*ry*pleat,z+.0015*t*math.cos(48*a)));uvs.append((j/n,t))
for k in range(3):
 for j in range(n):a=k*(n+1)+j;faces.append((a,a+n+1,a+n+2,a+1))
data=bpy.data.meshes.new('Art_PleatedPetticoat');data.from_pydata(verts,[],faces);data.update();o=bpy.data.objects.new('Dress_ArtPetticoat',data);bpy.context.scene.collection.objects.link(o);o.parent=rig;data.materials.append(bpy.data.materials['Art_WarmSilk']);uv=data.uv_layers.new(name='UVMap')
for p in data.polygons:
 p.use_smooth=True
 for li in p.loop_indices:uv.data[li].uv=uvs[data.loops[li].vertex_index]
for g in source.vertex_groups:o.vertex_groups.new(name=g.name)
for v in data.vertices:
 amounts={}
 for co,index,distance in tree.find_n(v.co,4):
  for g in source.data.vertices[index].groups:amounts[g.group]=amounts.get(g.group,0)+g.weight/max(distance,.002)**2
 rows=sorted(amounts.items(),key=lambda row:row[1],reverse=True)[:4];total=sum(w for _,w in rows)
 for group,weight in rows:o.vertex_groups[group].add([v.index],weight/total,'REPLACE')
o.modifiers.new('Armature','ARMATURE').object=rig;bpy.context.view_layer.objects.active=o;mod=o.modifiers.new('Cloth thickness','SOLIDIFY');mod.thickness=.001;bpy.ops.object.modifier_apply(modifier=mod.name)
for obj in [hair,fringe,bpy.data.objects['Hair001_ArtUnderlayer'],o]:
 bm=bmesh.new();bm.from_mesh(obj.data);bmesh.ops.recalc_face_normals(bm,faces=list(bm.faces));bm.to_mesh(obj.data);bm.free();obj.data.update()
report['petticoat']='pleated real cloth geometry, inherited nearest accepted dress skin weights';rig.data.vrm_addon_extension.vrm0.meta.version='motion-v43';bpy.ops.wm.save_as_mainfile(filepath=str(out/'character.blend'));(out/'humanoid-map.json').write_bytes((r/'runs/motion-v42/humanoid-map.json').read_bytes());(out/'art-changes.json').write_text(json.dumps(report,indent=2));print(json.dumps(report),flush=True)
