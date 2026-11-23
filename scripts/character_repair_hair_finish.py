"""Replace stretched, split cards with a clean scalp and continuous swept volumetric locks."""
import bpy,pathlib,sys,json,math,numpy as np
from mathutils import Vector
r=pathlib.Path('/data/Users/zyyh/runtime/blender-avatar');out=r/'runs/repair-v8';out.mkdir(exist_ok=False);sys.path.insert(0,str(r/'addons'));bpy.ops.preferences.addon_enable(module='io_scene_vrm');bpy.ops.wm.open_mainfile(filepath=str(r/'runs/repair-v4/character.blend'));old=bpy.data.objects['Hair001'];rig=bpy.data.objects['Armature'];mat=old.data.materials[0].copy();mat.name='Claude_RebuiltHair'
# Packed strand colour is authored on this mesh; no retouched review images.
w,h=256,512;u=(np.arange(w)+.5)/w;v=(np.arange(h)+.5)/h;gain=.78+.14*np.cos((u-.25)*math.tau)+.025*np.cos(u*24*math.tau);gain=np.maximum(.58,gain)[None,:]*(.91+.09*v[:,None]);gain+=.07*np.exp(-((v[:,None]-.68)/.10)**2);pixels=np.ones((h,w,4),np.float32);pixels[:,:,:3]=np.array([.88,.48,.25])[None,None,:]*gain[:,:,None]
image=bpy.data.images.new('Claude_HairFlow',width=w,height=h,alpha=False);image.pixels.foreach_set(pixels.ravel());image.pack();mt=mat.vrm_addon_extension.mtoon1;mt.pbr_metallic_roughness.base_color_texture.index.source=image;mt.pbr_metallic_roughness.base_color_factor=(1,1,1,1);mt.extensions.vrmc_materials_mtoon.shade_multiply_texture.index.source=image;mt.normal_texture.index.source=None;mt.extensions.vrmc_materials_mtoon.matcap_texture.index.source=None;mt.double_sided=False;mt.alpha_mode='OPAQUE'
verts=[];faces=[];uv=[];weights=[]
def vertex(p,tex,ci=-1):verts.append(tuple(p));uv.append(tex);weights.append(ci);return len(verts)-1
# The cap has a real shared pole, avoiding collapsed polar triangles.
pole=vertex((0,.01,1.625),(.5,1));n=64;rows=14
for k in range(1,rows+1):
 for j in range(n):
  phi=j*math.tau/n;end=1.05+.75*(1-math.cos(phi))/2;theta=end*k/rows
  vertex((.132*math.sin(theta)*math.sin(phi),.01-.140*math.sin(theta)*math.cos(phi),1.495+.130*math.cos(theta)),(j/n,1-k/rows*.4))
for j in range(n):faces.append((pole,1+j,1+(j+1)%n))
for k in range(rows-1):
 for j in range(n):a=1+k*n+j;b=1+k*n+(j+1)%n;faces.append((a,a+n,b+n,b))
def bezier(points,t):return (1-t)**3*points[0]+3*(1-t)**2*t*points[1]+3*(1-t)*t*t*points[2]+t**3*points[3]
def lock(control,width,depth,normal,ci,segments=18):
 control=[Vector(p) for p in control];normal=Vector(normal).normalized();start=len(verts);cross=8
 for k in range(segments+1):
  t=k/segments;p=bezier(control,t);a=bezier(control,max(0,t-.002));b=bezier(control,min(1,t+.002));tangent=(b-a).normalized();side=tangent.cross(normal).normalized();out=side.cross(tangent).normalized();taper=max(.025,math.sin(math.pi*(.16+.84*t))**.6)*(1-.94*t**7)
  for j in range(cross):
   phi=j*math.tau/cross;q=p+side*(width*.5*taper*math.cos(phi))+out*(depth*taper*math.sin(phi));vertex(q,(j/cross,1-t),ci)
 for k in range(segments):
  for j in range(cross):a=start+k*cross+j;b=start+k*cross+(j+1)%cross;faces.append((a,b,b+cross,a+cross))
 faces.append(tuple(start+j for j in range(cross-1,-1,-1)));faces.append(tuple(start+segments*cross+j for j in range(cross)))
# Layered back locks; shoulder clearance is designed into their guide curves.
for j,phi in enumerate(np.linspace(1.18,math.tau-1.18,16)):
 x=math.sin(phi);back=max(0,-math.cos(phi));root=(.126*.88*x,.01-.140*.88*math.cos(phi),1.556)
 tipz=.70+.055*math.sin(j*1.7);tipx=.22*x+.018*math.sin(j*.8);tipy=.16+.075*back
 ci=(3 if x>0 else 2) if abs(x)>.70 else (5 if x>0 else 4)
 lock([root,(.17*x,.11+.08*back,1.39),(.205*x+.018*math.sin(j),.17+.07*back,.93),(tipx,tipy,tipz)],.044,.006,(x*.5,.8,0),ci,22)
