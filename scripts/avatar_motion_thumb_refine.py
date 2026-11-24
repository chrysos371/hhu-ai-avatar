"""Refine the thumb hinge plane on the saved repaired hand, using unchanged upstream reach/collision costs."""
import bpy,sys,pathlib,json,numpy as np,importlib.util
from mathutils import Vector
r=pathlib.Path('/data/Users/zyyh/runtime/blender-avatar');out=r/'runs/motion-v10';out.mkdir(exist_ok=False);sys.path.insert(0,str(r/'addons'));bpy.ops.preferences.addon_enable(module='io_scene_vrm');bpy.ops.wm.open_mainfile(filepath=str(r/'runs/motion-v9/character.blend'));spec=importlib.util.spec_from_file_location('adapter',pathlib.Path.cwd()/'scripts/lida_hand_sparse_adapter.py');adapter=importlib.util.module_from_spec(spec);spec.loader.exec_module(adapter);m=adapter.mod;rig=bpy.data.objects['Armature'];body=bpy.data.objects['Body'];mapping=m.read_bone_map(r/'runs/outfit-v4/hand-bones.json');report={};chosen={}
for side in ['left','right']:
 hand,names,axes,weights,model=m._pose_model(body,rig,mapping,side,m.resolve_options({}));rows=[];best=None
 for roll in [None,-20,-15,-10,-5,0,5,10]:
  candidate=axes['Thumb'].copy() if roll is None else m.hinge_axes(hand,thumb_roll=roll)['Thumb']
  for k in range(3):
   b=rig.data.bones[names[1+k]];d=np.array(b.tail_local-b.head_local);d/=np.linalg.norm(d);candidate[k]-=d*(candidate[k]@d);candidate[k]/=np.linalg.norm(candidate[k])
  model.axes['Thumb']=candidate;grip=m.fit_thumb(model,'grip');fist=m.fit_thumb(model,'fist');cost=grip[1]+fist[1]+20*(grip[2]+fist[2]);rows.append({'roll':roll,'grip_gap_mm':grip[1],'fist_gap_mm':fist[1],'crossing_mm':grip[2]+fist[2],'cost':cost})
  if best is None or cost<best[0]:best=(cost,candidate.copy(),roll)
 chosen[side]=(names[1:4],best[1]);report[side]={'chosen':best[2],'trials':rows};print(side,report[side],flush=True)
bpy.context.view_layer.objects.active=rig;rig.select_set(True);bpy.ops.object.mode_set(mode='EDIT')
for names,axes in chosen.values():
 for name,axis in zip(names,axes):
  b=rig.data.edit_bones[name];b.align_roll(Vector(axis).cross((b.tail-b.head).normalized()))
bpy.ops.object.mode_set(mode='OBJECT');rig.data.vrm_addon_extension.vrm0.meta.version='motion-v10';bpy.ops.wm.save_as_mainfile(filepath=str(out/'character.blend'));(out/'thumb-development.json').write_text(json.dumps(report,indent=2))
