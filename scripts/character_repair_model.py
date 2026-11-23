"""Repair a saved character with local facial, hair, garment and rig changes."""
import bpy,bmesh,numpy as np,pathlib,sys,json,math,uuid
from mathutils import Vector,Matrix
r=pathlib.Path('/data/Users/zyyh/runtime/blender-avatar');out=r/'runs/repair-v1';out.mkdir(exist_ok=False)
sys.path.insert(0,str(r/'addons'));bpy.ops.preferences.addon_enable(module='io_scene_vrm');bpy.ops.wm.open_mainfile(filepath=str(r/'runs/outfit-v4/character.blend'))
rig=bpy.data.objects['Armature'];face=bpy.data.objects['Face'];body=bpy.data.objects['Body'];hair=bpy.data.objects['Hair001'];report={}
materials=json.loads((r/'runs/repair-diagnosis/face-materials.json').read_text());rest=np.array([v.co[:] for v in face.data.shape_keys.key_blocks[0].data]);closed=np.load(r/'runs/repair-diagnosis/blink-fixed-v2.npy');keys=face.data.shape_keys.key_blocks
for name in ['Fcl_EYE_Close','Fcl_EYE_Close_L','Fcl_EYE_Close_R','eyeBlinkLeft','eyeBlinkRight']:
 k=keys.get(name)
 if not k:continue
 if name=='Fcl_EYE_Close':target=closed
 else:
  old=np.array([v.co[:] for v in k.data])-rest;sign=np.sign(np.sum(rest[:,0]*np.linalg.norm(old,axis=1)));mask=rest[:,0]*sign>0;target=rest+(closed-rest)*mask[:,None]
 for v,p in zip(k.data,target):v.co=p
# A smooth, monotone eye/cheek/jaw map is shared by ALL keys, retaining correspondence.
for k in keys:
 for v in k.data:
  x,y,z=v.co;eye=math.exp(-((abs(x)-.043)/.040)**4-((z-1.448)/.034)**4);z-=.17*eye*(z-1.448)
  jaw=math.exp(-((z-1.377)/.035)**4);x*=1-.045*jaw
  nose=math.exp(-(x/.018)**4-((z-1.414)/.016)**4);y+=.0018*nose
  v.co=(x,y,z)
# Slimmer irises and lower/straighter brows make the neutral expression less childlike.
for mat,ids in materials.items():
 if 'EyeIris' in mat or 'EyeHighlight' in mat:
  for k in keys:
   for i in ids:
    v=k.data[i];cx=.043 if v.co.x>0 else -.043;v.co.x=cx+(v.co.x-cx)*.90
 if 'FaceBrow' in mat:
  for k in keys:
   for i in ids:k.data[i].co.z-=.0015
# Repair seam connectivity on the body rather than changing the hand detector thresholds.
old_count=len(body.data.vertices);bm=bmesh.new();bm.from_mesh(body.data);bmesh.ops.remove_doubles(bm,verts=list(bm.verts),dist=.000001);bm.to_mesh(body.data);bm.free();report['body_seam_weld']=[old_count,len(body.data.vertices)]
# Bvh front/rear surface queries avoid treating the open, clothed body as a closed solid.
bpy.context.view_layer.update();deps=bpy.context.evaluated_depsgraph_get()
def surface_y(obj,x,z,front):
 origin=Vector((x,-2 if front else 2,z));direction=Vector((0,1 if front else -1,0));inv=obj.matrix_world.inverted();ok,p,_,_=obj.evaluated_get(deps).ray_cast(inv@origin,inv.to_3x3()@direction)
 return (obj.matrix_world@p).y if ok else None
