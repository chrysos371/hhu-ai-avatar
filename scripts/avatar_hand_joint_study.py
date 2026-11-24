"""Read-only cause study: compare bone/mesh correspondence rather than hiding strict hand findings."""
import bpy,sys,pathlib,importlib.util,json,numpy as np,copy
r=pathlib.Path('/data/Users/zyyh/runtime/blender-avatar');args=sys.argv[sys.argv.index('--')+1:];target=pathlib.Path(args[0]);assert not target.exists();sys.path.insert(0,str(r/'addons'));bpy.ops.preferences.addon_enable(module='io_scene_vrm');bpy.ops.wm.open_mainfile(filepath=str(r/'runs/motion-v21/character.blend'))
spec=importlib.util.spec_from_file_location('adapter',pathlib.Path.cwd()/'scripts/lida_hand_sparse_adapter.py');a=importlib.util.module_from_spec(spec);spec.loader.exec_module(a);m=a.mod;mesh=bpy.data.objects['Body'];rig=bpy.data.objects['Armature'];mapping=m.read_bone_map(r/'runs/outfit-v4/hand-bones.json');hand,names,axes,weights,original=m._pose_model(mesh,rig,mapping,'left',m.resolve_options({}));report={}
cases=[('baseline','joints',0),('measured_thumb_joints','joints',1),('half_measured_thumb_joints','joints',.5),('shorter_thumb','length',.85),('shorter_thumb_small','length',.93)] if len(args)==1 else [('balanced_hinge','plane',0),('palm_hinge','plane',-45),('across_hinge','plane',45)]
for label,kind,value in cases:
 model=copy.deepcopy(original)
 if kind=='joints':
  model.joints['Thumb']=(np.array(original.joints['Thumb'])*(1-value)+hand['fingers']['Thumb']['joints']*value).tolist()
 elif kind=='length':
  root=np.array(model.joints['Thumb'][0]);total=weights[:,1:4].sum(1);model.points=root+(model.points-root)*(1+(value-1)*total[:,None]);model.joints['Thumb']=(root+(np.array(model.joints['Thumb'])-root)*value).tolist()
 else:
  model.joints['Thumb']=hand['fingers']['Thumb']['joints'].tolist();model.axes['Thumb']=m.hinge_axes(hand,thumb_roll=value)['Thumb']
 fits={}
 for pose in ['grip','fist']:
  solution,gap,cross=m.fit_thumb(model,pose);model.thumb_pose[pose]=solution;metrics=model.metrics(model.pose(pose),m.resolve_options({}));fits[pose]={'solution':solution,'gap_mm':gap,'crossing_mm':cross,'stretched_edges':metrics[1]}
 report[label]=fits;print(label,json.dumps(fits),flush=True)
target.write_text(json.dumps(report,indent=2))
