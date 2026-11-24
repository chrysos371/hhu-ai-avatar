"""Compare measured local thumb designs using the full, unchanged segmentation and pose checker."""
import sys,pathlib,pickle,importlib.util,json,numpy as np,copy
source,target=map(pathlib.Path,sys.argv[1:]);assert not target.exists();spec=importlib.util.spec_from_file_location('adapter',pathlib.Path.cwd()/'scripts/lida_hand_sparse_adapter.py');a=importlib.util.module_from_spec(spec);spec.loader.exec_module(a);m=a.mod;d=pickle.loads(source.read_bytes());hand=d['hand'];points=hand['points'];root=np.array(d['joints']['Thumb'][0]);total=d['weights'][:,1:4].sum(1);report=[]
designs=[(-8,1.1,0,0,5),(-8,1.1,0,-3,5),(-8,1.1,0,3,5),(-8,1.1,0,0,3),(-8,1.1,0,0,7),(-12,1.1,0,-3,5),(-4,1.1,0,-3,5)]
for angle,scale,x,y,z in designs:
 rotation=m.rotation(np.array([0.,0.,1.]),angle);linear=rotation*scale;shift=np.array([x,y,z])*.001;new_points=points+total[:,None]*(((points-root)@linear.T+root+shift)-points);h=m.measure_hand(new_points,hand['triangles'],hand['wrist'],hand['toward'],'left',options=hand['options']);joints=copy.deepcopy(d['joints']);joints['Thumb']=((np.array(joints['Thumb'])-root)@linear.T+root+shift).tolist();axes=copy.deepcopy(d['axes']);axes['Thumb']=axes['Thumb']@rotation.T
 for k in range(3):
  along=np.array(joints['Thumb'][k+1])-joints['Thumb'][k]
  if np.cross(axes['Thumb'][k],along)@(-h['back'])<0:axes['Thumb'][k]*=-1
 model=m.HandModel(h,joints,axes,d['weights']);fits={}
 for pose in ['relax','grip','fist']:
  if pose!='relax':solution,gap,cross=m.fit_thumb(model,pose);model.thumb_pose[pose]=solution
  else:gap=cross=0;solution=None
  groups,stretch,_=model.metrics(model.pose(pose),h['options']);fits[pose]={'gap_mm':gap,'crossing_mm':cross,'stretched_edges':stretch,'solution':solution,'fold_curves_mm':sum(v['curve_mm'] for k,v in groups.items() if k.startswith('fold:'))}
 row={'parameters':[angle,scale,x,y,z],'fits':fits,'thumb_gate_mm':2*h['fingers']['Thumb']['radius']*1000,'max_delta_m':float(np.linalg.norm(new_points-points,axis=1).max())};report.append(row);print(json.dumps(row),flush=True)
target.write_text(json.dumps(report,indent=2))
