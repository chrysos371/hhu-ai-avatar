"""Bake externally captured target-viewer geometry for unchanged Lida triangle penetration checks."""
import bpy,sys,json,pathlib
root=pathlib.Path(sys.argv[sys.argv.index('--')+1]);bpy.ops.wm.read_factory_settings(use_empty=True)
for pose in ['rest','book','fist','lean','leg']:
 for o in list(bpy.data.objects):bpy.data.objects.remove(o,do_unlink=True)
 data=json.loads((root/(pose+'.json')).read_text());body_points=[];body_faces=[];parts=[]
 for d in data['meshes']:
  points=d['points'];faces=[d['indices'][i:i+3] for i in range(0,len(d['indices']),3)]
  if d['name'].startswith('Body'):
   offset=len(body_points);body_points+=points;body_faces += [[i+offset for i in f] for f in faces];continue
  mesh=bpy.data.meshes.new(d['name']);mesh.from_pydata(points,[],faces);mesh.update();o=bpy.data.objects.new(d['name'],mesh);bpy.context.scene.collection.objects.link(o);parts.append(o.name)
 mesh=bpy.data.meshes.new('Body');mesh.from_pydata(body_points,[],body_faces);mesh.update();o=bpy.data.objects.new('Body',mesh);bpy.context.scene.collection.objects.link(o);bpy.context.scene.unit_settings.scale_length=1;bpy.ops.wm.save_as_mainfile(filepath=str(root/(pose+'.blend')));(root/(pose+'-parts.json')).write_text(json.dumps(parts))
