"""Read-only full-model invariant check: no neutral vertex escape, no facial key change, no hidden backup export."""
import bpy,sys,pathlib,json,numpy as np,hashlib,struct
r=pathlib.Path('/data/Users/zyyh/runtime/blender-avatar');run=r/'runs/motion-v21';sys.path.insert(0,str(r/'addons'));bpy.ops.preferences.addon_enable(module='io_scene_vrm')
def object_world(o):
 return object_world(o.parent)@o.matrix_parent_inverse@o.matrix_basis if o.parent else o.matrix_basis.copy()
def face_hash():
 o=bpy.data.objects['Face'];h=hashlib.sha256()
 for k in o.data.shape_keys.key_blocks:h.update(k.name.encode());h.update(np.array([v.co[:] for v in k.data],dtype='f4').tobytes())
 return h.hexdigest()
bpy.ops.wm.open_mainfile(filepath=str(r/'runs/motion-v8/character.blend'));o=bpy.data.objects['Body'];baseline=np.array([object_world(o)@v.co for v in o.data.vertices]);original_face=face_hash();bpy.ops.wm.open_mainfile(filepath=str(run/'character.blend'));backup=bpy.data.objects['HHU_CoveredBody_AuthoringBackup'];current=np.array([object_world(backup)@v.co for v in backup.data.vertices]);assert baseline.shape==current.shape;delta=np.linalg.norm(current-baseline,axis=1);assert delta.max()<.0007;assert face_hash()==original_face
with open(run/'character-web.vrm','rb') as f:f.read(12);length,kind=struct.unpack('<II',f.read(8));g=json.loads(f.read(length))
assert not any('CoveredBody' in m.get('name','') for m in g['meshes']);report={'hidden_transform_check':'derived from parent/basis; hidden objects have an unevaluated matrix_world cache','global_neutral_vertex_count':len(delta),'max_neutral_displacement_m':float(delta.max()),'budget_m':.0007,'face_all_keys_unchanged':True,'face_key_hash':original_face,'hidden_full_body_backup':True,'backup_excluded_from_vrm':True};(run/'full-model-integrity.json').write_text(json.dumps(report,indent=2));print(json.dumps(report),flush=True)
