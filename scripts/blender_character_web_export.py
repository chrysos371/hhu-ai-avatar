"""Export only web-used facial targets; editable source retains all 124 keys."""
import bpy,sys,pathlib,json
r=pathlib.Path('/data/Users/zyyh/runtime/blender-avatar');stage=sys.argv[sys.argv.index('--')+1] if '--' in sys.argv else 'outfit-v4';run=r/'runs'/stage;sys.path.insert(0,str(r/'addons'));bpy.ops.preferences.addon_enable(module='io_scene_vrm');bpy.ops.wm.open_mainfile(filepath=str(run/'character.blend'))
rig=bpy.data.objects['Armature'];groups=rig.data.vrm_addon_extension.vrm0.blend_shape_master.blend_shape_groups
for i in range(len(groups)-1,-1,-1):
 if groups[i].preset_name=='unknown':groups.remove(i)
keep={bind.index for group in groups for bind in group.binds}
face=bpy.data.objects['Face'];before=len(face.data.shape_keys.key_blocks)
for key in list(face.data.shape_keys.key_blocks)[::-1]:
 if key.name!='Basis' and key.name not in keep:face.shape_key_remove(key)
result=bpy.ops.export_scene.vrm(filepath=str(run/'character-web.vrm'),export_invisibles=False,export_only_selections=False)
(run/'web-export.json').write_text(json.dumps({'authoring_keys':before,'web_keys':len(face.data.shape_keys.key_blocks),'kept_key_names':list(face.data.shape_keys.key_blocks.keys()),'expressions':[g.preset_name for g in groups],'export':list(result),'source_saved':False},indent=2))
