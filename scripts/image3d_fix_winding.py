"""Repair the recorded CPU marching-cubes winding mismatch, without model inference."""
import hashlib,json,pathlib,shutil,trimesh
r=pathlib.Path('/data/Users/zyyh/runtime/image3d-lab/runs');src=r/'pilot-v1';dst=r/'pilot-v1-winding-fixed';dst.mkdir(exist_ok=False)
m=trimesh.load(src/'mesh.glb',force='mesh');assert m.is_watertight and m.is_winding_consistent and m.volume<0
before=m.volume;m.invert();assert m.volume>0
m.export(dst/'mesh.glb')
for name in ['input.png','foreground.png']:shutil.copyfile(src/name,dst/name)
sha=lambda p:hashlib.sha256(p.read_bytes()).hexdigest()
record={'original_volume':before,'corrected_volume':m.volume,'original_mesh_sha256':sha(src/'mesh.glb'),'mesh_sha256':sha(dst/'mesh.glb'),'script_sha256':sha(pathlib.Path(__file__)),'note':'Pure CPU face-winding repair; no second neural inference, no geometry or color retuning','vertices':len(m.vertices),'faces':len(m.faces)}
(dst/'repair.json').write_text(json.dumps(record,indent=2));print(json.dumps(record))
