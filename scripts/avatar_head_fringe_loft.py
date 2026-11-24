"""Preserve fringe cross-sections while fitting its end around the face layers.

The v52 per-vertex projection removed crossings but introduced a small folded tip
visible in the oblique render. Refit whole loft rings from the unprojected v50.
"""
import bpy,sys,pathlib,json,math
from mathutils import Vector
from mathutils.bvhtree import BVHTree
r=pathlib.Path('/data/Users/zyyh/runtime/blender-avatar');out=r/'runs/motion-v54';out.mkdir(exist_ok=False)
sys.path.insert(0,str(r/'addons'));bpy.ops.preferences.addon_enable(module='io_scene_vrm');bpy.ops.wm.open_mainfile(filepath=str(r/'runs/motion-v50/character.blend'))
original=[v.co.copy() for v in bpy.data.objects['Art_Fringe'].data.vertices]
bpy.ops.wm.open_mainfile(filepath=str(r/'runs/motion-v53/character.blend'));face=bpy.data.objects['Face'];obj=bpy.data.objects['Art_Fringe'];rig=bpy.data.objects['Armature'];assert len(original)==len(obj.data.vertices)
for v,p in zip(obj.data.vertices,original):v.co=p
bpy.context.view_layer.update();ev=face.evaluated_get(bpy.context.evaluated_depsgraph_get());mesh=ev.to_mesh();mesh.calc_loop_triangles();surface=BVHTree.FromPolygons([ev.matrix_world@v.co for v in mesh.vertices],[tuple(t.vertices) for t in mesh.loop_triangles],all_triangles=True);ev.to_mesh_clear()
head=rig.pose.bones['J_Bip_C_Head'];transform=rig.matrix_world@head.matrix@head.bone.matrix_local.inverted()@rig.matrix_world.inverted()@obj.matrix_world;inverse=transform.inverted();rows=[]
for index,g in enumerate(json.loads(obj['art_guides'])):
    start=index*(36*12+1);rings=[list(range(start+k*12,start+(k+1)*12)) for k in range(36)]+[[start+432]];required=[]
    for ids in rings:
        shift=0
        for i in ids:
            p=transform@original[i]
            if not (-.11<p.x<-.025 and 1.41<p.z<1.52):continue
            q,_,_,_=surface.ray_cast(Vector((p.x,-2,p.z)),Vector((0,1,0)))
            if q is not None and q.y<-.02:shift=max(shift,p.y-q.y+.006)
        required.append(max(0,shift))
    shifts=[max(required[j]*math.exp(-((k-j)/5)**2) for j in range(37)) for k in range(37)]
    for ids,shift in zip(rings,shifts):
        for i in ids:p=transform@original[i];p.y-=shift;obj.data.vertices[i].co=inverse@p
    rows.append({'guide':g['label'],'max_whole_ring_shift_m':max(shifts)})
rig.data.vrm_addon_extension.vrm0.meta.version='motion-v54';bpy.ops.wm.save_as_mainfile(filepath=str(out/'character.blend'))
for n in ['humanoid-map.json','head-study.json']:(out/n).write_bytes((r/'runs/motion-v53'/n).read_bytes())
d=json.loads((out/'head-study.json').read_text());d.update(candidate='motion-v54',fringe_refit='v50 entire cross-section rings, smooth forward displacement; v53 animated clearance retained',ring_shifts=rows);(out/'head-study.json').write_text(json.dumps(d,indent=2));print(json.dumps(rows),flush=True)
