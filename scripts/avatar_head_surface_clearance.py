"""Resolve the measured fringe contact against the complete evaluated face surface.

The face has eyelash/eyeline layers in front of skin. A skin-only distance or
uniform offset is insufficient; project only the affected left fringe patch.
"""
import bpy,sys,pathlib,json
from mathutils import Vector
from mathutils.bvhtree import BVHTree
r=pathlib.Path('/data/Users/zyyh/runtime/blender-avatar');out=r/'runs/motion-v52';out.mkdir(exist_ok=False)
sys.path.insert(0,str(r/'addons'));bpy.ops.preferences.addon_enable(module='io_scene_vrm');bpy.ops.wm.open_mainfile(filepath=str(r/'runs/motion-v51/character.blend'))
face=bpy.data.objects['Face'];fringe=bpy.data.objects['Art_Fringe'];rig=bpy.data.objects['Armature'];bpy.context.view_layer.update()
evaluated=face.evaluated_get(bpy.context.evaluated_depsgraph_get());mesh=evaluated.to_mesh();mesh.calc_loop_triangles()
surface=BVHTree.FromPolygons([evaluated.matrix_world@v.co for v in mesh.vertices],[tuple(t.vertices) for t in mesh.loop_triangles],all_triangles=True);evaluated.to_mesh_clear()
head=rig.pose.bones['J_Bip_C_Head'];transform=rig.matrix_world@head.matrix@head.bone.matrix_local.inverted()@rig.matrix_world.inverted()@fringe.matrix_world;inverse=transform.inverted();moved=set()
def distance(p):
    if not (-.10<p.x<-.03 and 1.42<p.z<1.515):return 0
    q,_,_,_=surface.ray_cast(Vector((p.x,-2,p.z)),Vector((0,1,0)))
    return min(0,q.y-.0045-p.y) if q is not None and q.y<-.02 else 0
for iteration in range(3):
    for v in fringe.data.vertices:
        p=transform@v.co;dy=distance(p)
        if dy:p.y+=dy;v.co=inverse@p;moved.add(v.index)
    fringe.data.calc_loop_triangles();shifts={}
    for t in fringe.data.loop_triangles:
        p=sum((transform@fringe.data.vertices[i].co for i in t.vertices),Vector())/3;dy=distance(p)
        if dy:
            for i in t.vertices:shifts[i]=min(shifts.get(i,0),dy)
    for i,dy in shifts.items():p=transform@fringe.data.vertices[i].co;p.y+=dy;fringe.data.vertices[i].co=inverse@p;moved.add(i)
rig.data.vrm_addon_extension.vrm0.meta.version='motion-v52';bpy.ops.wm.save_as_mainfile(filepath=str(out/'character.blend'))
for n in ['humanoid-map.json','head-study.json']:(out/n).write_bytes((r/'runs/motion-v51'/n).read_bytes())
report=json.loads((out/'head-study.json').read_text());report.update(candidate='motion-v52',surface_clearance_vertices=len(moved),surface_clearance_m=.0045);(out/'head-study.json').write_text(json.dumps(report,indent=2));print('Complete face-layer clearance',len(moved),flush=True)