moved=0
for v in hair.data.vertices:
 w=hair.matrix_world@v.co;x,y,z=w;t=max(0,min(1,(1.48-z)/.78))
 if z<1.47:
  x+=math.copysign(.025*math.sin(t*math.pi*.8)+.010*t*math.sin(2*math.pi*t),x);y+=.026*t if y>0 else -.007*t
 if y<0 and z>1.40:
  fy=surface_y(face,x,z,True)
  if fy is not None and y>fy-.004:y=fy-.004;moved+=1
 if y>=0 and z<1.46:
  by=surface_y(body,x,z,False)
  if by is not None and y<by+.012:y=by+.012;moved+=1
 # Route face-framing long locks around the shoulders instead of through them.
 if z<1.35 and y<.07:
  shoulder=math.exp(-((z-1.26)/.11)**4);x=math.copysign(max(abs(x),.175*shoulder),x)
 v.co=hair.matrix_world.inverted()@Vector((x,y,z))
report['hair_surface_clearance_vertices']=moved
# Add dedicated, short spring chains; retain a fixed head-following root region.
centres=[(-.14,-.04),(.14,-.04),(-.14,.095),(.14,.095),(-.06,.16),(.06,.16)];chains=[]
bpy.ops.object.select_all(action='DESELECT');rig.select_set(True);bpy.context.view_layer.objects.active=rig;bpy.ops.object.mode_set(mode='EDIT')
for ci,(x,y) in enumerate(centres):
 chain=[];parent=rig.data.edit_bones['J_Bip_C_Head']
 for j,(top,bottom) in enumerate([(1.47,1.24),(1.24,1.01),(1.01,.76)]):
  b=rig.data.edit_bones.new(f'HHU_Hair_{ci}_{j}');b.head=(x,y,top);b.tail=(x*1.08,y+.008,bottom);b.parent=parent;parent=b;chain.append(b.name)
 chains.append(chain)
bpy.ops.object.mode_set(mode='OBJECT')
hair.vertex_groups.clear();hair.vertex_groups.new(name='J_Bip_C_Head')
for chain in chains:
 for name in chain:hair.vertex_groups.new(name=name)
for v in hair.data.vertices:
 p=hair.matrix_world@v.co;z=p.z;ci=min(range(len(centres)),key=lambda i:(p.x-centres[i][0])**2+(p.y-centres[i][1])**2)
 if z>=1.46:weights={'J_Bip_C_Head':1}
 elif z>=1.24:
  t=(1.46-z)/.22;weights={'J_Bip_C_Head':1-t,chains[ci][0]:t}
 elif z>=1.01:
  t=(1.24-z)/.23;weights={chains[ci][0]:1-t,chains[ci][1]:t}
 else:
  t=min(1,(1.01-z)/.25);weights={chains[ci][1]:1-t,chains[ci][2]:t}
 for name,w in weights.items():
  if w>0:hair.vertex_groups[name].add([v.index],w,'REPLACE')
secondary=rig.data.vrm_addon_extension.vrm0.secondary_animation;secondary.bone_groups.clear();secondary.collider_groups.clear();collider_ids=[]
for name,points in [('J_Bip_C_Head',[(0,.01,1.49,.095)]),('J_Bip_C_UpperChest',[(0,.005,1.19,.12),(-.13,0,1.25,.055),(.13,0,1.25,.055)]),('J_Bip_C_Spine',[(0,.035,1.04,.105)])]:
 group=secondary.collider_groups.add();group.uuid=str(uuid.uuid4());group.node.bone_name=name;collider_ids.append(group.uuid)
 for x,y,z,radius in points:
  empty=bpy.data.objects.new('HHU_HairCollider',None);bpy.context.scene.collection.objects.link(empty);empty.empty_display_type='SPHERE';empty.empty_display_size=radius;empty.parent=rig;empty.parent_type='BONE';empty.parent_bone=name;empty.matrix_world=Matrix.Translation((x,y,z));collider=group.colliders.add();collider.bpy_object=empty
for chain in chains:
 group=secondary.bone_groups.add();group.comment='HHU long hair · fixed roots, damped free ends';group.stiffiness=1.8;group.gravity_power=.08;group.gravity_dir=(0,0,-1);group.drag_force=.65;group.hit_radius=.012;group.bones.add().bone_name=chain[1]
 for uid in collider_ids:group.collider_groups.add().collider_group_uuid=uid