# Four face-framing ribbons stay in front of the shoulder/chest rather than crossing them.
for sign in [-1,1]:
 for k in range(2):
  lock([(sign*(.080+.009*k),-.045,1.592),(sign*(.14+.012*k),-.13,1.40),(sign*(.18+.012*k),-.19,1.13),(sign*(.20+.015*k),-.18,.88+.055*k)],.028,.0045,(0,-1,0),0 if sign<0 else 1,22)
# Side-swept bangs have individual clean tips and a common covered parting.
for j,x in enumerate(np.linspace(-.115,.115,7)):
 endz=1.520+.018*max(0,-x/.115)-.030*max(0,x/.115)
 lock([(-.025,-.018,1.618),(x*.4-.012,-.115,1.618),(x*.85,-.139,1.55),(x,-.120,endz)],.052,.004,(0,-1,0),-1,18)
mesh=bpy.data.meshes.new('Claude_ContinuousHair');mesh.from_pydata(verts,[],faces);mesh.update();import bmesh
bm=bmesh.new();bm.from_mesh(mesh);bm.faces.ensure_lookup_table();bmesh.ops.reverse_faces(bm,faces=[f for f in bm.faces if f.index>=64*14]);bm.to_mesh(mesh);bm.free()
o=bpy.data.objects.new('Hair001',mesh);bpy.context.scene.collection.objects.link(o);mesh.materials.append(mat);layer=mesh.uv_layers.new(name='UVMap')
for p in mesh.polygons:
 p.use_smooth=True
 for li in p.loop_indices:layer.data[li].uv=uv[mesh.loops[li].vertex_index]
o.parent=rig;mod=o.modifiers.new('Hair skeleton','ARMATURE');mod.object=rig;o.vertex_groups.new(name='J_Bip_C_Head')
for ci in range(6):
 for j in range(3):o.vertex_groups.new(name=f'HHU_Hair_{ci}_{j}')
for i,ci in enumerate(weights):
 z=verts[i][2]
 if ci<0 or z>=1.46:amounts={'J_Bip_C_Head':1}
 elif z>=1.24:t=(1.46-z)/.22;amounts={'J_Bip_C_Head':1-t,f'HHU_Hair_{ci}_0':t}
 elif z>=1.01:t=(1.24-z)/.23;amounts={f'HHU_Hair_{ci}_0':1-t,f'HHU_Hair_{ci}_1':t}
 else:t=min(1,(1.01-z)/.25);amounts={f'HHU_Hair_{ci}_1':1-t,f'HHU_Hair_{ci}_2':t}
 for name,weight in amounts.items():
  if weight>0:o.vertex_groups[name].add([i],weight,'REPLACE')
bpy.data.objects.remove(old,do_unlink=True);o.name='Hair001'
# Re-align the six rest chains with the new guide locations. No humanoid bone changes.
bpy.ops.object.select_all(action='DESELECT');rig.select_set(True);bpy.context.view_layer.objects.active=rig;bpy.ops.object.mode_set(mode='EDIT')
for ci in range(6):
 sign=-1 if ci%2==0 else 1
 points=[(sign*.13,-.08,1.47),(sign*.16,-.15,1.24),(sign*.18,-.18,1.01),(sign*.20,-.18,.76)] if ci<2 else [(sign*.15,.12,1.47),(sign*.18,.16,1.24),(sign*.20,.18,1.01),(sign*.22,.18,.76)] if ci<4 else [(sign*.065,.17,1.47),(sign*.08,.20,1.24),(sign*.09,.23,1.01),(sign*.10,.235,.76)]
 for j in range(3):b=rig.data.edit_bones[f'HHU_Hair_{ci}_{j}'];b.head=points[j];b.tail=points[j+1]
bpy.ops.object.mode_set(mode='OBJECT')
rig.data.vrm_addon_extension.vrm0.meta.version='repair-v8';bpy.data.orphans_purge(do_local_ids=True,do_linked_ids=False,do_recursive=True);bpy.ops.wm.save_as_mainfile(filepath=str(out/'character.blend'));(out/'changes.json').write_text(json.dumps({'hair':'new volumetric scalp, 16 back locks, 4 face framing locks, 7 overlapping swept bangs; buried framing roots','vertices':len(verts),'faces':len(faces),'old_shredded_projection_v5':'rejected, preserved','physics':'six chains aligned with the new guides','paid_services':False},indent=2))
