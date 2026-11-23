import fcntl, hashlib, json, os, pathlib, subprocess, sys, time
root=pathlib.Path('/data/Users/zyyh/runtime/image3d-lab');repo=pathlib.Path('/data/Users/zyyh/hhu-ai-avatar-preview-2.0');model=pathlib.Path('/data/Users/zyyh/models/image3d/TripoSR')
# Wait only for the already running download to finish. Do not allocate a GPU meanwhile.
while not (model/'model.ckpt').exists():time.sleep(5)
inputs=[repo/'scripts/image3d_run.py',repo/'scripts/image3d_pilot.py',repo/'audit/2026-11-23-image-to-vrm/计划.md',root/'inputs/source.json',root/'inputs/claude-original.jpg',root/'inputs/TripoSR-metadata.json',root/'inputs/dino-vitb16-metadata.json',model/'config.yaml',model/'model.ckpt',root/'hf-cache/models--facebook--dino-vitb16/snapshots/f205d5d8e640a89a2b8ef0369670dfc37cc07fc2/config.json']
def sha(p):
 h=hashlib.sha256()
 with open(p,'rb') as f:
  for b in iter(lambda:f.read(4*1024*1024),b''):h.update(b)
 return h.hexdigest()
commit=subprocess.check_output(['git','rev-parse','HEAD'],cwd=repo,text=True).strip()
for rel in ['scripts/image3d_run.py','scripts/image3d_pilot.py','audit/2026-11-23-image-to-vrm/计划.md']:
 assert subprocess.check_output(['git','show',f'{commit}:{rel}'],cwd=repo)==(repo/rel).read_bytes()
freeze={'git_commit':commit,'files':{str(p):sha(p) for p in inputs},'third_party_commit':subprocess.check_output(['git','rev-parse','HEAD'],cwd=root/'vendor/TripoSR',text=True).strip()}
(root/'runs/freeze-v1.json').write_text(json.dumps(freeze,indent=2,ensure_ascii=False))
rows=subprocess.check_output(['nvidia-smi','--query-gpu=index,uuid,memory.used,utilization.gpu','--format=csv,noheader,nounits'],text=True)
(root/'runs/gpus-before-v1.csv').write_text(rows)
for line in rows.splitlines():
 index,uuid,mem,util=[s.strip() for s in line.split(',')]
 if int(mem) or int(util):continue
 lock=open(f'/data/Users/zyyh/runtime/gpu-leases/gpu-{index}.lock','a')
 try:fcntl.flock(lock,fcntl.LOCK_EX|fcntl.LOCK_NB)
 except BlockingIOError:lock.close();continue
 check=subprocess.check_output(['nvidia-smi',f'--id={uuid}','--query-gpu=memory.used,utilization.gpu','--format=csv,noheader,nounits'],text=True)
 if any(int(v.strip()) for v in check.strip().split(',')):lock.close();continue
 env=os.environ.copy();env.update(CUDA_VISIBLE_DEVICES=uuid,OMP_NUM_THREADS='4',OPENBLAS_NUM_THREADS='4',HF_HUB_CACHE=str(root/'hf-cache'),HF_HUB_OFFLINE='1',NUMBA_CACHE_DIR=str(root/'numba-cache'))
 with open(root/'runs/pilot-v1.log','w') as log:
  rc=subprocess.call(['/data/Users/zyyh/envs/hhu-avatar-image3d/bin/python',str(repo/'scripts/image3d_pilot.py'),'--lab',str(root),'--model',str(model),'--output',str(root/'runs/pilot-v1')],cwd=repo,env=env,stdout=log,stderr=subprocess.STDOUT)
 (root/'runs/exit-v1.json').write_text(json.dumps({'exit_code':rc,'gpu_uuid':uuid,'git_commit':commit}))
 print('pilot exit',rc,uuid,flush=True);sys.exit(rc)
raise RuntimeError('No idle GPU could be leased')
