"""Fit garment clearance after measured front-ray diagnosis; preserve v2."""
import bpy,sys,pathlib,json
r=pathlib.Path('/data/Users/zyyh/runtime/blender-avatar');out=r/'runs/outfit-v3';out.mkdir(exist_ok=False)
sys.path.insert(0,str(r/'addons'));bpy.ops.preferences.addon_enable(module='io_scene_vrm');bpy.ops.wm.open_mainfile(filepath=str(r/'runs/outfit-v2/character.blend'))
changes={}
for o in bpy.data.objects:
 if o.type!='MESH':continue
 factor=1.28 if o.name.startswith('Corset') else 1.20 if o.name in ['Blouse','ShoulderYoke'] else 1.07 if o.name.startswith('Apron') else 1
 if factor==1:continue
 for v in o.data.vertices:
  if o.name in ['Blouse','ShoulderYoke'] and v.co.z>1.26:continue
  v.co.y*=factor
 changes[o.name]=factor
rig=bpy.data.objects['Armature'];rig.data.vrm_addon_extension.vrm0.meta.version='outfit-v3'
bpy.ops.wm.save_as_mainfile(filepath=str(out/'character.blend'))
result=bpy.ops.export_scene.vrm(filepath=str(out/'character.vrm'),export_invisibles=False,export_only_selections=False)
(out/'fit.json').write_text(json.dumps({'cause':'front ray z=1.0: body front y=-.11366, corset y=-.10929; body protrudes 4.4 mm','changes_y_only':changes,'unchanged':'Face, hair, all shape keys and bones, sleeves and hands','export':list(result)},indent=2))
