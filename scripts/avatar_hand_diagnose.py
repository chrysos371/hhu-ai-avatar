"""Read-only hand structure/strict thumb target diagnosis of an explicit saved candidate."""
import bpy,sys,pathlib,importlib.util,json,numpy as np
r=pathlib.Path('/data/Users/zyyh/runtime/blender-avatar')
args=sys.argv[sys.argv.index('--')+1:];run=r/'runs'/args[0];target=pathlib.Path(args[1]);assert not target.exists()
sys.path.insert(0,str(r/'addons'));bpy.ops.preferences.addon_enable(module='io_scene_vrm');bpy.ops.wm.open_mainfile(filepath=str(run/'character.blend'))
spec=importlib.util.spec_from_file_location('adapter',pathlib.Path.cwd()/'scripts/lida_hand_sparse_adapter.py');a=importlib.util.module_from_spec(spec);spec.loader.exec_module(a);m=a.mod
mesh=bpy.data.objects['Body'];rig=bpy.data.objects['Armature'];mapping=m.read_bone_map(r/'runs/outfit-v4/hand-bones.json');report={}
for side in ['left','right']:
 hand,names,axes,weights,model=m._pose_model(mesh,rig,mapping,side,m.resolve_options({}));fits={}
 for pose in ['grip','fist']:
  solution,gap,cross=m.fit_thumb(model,pose);fits[pose]={'solution':solution,'gap_mm':gap,'crossing_mm':cross}
 report[side]={'names':names,'axes':{k:v.tolist() for k,v in axes.items()},'wrist':hand['wrist'].tolist(),'toward':hand['toward'].tolist(),'back':hand['back'].tolist(),'joints':{n:{'head':list(rig.data.bones[n].head_local),'tail':list(rig.data.bones[n].tail_local)} for n in names[:7]},'finger_analysis':{k:{'joints':v['joints'].tolist(),'visible':v['visible']} for k,v in hand['fingers'].items()},'fits':fits}
target.write_text(json.dumps(report,indent=2));print(json.dumps(report),flush=True)
