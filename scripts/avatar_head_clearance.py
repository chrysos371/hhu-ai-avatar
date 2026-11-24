"""Repair the two measured left-fringe contacts in the saved head study.

Keep v50 and its failed contact report; do not change any collision thresholds.
"""
import bpy, sys, pathlib, math, json
r=pathlib.Path('/data/Users/zyyh/runtime/blender-avatar')
out=r/'runs/motion-v51';out.mkdir(exist_ok=False)
sys.path.insert(0,str(r/'addons'));bpy.ops.preferences.addon_enable(module='io_scene_vrm')
bpy.ops.wm.open_mainfile(filepath=str(r/'runs/motion-v50/character.blend'))
fringe=bpy.data.objects['Art_Fringe'];count=0
for v in fringe.data.vertices:
    p=v.co;weight=math.exp(-((p.x+.066)/.025)**4-((p.z-1.459)/.041)**4)
    p.y-=.006*weight
    if weight>.01:count+=1
# The new crown also met the stock hidden rear scalp by <1mm; add clearance.
for v in bpy.data.objects['Hair001'].data.vertices:
    p=v.co;weight=max(0,min(1,(p.y-.075)/.03))*math.exp(-((p.z-1.472)/.035)**4)
    p.y+=.0025*weight
bpy.data.objects['Armature'].data.vrm_addon_extension.vrm0.meta.version='motion-v51'
bpy.ops.wm.save_as_mainfile(filepath=str(out/'character.blend'))
(out/'humanoid-map.json').write_bytes((r/'runs/motion-v50/humanoid-map.json').read_bytes())
report=json.loads((r/'runs/motion-v50/head-study.json').read_text())
report.update(candidate='motion-v51',repair_input='motion-v50',measured_contacts='left fringe / Face: 7.4mm and 2.1mm curves',fringe_corrected_vertices=count)
(out/'head-study.json').write_text(json.dumps(report,indent=2))
print('Saved measured head clearance repair',count,flush=True)
