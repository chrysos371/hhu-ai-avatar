"""Correct the prop's coordinate frame and bind cloth by its anatomical region, not arbitrary nearest surfaces."""
import bpy,sys,pathlib,json,numpy as np
from mathutils import Vector,Matrix
r=pathlib.Path('/data/Users/zyyh/runtime/blender-avatar');out=r/'runs/motion-v5';out.mkdir(exist_ok=False);sys.path.insert(0,str(r/'addons'));bpy.ops.preferences.addon_enable(module='io_scene_vrm');bpy.ops.wm.open_mainfile(filepath=str(r/'runs/repair-v8/character.blend'))
book={o.name:[o.matrix_world@v.co for v in o.data.vertices] for o in bpy.data.objects if o.type=='MESH' and o.name.startswith('Claude_Book')};hand=bpy.data.objects['Armature'].data.bones['J_Bip_L_Hand'].head_local.copy();oldcenter=hand+Vector((.055,-.025,0));newcenter=hand+Vector((.15,-.005,-.01));turn=Matrix.Rotation(np.pi/2,4,'X').to_3x3()
bpy.ops.wm.open_mainfile(filepath=str(r/'runs/motion-v3/character.blend'));rig=bpy.data.objects['Armature'];report={'book':'all components transformed in world space, then converted back to each object local space','cloth':{}}
for name,points in book.items():
 o=bpy.data.objects[name];inverse=o.matrix_world.inverted()
 for vertex,p in zip(o.data.vertices,points):vertex.co=inverse@(newcenter+turn@(p-oldcenter))
 o.data.update()
def smooth(x):x=max(0,min(1,x));return x*x*(3-2*x)
def torso(p):
 bones=['J_Bip_C_Hips','J_Bip_C_Spine','J_Bip_C_Chest','J_Bip_C_UpperChest','J_Bip_C_Neck'];centers=[rig.data.bones[n].head_local.z for n in bones];z=p.z
 if z<=centers[0]:return {bones[0]:1}
 for i in range(len(bones)-1):
  if z<centers[i+1]:t=smooth((z-centers[i])/(centers[i+1]-centers[i]));return {bones[i]:1-t,bones[i+1]:t}
 return {bones[-1]:1}
for o in bpy.data.objects:
 if o.type!='MESH':continue
 sleeve=o.name in ['L_Sleeve','R_Sleeve','L_PuffSleeve','R_PuffSleeve','Claude_Ivory_J_Bip_L_LowerArm','Claude_Ivory_J_Bip_R_LowerArm']
 fitted=o.name in ['Blouse','ShoulderYoke','HighCollar','Corset','Claude_Gold_J_Bip_C_Chest','Claude_Gold_J_Bip_C_Spine','Claude_Gold_J_Bip_C_UpperChest']
 if not(sleeve or fitted):continue
 o.vertex_groups.clear();groups={}
 for vertex in o.data.vertices:
  p=o.matrix_world@vertex.co
  if sleeve:
   side='L' if p.x>0 else 'R';shoulder=abs(rig.data.bones[f'J_Bip_{side}_UpperArm'].head_local.x);elbow=abs(rig.data.bones[f'J_Bip_{side}_LowerArm'].head_local.x);lower=smooth((abs(p.x)-elbow+.045)/.09);root=1-smooth((abs(p.x)-shoulder+.015)/.055);weights={f'J_Bip_{side}_UpperArm':(1-root)*(1-lower),f'J_Bip_{side}_LowerArm':(1-root)*lower,'J_Bip_C_UpperChest':root}
  else:weights=torso(p)
  for name,weight in weights.items():
   if weight<1e-7:continue
   if name not in groups:groups[name]=o.vertex_groups.new(name=name)
   groups[name].add([vertex.index],weight,'REPLACE')
 report['cloth'][o.name]={'vertices':len(o.data.vertices),'method':'continuous anatomical shoulder/elbow bands' if sleeve else 'shared torso chain profile for garment and trim'}
rig.data.vrm_addon_extension.vrm0.meta.version='motion-v5';bpy.ops.wm.save_as_mainfile(filepath=str(out/'character.blend'));(out/'changes.json').write_text(json.dumps(report,indent=2))
