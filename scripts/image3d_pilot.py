"""Frozen one-image TripoSR diagnostic; outputs GLB, never labels it VRM."""
from __future__ import annotations
import argparse, hashlib, json, os, pathlib, subprocess, sys, time, types

p = argparse.ArgumentParser()
p.add_argument('--lab', required=True)
p.add_argument('--model', required=True)
p.add_argument('--output', required=True)
a = p.parse_args()
lab, out = pathlib.Path(a.lab), pathlib.Path(a.output)
out.mkdir(parents=True, exist_ok=False)
def sha(path):
    return hashlib.file_digest(open(path, 'rb'), 'sha256').hexdigest() if sys.version_info >= (3,11) else hashlib.sha256(pathlib.Path(path).read_bytes()).hexdigest()

import numpy as np
import torch
from PIL import Image
from scipy.ndimage import binary_propagation
from skimage.measure import marching_cubes
assert torch.cuda.is_available(), 'CUDA required; no CPU neural fallback'
assert os.environ.get('CUDA_VISIBLE_DEVICES', '').startswith('GPU-'), 'Explicit UUID required'
# torchmcubes returns xyz in reversed volume-axis order; TSR reverses it back.
def cpu_marching(level, threshold):
    verts, faces, _, _ = marching_cubes(level.detach().cpu().numpy(), threshold)
    return torch.tensor(verts[:, [2,1,0]].copy()), torch.tensor(faces.copy(), dtype=torch.long)
shim = types.ModuleType('torchmcubes'); shim.marching_cubes = cpu_marching
sys.modules['torchmcubes'] = shim
sys.path.insert(0, str(lab/'vendor/TripoSR'))
import huggingface_hub
original_download = huggingface_hub.hf_hub_download
dino_revision = json.loads((lab/'inputs/dino-vitb16-metadata.json').read_text())['sha']
def pinned_download(repo_id, filename, **kwargs):
    assert repo_id == 'facebook/dino-vitb16' and filename == 'config.json'
    return original_download(repo_id, filename, revision=dino_revision, local_files_only=True)
huggingface_hub.hf_hub_download = pinned_download
from tsr.system import TSR
from tsr.utils import resize_foreground
from tsr.models.isosurface import MarchingCubeHelper
# Off-centre sphere tests post-adapter axis convention, independently of mesh content.
grid = torch.stack(torch.meshgrid(*[torch.linspace(0,1,32)]*3, indexing='ij'), -1)
centre = torch.tensor([.3,.5,.7])
v, _ = MarchingCubeHelper(32)(((grid-centre)**2).sum(-1)-.12**2)
assert torch.max(torch.abs(v.mean(0)-centre)) < .01
source = lab/'inputs/claude-original.jpg'
assert sha(source) == '6fb3d6568ccd23cea1437226947276ab052bcdd47d6b7d55d8b5ca148c779782'
im = Image.open(source).convert('RGB'); im.thumbnail((1024,1024), Image.Resampling.LANCZOS)
rgb = np.array(im); white = rgb.min(-1) >= 240
seed = np.zeros_like(white); seed[0,:]=white[0,:]; seed[-1,:]=white[-1,:]; seed[:,0]=white[:,0]; seed[:,-1]=white[:,-1]
bg = binary_propagation(seed, mask=white)
alpha = np.where(bg, 0, 255).astype(np.uint8)
rgba = Image.fromarray(np.dstack((rgb,alpha))); rgba.save(out/'foreground.png')
rgba = resize_foreground(rgba, .85)
x = np.array(rgba).astype(np.float32)/255
im = Image.fromarray(((x[:,:,:3]*x[:,:,3:]+.5*(1-x[:,:,3:]))*255).astype(np.uint8)); im.save(out/'input.png')
torch.manual_seed(20261123); np.random.seed(20261123)
info = {'source_sha256':sha(source),'gpu_uuid':os.environ['CUDA_VISIBLE_DEVICES'], 'device':torch.cuda.get_device_name(0),'torch':torch.__version__, 'mc_backend':'CPU scikit-image; CUDA neural inference and field queries', 'seed':20261123,'resolution':256,'threshold':25,'chunk':8192,'script_sha256':sha(__file__)}
(out/'started.json').write_text(json.dumps(info,ensure_ascii=False,indent=2))
start=time.perf_counter(); model=TSR.from_pretrained(a.model,config_name='config.yaml',weight_name='model.ckpt').eval().to('cuda:0'); model.renderer.set_chunk_size(8192); torch.cuda.synchronize(); info['load_seconds']=time.perf_counter()-start
start=time.perf_counter()
with torch.inference_mode():
    codes=model([im],device='cuda:0')
torch.cuda.synchronize(); info['inference_seconds']=time.perf_counter()-start
start=time.perf_counter()
with torch.inference_mode():
    mesh=model.extract_mesh(codes,True,resolution=256,threshold=25)[0]
torch.cuda.synchronize(); info['extraction_seconds']=time.perf_counter()-start
mesh.export(out/'mesh.glb')
info.update(vertices=len(mesh.vertices),faces=len(mesh.faces),bounds=mesh.bounds.tolist(),extent=mesh.extents.tolist(),mesh_sha256=sha(out/'mesh.glb'),peak_cuda_mib=torch.cuda.max_memory_allocated()/1024**2)
(out/'result.json').write_text(json.dumps(info,ensure_ascii=False,indent=2)); print(json.dumps(info,ensure_ascii=False),flush=True)
