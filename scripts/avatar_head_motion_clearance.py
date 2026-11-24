"""Reroute two hair regions measured against actual animated upper-arm colliders.

v52 collision-diagnosis.json identifies the right front lock and the rear inner
layer at shoulder height. Preserve collisions, spring bones and their limits.
"""
import bpy,sys,pathlib,json,math
r=pathlib.Path('/data/Users/zyyh/runtime/blender-avatar');out=r/'runs/motion-v53';out.mkdir(exist_ok=False)
sys.path.insert(0,str(r/'addons'));bpy.ops.preferences.addon_enable(module='io_scene_vrm');bpy.ops.wm.open_mainfile(filepath=str(r/'runs/motion-v52/character.blend'))
for v in bpy.data.objects['Hair001_DesignedLocks'].data.vertices:
    p=v.co
    if p.x>.07 and p.y<-.045:p.y-=.030*math.exp(-((p.z-1.19)/.115)**4)
for v in bpy.data.objects['Hair001_ArtUnderlayer'].data.vertices:
    p=v.co;p.y+=.028*math.exp(-((p.z-1.21)/.135)**4)*min(1,abs(p.x)/.10)
bpy.data.objects['Armature'].data.vrm_addon_extension.vrm0.meta.version='motion-v53';bpy.ops.wm.save_as_mainfile(filepath=str(out/'character.blend'))
for n in ['humanoid-map.json','head-study.json']:(out/n).write_bytes((r/'runs/motion-v52'/n).read_bytes())
d=json.loads((out/'head-study.json').read_text());d.update(candidate='motion-v53',dynamic_clearance={'input':'motion-v52/collision-diagnosis.json','right_front_lock':'30mm forward around z1.19','inner_layer':'28mm rearward around z1.21','unchanged':'colliders, thresholds, spring bones and weights'});(out/'head-study.json').write_text(json.dumps(d,indent=2));print('Saved measured animated clearance repair',flush=True)
