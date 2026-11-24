"""Optimize only skin weights against actual multi-pose edge stretch; preserve tip motion and rest geometry."""
import bpy,sys,pathlib,json,numpy as np,importlib.util
r=pathlib.Path('/data/Users/zyyh/runtime/blender-avatar');out=r/'runs/motion-v7';out.mkdir(exist_ok=False);sys.path.insert(0,str(r/'addons'));bpy.ops.preferences.addon_enable(module='io_scene_vrm');bpy.ops.wm.open_mainfile(filepath=str(r/'runs/motion-v6/character.blend'));spec=importlib.util.spec_from_file_location('adapter',pathlib.Path.cwd()/'scripts/lida_hand_sparse_adapter.py');adapter=importlib.util.module_from_spec(spec);spec.loader.exec_module(adapter);m=adapter.mod;rig=bpy.data.objects['Armature'];body=bpy.data.objects['Body'];mapping=m.read_bone_map(r/'runs/outfit-v4/hand-bones.json');report={}
for side in ['left','right']:
 hand,names,axes,prior,model=m._pose_model(body,rig,mapping,side,m.resolve_options({}));m.fit_thumb_poses(model,['grip','fist']);ids=np.flatnonzero(hand['mask']&(prior.sum(1)>.05));index=np.full(len(prior),-1);index[ids]=np.arange(len(ids));total=prior[ids].sum(1);old=prior[ids]/total[:,None];W=old.copy();points=model.points[ids];H=np.column_stack([points,np.ones(len(points))]);edges=index[model.edges];edges=edges[(edges>=0).all(1)];length=np.linalg.norm(points[edges[:,0]]-points[edges[:,1]],axis=1);transforms=[]
 for pose in ['relax','grip','fist']:
  for scale in [.5,1]:transforms.append(np.einsum('bij,nj->nbi',model.matrices(pose,scale)[:,:3,:],H))
 X=np.stack(transforms);rest=(1-total)[None,:,None]*points[None,:,:];reference=np.einsum('nb,pnbi->pni',old*total[:,None],X)+rest
 allowed=old>1e-5
 for i,vi in enumerate(ids):
  label=hand['labels'][vi]
  if label>0:allowed[i,0]=True;allowed[i,1+3*(label-1):1+3*label]=True
 fixed=np.zeros(len(ids),bool)
 for label in range(1,6):
  ix=np.flatnonzero(hand['labels'][ids]==label)
  if len(ix):fixed[ix[hand['distance'][ids[ix]]>=np.quantile(hand['distance'][ids[ix]],.9)]]=True
 first=np.zeros_like(W);second=np.zeros_like(W);history=[]
 for step in range(1,1201):
  Y=np.einsum('nb,pnbi->pni',W*total[:,None],X)+rest;D=Y[:,edges[:,0]]-Y[:,edges[:,1]];dist=np.linalg.norm(D,axis=2);excess=np.maximum(dist-(length[None,:]*1.28+.0005),0);G=2*excess[:,:,None]*D/np.maximum(dist[:,:,None],1e-9);gy=.3*(Y-reference)
  for k in range(len(X)):
   np.add.at(gy[k],edges[:,0],G[k]);np.add.at(gy[k],edges[:,1],-G[k])
  grad=np.einsum('pni,pnbi->nb',gy,X)*total[:,None]+1e-6*(W-old);grad[~allowed]=0;grad[fixed]=0;first=.9*first+.1*grad;second=.999*second+.001*grad**2;W-=.008*(first/(1-.9**step))/(np.sqrt(second/(1-.999**step))+1e-8);W=np.maximum(W,0)*allowed;W/=np.maximum(W.sum(1,keepdims=True),1e-9);W[fixed]=old[fixed]
  if step in [1,100,400,1200]:history.append({'step':step,'stretch_loss':float((excess**2).sum()),'max_pose_shift_m':float(np.linalg.norm(Y-reference,axis=2).max())})
 groups=[body.vertex_groups[n] for n in names]
 for local,i in enumerate(ids):
  for g in groups:g.remove([int(i)])
  for k,g in enumerate(groups):
   value=float(W[local,k]*total[local])
   if value>1e-7:g.add([int(i)],value,'REPLACE')
 report[side]={'history':history,'fixed_tip_vertices':int(fixed.sum()),'iterations':1200,'rest_geometry_and_bones':'unchanged','development_poses':'relax/grip/fist at 0.5 and 1; separate unchanged upstream checker still required'};print(side,history,flush=True)
rig.data.vrm_addon_extension.vrm0.meta.version='motion-v7';bpy.ops.wm.save_as_mainfile(filepath=str(out/'character.blend'));(out/'weight-optimization.json').write_text(json.dumps(report,indent=2))
