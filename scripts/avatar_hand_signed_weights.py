"""Fit real runtime hand poses, preserving tips/wrist and correcting compressed joint triangles."""
import bpy,sys,pathlib,json,numpy as np,importlib.util
r=pathlib.Path('/data/Users/zyyh/runtime/blender-avatar');args=sys.argv[sys.argv.index('--')+1:] if '--' in sys.argv else ['motion-v31','motion-v35'];source=r/'runs'/args[0];out=r/'runs'/args[1];out.mkdir(exist_ok=False);sys.path.insert(0,str(r/'addons'));bpy.ops.preferences.addon_enable(module='io_scene_vrm');bpy.ops.wm.open_mainfile(filepath=str(source/'character.blend'));spec=importlib.util.spec_from_file_location('adapter',pathlib.Path.cwd()/'scripts/lida_hand_sparse_adapter.py');adapter=importlib.util.module_from_spec(spec);spec.loader.exec_module(adapter);m=adapter.mod;rig=bpy.data.objects['Armature'];body=bpy.data.objects['Body'];mapping=m.read_bone_map(r/'runs/outfit-v4/hand-bones.json');report={}
m.POSES['book']={'fingers':(70,70,45),'Index':(70,70,45),'Middle':(80,70,45),'Ring':(78,70,45),'Little':(68,70,45),'thumb':(22,5,5),'oppose':0}
for side in ['left','right']:
 hand,names,axes,prior,model=m._pose_model(body,rig,mapping,side,m.resolve_options({}));m.fit_thumb_poses(model,['grip','fist']);ids=np.flatnonzero(hand['mask']&(prior.sum(1)>.05));index=np.full(len(prior),-1);index[ids]=np.arange(len(ids));total=prior[ids].sum(1);old=prior[ids]/total[:,None];W=old.copy();points=model.points[ids];H=np.column_stack([points,np.ones(len(points))]);edges=index[model.edges];edges=edges[(edges>=0).all(1)];length=np.linalg.norm(points[edges[:,0]]-points[edges[:,1]],axis=1);transforms=[];rotation_rows=[]
 for pose in ['relax','grip','fist','book']:
  for scale in [.25,.5,.75,1]:
   matrices=model.matrices(pose,scale);transforms.append(np.einsum('bij,nj->nbi',matrices[:,:3,:],H));rotation_rows.append(matrices[:,:3,:3])
 X=np.stack(transforms);rest=(1-total)[None,:,None]*points[None,:,:];reference=np.einsum('nb,pnbi->pni',old*total[:,None],X)+rest
 allowed=old>1e-5
 for i,vi in enumerate(ids):
  label=hand['labels'][vi]
  if label>0:
   allowed[i]=False;allowed[i,0]=True;allowed[i,1+3*(label-1):1+3*label]=True
 old*=allowed;old/=np.maximum(old.sum(1,keepdims=True),1e-9);W=old.copy();reference=np.einsum('nb,pnbi->pni',old*total[:,None],X)+rest
 editable=old[:,1:4].sum(1)>.001;ring=editable.copy()
 for x,y in edges:
  if editable[x] or editable[y]:ring[x]=ring[y]=True
 ring &= hand['labels'][ids]<=1
 allowed[ring,0]=True;allowed[ring,1]=True
 # All hand joints may need tiny weight corrections; neutral geometry remains fixed.
 for i in range(len(allowed)):
  if allowed[i].sum()>4:
   keep=np.argsort(old[i]+allowed[i]*1e-9)[-4:];allowed[i]=False;allowed[i,keep]=True
 fixed=np.linalg.norm(points-hand['wrist'],axis=1)<.015
 for label in range(1,6):
  ix=np.flatnonzero(hand['labels'][ids]==label)
  if len(ix):fixed[ix[hand['distance'][ids[ix]]>=np.quantile(hand['distance'][ids[ix]],.9)]]=True
 tri=index[model.triangles];tri=tri[(tri>=0).all(1)];rest_cross=np.cross(points[tri[:,1]]-points[tri[:,0]],points[tri[:,2]]-points[tri[:,0]]);rest_area=np.linalg.norm(rest_cross,axis=1);tri=tri[rest_area>2e-8];rest_area=rest_area[rest_area>2e-8];area_scale=np.sqrt(rest_area);triangle_weights=(old[tri]*total[tri,None]).mean(1);rest_normals=np.cross(points[tri[:,1]]-points[tri[:,0]],points[tri[:,2]]-points[tri[:,0]]);expected_normals=np.einsum('tb,pbij,tj->pti',triangle_weights,np.stack(rotation_rows),rest_normals)+rest_normals[None,:,:]*(1-triangle_weights.sum(1))[None,:,None];expected_normals/=np.maximum(np.linalg.norm(expected_normals,axis=2)[:,:,None],1e-15)
 def evaluate(value,gradient=False):
  Y=np.einsum('nb,pnbi->pni',value*total[:,None],X)+rest;D=Y[:,edges[:,0]]-Y[:,edges[:,1]];dist=np.linalg.norm(D,axis=2);excess=np.maximum(dist-(length[None,:]*1.28+.0005),0);u=Y[:,tri[:,1]]-Y[:,tri[:,0]];vv=Y[:,tri[:,2]]-Y[:,tri[:,0]];cross=np.cross(u,vv);area=np.einsum('pti,pti->pt',cross,expected_normals);area_error=np.maximum(rest_area[None,:]*.15-area,0)/area_scale[None,:];loss=float((excess**2).sum()+20*(area_error**2).sum()+.05*((Y-reference)**2).sum()+.5e-6*((value-old)**2).sum())
  if not gradient:return loss,Y,excess
  G=2*excess[:,:,None]*D/np.maximum(dist[:,:,None],1e-9);gy=.1*(Y-reference);normal=expected_normals;gb=np.cross(vv,normal);gc=np.cross(normal,u);ga=-gb-gc;area_grad=-40*area_error/area_scale[None,:]
  for k in range(len(X)):
   np.add.at(gy[k],edges[:,0],G[k]);np.add.at(gy[k],edges[:,1],-G[k])
   for part,derivative in enumerate([ga,gb,gc]):np.add.at(gy[k],tri[:,part],area_grad[k,:,None]*derivative[k])
  grad=np.einsum('pni,pnbi->nb',gy,X)*total[:,None]+1e-6*(value-old);grad[fixed]=0;return loss,grad
 def project(value):
  value=np.where(allowed,value,-1e6);ordered=np.sort(value,axis=1)[:,::-1];css=np.cumsum(ordered,axis=1)-1;ind=np.arange(1,value.shape[1]+1);rho=(ordered-css/ind>0).sum(1)-1;theta=css[np.arange(len(value)),rho]/(rho+1);value=np.maximum(value-theta[:,None],0)*allowed;value[fixed]=old[fixed];return value
 rate=50.;history=[]
 for step in range(1,801):
  loss,grad=evaluate(W,True)
  for attempt in range(20):
   candidate=project(W-rate*grad);next_loss,Y,excess=evaluate(candidate)
   if next_loss<=loss+1e-13:break
   rate*=.5
  if next_loss>loss+1e-13:raise RuntimeError('line search failed')
  W=candidate;rate=min(200,rate*1.05)
  if step in [1,100,400,800]:history.append({'step':step,'objective':next_loss,'stretch_loss':float((excess**2).sum()),'max_pose_shift_m':float(np.linalg.norm(Y-reference,axis=2).max())})
 groups=[body.vertex_groups[n] for n in names]
 for local,i in enumerate(ids):
  for g in groups:g.remove([int(i)])
  for k,g in enumerate(groups):
   value=float(W[local,k]*total[local])
   if value>1e-7:g.add([int(i)],value,'REPLACE')
 report[side]={'history':history,'fixed_tip_vertices':int(fixed.sum()),'iterations':800,'rest_geometry_and_bones':'unchanged','development_poses':'relax/grip/fist/runtime book at .25/.5/.75/1; unchanged upstream and actual viewer checks required', 'fixed_region':'15mm wrist band and all fingertip anchors; every neutral vertex remains fixed'};print(side,history,flush=True)
(out/'humanoid-map.json').write_bytes((source/'humanoid-map.json').read_bytes());rig.data.vrm_addon_extension.vrm0.meta.version=args[1];bpy.ops.wm.save_as_mainfile(filepath=str(out/'character.blend'));(out/'weight-optimization.json').write_text(json.dumps(report,indent=2))
if (source/'thumb-structure.json').exists():(out/'thumb-structure.json').write_bytes((source/'thumb-structure.json').read_bytes())
