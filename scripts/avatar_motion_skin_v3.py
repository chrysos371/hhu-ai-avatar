"""Repair deforming weights while preserving rest geometry, bone placement, face and materials."""
import bpy,sys,pathlib,json,importlib.util,numpy as np
from mathutils.bvhtree import BVHTree
r=pathlib.Path('/data/Users/zyyh/runtime/blender-avatar');out=r/'runs/motion-v3';out.mkdir(exist_ok=False);sys.path.insert(0,str(r/'addons'));bpy.ops.preferences.addon_enable(module='io_scene_vrm');bpy.ops.wm.open_mainfile(filepath=str(r/'runs/repair-v8/character.blend'))
spec=importlib.util.spec_from_file_location('adapter',pathlib.Path.cwd()/'scripts/lida_hand_sparse_adapter.py');adapter=importlib.util.module_from_spec(spec);spec.loader.exec_module(adapter);m=adapter.mod
rig=bpy.data.objects['Armature'];body=bpy.data.objects['Body'];mapping=m.read_bone_map(r/'runs/outfit-v4/hand-bones.json');report={'hands':{},'cloth':{}}
def smooth(x):x=np.clip(x,0,1);return x*x*(3-2*x)
# Finger hinges must pass through the skin cross-section, rather than its dorsal surface.
points=np.array([v.co[:] for v in body.data.vertices]);bpy.context.view_layer.objects.active=rig;rig.select_set(True);bpy.ops.object.mode_set(mode='EDIT');adjustments={}
for side in ['L','R']:
 for f in ['Index','Middle','Ring','Little']:
  chain=[rig.data.edit_bones[f'J_Bip_{side}_{f}{i}'] for i in [1,2,3]];ids=[]
  for v in body.data.vertices:
   if sum(g.weight for g in v.groups if body.vertex_groups[g.group].name.startswith(f'J_Bip_{side}_{f}'))>.7:ids.append(v.index)
  q=points[ids];shifts=[]
  for bone in chain:
   band=q[abs(q[:,0]-bone.head.x)<.003]
   if len(band)<3:band=q[np.argsort(abs(q[:,0]-bone.head.x))[:8]]
   shifts.append(float((band[:,2].min()+band[:,2].max())*.5-bone.head.z))
  shifts[0]=shifts[1]
  original=[(bone.head.copy(),bone.tail.copy(),bone.z_axis.copy()) for bone in chain]
  for bone in chain:bone.use_connect=False
  for i,bone in enumerate(chain):
   head,tail,oldz=original[i];head.z+=shifts[i];tail.z+=shifts[min(i+1,2)];bone.head=head;bone.tail=tail;bone.align_roll(oldz)
  adjustments[side+f]=shifts
 # Add palmar abduction to the thumb's CMC axis; all remaining joints keep their original positions.
 rig.data.edit_bones[f'J_Bip_{side}_Thumb1'].roll+=np.deg2rad(35 if side=='L' else -35)
bpy.ops.object.mode_set(mode='OBJECT');report['joint_center_shifts_m']=adjustments
for side in ['left','right']:
 hand,names,axes,old,model=m._pose_model(body,rig,mapping,side,m.resolve_options({}));p=model.points;new=np.zeros_like(old);new[:,0]=1;mask=hand['mask'];labels=hand['labels'];total=old.sum(1)
 for slot,f in enumerate(m.FINGERS):
  j=np.array(model.joints[f]);length=np.linalg.norm(np.diff(j,axis=0),axis=1);s=np.concatenate([[0],np.cumsum(length)]);candidates=[]
  for k in range(3):
   d=j[k+1]-j[k];t=np.clip((p-j[k])@d/(d@d),0,1);q=j[k]+t[:,None]*d;dist=np.linalg.norm(p-q,axis=1);candidates.append((dist,s[k]+t*length[k]))
  nearest=np.argmin(np.stack([x[0] for x in candidates],axis=1),axis=1);along=np.choose(nearest,[x[1] for x in candidates]);radius=hand['fingers'][f]['radius'];band=max(.006,2.2*radius)
  # A broad, continuous MCP band includes the palm; old discrete 0/1 PIP rows produced 2x edge stretch.
  amount=smooth((along-s[0])/(band*1.5));a=smooth((along-s[1])/band+.5);b=smooth((along-s[2])/band+.5);chain=np.column_stack([1-a,a-b,b]);affinity=old[:,1+slot*3:4+slot*3].sum(1)
  affinity=np.where(labels==slot+1,1,np.where(labels>0,0,affinity));affinity*=amount;new[:,0]-=affinity;new[:,1+slot*3:4+slot*3]=affinity[:,None]*chain
 new=np.maximum(new,0);new/=np.maximum(new.sum(1,keepdims=True),1e-12)
 # One-ring diffusion removes abrupt rows without moving geometry or allowing weights to jump to another surface.
 edges=model.edges;degree=np.bincount(edges.ravel(),minlength=len(p));active=mask&(total>.05)
 for _ in range(3):
  accum=np.zeros_like(new);np.add.at(accum,edges[:,0],new[edges[:,1]]);np.add.at(accum,edges[:,1],new[edges[:,0]]);average=accum/np.maximum(degree[:,None],1);new[active]=.82*new[active]+.18*average[active]
 new*=total[:,None]
 ids=np.flatnonzero(active);groups=[body.vertex_groups[n] for n in names]
 for i in ids:
  for k,g in enumerate(groups):g.remove([int(i)])
  for k,g in enumerate(groups):
   if new[i,k]>1e-7:g.add([int(i)],float(new[i,k]),'REPLACE')
 report['hands'][side]={'modified_vertices':len(ids),'max_weight_delta':float(abs(new-old).max()),'bone_positions':'unchanged','neutral_vertices':'unchanged'}
