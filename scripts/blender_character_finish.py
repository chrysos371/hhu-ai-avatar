"""Keep dependencies together after fitting; disable unvalidated long-hair physics."""
import bpy,sys,pathlib,json,bmesh
from mathutils import Vector
r=pathlib.Path('/data/Users/zyyh/runtime/blender-avatar');out=r/'runs/outfit-v4';out.mkdir(exist_ok=False)
sys.path.insert(0,str(r/'addons'));bpy.ops.preferences.addon_enable(module='io_scene_vrm');bpy.ops.wm.open_mainfile(filepath=str(r/'runs/outfit-v3/character.blend'));rig=bpy.data.objects['Armature']
def front_y(x,z,names):
 hits=[];deps=bpy.context.evaluated_depsgraph_get()
 for n in names:
  o=bpy.data.objects[n];ok,p,_,_=o.evaluated_get(deps).ray_cast(o.matrix_world.inverted()@Vector((x,-3,z)),o.matrix_world.inverted().to_3x3()@Vector((0,1,0)))
  if ok:hits.append((o.matrix_world@p).y)
 return min(hits) if hits else None
moves={}
for o in bpy.data.objects:
 if o.name.startswith(('Blouse_Button','Corset_Eyelet')):
  y=front_y(o.location.x,o.location.z,['Blouse','ShoulderYoke'] if o.name.startswith('Blouse') else ['Corset'])
  if y is not None:moves[o.name]=[o.location.y,y-.004];o.location.y=y-.004
centre=bpy.data.objects['CollarFlower_Core'];y=front_y(centre.location.x,centre.location.z,['Blouse','ShoulderYoke','HighCollar']);delta=(y-.009)-centre.location.y
for o in bpy.data.objects:
 if o.name.startswith('CollarFlower'):o.location.y+=delta
# Occluded torso belongs under the fixed outfit; remove hidden shell, retain source.
body=bpy.data.objects['Body'];bm=bmesh.new();bm.from_mesh(body.data)
remove=[]
for f in bm.faces:
 c=body.matrix_world@f.calc_center_median()
 if .91<c.z<1.10 and abs(c.x)<.17:remove.append(f)
bmesh.ops.delete(bm,geom=remove,context='FACES');bm.to_mesh(body.data);bm.free()
rig.data.vrm_addon_extension.vrm0.secondary_animation.bone_groups.clear()
# Join only objects with the same material and exact single-bone binding.
# Face/body/hair and their morph correspondence remain untouched.
groups={}
for o in list(bpy.data.objects):
 if o.type=='MESH' and o.name not in ['Face','Body','Hair001'] and len(o.vertex_groups)==1 and len(o.data.materials)==1:
  groups.setdefault((o.data.materials[0].name,o.vertex_groups[0].name),[]).append(o)
joined={}
for (mat,bone),objects in groups.items():
 if len(objects)<2:continue
 bpy.ops.object.select_all(action='DESELECT')
 for o in objects:o.select_set(True)
 bpy.context.view_layer.objects.active=objects[0];names=[o.name for o in objects];bpy.ops.object.join();objects[0].name=mat+'_'+bone;joined[objects[0].name]=names
rig.data.vrm_addon_extension.vrm0.meta.version='outfit-v4'
bpy.ops.wm.save_as_mainfile(filepath=str(out/'character.blend'));result=bpy.ops.export_scene.vrm(filepath=str(out/'character.vrm'),export_invisibles=False,export_only_selections=False)
(out/'finish.json').write_text(json.dumps({'ornament_front_fit':moves,'brooch_shift_y':delta,'hidden_torso_faces_removed':len(remove),'same_material_and_bone_joined':joined,'hair_physics':'disabled pending validation; bone-following preserved','export':list(result)},indent=2))
