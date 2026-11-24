"""Correct visual issues found in first native renders: lock normals/roots and ornament fit."""
import bpy,bmesh,sys,pathlib,json,math,numpy as np
from mathutils import Vector
r=pathlib.Path('/data/Users/zyyh/runtime/blender-avatar');out=r/'runs/motion-v39';out.mkdir(exist_ok=False);sys.path.insert(0,str(r/'addons'));bpy.ops.preferences.addon_enable(module='io_scene_vrm');bpy.ops.wm.open_mainfile(filepath=str(r/'runs/motion-v38/character.blend'));report={}
fringe=bpy.data.objects['Art_Fringe'];volumes=[];bm=bmesh.new();bm.from_mesh(fringe.data);bmesh.ops.recalc_face_normals(bm,faces=list(bm.faces));bm.to_mesh(fringe.data);bm.free()
# Hide the cut ends inside the scalp, while preserving the flowing tips.
for v in fringe.data.vertices:
 t=max(0,min(1,(v.co.z-1.555)/.07));t=t*t*(3-2*t);v.co.z-=.014*t;v.co.y+=.006*t
fringe.data.update();report['fringe']='outward normals; roots sunk into scalp, not left as exposed tube caps'
# Match head accessories to the actual scalp at the right temple, retaining explicit folded shapes.
for o in bpy.data.objects:
 if o.name.startswith('Art_Detail_J_Bip_C_Head'):
  for v in o.data.vertices:v.co.x-=.015;v.co.y+=.026
# Jabot folds sit under, rather than over, the black neck tie. Round their lower edges.
for o in bpy.data.objects:
 if o.name.startswith('Art_Detail_J_Bip_C_UpperChest_Art_WarmSilk'):
  for v in o.data.vertices:
   if v.co.z<1.28:
    v.co.z-=.012;v.co.y+=.006
    if abs(v.co.x)<.04:v.co.y-=.003*math.cos(v.co.x/.04*math.pi*.5)
 if o.name.startswith('Art_Detail_J_Bip_C_UpperChest_Claude_Ink'):
  for v in o.data.vertices:v.co.y-=.014
# Deeper bronze floral palette; the first version washed out in the native render.
for name,color in [('Art_FlowerAmber',(.40,.115,.025)),('Art_FlowerLight',(.70,.31,.075)),('Art_FlowerCore',(.12,.035,.008))]:
 mt=bpy.data.materials[name].vrm_addon_extension.mtoon1;mt.pbr_metallic_roughness.base_color_factor=(*color,1);mt.extensions.vrmc_materials_mtoon.shade_color_factor=tuple(x*.65 for x in color)
face=bpy.data.objects['Face'];inverse=face.matrix_world.inverted();inv=json.loads((r/'runs/art-diagnosis/inventory.json').read_text());brows=inv['face_materials']['N00_000_00_FaceBrow_00_FACE']['ids'];iris=inv['face_materials']['N00_000_00_EyeIris_00_EYE']['ids']+inv['face_materials']['N00_000_00_EyeHighlight_00_EYE']['ids']
for key in face.data.shape_keys.key_blocks:
 for i in brows:
  p=face.matrix_world@key.data[i].co;p.y-=.004;key.data[i].co=inverse@p
 for i in iris:
  p=face.matrix_world@key.data[i].co;cx=.043 if p.x>0 else -.043;p.x=cx+(p.x-cx)*.92;p.z=1.445+(p.z-1.445)*.94+.0008;key.data[i].co=inverse@p
report['eyes']='slightly smaller amber iris under upper lid; brow surface moved forward to avoid sinking'
# Clean up any inward normals on new closed solid details; retain smooth curved sections.
for o in bpy.data.objects:
 if o.type=='MESH' and o.name.startswith('Art_'):
  bm=bmesh.new();bm.from_mesh(o.data);bmesh.ops.recalc_face_normals(bm,faces=list(bm.faces));bm.to_mesh(o.data);bm.free();o.data.update()
rig=bpy.data.objects['Armature'];rig.data.vrm_addon_extension.vrm0.meta.version='motion-v39';bpy.ops.wm.save_as_mainfile(filepath=str(out/'character.blend'));(out/'humanoid-map.json').write_bytes((r/'runs/motion-v38/humanoid-map.json').read_bytes());(out/'art-changes.json').write_text(json.dumps(report,indent=2));print(json.dumps(report),flush=True)
