"""Finalize four-bone weights and synchronize the hidden authoring hand before freezing."""
import bpy,sys,pathlib,json
from mathutils.kdtree import KDTree
r=pathlib.Path('/data/Users/zyyh/runtime/blender-avatar');args=sys.argv[sys.argv.index('--')+1:] if '--' in sys.argv else ['motion-v29','motion-v30'];source=r/'runs'/args[0];out=r/'runs'/args[1];out.mkdir(exist_ok=False);sys.path.insert(0,str(r/'addons'));bpy.ops.preferences.addon_enable(module='io_scene_vrm');bpy.ops.wm.open_mainfile(filepath=str(source/'character.blend'));body=bpy.data.objects['Body'];backup=bpy.data.objects['HHU_CoveredBody_AuthoringBackup'];trimmed=0
for v in body.data.vertices:
 rows=sorted([(g.group,g.weight) for g in v.groups if g.weight>1e-7],key=lambda x:x[1],reverse=True)
 if len(rows)>4:
  trimmed+=1;total=sum(w for _,w in rows[:4])
  for group,_ in rows:body.vertex_groups[group].remove([v.index])
  for group,w in rows[:4]:body.vertex_groups[group].add([v.index],w/total,'REPLACE')
tree=KDTree(len(body.data.vertices))
for v in body.data.vertices:tree.insert(v.co,v.index)
tree.balance();synced=0;covered_skipped=0;world=backup.parent.matrix_world@backup.matrix_parent_inverse@backup.matrix_basis if backup.parent else backup.matrix_basis;wrist_limit=abs(bpy.data.objects['Armature'].data.bones['J_Bip_L_Hand'].head_local.x)-.015
for v in backup.data.vertices:
 if not any(any(part in backup.vertex_groups[g.group].name for part in ['_Hand','_Thumb','_Index','_Middle','_Ring','_Little']) and g.weight>0 for g in v.groups):continue
 co,index,distance=tree.find(v.co)
 if distance>=1e-6:
  # Full backup includes covered forearm skin omitted from this fixed-outfit export.
  assert abs((world@v.co).x)<wrist_limit+1e-5,(v.index,distance)
  covered_skipped+=1;continue
 for group in list(v.groups):backup.vertex_groups[group.group].remove([v.index])
 for group in body.data.vertices[index].groups:backup.vertex_groups[body.vertex_groups[group.group].name].add([v.index],group.weight,'REPLACE')
 synced+=1
bpy.data.objects['Armature'].data.vrm_addon_extension.vrm0.meta.version=args[1];bpy.ops.wm.save_as_mainfile(filepath=str(out/'character.blend'))
for name in ['humanoid-map.json','thumb-structure.json','weight-optimization.json']:(out/name).write_bytes((source/name).read_bytes())
(out/'finalization.json').write_text(json.dumps({'trimmed_vertices':trimmed,'synced_backup_hand_vertices':synced,'unexported_covered_forearm_vertices_preserved':covered_skipped,'geometry':'unchanged from '+args[0]},indent=2))
