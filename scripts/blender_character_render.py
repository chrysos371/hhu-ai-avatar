"""Render saved authoring versions; review images are never generated or retouched."""
import bpy,sys,pathlib,math,json,hashlib
from mathutils import Vector,Quaternion
args=sys.argv[sys.argv.index('--')+1:];src=pathlib.Path(args[0]);out=pathlib.Path(args[1]);out.mkdir(exist_ok=False)
bpy.ops.wm.open_mainfile(filepath=str(src));root=pathlib.Path('/data/Users/zyyh/runtime/blender-avatar');sys.path.insert(0,str(root/'addons'));bpy.ops.preferences.addon_enable(module='io_scene_vrm')
for o in list(bpy.data.objects):
 if o.name=='Cube' or o.type in {'LIGHT','CAMERA'}:bpy.data.objects.remove(o,do_unlink=True)
rig=next(o for o in bpy.data.objects if o.type=='ARMATURE')
for pb in rig.pose.bones:
 if 'UpperArm' in pb.name and 'Twist' not in pb.name:
  d=pb.bone.tail_local-pb.bone.head_local;target=Vector((d.x*.35,d.y,-abs(d.x)*.94));q=d.rotation_difference(target);rest=pb.bone.matrix_local.to_quaternion();pb.rotation_mode='QUATERNION';pb.rotation_quaternion=rest.inverted()@q@rest
scene=bpy.context.scene;scene.render.engine='CYCLES';scene.cycles.device='CPU';scene.cycles.samples=8;scene.cycles.use_denoising=True
scene.render.resolution_x=640;scene.render.resolution_y=800;scene.render.resolution_percentage=100;scene.render.image_settings.file_format='PNG';scene.render.film_transparent=False
scene.world.color=(.3,.3,.3);scene.view_settings.view_transform='Standard'
# World nodes provide a reproducible neutral studio, not a black void.
scene.world.use_nodes=True;scene.world.node_tree.nodes['Background'].inputs['Color'].default_value=(.15,.18,.24,1);scene.world.node_tree.nodes['Background'].inputs['Strength'].default_value=.8
for loc,power,size in [((2,3,4),350,4),((-2,1,2),200,3),((0,-3,3),250,3)]:
 data=bpy.data.lights.new('Studio','AREA');data.energy=power;data.shape='DISK';data.size=size;o=bpy.data.objects.new('Studio',data);scene.collection.objects.link(o);o.location=loc;o.rotation_euler=(Vector((0,0,1))-o.location).to_track_quat('-Z','Y').to_euler()
c=bpy.data.cameras.new('Review');cam=bpy.data.objects.new('Review',c);scene.collection.objects.link(cam);scene.camera=cam;c.type='ORTHO'
face=next(o for o in bpy.data.objects if o.type=='MESH' and o.data.shape_keys)
keys=face.data.shape_keys.key_blocks
print('KEYS',list(keys.keys()),flush=True)
head=rig.pose.bones['J_Bip_C_Head'];head.rotation_mode='QUATERNION'
views=[('front',0,False),('side',math.pi/2,False),('back',math.pi,False),('face',0,True),('blink25',0,True),('blink50',0,True),('blink75',0,True),('blink',0,True),('mouth',0,True),('turn',0,True)]
if '--art-views' in args:views[3:3]=[('oblique',math.pi/4,False),('face-oblique',math.pi/4,True)]
for name,angle,close in views:
 for k in keys:k.value=0
 head.rotation_quaternion=Quaternion()
 if name=='turn':head.rotation_quaternion=Quaternion(head.bone.matrix_local.to_quaternion().inverted()@Vector((0,0,1)),.5)
 if name.startswith('blink'):
  k=next((k for k in keys if k.name=='Fcl_EYE_Close'),None)
  if k:k.value={'blink25':.25,'blink50':.5,'blink75':.75}.get(name,1)
 if name=='mouth':
  k=next((k for k in keys if k.name=='Fcl_MTH_A'),None)
  if k:k.value=.8
 target=Vector((0,.025,1.46 if close else .82));dist=3;c.ortho_scale=.48 if close else 1.85
 cam.location=target+Vector((math.sin(angle)*dist,-math.cos(angle)*dist,.015));cam.rotation_euler=(target-cam.location).to_track_quat('-Z','Y').to_euler();scene.render.filepath=str(out/(name+'.png'));bpy.ops.render.render(write_still=True)
(out/'manifest.json').write_text(json.dumps({'source':str(src),'sha256':hashlib.sha256(src.read_bytes()).hexdigest(),'script_sha256':hashlib.sha256(pathlib.Path(__file__).read_bytes()).hexdigest(),'blender':bpy.app.version_string,'engine':'Cycles CPU, 8 samples','art_views':'--art-views' in args,'views':[v[0] for v in views]},indent=2))
