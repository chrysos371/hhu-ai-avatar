"""Resolve measured fringe/face contact and hem overlap; finish reference jewelry and book palette."""
import bpy,bmesh,sys,pathlib,json,math,numpy as np
from mathutils import Vector,Quaternion
from mathutils.bvhtree import BVHTree
r=pathlib.Path('/data/Users/zyyh/runtime/blender-avatar');out=r/'runs/motion-v44';out.mkdir(exist_ok=False);sys.path.insert(0,str(r/'addons'));bpy.ops.preferences.addon_enable(module='io_scene_vrm');bpy.ops.wm.open_mainfile(filepath=str(r/'runs/motion-v43/character.blend'));rig=bpy.data.objects['Armature'];face=bpy.data.objects['Face'];fringe=bpy.data.objects['Art_Fringe'];report={}
bpy.context.view_layer.update();deps=bpy.context.evaluated_depsgraph_get();evaluated=face.evaluated_get(deps);mesh=evaluated.to_mesh();mesh.calc_loop_triangles();points=[evaluated.matrix_world@v.co for v in mesh.vertices];triangles=[tuple(t.vertices) for t in mesh.loop_triangles];surface=BVHTree.FromPolygons(points,triangles,all_triangles=True);evaluated.to_mesh_clear()
head=rig.pose.bones['J_Bip_C_Head'];transform=rig.matrix_world@head.matrix@head.bone.matrix_local.inverted()@rig.matrix_world.inverted()@fringe.matrix_world;inverse=transform.inverted();moved=set()
for iteration in range(3):
 for v in fringe.data.vertices:
  p=transform@v.co;q,n,i,d=surface.ray_cast(Vector((p.x,-2,p.z)),Vector((0,1,0)))
  if q is not None and p.y>q.y-.006:p.y=q.y-.006;v.co=inverse@p;moved.add(v.index)
 fringe.data.calc_loop_triangles();shifts={}
 for t in fringe.data.loop_triangles:
  p=sum((transform@fringe.data.vertices[i].co for i in t.vertices),Vector())/3;q,n,i,d=surface.ray_cast(Vector((p.x,-2,p.z)),Vector((0,1,0)))
  if q is not None and p.y>q.y-.0045:
   for index in t.vertices:shifts[index]=min(shifts.get(index,0),q.y-.0045-p.y)
 for i,dy in shifts.items():p=transform@fringe.data.vertices[i].co;p.y+=dy;fringe.data.vertices[i].co=inverse@p;moved.add(i)
bm=bmesh.new();bm.from_mesh(fringe.data);bmesh.ops.recalc_face_normals(bm,faces=list(bm.faces));bm.to_mesh(fringe.data);bm.free();report['fringe_clearance_corrected_vertices']=len(moved)
# The old dark hem protruded through the first petticoat's narrow folds. Preserve its weights and add radial allowance.
hem=bpy.data.objects['Dress_ArtPetticoat']
for v in hem.data.vertices:
 radius=math.hypot(v.co.x,v.co.y);factor=1+.018/max(radius,.1);v.co.x*=factor;v.co.y*=factor
report['petticoat_radial_allowance_m']=.018
def material(name,color):
 m=bpy.data.materials.new(name);m.use_nodes=True;mt=m.vrm_addon_extension.mtoon1;mt.enabled=True;mt.pbr_metallic_roughness.base_color_factor=(*color,1);mt.extensions.vrmc_materials_mtoon.shade_color_factor=tuple(x*.65 for x in color);mt.extensions.vrmc_materials_mtoon.outline_width_factor=.00015;return m
gold=material('Art_AntiqueGilt',(.62,.33,.09));leather=material('Art_BookLeather',(.09,.035,.018))
for name in ['Claude_Book_Cover','Claude_Book_Cover.001']:bpy.data.objects[name].data.materials[0]=leather
parts=[]
def bind(o,bone):
 bpy.ops.object.transform_apply(location=True,rotation=True,scale=True);o.parent=rig;o.data.materials.append(gold);o.modifiers.new('Armature','ARMATURE').object=rig;o.vertex_groups.new(name=bone).add(list(range(len(o.data.vertices))),1,'REPLACE')
 for p in o.data.polygons:p.use_smooth=True
 parts.append(o)
corset=bpy.data.objects['Corset'];corset.data.calc_loop_triangles();surface=BVHTree.FromPolygons([corset.matrix_world@v.co for v in corset.data.vertices],[tuple(t.vertices) for t in corset.data.loop_triangles],all_triangles=True)
for k in range(27):
 t=k/26;x=-.105+.21*t;z=1.026-.025*math.sin(math.pi*t)+.013*t;p,n,i,d=surface.ray_cast(Vector((x,-2,z)),Vector((0,1,0)));y=p.y-.0045 if p is not None else -.16;bpy.ops.mesh.primitive_torus_add(major_segments=10,minor_segments=4,major_radius=.0045,minor_radius=.00065,location=(x,y,z));o=bpy.context.object;o.name='Art_WaistChain';o.rotation_mode='QUATERNION';o.rotation_quaternion=Quaternion((1,0,0),math.pi/2)
 if k%2:o.rotation_quaternion=Quaternion(Vector((1,0,.06)).normalized(),math.pi/3)@o.rotation_quaternion
 bind(o,'J_Bip_C_Spine')
for sign in [-1,1]:
 for k in range(3):
  bpy.ops.mesh.primitive_torus_add(major_segments=10,minor_segments=4,major_radius=.0025,minor_radius=.00055,location=(sign*.106,-.006,1.434-k*.005));o=bpy.context.object;o.name='Art_EarringChain';o.rotation_euler.x=math.pi/2;bind(o,'J_Bip_C_Head')
 bpy.ops.mesh.primitive_uv_sphere_add(segments=12,ring_count=8,location=(sign*.106,-.006,1.408));o=bpy.context.object;o.name='Art_EarringDrop';o.scale=(.0028,.0025,.0085);bind(o,'J_Bip_C_Head')
groups={}
for o in parts:groups.setdefault(o.vertex_groups[0].name,[]).append(o)
for bone,objects in groups.items():
 bpy.ops.object.select_all(action='DESELECT')
 for o in objects:o.select_set(True)
 bpy.context.view_layer.objects.active=objects[0];bpy.ops.object.join();objects[0].name='Art_Jewelry_'+bone
report['details']='dark leather book covers, small hanging earrings and waist chain; rigid bind to accepted head/spine'
rig.data.vrm_addon_extension.vrm0.meta.version='motion-v44';bpy.ops.wm.save_as_mainfile(filepath=str(out/'character.blend'));(out/'humanoid-map.json').write_bytes((r/'runs/motion-v43/humanoid-map.json').read_bytes());(out/'art-changes.json').write_text(json.dumps(report,indent=2));print(json.dumps(report),flush=True)