# Real folds: subdivide long vertical cloth edges, then displace all joined trims identically.
cloth=[]
for o in list(bpy.data.objects):
 if o.type!='MESH' or o.name in ['Face','Body','Hair001']:continue
 if o.name.startswith(('Dress','Apron','Claude_Gold_J_Bip_C_Hips','Claude_Ink_J_Bip_C_Hips')):cloth.append(o)
for o in cloth:
 bm=bmesh.new();bm.from_mesh(o.data);edges=[e for e in bm.edges if abs(e.verts[0].co.z-e.verts[1].co.z)>.10];bmesh.ops.subdivide_edges(bm,edges=edges,cuts=2,use_grid_fill=True);bm.to_mesh(o.data);bm.free()
 for v in o.data.vertices:
  p=o.matrix_world@v.co;x,y,z=p;t=max(0,min(1,(.94-z)/.84));a=math.atan2(x,-y);wave=1+.015*t**.7*math.cos(24*a)+.012*t*math.sin(5*a+3*t);p.x*=wave;p.y*=wave;p.z+=.005*t*t*math.cos(12*a);v.co=o.matrix_world.inverted()@p
# Continuous weights shared by garment layers and their trim at the same position.
def bind(o,kind):
 o.vertex_groups.clear();groups={}
 def add(i,name,w):
  if w<1e-6:return
  if name not in groups:groups[name]=o.vertex_groups.new(name=name)
  groups[name].add([i],float(w),'REPLACE')
 for v in o.data.vertices:
  x,y,z=o.matrix_world@v.co
  if kind=='skirt':
   free=max(0,min(1,(.94-z)/.40));leg=.48*free*(.4+.6*max(0,-y)/max(.05,math.hypot(x,y)));left=max(0,min(1,.5+x/.20));weights={'J_Bip_C_Hips':1-leg,'J_Bip_L_UpperLeg':leg*left,'J_Bip_R_UpperLeg':leg*(1-left)}
  elif kind=='sleeve':
   side='L' if x>0 else 'R';elbow=abs(rig.data.bones[f'J_Bip_{side}_LowerArm'].head_local.x);lower=max(0,min(1,(abs(x)-elbow+.04)/.08));shoulder=max(0,min(1,(.17-abs(x))/.07));weights={'J_Bip_C_UpperChest':shoulder,f'J_Bip_{side}_UpperArm':(1-shoulder)*(1-lower),f'J_Bip_{side}_LowerArm':(1-shoulder)*lower}
  else:
   t=max(0,min(1,(z-1.02)/.18));weights={'J_Bip_C_Spine':1-t,'J_Bip_C_UpperChest':t}
  for name,w in weights.items():add(v.index,name,w)
for o in cloth:bind(o,'skirt')
for o in bpy.data.objects:
 if o.type!='MESH':continue
 if 'Sleeve' in o.name:bind(o,'sleeve')
 elif o.name in ['Blouse','Corset','ShoulderYoke']:bind(o,'torso')
# Remove body surfaces fully enclosed by this fixed dress, reducing invisible triangles.
bm=bmesh.new();bm.from_mesh(body.data);hidden=[]
for f in bm.faces:
 if 'Body_00_SKIN' not in body.data.materials[f.material_index].name:continue
 c=body.matrix_world@f.calc_center_median()
 if .13<c.z<.90:hidden.append(f)
