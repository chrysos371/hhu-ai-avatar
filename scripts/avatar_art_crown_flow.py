"""Rebuild rear locks continuously from the crown, removing the cap-to-lock cut line seen in renders."""
import bpy,bmesh,sys,pathlib,json,math,numpy as np
from mathutils import Vector
from mathutils.bvhtree import BVHTree
from mathutils.kdtree import KDTree
r=pathlib.Path('/data/Users/zyyh/runtime/blender-avatar');out=r/'runs/motion-v46';out.mkdir(exist_ok=False);sys.path.insert(0,str(r/'addons'));bpy.ops.preferences.addon_enable(module='io_scene_vrm');bpy.ops.wm.open_mainfile(filepath=str(r/'runs/motion-v45/character.blend'));rig=bpy.data.objects['Armature'];hair=bpy.data.objects['Hair001'];nb=[[] for _ in hair.data.vertices]
for e in hair.data.edges:a,b=e.vertices;nb[a].append(b);nb[b].append(a)
seen=set();parts=[]
for seed in range(len(nb)):
 if seed in seen:continue
 seen.add(seed);stack=[seed];ids=[]
 while stack:
  i=stack.pop();ids.append(i)
  for j in nb[i]:
   if j not in seen:seen.add(j);stack.append(j)
 parts.append(ids)
cap=set(max(parts,key=len));hair.data.calc_loop_triangles();points=[v.co.copy() for v in hair.data.vertices];surface=BVHTree.FromPolygons(points,[tuple(t.vertices) for t in hair.data.loop_triangles if all(i in cap for i in t.vertices)],all_triangles=True);tree=KDTree(len(points));source_weights=[]
for v in hair.data.vertices:tree.insert(v.co,v.index);source_weights.append([(g.group,g.weight) for g in v.groups])
tree.balance();remove=set()
for ids in parts:
 q=np.array([points[i] for i in ids])
 if len(ids)<500 and q[:,1].mean()>=0 and q[:,2].min()<1.0:remove.update(ids)
bm=bmesh.new();bm.from_mesh(hair.data);bm.verts.ensure_lookup_table();bmesh.ops.delete(bm,geom=[bm.verts[i] for i in remove],context='VERTS');bm.to_mesh(hair.data);bm.free()
verts=[];faces=[];uvs=[];cross=10;steps=54
def smooth(t):t=max(0,min(1,t));return t*t*(3-2*t)
def curve(c,t):
 p=t*(len(c)-1);i=min(len(c)-2,int(p));u=p-i;a=c[max(0,i-1)];b=c[i];cc=c[i+1];d=c[min(len(c)-1,i+2)];return .5*((2*b)+(-a+cc)*u+(2*a-5*b+4*cc-d)*u*u+(-a+3*b-3*cc+d)*u*u*u)
def center(c,t):
 p=curve(c,t)
 if p.z>1.455:
  q,n,index,distance=surface.find_nearest(p)
  if q is not None:
   if n.dot(q-Vector((0,.01,1.495)))<0:n.negate()
   p=p.lerp(q+n*.0025,smooth((p.z-1.455)/.055))
 return p
for j,phi in enumerate(np.linspace(1.15,math.tau-1.15,16)):
 x=math.sin(phi);back=max(0,-math.cos(phi));controls=list(map(Vector,[(.015*x,.01-.018*math.cos(phi),1.632),(.070*x,.01-.083*math.cos(phi),1.602),(.118*x,.01-.125*math.cos(phi),1.52),(.170*x,.12+.080*back,1.38),(.205*x+.010*math.sin(j),.18+.065*back,1.07),(.245*x+.015*math.sin(j*.8),.205+.055*back,.84),(.23*x+.025*math.sin(j*.8+.4),.215+.05*back,.72+.045*math.sin(j*1.7))]));start=len(verts)
 for k in range(steps):
  t=k/steps;p=center(controls,t);tangent=(center(controls,min(1,t+.001))-center(controls,max(0,t-.001))).normalized();normal=Vector((x,-math.cos(phi),.08)).normalized()
  if p.z>1.50:
   q,n,index,distance=surface.find_nearest(p)
   if q is not None:
    if n.dot(q-Vector((0,.01,1.495)))<0:n.negate()
    normal=n
  side=tangent.cross(normal).normalized();normal=side.cross(tangent).normalized();width=(.008+.034*smooth(t*4))*(.93+.07*math.sin(j*1.5)**2)*max(.045,math.sqrt(1-t));depth=.0032*(.6+.4*smooth(t*5))*max(.08,math.sqrt(1-t))
  for a in range(cross):
   angle=a*math.tau/cross;verts.append(p+side*(width*.5*math.cos(angle))+normal*(depth*math.sin(angle)));uvs.append((a/cross,1-t))
 for k in range(steps-1):
  for a in range(cross):i=start+k*cross+a;b=start+k*cross+(a+1)%cross;faces.append((i,i+cross,b+cross,b))
 faces.append(tuple(start+a for a in range(cross)));tip=len(verts);verts.append(center(controls,1));uvs.append((.5,0))
 for a in range(cross):faces.append((start+(steps-1)*cross+a,tip,start+(steps-1)*cross+(a+1)%cross))
mesh=bpy.data.meshes.new('Art_CrownToTipLocks');mesh.from_pydata(verts,[],faces);mesh.update();o=bpy.data.objects.new('Hair001_ArtOuter',mesh);bpy.context.scene.collection.objects.link(o);o.parent=rig;mesh.materials.append(hair.data.materials[0]);uv=mesh.uv_layers.new(name='UVMap')
for p in mesh.polygons:
 p.use_smooth=True
 for li in p.loop_indices:uv.data[li].uv=uvs[mesh.loops[li].vertex_index]
for g in hair.vertex_groups:o.vertex_groups.new(name=g.name)
for v in mesh.vertices:
 amounts={}
 for co,index,distance in tree.find_n(v.co,4):
  for group,weight in source_weights[index]:amounts[group]=amounts.get(group,0)+weight/max(distance,.002)**2
 rows=sorted(amounts.items(),key=lambda row:row[1],reverse=True)[:4];total=sum(w for _,w in rows)
 for group,weight in rows:o.vertex_groups[group].add([v.index],weight/total,'REPLACE')
o.modifiers.new('Armature','ARMATURE').object=rig
for obj in [hair,o]:
 bm=bmesh.new();bm.from_mesh(obj.data);bmesh.ops.recalc_face_normals(bm,faces=list(bm.faces));bm.to_mesh(obj.data);bm.free();obj.data.update()
rig.data.vrm_addon_extension.vrm0.meta.version='motion-v46';bpy.ops.wm.save_as_mainfile(filepath=str(out/'character.blend'));(out/'humanoid-map.json').write_bytes((r/'runs/motion-v45/humanoid-map.json').read_bytes());(out/'art-changes.json').write_text(json.dumps({'removed_rear_vertices':len(remove),'new_rear_vertices':len(verts),'continuous_crown_to_tip_locks':16,'shared_tip_poles':True,'physics':'nearest accepted spring skin weights, max four influences; skeleton unchanged'},indent=2));print('Continuous crown-to-tip rear hair saved',flush=True)
