"""Rebuild lock connectivity before routing, preventing UV/normal seams from splitting locks."""
import bpy,bmesh,pathlib,sys,json,math
from mathutils import Vector
r=pathlib.Path('/data/Users/zyyh/runtime/blender-avatar');out=r/'runs/repair-v4';out.mkdir(exist_ok=False);sys.path.insert(0,str(r/'addons'));bpy.ops.preferences.addon_enable(module='io_scene_vrm');bpy.ops.wm.open_mainfile(filepath=str(r/'runs/repair-v3b/character.blend'));hair=bpy.data.objects['Hair001'];rig=bpy.data.objects['Armature'];mats=list(hair.data.materials)
with bpy.data.libraries.load(str(r/'runs/outfit-v4/character.blend'),link=False) as (_,dst):dst.objects=['Hair001']
o=dst.objects[0];hair.data=o.data.copy();bpy.data.objects.remove(o,do_unlink=True);hair.data.materials.clear()
for m in mats:hair.data.materials.append(m)
start=len(hair.data.vertices);bm=bmesh.new();bm.from_mesh(hair.data);bmesh.ops.remove_doubles(bm,verts=list(bm.verts),dist=.000002);welded=len(bm.verts);edges=[e for e in bm.edges if abs(e.verts[0].co.z-e.verts[1].co.z)>.045];bmesh.ops.subdivide_edges(bm,edges=edges,cuts=2,use_grid_fill=True);bm.to_mesh(hair.data);bm.free();bpy.context.view_layer.update();deps=bpy.context.evaluated_depsgraph_get()
neighbours=[[] for _ in hair.data.vertices]
for e in hair.data.edges:a,b=e.vertices;neighbours[a].append(b);neighbours[b].append(a)
points=[hair.matrix_world@v.co for v in hair.data.vertices];seen=set();locks=[]
for start_i in range(len(points)):
 if start_i in seen:continue
 stack=[start_i];seen.add(start_i);indices=[]
 while stack:
  i=stack.pop();indices.append(i)
  for j in neighbours[i]:
   if j not in seen:seen.add(j);stack.append(j)
 locks.append(indices)
surfaces=[bpy.data.objects[n] for n in ['Body','Face','Blouse','Corset','Dress_Ivory']]
def hit(o,x,z,front):
 inv=o.matrix_world.inverted();ok,p,_,_=o.evaluated_get(deps).ray_cast(inv@Vector((x,-2 if front else 2,z)),inv.to_3x3()@Vector((0,1 if front else -1,0)));return (o.matrix_world@p).y if ok else None
routed=0
for indices in locks:
 sample=[points[i].y for i in indices if points[i].z<1.45];front=(sum(sample)/len(sample)<.012) if sample else (sum(points[i].y for i in indices)/len(indices)<0)
 for i in indices:
  x,y,z=points[i];t=max(0,min(1,(1.48-z)/.78))
  if z<1.47:
   x+=math.copysign(.022*math.sin(t*math.pi*.8)+.010*t*math.sin(2*math.pi*t),x)
   y+=.022*t if not front else -.008*t
  if z<1.515:
   ys=[q for o in surfaces if (q:=hit(o,x,z,front)) is not None]
   if ys:y=min(y,min(ys)-.012) if front else max(y,max(ys)+.016);routed+=1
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
rig.data.vrm_addon_extension.vrm0.meta.version='repair-v4';bpy.data.orphans_purge(do_local_ids=True,do_linked_ids=False,do_recursive=True);bpy.ops.wm.save_as_mainfile(filepath=str(out/'character.blend'));(out/'changes.json').write_text(json.dumps({'source_vertices':start,'welded_vertices':welded,'final_vertices':len(hair.data.vertices),'real_connected_locks':len(locks),'routed_vertices':routed,'method':'weld geometric seams before subdivisions and consistent whole-lock front/back clearance; intentional scalp roots fixed above z=1.515'},indent=2))