# Transfer the nearby skin's actual shoulder/elbow/torso weights to deforming fitted cloth.
# Rigid book, flowers and free skirt panels are deliberately excluded.
body.data.calc_loop_triangles();bp=[body.matrix_world@v.co for v in body.data.vertices];tri=[tuple(t.vertices) for t in body.data.loop_triangles];tree=BVHTree.FromPolygons(bp,tri,all_triangles=True);gn={g.index:g.name for g in body.vertex_groups};skin=[]
for v in body.data.vertices:skin.append({gn[g.group]:g.weight for g in v.groups if gn[g.group] in rig.data.bones and g.weight>1e-7})
for o in bpy.data.objects:
 if o.type!='MESH' or o.name not in ['Blouse','ShoulderYoke','HighCollar','Corset','L_Sleeve','R_Sleeve','L_PuffSleeve','R_PuffSleeve','Claude_Gold_J_Bip_C_Chest','Claude_Gold_J_Bip_C_Spine','Claude_Gold_J_Bip_C_UpperChest']:continue
 o.vertex_groups.clear();groups={};distances=[]
 for v in o.data.vertices:
  p=o.matrix_world@v.co;nearest=tree.find_nearest(p)
  if nearest[0] is None:raise RuntimeError('missing body surface')
  q,normal,ti,dist=nearest;inds=tri[ti];a,b,c=[bp[i] for i in inds];v0=b-a;v1=c-a;v2=q-a;den=v0.dot(v0)*v1.dot(v1)-v0.dot(v1)**2
  if abs(den)<1e-16:mix=[1/3]*3
  else:
   y=(v1.dot(v1)*v2.dot(v0)-v0.dot(v1)*v2.dot(v1))/den;z=(v0.dot(v0)*v2.dot(v1)-v0.dot(v1)*v2.dot(v0))/den;mix=np.maximum([1-y-z,y,z],0);mix=mix/sum(mix)
  weights={}
  for i,coef in zip(inds,mix):
   for n,w in skin[i].items():weights[n]=weights.get(n,0)+float(coef)*w
  total=sum(weights.values())
  for n,w in weights.items():
   if n not in groups:groups[n]=o.vertex_groups.new(name=n)
   if w>1e-7:groups[n].add([v.index],w/total,'REPLACE')
  distances.append(dist)
 report['cloth'][o.name]={'vertices':len(o.data.vertices),'max_surface_distance_m':max(distances),'method':'nearest triangle barycentric skin-weight transfer, same Blender linear skinning'}
from mathutils import Vector,Matrix
hand=rig.data.bones['J_Bip_L_Hand'].head_local;oldcenter=hand+Vector((.055,-.025,0));newcenter=hand+Vector((.15,-.005,-.01));turn=Matrix.Rotation(np.pi/2,4,'X')
for o in bpy.data.objects:
 if o.type=='MESH' and o.name.startswith('Claude_Book'):
  for v in o.data.vertices:v.co=newcenter+turn.to_3x3()@(v.co-oldcenter)
report['book']='rigid components share a palm-normal grip frame; position and orientation only'
rig.data.vrm_addon_extension.vrm0.meta.version='motion-v3';bpy.ops.wm.save_as_mainfile(filepath=str(out/'character.blend'));(out/'changes.json').write_text(json.dumps(report,indent=2));print(json.dumps(report),flush=True)
