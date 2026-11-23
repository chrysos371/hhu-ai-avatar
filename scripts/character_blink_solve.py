"""Repair eyelid corner triangles, retaining spherical eye surfaces behind the closing lids."""
import pathlib,json,sys,numpy as np
from scipy.optimize import least_squares
sys.path.insert(0,'/data/Users/zyyh/skills/lida-avatar-workflow/scripts')
from lida_shape_key_sweep import Topology,sweep
r=pathlib.Path('/data/Users/zyyh/runtime/blender-avatar/runs/repair-diagnosis');d=np.load(r/'face.npz');materials=json.loads((r/'face-materials.json').read_text());p=d['rest'];tri=d['triangles'];tp=Topology(p,tri);q=d['Fcl_EYE_Close'].copy();skin=np.zeros(len(p),bool)
for name,ids in materials.items():
 if 'Face_00_SKIN' in name:skin[ids]=True
 if any(x in name for x in ['EyeWhite','EyeIris','EyeHighlight']):q[ids]=p[ids]
# Keep the closed skin slightly in front of the non-collapsing eye surfaces.
for i in np.where(skin)[0]:
 x,y,z=p[i];w=np.exp(-((abs(x)-.042)/.038)**4-((z-1.445)/.030)**4)
 q[i,1]+=.001*w
angles=tp.angles(q);fold=tp.pair[(angles>145)&(tp.angle0<120)].ravel();collapsed=np.where((tp.area0>1e-14)&(tp.areas(q)<.08*tp.area0))[0];bad=np.unique(tri[np.unique(np.r_[fold,collapsed])].ravel());ids=set(i for i in bad if skin[i])
seed_ids=set(ids)
for edge in tp.edges:
 if any(int(i) in seed_ids for i in edge) and all(skin[i] for i in edge):ids.update(int(i) for i in edge)
ids=np.array(sorted(ids),dtype=int);variable=np.zeros(len(p),bool);variable[ids]=True
faces=np.where(variable[tri].any(1))[0];edges=np.where(variable[tp.edges].any(1)&(tp.length0>=.001))[0];pairs=np.where(variable[tri[tp.pair]].any((1,2))&(tp.angle0<120))[0]
t=tri[faces];ft=tri[tp.pair[pairs]];e=tp.edges[edges];area0=tp.area0[faces];len0=tp.length0[edges];steps=np.linspace(0,1,21)[:,None,None]
def residual(x):
 end=q.copy();end[ids]+=x.reshape(-1,3)*.001;pos=p[None]+steps*(end-p)[None];a=pos[:,t[:,1]]-pos[:,t[:,0]];b=pos[:,t[:,2]]-pos[:,t[:,0]];area=np.linalg.norm(np.cross(a,b),axis=-1)*.5
 ep=np.linalg.norm(pos[:,e[:,1]]-pos[:,e[:,0]],axis=-1)/len0
 v=pos[:,ft];norm=np.cross(v[:,:,:,1]-v[:,:,:,0],v[:,:,:,2]-v[:,:,:,0]);norm/=np.maximum(np.linalg.norm(norm,axis=-1,keepdims=True),1e-15);cos=(norm[:,:,0]*norm[:,:,1]).sum(-1)
 return np.r_[np.maximum(0,.08-area/np.maximum(area0,1e-15)).ravel()*100,np.maximum(0,np.cos(np.deg2rad(145))-cos).ravel()*20,np.maximum(0,ep-2.9).ravel()*20,x*.02]
print('corner variables',len(ids),flush=True)
sol=least_squares(residual,np.zeros(len(ids)*3),bounds=(-3,3),max_nfev=100,ftol=1e-8,xtol=1e-8,gtol=1e-8);q[ids]+=sol.x.reshape(-1,3)*.001
report=sweep('Fcl_EYE_Close',[('Fcl_EYE_Close',None)],p,tp,{'Fcl_EYE_Close':q-p});report.update(solver_success=bool(sol.success),evaluations=sol.nfev,corner_vertices=len(ids),max_corner_correction_mm=float(np.abs(sol.x).max()),method='Non-collapsing sclera/iris plus constrained local lid-corner repair; unchanged scan thresholds')
np.save(r/'blink-fixed-v2.npy',q);(r/'blink-solve-v2.json').write_text(json.dumps(report,indent=2));print(json.dumps(report),flush=True)
