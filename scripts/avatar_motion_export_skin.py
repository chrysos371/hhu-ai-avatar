"""Make the editable skin match the four-influence web skin and record the full declared humanoid map."""
import bpy,sys,pathlib,json
r=pathlib.Path('/data/Users/zyyh/runtime/blender-avatar');out=r/'runs/motion-v15';out.mkdir(exist_ok=False);sys.path.insert(0,str(r/'addons'));bpy.ops.preferences.addon_enable(module='io_scene_vrm');bpy.ops.wm.open_mainfile(filepath=str(r/'runs/motion-v14/character.blend'));rig=bpy.data.objects['Armature'];report={}
for o in bpy.data.objects:
 if o.type!='MESH':continue
 groups={g.index:g for g in o.vertex_groups if g.name in rig.data.bones};changed=0;maximum=0
 for v in o.data.vertices:
  values=sorted([(groups[g.group],g.weight) for g in v.groups if g.group in groups and g.weight>0],key=lambda row:row[1],reverse=True)
  if len(values)<=4:continue
  maximum=max(maximum,sum(w for g,w in values[4:]));total=sum(w for g,w in values[:4]);changed+=1
  for g,w in values:g.remove([v.index])
  for g,w in values[:4]:g.add([v.index],w/total,'REPLACE')
 if changed:report[o.name]={'vertices':changed,'max_dropped_weight':maximum,'retained':'four greatest bone influences, normalized; matches target GPU skinning'}
mapping={}
for human in rig.data.vrm_addon_extension.vrm0.humanoid.human_bones:
 role=human.bone;name=human.node.bone_name
 if not role or not name:continue
 if role.endswith('ThumbProximal'):role=role.replace('ThumbProximal','ThumbMetacarpal')
 elif role.endswith('ThumbIntermediate'):role=role.replace('ThumbIntermediate','ThumbProximal')
 mapping[role]=name
(out/'humanoid-map.json').write_text(json.dumps({'schema':'lida.model-tools.humanoid-map.v1','spec_version':'1.0','human_bones':mapping},indent=2));rig.data.vrm_addon_extension.vrm0.meta.version='motion-v15';bpy.ops.wm.save_as_mainfile(filepath=str(out/'character.blend'));(out/'export-skin.json').write_text(json.dumps(report,indent=2));print(json.dumps(report),flush=True)
