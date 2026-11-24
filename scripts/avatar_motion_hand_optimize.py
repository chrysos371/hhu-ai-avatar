"""Development comparison of local surface weight diffusion, unchanged rig, mesh and checker limits."""
import bpy,sys,pathlib,json,numpy as np,importlib.util
r=pathlib.Path('/data/Users/zyyh/runtime/blender-avatar');out=r/'runs/motion-v4';out.mkdir(exist_ok=False);sys.path.insert(0,str(r/'addons'));bpy.ops.preferences.addon_enable(module='io_scene_vrm');bpy.ops.wm.open_mainfile(filepath=str(r/'runs/motion-v3/character.blend'))
spec=importlib.util.spec_from_file_location('adapter',pathlib.Path.cwd()/'scripts/lida_hand_sparse_adapter.py');adapter=importlib.util.module_from_spec(spec);spec.loader.exec_module(adapter);m=adapter.mod;rig=bpy.data.objects['Armature'];body=bpy.data.objects['Body'];mapping=m.read_bone_map(r/'runs/outfit-v4/hand-bones.json');report={}
for side in ['left','right']:
 hand,names,axes,old,model=m._pose_model(body,rig,mapping,side,m.resolve_options({}));total=old.sum(1);active=hand['mask']&(total>.05);edges=model.edges;degree=np.bincount(edges.ravel(),minlength=len(old));base=old/np.maximum(total[:,None],1e-9);new=base.copy();options=m.resolve_options({});m.fit_thumb_poses(model,['grip','fist']);results=[];best=None
 for step in range(33):
  if step in [0,3,8,16,32]:
   model.weights=new*total[:,None];rows=[];score=0
   for pose in ['relax','grip','fist']:
    for weight in [.5,1]:
     points=model.pose(pose,weight);groups,stretched,_=model.metrics(points,options);length=np.linalg.norm(points[edges[:,0]]-points[edges[:,1]],axis=1);ratio=length/np.maximum(model.rest_length,.001);excess=np.maximum(length-model.rest_length*1.25,0);fold=sum(value['curve_mm'] for key,value in groups.items() if key.startswith('fold:'));score+=float((excess**2).sum())*1e5+fold*2+float(np.maximum(ratio-1.5,0).sum())*.1;rows.append({'pose':pose,'weight':weight,'stretched':stretched,'fold_mm':fold,'max_edge_ratio':float(ratio.max())})
   entry={'diffusion_steps':step,'score':score,'poses':rows};results.append(entry)
   if best is None or score<best[0]:best=(score,new.copy(),step)
  accum=np.zeros_like(new);np.add.at(accum,edges[:,0],new[edges[:,1]]);np.add.at(accum,edges[:,1],new[edges[:,0]]);average=accum/np.maximum(degree[:,None],1);new[active]=.7*new[active]+.3*average[active];new/=np.maximum(new.sum(1,keepdims=True),1e-9)
 chosen=best[1]*total[:,None];groups=[body.vertex_groups[n] for n in names]
 for i in np.flatnonzero(active):
  for g in groups:g.remove([int(i)])
  for k,g in enumerate(groups):
   if chosen[i,k]>1e-7:g.add([int(i)],float(chosen[i,k]),'REPLACE')
 report[side]={'chosen_diffusion_steps':best[2],'comparisons':results,'development_only':True};print(side,best[2],best[0],flush=True)
rig.data.vrm_addon_extension.vrm0.meta.version='motion-v4';bpy.ops.wm.save_as_mainfile(filepath=str(out/'character.blend'));(out/'weight-development.json').write_text(json.dumps(report,indent=2))
