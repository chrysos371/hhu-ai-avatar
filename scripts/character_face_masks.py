import bpy,pathlib,json
r=pathlib.Path('/data/Users/zyyh/runtime/blender-avatar');bpy.ops.wm.open_mainfile(filepath=str(r/'runs/outfit-v4/character.blend'));o=bpy.data.objects['Face'];masks={m.name:set() for m in o.data.materials}
for p in o.data.polygons:masks[o.data.materials[p.material_index].name].update(p.vertices)
p=r/'runs/repair-diagnosis/face-materials.json';assert not p.exists();p.write_text(json.dumps({k:sorted(v) for k,v in masks.items()}));print({k:len(v) for k,v in masks.items()})
