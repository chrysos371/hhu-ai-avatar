"""Separate CMC opposition and phalangeal flexion planes; mirror the selected anatomical configuration."""
import bpy,sys,pathlib,json,numpy as np,importlib.util
from mathutils import Vector
r=pathlib.Path('/data/Users/zyyh/runtime/blender-avatar');out=r/'runs/motion-v12';out.mkdir(exist_ok=False);sys.path.insert(0,str(r/'addons'));bpy.ops.preferences.addon_enable(module='io_scene_vrm');bpy.ops.wm.open_mainfile(filepath=str(r/'runs/motion-v11/character.blend'));spec=importlib.util.spec_from_file_location('adapter',pathlib.Path.cwd()/'scripts/lida_hand_sparse_adapter.py');adapter=importlib.util.module_from_spec(spec);spec.loader.exec_module(adapter);m=adapter.mod;rig=bpy.data.objects['Armature'];body=bpy.data.objects['Body'];mapping=m.read_bone_map(r/'runs/outfit-v4/hand-bones.json');records=[];selected={};best=None
for side in ['left','right']:
 hand,names,axes,weights,model=m._pose_model(body,rig,mapping,side,m.resolve_options({}));tests=[(None,None)]+[(a,b) for a in [-10,0,10,20] for b in [-60,-30,0,30,60]] if side=='left' else [best[2]]
 for cmc,ip in tests:
  candidate=axes['Thumb'].copy() if cmc is None else np.vstack([m.hinge_axes(hand,thumb_roll=cmc)['Thumb'][0],m.hinge_axes(hand,thumb_roll=ip)['Thumb'][1:]])
  for k in range(3):
   bone=rig.data.bones[names[1+k]];direction=np.array(bone.tail_local-bone.head_local);direction/=np.linalg.norm(direction);candidate[k]-=direction*(candidate[k]@direction);candidate[k]/=np.linalg.norm(candidate[k])
  model.axes['Thumb']=candidate;grip=m.fit_thumb(model,'grip');fist=m.fit_thumb(model,'fist');cost=max(grip[1],fist[1])+.3*(grip[1]+fist[1])+20*(grip[2]+fist[2]);row={'side':side,'cmc':cmc,'phalanges':ip,'grip_gap_mm':grip[1],'fist_gap_mm':fist[1],'crossing_mm':grip[2]+fist[2],'cost':cost};records.append(row)
  if side=='left' and (best is None or cost<best[0]):best=(cost,candidate.copy(),(cmc,ip))
  if side=='right':selected[side]=(names[1:4],candidate)
  print(json.dumps(row),flush=True)
 if side=='left':selected[side]=(names[1:4],best[1])
bpy.context.view_layer.objects.active=rig;rig.select_set(True);bpy.ops.object.mode_set(mode='EDIT')
for names,axes in selected.values():
 for name,axis in zip(names,axes):
  bone=rig.data.edit_bones[name];bone.align_roll(Vector(axis).cross((bone.tail-bone.head).normalized()))
bpy.ops.object.mode_set(mode='OBJECT');rig.data.vrm_addon_extension.vrm0.meta.version='motion-v12';bpy.ops.wm.save_as_mainfile(filepath=str(out/'character.blend'));(out/'thumb-planes.json').write_text(json.dumps({'selected':best[2],'development':records},indent=2))
