"""Finalize four-bone weights and synchronize the hidden authoring hand before freezing."""
import bpy,sys,pathlib,json
from mathutils.kdtree import KDTree
r=pathlib.Path('/data/Users/zyyh/runtime/blender-avatar');out=r/'runs/motion-v30';out.mkdir(exist_ok=False);sys.path.insert(0,str(r/'addons'));bpy.ops.preferences.addon_enable(module='io_scene_vrm');bpy.ops.wm.open_mainfile(filepath=str(r/'runs/motion-v29/character.blend'));body=bpy.data.objects['Body'];backup=bpy.data.objects['HHU_CoveredBody_AuthoringBackup'];trimmed=0
for v in body.data.vertices:
 rows=sorted([(g.group,g.weight) for g in v.groups if g.weight>1e-7],key=lambda x:x[1],reverse=True)
 if len(rows)>4:
  trimmed+=1;total=sum(w for _,w in rows[:4])
  for group,_ in rows:body.vertex_groups[group].remove([v.index])
  for group,w in rows[:4]:body.vertex_groups[group].add([v.index],w/total,'REPLACE')
tree=KDTree(len(body.data.vertices))
for v in body.data.vertices:tree.insert(v.co,v.index)
tree.balance();synced=0
for v in backup.data.vertices:
 if not any('Thumb' in backup.vertex_groups[g.group].name and g.weight>0 for g in v.groups):continue
 co,index,distance=tree.find(v.co);assert distance<1e-6,distance
 for group in list(v.groups):backup.vertex_groups[group.group].remove([v.index])
 for group in body.data.vertices[index].groups:backup.vertex_groups[body.vertex_groups[group.group].name].add([v.index],group.weight,'REPLACE')
 synced+=1
bpy.data.objects['Armature'].data.vrm_addon_extension.vrm0.meta.version='motion-v30';bpy.ops.wm.save_as_mainfile(filepath=str(out/'character.blend'))
for name in ['humanoid-map.json','thumb-structure.json','weight-optimization.json']:(out/name).write_bytes((r/'runs/motion-v29'/name).read_bytes())
(out/'finalization.json').write_text(json.dumps({'trimmed_vertices':trimmed,'synced_backup_thumb_vertices':synced,'geometry':'unchanged from motion-v29'},indent=2))
