"""Finalize the rigid corset region and physical hair clearance on the repaired model copy."""
import bpy,sys,pathlib,json
r=pathlib.Path('/data/Users/zyyh/runtime/blender-avatar');out=r/'runs/motion-v14';out.mkdir(exist_ok=False);sys.path.insert(0,str(r/'addons'));bpy.ops.preferences.addon_enable(module='io_scene_vrm');bpy.ops.wm.open_mainfile(filepath=str(r/'runs/motion-v13/character.blend'));rig=bpy.data.objects['Armature'];report={'corset':{},'hair':[]}
for o in bpy.data.objects:
 if o.type!='MESH':continue
 if o.name=='Corset':ids=list(range(len(o.data.vertices)))
 elif o.name in ['Claude_Gold_J_Bip_C_Chest','Claude_Gold_J_Bip_C_Spine','Claude_Gold_J_Bip_C_UpperChest']:ids=[v.index for v in o.data.vertices if (o.matrix_world@v.co).z<=1.155]
 else:continue
 if not ids:continue
 for g in o.vertex_groups:g.remove(ids)
 g=o.vertex_groups.get('J_Bip_C_Spine') or o.vertex_groups.new(name='J_Bip_C_Spine');g.add(ids,1,'REPLACE');report['corset'][o.name]=len(ids)
for group in rig.data.vrm_addon_extension.vrm0.secondary_animation.bone_groups:
 old=group.hit_radius;group.hit_radius=old+.003;report['hair'].append({'previous_hit_radius_m':old,'new_hit_radius_m':group.hit_radius,'reason':'physical clearance for actual strand thickness, not a relaxed collision threshold'})
rig.data.vrm_addon_extension.vrm0.meta.version='motion-v14';bpy.ops.wm.save_as_mainfile(filepath=str(out/'character.blend'));(out/'changes.json').write_text(json.dumps(report,indent=2))
