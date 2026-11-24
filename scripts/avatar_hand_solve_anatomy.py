"""Constrained local thumb anatomy fitting, unchanged strict poses and collision penalty.

Only reads our own trusted diagnosis pickle. This is offline authoring, never runtime pose search.
"""
import sys,pathlib,pickle,importlib.util,json,numpy as np
from scipy.optimize import least_squares,minimize
source,target=map(pathlib.Path,sys.argv[1:3]);assert not target.exists()
spec=importlib.util.spec_from_file_location('adapter',pathlib.Path.cwd()/'scripts/lida_hand_sparse_adapter.py');a=importlib.util.module_from_spec(spec);spec.loader.exec_module(a);m=a.mod;d=pickle.loads(source.read_bytes());hand=d['hand'];model=m.HandModel(hand,d['joints'],d['axes'],d['weights']);points=model.points.copy();root=np.array(d['joints']['Thumb'][0]);total=d['weights'][:,1:4].sum(1);original_joints=np.array(d['joints']['Thumb']);base_axes=d['axes']['Thumb'].copy();history=[]
def configure(x):
 rotation=m.rotation(np.array([0.,0.,1.]),x[4]);linear=rotation*x[3];shift=x[:3]*.001
 model.points=points+total[:,None]*(((points-root)@linear.T+root+shift)-points)
 model.joints['Thumb']=((original_joints-root)@linear.T+root+shift).tolist();model.axes['Thumb']=base_axes@rotation.T
def residual(x,record=False):
 configure(x);res=[];rows={}
 for i,pose in enumerate(['grip','fist']):
  thumb=m.thumb_from(x[5+i*2],x[6+i*2]);moved=model.pose(pose,thumb=thumb);tip=m._thumb_tip(model,moved);middle=model.segment_vertices('Index',1);center=moved[middle].mean(0);palm=model.points[hand['labels']==0].mean(0);out=(center-palm)/np.linalg.norm(center-palm);target_point=center+out*(hand['fingers']['Index']['radius']+hand['fingers']['Thumb']['radius']);delta=(tip-target_point)*1000;cross=model.thumb_crossing(moved)*1000;res.extend(delta);res.append(cross*20);rows[pose]={'gap_mm':float(np.linalg.norm(delta)),'crossing_mm':cross,'thumb':thumb}
 res.extend(x[:3]*.12);res.extend([(x[3]-1)*20,x[4]*.06])
 if record:return rows
 return np.array(res)
x0=np.array([0,0,0,1,0,.5,15,.65625,0]);bounds=([-8,-8,-8,.85,-15,0,0,0,0],[8,8,8,1.2,15,1,70,1,70])
if len(sys.argv)>3:
 x0=np.array([0,0,5,1.10,-8,.65,15,.85,5]);result=minimize(lambda x:float((residual(x)**2).sum()),x0,method='Powell',bounds=list(zip(*bounds)),options={'maxiter':60,'maxfev':3500,'ftol':1e-6,'xtol':1e-4})
else:result=least_squares(residual,x0,bounds=bounds,max_nfev=180,ftol=1e-7,xtol=1e-7,gtol=1e-6,diff_step=1e-3)
report={'parameters':result.x.tolist(),'parameter_order':['shift_x_mm','shift_y_mm','shift_z_mm','length_scale','rotation_about_back_deg','grip_curl','grip_oppose','fist_curl','fist_oppose'],'initial':residual(x0,True),'result':residual(result.x,True),'max_neutral_displacement_m':float(np.linalg.norm(model.points-points,axis=1).max()),'nfev':result.nfev,'success':bool(result.success),'message':result.message,'unchanged':'strict pose bounds, upstream collision penalty, non-thumb vertices and original rig correspondence'};target.write_text(json.dumps(report,indent=2));print(json.dumps(report),flush=True)