bmesh.ops.delete(bm,geom=hidden,context='FACES');bm.to_mesh(body.data);bm.free();report['hidden_leg_faces_removed']=len(hidden)
# Authored cylinder UVs and packed floral embroidery: real model texture, not a generated review image.
size=(1024,1024);u=(np.arange(size[0])+.5)/size[0];z=(np.arange(size[1])+.5)/size[1]*1.7;xx=((u*24)%1-.5)[None,:]*.11;zz=z[:,None];cx=xx-.006*np.sin((zz-.20)*35);stem=(abs(cx)<.00075)&(zz>.205)&(zz<.285);rho=np.sqrt(xx*xx+(zz-.286)**2);theta=np.arctan2(zz-.286,xx);petal=(abs(rho-(.010+.003*np.cos(theta*5)))<.0008)&(abs(xx)<.02)&(abs(zz-.286)<.018);leaves=np.zeros((size[1],size[0]),bool)
for sign in [-1,1]:
 rr=((xx-sign*.008)/.008)**2+((zz-.245-sign*.008)/.013)**2;leaves|=(abs(rr-1)<.15)&(abs(xx)<.023)
pattern=stem|petal|leaves;pixels=np.empty((size[1],size[0],4),np.float32);pixels[:]=(.97,.92,.81,1);pixels[pattern]=(.62,.40,.16,1)
image=bpy.data.images.new('Claude_EmbroideredIvory',width=size[0],height=size[1],alpha=True);image.pixels.foreach_set(pixels.ravel());image.pack()
for o in cloth:
 uv=o.data.uv_layers.active or o.data.uv_layers.new(name='UVMap')
 for poly in o.data.polygons:
  for li in poly.loop_indices:
   p=o.matrix_world@o.data.vertices[o.data.loops[li].vertex_index].co;uv.data[li].uv=((math.atan2(p.x,-p.y)/math.tau)%1,p.z/1.7)
for m in bpy.data.materials:
 if m.name.startswith('Claude_Cream'):
  mt=m.vrm_addon_extension.mtoon1;mt.pbr_metallic_roughness.base_color_factor=(1,1,1,1);mt.pbr_metallic_roughness.base_color_texture.index.source=image;mt.extensions.vrmc_materials_mtoon.shade_multiply_texture.index.source=image
# Move flower petals toward the reference's smaller, pointed copper ornament, retain binding.
for o in bpy.data.objects:
 if o.type=='MESH' and o.name.startswith('Claude_Gold_J_Bip_C_Head'):
  center=Vector((-.105,-.055,1.555))
  for v in o.data.vertices:
   p=o.matrix_world@v.co;p=center+(p-center)*.78;v.co=o.matrix_world.inverted()@p
# A physical book attached to the palm, with a separate page block and bound cover.
def box(name,loc,scale,mat):
 bpy.ops.mesh.primitive_cube_add(size=1,location=loc);o=bpy.context.object;o.name=name;o.data.name=name;o.scale=scale;bpy.ops.object.transform_apply(location=False,rotation=False,scale=True);o.data.materials.append(mat);bevel=o.modifiers.new('Bound edges','BEVEL');bevel.width=.002;bevel.segments=2;bpy.context.view_layer.objects.active=o;bpy.ops.object.modifier_apply(modifier=bevel.name);o.parent=rig;modifier=o.modifiers.new('Hand skin','ARMATURE');modifier.object=rig;o.vertex_groups.new(name='J_Bip_L_Hand').add(list(range(len(o.data.vertices))),1,'REPLACE');return o
hand=rig.data.bones['J_Bip_L_Hand'].head_local
box('Claude_Book',hand+Vector((.055,-.025,0)),(.16,.026,.105),bpy.data.materials['Claude_Ink'])
box('Claude_Book_Pages',hand+Vector((.055,-.026,0)),(.148,.021,.097),bpy.data.materials['Claude_Cream'])
for y in [-.041,-.009]:box('Claude_Book_Cover',hand+Vector((.055,y,0)),(.162,.005,.108),bpy.data.materials['Claude_Copper'])
rig.data.vrm_addon_extension.vrm0.meta.version='repair-v1';rig.data.vrm_addon_extension.vrm0.meta.title='Claude · reference repair study'
bpy.ops.wm.save_as_mainfile(filepath=str(out/'character.blend'));report['spring_chains']=chains;report['colliders']=5;report['face_keys']=len(keys);(out/'changes.json').write_text(json.dumps(report,indent=2));print(json.dumps(report),flush=True)
