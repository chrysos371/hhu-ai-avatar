"""Read-only Blender diagnosis of the exact saved skin and rig; dump data for local repair."""
import bpy,sys,pathlib,json,numpy as np,importlib.util
r=pathlib.Path('/data/Users/zyyh/runtime/blender-avatar');out=r/'runs/motion-diagnosis';out.mkdir(exist_ok=False)
sys.path.insert(0,str(r/'addons'));bpy.ops.preferences.addon_enable(module='io_scene_vrm');bpy.ops.wm.open_mainfile(filepath=str(r/'runs/repair-v8/character.blend'))
spec=importlib.util.spec_from_file_location('hand_adapter',pathlib.Path.cwd()/'scripts/lida_hand_sparse_adapter.py');adapter=importlib.util.module_from_spec(spec);spec.loader.exec_module(adapter);m=adapter.mod
rig=bpy.data.objects['Armature'];body=bpy.data.objects['Body'];mapping=json.loads((r/'runs/outfit-v4/hand-bones.json').read_text());report={'hands':{},'cloth':{}}
for side in ['left','right']:
 hand,names,axes,weights,model=m._pose_model(body,rig,mapping,side,m.resolve_options({}))
 np.savez_compressed(out/f'{side}.npz',points=model.points,triangles=model.triangles,labels=hand['labels'],mask=hand['mask'],weights=weights,edges=model.edges,relax=model.pose('relax'),fist=model.pose('fist'),**{f'joint_{k}':v for k,v in model.joints.items()},**{f'axis_{k}':v for k,v in model.axes.items()})
 report['hands'][side]={'names':names,'back':hand['back'].tolist(),'long_axis':hand['long'].tolist() if 'long' in hand else None,'warnings':hand['warnings'],'measure':m.joint_report(hand,model.joints),'bones':[{'name':n,'head':list(rig.data.bones[n].head_local),'tail':list(rig.data.bones[n].tail_local),'matrix':[list(row) for row in rig.data.bones[n].matrix_local]} for n in names]}
for o in bpy.data.objects:
 if o.type!='MESH' or o.name in ['Body','Face','Hair001']:continue
 groups={g.index:g.name for g in o.vertex_groups};counts={}
 for v in o.data.vertices:
  for g in v.groups:
   if g.weight>.001:counts[groups[g.group]]=counts.get(groups[g.group],0)+1
 report['cloth'][o.name]={'vertices':len(o.data.vertices),'influences':counts}
(out/'report.json').write_text(json.dumps(report,indent=2));print('diagnosis complete',flush=True)
