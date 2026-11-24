"""Repair the remaining tiny index crease crossing; compare thumb hinge planes without moving joints."""
import bpy,sys,pathlib,json,numpy as np,importlib.util
from mathutils import Vector
r=pathlib.Path('/data/Users/zyyh/runtime/blender-avatar');out=r/'runs/motion-v9';out.mkdir(exist_ok=False);sys.path.insert(0,str(r/'addons'));bpy.ops.preferences.addon_enable(module='io_scene_vrm');bpy.ops.wm.open_mainfile(filepath=str(r/'runs/motion-v8/character.blend'));spec=importlib.util.spec_from_file_location('adapter',pathlib.Path.cwd()/'scripts/lida_hand_sparse_adapter.py');adapter=importlib.util.module_from_spec(spec);spec.loader.exec_module(adapter);m=adapter.mod;rig=bpy.data.objects['Armature'];body=bpy.data.objects['Body'];mapping=m.read_bone_map(r/'runs/outfit-v4/hand-bones.json');report={};rolls={}
for side in ['left','right']:
 hand,names,axes,weights,model=m._pose_model(body,rig,mapping,side,m.resolve_options({}));original=model.points.copy();tr=model.triangles[model.triangle_labels==2];pen=m._penetration();fixed=0
 for iteration in range(12):
  moved=model.pose('fist');pairs=m.box_pairs(moved[tr]);shared=(tr[pairs[:,0]][:,:,None]==tr[pairs[:,1]][:,None,:]).any((1,2));pairs=pairs[~shared]
  if not len(pairs):break
  segments,hit=pen.tri_tri_segments(moved,tr,moved,tr,pairs,return_mask=True);pairs=pairs[hit]
  if not len(pairs):break
  matrices=model.matrices('fist');offsets=np.zeros_like(original);count=np.zeros(len(original))
  for a,b in pairs:
   va,vb=tr[a],tr[b];q=moved[vb];normal=np.cross(q[1]-q[0],q[2]-q[0]);normal/=max(np.linalg.norm(normal),1e-12);distance=(moved[va]-q.mean(0))@normal;shift=(.00008-distance.min()) if distance.mean()>=0 else (-.00008-distance.max());shift=np.clip(shift,-.00025,.00025)
   for vi in va:
    transform=np.einsum('b,bij->ij',weights[vi],matrices[:,:3,:3])+(1-weights[vi].sum())*np.eye(3);offsets[vi]+=np.linalg.solve(transform,normal*shift);count[vi]+=1
  ids=np.flatnonzero(count);offsets[ids]/=count[ids,None];model.points[ids]+=offsets[ids];delta=model.points-original;length=np.linalg.norm(delta,axis=1);over=length>.0006;model.points[over]=original[over]+delta[over]*(.0006/length[over,None]);fixed+=len(pairs)
 for i in np.flatnonzero(np.linalg.norm(model.points-original,axis=1)>1e-9):body.data.vertices[int(i)].co=model.points[i]
 # Development search of the thumb's hinge plane; pose angles and collision penalties stay upstream defaults.
 trials=[];best=None
 for roll in [None,-90,-60,-30,0,30,60,90]:
  candidate=axes['Thumb'].copy() if roll is None else m.hinge_axes(hand,thumb_roll=roll)['Thumb']
  for k in range(3):
   bone=rig.data.bones[names[1+k]];direction=np.array(bone.tail_local-bone.head_local);direction/=np.linalg.norm(direction);candidate[k]-=direction*(candidate[k]@direction);candidate[k]/=np.linalg.norm(candidate[k])
  model.axes['Thumb']=candidate;grip=m.fit_thumb(model,'grip');fist=m.fit_thumb(model,'fist');score=grip[1]+fist[1]+20*(grip[2]+fist[2]);trials.append({'roll':roll,'grip_gap_mm':grip[1],'fist_gap_mm':fist[1],'crossing_mm':grip[2]+fist[2],'score':score})
  if best is None or score<best[0]:best=(score,candidate.copy(),roll)
 rolls[side]=(names[1:4],best[1]);report[side]={'index_crossing_pairs_corrected':fixed,'max_neutral_shift_m':float(np.linalg.norm(model.points-original,axis=1).max()),'thumb_trials':trials,'chosen_roll':best[2]};print(side,report[side],flush=True)
bpy.context.view_layer.objects.active=rig;rig.select_set(True);bpy.ops.object.mode_set(mode='EDIT')
for side,(names,axes) in rolls.items():
 for name,axis in zip(names,axes):
  b=rig.data.edit_bones[name];direction=(b.tail-b.head).normalized();b.align_roll(Vector(axis).cross(direction))
bpy.ops.object.mode_set(mode='OBJECT');rig.data.vrm_addon_extension.vrm0.meta.version='motion-v9';bpy.ops.wm.save_as_mainfile(filepath=str(out/'character.blend'));(out/'hand-finish-development.json').write_text(json.dumps(report,indent=2))
