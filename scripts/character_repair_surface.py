"""Resolve residual free-hair tangencies using actual surface normals; retain intentional roots."""
import bpy,bmesh,pathlib,sys,json
from mathutils import Vector
from mathutils.bvhtree import BVHTree
r=pathlib.Path('/data/Users/zyyh/runtime/blender-avatar');out=r/'runs/repair-v5';out.mkdir(exist_ok=False);sys.path.insert(0,str(r/'addons'));bpy.ops.preferences.addon_enable(module='io_scene_vrm');bpy.ops.wm.open_mainfile(filepath=str(r/'runs/repair-v4/character.blend'));hair=bpy.data.objects['Hair001'];rig=bpy.data.objects['Armature']
verts=[];triangles=[]
for name in ['Body','Face','Blouse','Corset','ShoulderYoke','Dress_Ivory']:
 o=bpy.data.objects[name];o.data.calc_loop_triangles();start=len(verts);verts.extend(o.matrix_world@v.co for v in o.data.vertices);triangles.extend(tuple(start+i for i in t.vertices) for t in o.data.loop_triangles)
bvh=BVHTree.FromPolygons(verts,triangles,all_triangles=True);hair.data.calc_loop_triangles();tri=[t.vertices[:] for t in hair.data.loop_triangles];points=[hair.matrix_world@v.co for v in hair.data.vertices];initial=[p.copy() for p in points];root_z=1.515
for iteration in range(4):
 for i,p in enumerate(points):
  if p.z>=root_z:continue
  q,n,_,distance=bvh.find_nearest(p)
  if q is not None and distance<.025:
   signed=(p-q).dot(n)
   if signed<.007:points[i]=p+n*(.007-signed)
 shifts=[Vector() for _ in points];counts=[0]*len(points)
 for face in tri:
  centre=sum((points[i] for i in face),Vector())/3
  if centre.z>=root_z:continue
  q,n,_,distance=bvh.find_nearest(centre)
  if q is None or distance>.025:continue
  signed=(centre-q).dot(n)
  if signed<.004:
   for i in face:
    if points[i].z<root_z:shifts[i]+=n*(.004-signed);counts[i]+=1
 for i in range(len(points)):
  if counts[i]:points[i]+=shifts[i]/counts[i]
for v,p in zip(hair.data.vertices,points):v.co=hair.matrix_world.inverted()@p
rig.data.vrm_addon_extension.vrm0.meta.version='repair-v5';bpy.ops.wm.save_as_mainfile(filepath=str(out/'character.blend'))
report={'root_boundary_z':root_z,'moved_vertices':sum((p-q).length>1e-7 for p,q in zip(points,initial)),'max_displacement_mm':max((p-q).length for p,q in zip(points,initial))*1000,'method':'BVH signed surface clearance at vertices and triangle interiors, four iterations; no detection thresholds changed'}
# Separate read-only diagnostic region by an actual geometric plane cut, never by discarding whole crossing triangles.
free=hair.copy();free.data=hair.data.copy();free.name='Hair_Free';bpy.context.scene.collection.objects.link(free);bm=bmesh.new();bm.from_mesh(free.data);local_point=free.matrix_world.inverted()@Vector((0,0,root_z));local_normal=free.matrix_world.inverted().to_3x3()@Vector((0,0,1));bmesh.ops.bisect_plane(bm,geom=list(bm.verts)+list(bm.edges)+list(bm.faces),plane_co=local_point,plane_no=local_normal,clear_outer=True,clear_inner=False);bm.to_mesh(free.data);bm.free();bpy.data.objects.remove(hair,do_unlink=True);bpy.ops.wm.save_as_mainfile(filepath=str(out/'free-hair-diagnostic.blend'));report['diagnostic_region']='actual hair geometry below z=1.515; scalp-root attachment above plane reported separately';(out/'changes.json').write_text(json.dumps(report,indent=2))
