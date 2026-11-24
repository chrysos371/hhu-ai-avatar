"""Repair a diagnosed frame-conversion error; assert global neutral geometry stays within the local repair budget."""
import bpy,sys,pathlib,numpy as np,json
from mathutils import Vector
r=pathlib.Path('/data/Users/zyyh/runtime/blender-avatar');out=r/'runs/motion-v19';out.mkdir(exist_ok=False);sys.path.insert(0,str(r/'addons'));bpy.ops.preferences.addon_enable(module='io_scene_vrm');bpy.ops.wm.open_mainfile(filepath=str(r/'runs/motion-v8/character.blend'));baseline=np.array([v.co[:] for v in bpy.data.objects['Body'].data.vertices]);bpy.ops.wm.open_mainfile(filepath=str(r/'runs/motion-v16/character.blend'));body=bpy.data.objects['Body'];rig=bpy.data.objects['Armature'];current=np.array([v.co[:] for v in body.data.vertices]);bad=np.flatnonzero(np.linalg.norm(current-baseline,axis=1)>.01);to_mesh=body.matrix_world.inverted()@rig.matrix_world
for i in bad:body.data.vertices[int(i)].co=to_mesh@Vector(current[i])
fixed=np.array([v.co[:] for v in body.data.vertices]);delta=np.linalg.norm(fixed-baseline,axis=1);assert delta.max()<.0007,(bad.tolist(),float(delta.max()))
# Read mesh points in the same armature coordinate system as the actual bone heads.
space=rig.matrix_world.inverted()@body.matrix_world;points=np.array([space@v.co for v in body.data.vertices]);bpy.context.view_layer.objects.active=rig;rig.select_set(True);bpy.ops.object.mode_set(mode='EDIT');shifts={}
for side in ['L','R']:
 for finger in ['Index','Middle','Ring','Little']:
  names=[f'J_Bip_{side}_{finger}{k}' for k in [1,2,3]];verts=[v.index for v in body.data.vertices if sum(g.weight for g in v.groups if body.vertex_groups[g.group].name in names)>.7];skin=points[verts];chain=[rig.data.edit_bones[n] for n in names];move=[]
  for bone in chain:
   band=skin[abs(skin[:,0]-bone.head.x)<.003]
   if len(band)<3:band=skin[np.argsort(abs(skin[:,0]-bone.head.x))[:8]]
   move.append(float((band[:,2].min()+band[:,2].max())*.5-bone.head.z))
  move[0]=move[1];original=[(b.head.copy(),b.tail.copy(),b.z_axis.copy()) for b in chain]
  for b in chain:b.use_connect=False
  for i,b in enumerate(chain):
   head,tail,z=original[i];head.z+=move[i];tail.z+=move[min(i+1,2)];b.head=head;b.tail=tail;b.align_roll(z)
  shifts[side+finger]=move
bpy.ops.object.mode_set(mode='OBJECT');rig.data.vrm_addon_extension.vrm0.meta.version='motion-v19';bpy.ops.wm.save_as_mainfile(filepath=str(out/'character.blend'));(out/'humanoid-map.json').write_bytes((r/'runs/motion-v16/humanoid-map.json').read_bytes());(out/'neutral-integrity.json').write_text(json.dumps({'repaired_vertex_ids':bad.tolist(),'incorrect_frame_max_displacement_m':float(np.linalg.norm(current-baseline,axis=1).max()),'corrected_max_neutral_delta_m':float(delta.max()),'budget_m':.0007,'joint_center_additional_shifts_m':shifts,'coordinate_conversion':'mesh.matrix_world.inverse @ rig.matrix_world @ armature_point'},indent=2));print('global neutral displacement',float(delta.max()),'repaired vertices',len(bad),flush=True)
