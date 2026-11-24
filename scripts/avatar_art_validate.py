"""Run the original Lida rig, rigid-piece, face and hand tools against one saved art candidate."""
import bpy,sys,pathlib,importlib.util,json
r=pathlib.Path('/data/Users/zyyh/runtime/blender-avatar');name=sys.argv[sys.argv.index('--')+1];run=r/'runs'/name;sys.path.insert(0,str(r/'addons'));bpy.ops.preferences.addon_enable(module='io_scene_vrm');bpy.ops.wm.open_mainfile(filepath=str(run/'character.blend'));skill=pathlib.Path('/data/Users/zyyh/skills/lida-avatar-workflow/scripts');meshes=[o.name for o in bpy.data.objects if o.type=='MESH' and not o.hide_render and not o.hide_viewport];groups={}
for o in bpy.data.objects:
 if o.type!='MESH' or not o.name.startswith('Art_'):continue
 used={o.vertex_groups[g.group].name for v in o.data.vertices for g in v.groups if g.weight>1e-7}
 if len(used)==1:groups.setdefault(next(iter(used)),[]).append(o.name)
def invoke(path,argv,label):
 spec=importlib.util.spec_from_file_location('art_'+label,path);module=importlib.util.module_from_spec(spec);spec.loader.exec_module(module);code=module.mod.main(argv) if label=='hand' else module.main(argv);return code
codes={};codes['rig']=invoke(skill/'lida_model_tools.py',['rig-audit','--input',str(run/'character.blend'),'--rig','Armature','--objects',*meshes,'--human-bones',str(run/'humanoid-map.json'),'--report',str(run/'rig-audit.json')],'rig')
args=['check','--input',str(run/'character.blend'),'--rig','Armature']
for objects in groups.values():args+=['--group',*objects]
args+=['--report',str(run/'rigid-check.json')];codes['rigid']=invoke(skill/'lida_rigid_group_check.py',args,'rigid')
codes['face']=invoke(skill/'lida_shape_key_sweep.py',['sweep','--input',str(run/'character.blend'),'--object','Face','--keys','Fcl_EYE_Close','Fcl_EYE_Close_L','Fcl_EYE_Close_R','Fcl_MTH_A','Fcl_MTH_I','Fcl_MTH_U','Fcl_MTH_E','Fcl_MTH_O','--combo','Fcl_EYE_Close+Fcl_MTH_A','Fcl_EYE_Close_L+Fcl_EYE_Close_R','--report',str(run/'shape-sweep.json')],'face')
codes['hand']=invoke(pathlib.Path.cwd()/'scripts/lida_hand_sparse_adapter.py',['check','--input',str(run/'character.blend'),'--mesh','Body','--rig','Armature','--bones',str(r/'runs/outfit-v4/hand-bones.json'),'--side','both','--poses','relax','grip','fist','--report',str(run/'hand-check.json')],'hand');(run/'validation-codes.json').write_text(json.dumps({'codes':codes,'rigid_groups':groups,'meshes':meshes},indent=2));print(json.dumps(codes),flush=True)
