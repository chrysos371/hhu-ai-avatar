"""Add a shared skirt support and calibrate the rigid grip without changing appearance design."""
import bpy,sys,pathlib,json
from mathutils import Vector
r=pathlib.Path('/data/Users/zyyh/runtime/blender-avatar');out=r/'runs/motion-v6';out.mkdir(exist_ok=False);sys.path.insert(0,str(r/'addons'));bpy.ops.preferences.addon_enable(module='io_scene_vrm');bpy.ops.wm.open_mainfile(filepath=str(r/'runs/motion-v5/character.blend'));rig=bpy.data.objects['Armature']
for o in bpy.data.objects:
 if o.type=='MESH' and o.name.startswith('Claude_Book'):
  delta=o.matrix_world.inverted().to_3x3()@Vector((.015,0,-.018))
  for v in o.data.vertices:v.co+=delta
  o.data.update()
# A puff does not cross the elbow; it follows the upper arm as a volume.
for side in ['L','R']:
 o=bpy.data.objects[f'{side}_PuffSleeve'];o.vertex_groups.clear();o.vertex_groups.new(name=f'J_Bip_{side}_UpperArm').add(list(range(len(o.data.vertices))),1,'REPLACE')
bpy.context.view_layer.objects.active=rig;rig.select_set(True);bpy.ops.object.mode_set(mode='EDIT');b=rig.data.edit_bones.new('HHU_SkirtFront');b.parent=rig.data.edit_bones['J_Bip_C_Hips'];b.head=b.parent.head;b.tail=b.head+Vector((0,0,-.45));b.align_roll(Vector((0,1,0)));bpy.ops.object.mode_set(mode='OBJECT')
changed=[]
for o in bpy.data.objects:
 if o.type!='MESH' or not(o.name.startswith(('Dress','Apron','Claude_Gold_J_Bip_C_Hips','Claude_Ink_J_Bip_C_Hips'))):continue
 names={g.index:g.name for g in o.vertex_groups};amounts=[]
 for v in o.data.vertices:amounts.append(sum(g.weight for g in v.groups if names[g.group] in ['J_Bip_L_UpperLeg','J_Bip_R_UpperLeg']))
 for name in ['J_Bip_L_UpperLeg','J_Bip_R_UpperLeg']:
  if name in o.vertex_groups:o.vertex_groups.remove(o.vertex_groups[name])
 g=o.vertex_groups.new(name='HHU_SkirtFront')
 for i,w in enumerate(amounts):
  if w>1e-7:g.add([i],w,'REPLACE')
 changed.append(o.name)
rig.data.vrm_addon_extension.vrm0.meta.version='motion-v6';bpy.ops.wm.save_as_mainfile(filepath=str(out/'character.blend'));(out/'changes.json').write_text(json.dumps({'skirt_support':changed,'driver':'HHU_SkirtFront follows the forward leg pitch with a 0.6 soft ratio; app constraint, not full cloth simulation','puff':'rigid upper arm volume, elbow-crossing sleeve keeps continuous weights','grip_world_delta_m':[.015,0,-.018]},indent=2))
