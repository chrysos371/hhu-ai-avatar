"""Consistent front/back routing per connected lock, preserving scalp attachment."""
import bpy,pathlib,sys,json,uuid
from mathutils import Vector,Matrix
r=pathlib.Path('/data/Users/zyyh/runtime/blender-avatar');out=r/'runs/repair-v3b';out.mkdir(exist_ok=False);sys.path.insert(0,str(r/'addons'));bpy.ops.preferences.addon_enable(module='io_scene_vrm');bpy.ops.wm.open_mainfile(filepath=str(r/'runs/repair-v2/character.blend'));hair=bpy.data.objects['Hair001'];rig=bpy.data.objects['Armature'];face=bpy.data.objects['Face'];deps=bpy.context.evaluated_depsgraph_get();surfaces=[bpy.data.objects[n] for n in ['Body','Blouse','Corset','Dress_Ivory']]
neighbours=[[] for v in hair.data.vertices]
for e in hair.data.edges:a,b=e.vertices;neighbours[a].append(b);neighbours[b].append(a)
world=[hair.matrix_world@v.co for v in hair.data.vertices];seen=set();locks=[]
for start in range(len(world)):
 if start in seen:continue
 seen.add(start);stack=[start];component=[]
 while stack:
  i=stack.pop();component.append(i)
  for j in neighbours[i]:
   if j not in seen:seen.add(j);stack.append(j)
 locks.append(component)
def hit(obj,origin,direction):
 inv=obj.matrix_world.inverted();ok,p,_,_=obj.evaluated_get(deps).ray_cast(inv@origin,inv.to_3x3()@direction);return obj.matrix_world@p if ok else None
moved=0
for indices in locks:
 low=[world[i] for i in indices if world[i].z<1.45];front=(sum(v.y for v in low)/len(low)<.015) if low else (sum(world[i].y for i in indices)/len(indices)<0)
 for i in indices:
  p=world[i].copy();x,y,z=p
  if z>1.515:continue
  direction=Vector((0,1 if front else -1,0));origin=Vector((x,-2 if front else 2,z));objects=[face] if z>1.40 else surfaces
  hits=[h for o in objects if (h:=hit(o,origin,direction)) is not None]
  if hits:
   ys=[h.y for h in hits];p.y=min(p.y,min(ys)-.008) if front else max(p.y,max(ys)+.015)
  # Side fringe clears the cheek at triangle interiors as well as at its vertices.
  if 1.41<z<1.49 and abs(x)>.060 and y<0:
   side=1 if x>0 else -1;h=hit(face,Vector((side*2,p.y,z)),Vector((-side,0,0)))
   if h is not None:p.x=side*max(abs(p.x),abs(h.x)+.006)
  if (p-world[i]).length>1e-7:moved+=1
  hair.data.vertices[i].co=hair.matrix_world.inverted()@p
# Arm colliders move with the arm instead of remaining fixed at the shoulder.
secondary=rig.data.vrm_addon_extension.vrm0.secondary_animation
for side in ['L','R']:
 group=secondary.collider_groups.add();group.uuid=str(uuid.uuid4());name=f'J_Bip_{side}_UpperArm';group.node.bone_name=name;b=rig.data.bones[name]
 for t in [.3,.7]:
  centre=b.head_local.lerp(b.tail_local,t);empty=bpy.data.objects.new('HHU_UpperArmCollider',None);bpy.context.scene.collection.objects.link(empty);empty.empty_display_type='SPHERE';empty.empty_display_size=.060;empty.parent=rig;empty.parent_type='BONE';empty.parent_bone=name;empty.matrix_world=Matrix.Translation(centre);group.colliders.add().bpy_object=empty
 for spring in secondary.bone_groups:spring.collider_groups.add().collider_group_uuid=group.uuid
rig.data.vrm_addon_extension.vrm0.meta.version='repair-v3';bpy.data.orphans_purge(do_local_ids=True,do_linked_ids=False,do_recursive=True);bpy.ops.wm.save_as_mainfile(filepath=str(out/'character.blend'));(out/'changes.json').write_text(json.dumps({'connected_locks':len(locks),'routed_vertices':moved,'root_boundary_z':1.515,'additional_moving_arm_colliders':4,'original_v2_preserved':True},indent=2))
