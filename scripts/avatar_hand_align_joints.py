"""Match thumb phalange lengths and hinge directions to this mesh; keep neutral shape intact."""
import bpy,sys,pathlib,json,importlib.util,numpy as np
from mathutils import Vector
r=pathlib.Path('/data/Users/zyyh/runtime/blender-avatar');out=r/'runs/motion-v23';out.mkdir(exist_ok=False);sys.path.insert(0,str(r/'addons'));bpy.ops.preferences.addon_enable(module='io_scene_vrm');bpy.ops.wm.open_mainfile(filepath=str(r/'runs/motion-v21/character.blend'))
spec=importlib.util.spec_from_file_location('adapter',pathlib.Path.cwd()/'scripts/lida_hand_sparse_adapter.py');a=importlib.util.module_from_spec(spec);spec.loader.exec_module(a);m=a.mod;rig=bpy.data.objects['Armature'];mesh=bpy.data.objects['Body'];mapping=m.read_bone_map(r/'runs/outfit-v4/hand-bones.json');rows={};report={}
for side in ['left','right']:
 hand,names,axes,weights,model=m._pose_model(mesh,rig,mapping,side,m.resolve_options({}));joints=hand['fingers']['Thumb']['joints'];rows[side]=[]
 for i,name in enumerate(names[1:4]):
  direction=joints[i+1]-joints[i];direction/=np.linalg.norm(direction);axis=axes['Thumb'][i];axis=axis-direction*(axis@direction);axis/=np.linalg.norm(axis);rows[side].append((name,joints[i],joints[i+1],np.cross(axis,direction)))
 report[side]={'before_joints':np.array(model.joints['Thumb']).tolist(),'measured_joints':joints.tolist(),'visible_thumb_length_m':hand['fingers']['Thumb']['visible'],'visible_index_length_m':hand['fingers']['Index']['visible']}
bpy.context.view_layer.objects.active=rig;rig.select_set(True);bpy.ops.object.mode_set(mode='EDIT')
for side,values in rows.items():
 for name,head,tail,z in values:
  bone=rig.data.edit_bones[name];bone.use_connect=False;bone.head=Vector(head);bone.tail=Vector(tail);bone.align_roll(Vector(z))
bpy.ops.object.mode_set(mode='OBJECT');rig.data.vrm_addon_extension.vrm0.meta.version='motion-v23';bpy.ops.wm.save_as_mainfile(filepath=str(out/'character.blend'));(out/'humanoid-map.json').write_bytes((r/'runs/motion-v21/humanoid-map.json').read_bytes());(out/'thumb-alignment.json').write_text(json.dumps(report,indent=2));print('Thumb joint lengths and directions matched, neutral mesh unchanged',flush=True)
