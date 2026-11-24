"""Create and verify a read-only, hash-bound model baseline; never overwrite older baselines."""
import sys,pathlib,json,hashlib,shutil,subprocess,datetime
repo=pathlib.Path(__file__).resolve().parents[1];runtime=pathlib.Path('/data/Users/zyyh/runtime/blender-avatar')
sha=lambda p:hashlib.sha256(p.read_bytes()).hexdigest()
mode=sys.argv[1]
if mode=='verify':
 root=pathlib.Path(sys.argv[2]);manifest=json.loads((root/'manifest.json').read_text());bad=[x['path'] for x in manifest['files'] if not (root/x['path']).is_file() or sha(root/x['path'])!=x['sha256']];print(json.dumps({'files':len(manifest['files']),'all_match':not bad,'mismatches':bad}));raise SystemExit(bool(bad))
assert mode=='freeze';candidate=sys.argv[2];target=pathlib.Path(sys.argv[3]);run=runtime/'runs'/candidate;assert not target.exists();delivery='--delivery' in sys.argv[4:]
def resolve(name):
 if delivery:
  if name=='app.js':name='app-delivery.js'
  for prefix in ['five-actions','continuous','voice-regression']:
   if name.startswith(prefix+'/'):name=name.replace(prefix+'/',prefix+'-delivery/',1)
 return run/name
load=lambda name:json.loads(resolve(name).read_text())
hand=load('hand-check.json');assert all('MCP: no clear mesh feature' in w for w in hand['warnings']),hand['warnings']
scope=load('scope-integrity.json');assert scope['wrist_15mm_band_max_delta_m']<1e-7 and scope['max_bone_influences']<=4
five=load('five-actions/report.json');assert set(five['modes'])=={'rest','book','fist','lean','leg'} and not five['errors']
assert five['bundleSHA']==sha(resolve('app.js'))
for phases in five['modes'].values():
 for state in phases.values():
  assert all(row['stretchedEdges']==0 and row['collapsedTriangles']==0 for row in state['hands'].values())
  assert state['deformation']['handIntegrity']['escapedVertices']==0
  assert state['motion']['wristAngleDeg']<=55.001
continuous=load('continuous/report.json');assert not continuous['errors'] and continuous['sequence']['nonfinite']==0
assert load('vrm-check.json')['summary']['errors']==0
target.mkdir(parents=True);pairs=[]
required=['character.blend','character-web.vrm','app.js','hand-rig.json','hand-check.json','scope-integrity.json','finalization.json','thumb-structure.json','weight-optimization.json','vrm-check.json','rig-audit.json','continuous/report.json','continuous/authored-test.vrma','five-actions/report.json','five-actions/clips.json','voice-regression/browser-check.json']
for name in required:pairs.append((resolve(name),'current/'+name))
for name in ['speech.mp3','speech.json']:pairs.append((runtime/name,'current/'+name))
for path in sorted(resolve('five-actions/report.json').parent.glob('*.png')):pairs.append((path,'current/five-actions/'+path.name))
for path in sorted((run/'render').glob('*.png')):pairs.append((path,'current/render/'+path.name))
for name in ['character.blend','character-web.vrm','app.js']:pairs.append((runtime/'runs/motion-v21'/name,'previous-motion-v21/'+name))
sources=['frontend/src/features/chat/avatarMotion.ts','frontend/src/features/chat/avatarDeformation.ts','frontend/src/features/chat/twoBoneIK.ts','frontend/src/features/chat/studyPose.ts','frontend/src/features/chat/threeAvatar.ts','frontend/scripts/character-study.ts','frontend/package.json','frontend/package-lock.json','scripts/avatar_model_baseline.mjs','scripts/avatar_model_bundle.mjs','scripts/avatar_model_freeze.py','scripts/avatar_hand_profile.py','scripts/avatar_hand_signed_weights.py','scripts/avatar_hand_structure.py','scripts/avatar_hand_wrist_boundary.py','scripts/avatar_hand_finalize.py','scripts/avatar_hand_verify_scope.py','scripts/blender_character_preview.py','NOTICE-avatar.md']
for name in sources:pairs.append((repo/name,'source/'+name))
records=[]
for source,name in pairs:
 dest=target/name;dest.parent.mkdir(parents=True,exist_ok=True);shutil.copy2(source,dest);records.append({'path':name,'sha256':sha(dest),'bytes':dest.stat().st_size});assert sha(source)==sha(dest)
manifest={'schema':'hhu.avatar-model-baseline.v1','client_date':'2026-11-24','created_utc':datetime.datetime.now(datetime.timezone.utc).isoformat(),'candidate':candidate,'previous':'motion-v21','source_commit':subprocess.check_output(['git','rev-parse','HEAD'],cwd=repo,text=True).strip(),'actions':['rest','book','fist','lean','leg'],'dt':1/60,'phases':{'warmup':60,'intermediate':10,'maximum_additional':80,'return':90},'hand_stretch_gate':{'ratio':1.5,'absolute_m':.003},'hand_triangle_collapse_gate':{'area_ratio':.05,'min_doubled_rest_area_m2':2e-8},'review':'40 fixed-camera native screenshots; isolated palm view hides clothing/hair, while back/thumb/full/side retain full context','files':records}
(target/'manifest.json').write_text(json.dumps(manifest,ensure_ascii=False,indent=2)+'\n')
for path in target.rglob('*'):
 if path.is_file():path.chmod(0o444)
for path in sorted([p for p in target.rglob('*') if p.is_dir()],key=lambda p:len(p.parts),reverse=True):path.chmod(0o555)
target.chmod(0o555);print(json.dumps({'candidate':candidate,'path':str(target),'files':len(records),'manifestSHA256':sha(target/'manifest.json'),'read_only':True}))
