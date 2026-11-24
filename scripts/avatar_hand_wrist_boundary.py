"""Preserve the exact accepted wrist band while retaining the corrected thumb and rig."""
import bpy,sys,pathlib,numpy as np,json
r=pathlib.Path('/data/Users/zyyh/runtime/blender-avatar');out=r/'runs/motion-v31';out.mkdir(exist_ok=False);sys.path.insert(0,str(r/'addons'));bpy.ops.preferences.addon_enable(module='io_scene_vrm');bpy.ops.wm.open_mainfile(filepath=str(r/'runs/motion-v21/character.blend'));wrists=[np.array(bpy.data.objects['Armature'].data.bones[n].head_local) for n in ['J_Bip_L_Hand','J_Bip_R_Hand']];original={};masks={}
for name in ['Body','HHU_CoveredBody_AuthoringBackup']:
 o=bpy.data.objects[name];original[name]=np.array([v.co[:] for v in o.data.vertices]);world=o.parent.matrix_world@o.matrix_parent_inverse@o.matrix_basis if o.parent else o.matrix_basis;points=np.array([world@v.co for v in o.data.vertices]);masks[name]=np.minimum(*[np.linalg.norm(points-w,axis=1) for w in wrists])<.015
bpy.ops.wm.open_mainfile(filepath=str(r/'runs/motion-v30/character.blend'));report={}
for name,old in original.items():
 o=bpy.data.objects[name];ids=np.flatnonzero(masks[name]);delta=np.array([o.data.vertices[int(i)].co[:]-old[i] for i in ids]);report[name]={'preserved_vertices':len(ids),'removed_boundary_drift_m':float(np.linalg.norm(delta,axis=1).max())}
 for i in ids:o.data.vertices[int(i)].co=old[i]
bpy.data.objects['Armature'].data.vrm_addon_extension.vrm0.meta.version='motion-v31';bpy.ops.wm.save_as_mainfile(filepath=str(out/'character.blend'))
for n in ['humanoid-map.json','thumb-structure.json']:(out/n).write_bytes((r/'runs/motion-v30'/n).read_bytes())
(out/'wrist-preservation.json').write_text(json.dumps(report,indent=2))
