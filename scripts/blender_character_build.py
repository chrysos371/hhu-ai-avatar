"""Reference-guided, editable character study on a licensed rig; no paid services."""
import bpy,sys,pathlib,math,json,colorsys,bmesh
from mathutils import Vector
root=pathlib.Path('/data/Users/zyyh/runtime/blender-avatar');stage=sys.argv[sys.argv.index('--')+1];out=root/'runs'/stage;out.mkdir(exist_ok=False)
sys.path.insert(0,str(root/'addons'));bpy.ops.preferences.addon_enable(module='io_scene_vrm');bpy.ops.wm.open_mainfile(filepath=str(root/'base.blend'))
for o in list(bpy.data.objects):
 if o.name=='Cube' or o.type in {'LIGHT','CAMERA'}:bpy.data.objects.remove(o,do_unlink=True)
rig=bpy.data.objects['Armature'];face=bpy.data.objects['Face'];hair=bpy.data.objects['Hair001'];body=bpy.data.objects['Body']
# Every key receives the same affine face-width adjustment: correspondence stays intact.
for k in face.data.shape_keys.key_blocks:
 for v in k.data:v.co.x*=.96

def hair_delta(p):
 x,y,z=p
 if z<1.49 and (y<.015 or abs(x)>.095):
  t=min(1,max(0,(1.49-z)/.17));return Vector((x*(1+.22*t),y-.025*t,z-.60*t**1.2))
 return Vector(p)
for v in hair.data.vertices:v.co=hair_delta(v.co)
# Rebuild existing hair rest joints with the same mapping, in the mesh's local frame.
bpy.context.view_layer.objects.active=rig;rig.select_set(True);bpy.ops.object.mode_set(mode='EDIT')
for b in rig.data.edit_bones:
 if 'Hair' in b.name:
  for attr in ['head','tail']:
   world=getattr(b,attr).copy();local=hair.matrix_world.inverted()@world;setattr(b,attr,hair.matrix_world@hair_delta(local))
bpy.ops.object.mode_set(mode='OBJECT')
# Duplicate and recolour only the hair/iris colour images; alpha and fine variations survive.
recoloured={}
for m in bpy.data.materials:
 if m.name.startswith('MToon Outline'):continue
 if not hasattr(m,'vrm_addon_extension') or not m.vrm_addon_extension.mtoon1.enabled:continue
 mt=m.vrm_addon_extension.mtoon1
 if 'HAIR' in m.name or 'EyeIris' in m.name or 'Shoes' in m.name:
  tint='hair' if 'HAIR' in m.name else 'shoe' if 'Shoes' in m.name else 'iris'
  for tex in [mt.pbr_metallic_roughness.base_color_texture,mt.extensions.vrmc_materials_mtoon.shade_multiply_texture]:
   image=tex.index.source
   if not image:continue
   key=(image.name,tint)
   if key not in recoloured:
    clone=image.copy();clone.name='Claude_'+tint+'_'+image.name
    pixels=list(clone.pixels)
    for i in range(0,len(pixels),4):
     r,g,b=pixels[i:i+3];lum=.2126*r+.7152*g+.0722*b
     if tint=='hair':rgb=colorsys.hsv_to_rgb(.061,.70,min(.95,.28+.68*lum))
     elif tint=='shoe':rgb=colorsys.hsv_to_rgb(.065,.58,.12+.18*lum)
     else:rgb=colorsys.hsv_to_rgb(.735,.23,min(.82,.14+.75*lum))
     pixels[i:i+3]=rgb
    clone.pixels.foreach_set(pixels);clone.pack();recoloured[key]=clone
   tex.index.source=recoloured[key]
  mt.pbr_metallic_roughness.base_color_factor=(1,1,1,1)
# Factory: actual closed surfaces with UVs and explicit skin groups.
def material(name,color):
 m=bpy.data.materials.new(name);m.use_nodes=True;m.vrm_addon_extension.mtoon1.enabled=True;mt=m.vrm_addon_extension.mtoon1;mt.pbr_metallic_roughness.base_color_factor=(*color,1);mt.extensions.vrmc_materials_mtoon.shade_color_factor=tuple(v*.72 for v in color);mt.extensions.vrmc_materials_mtoon.outline_width_mode='worldCoordinates';mt.extensions.vrmc_materials_mtoon.outline_width_factor=.0006
 return m
ivory=material('Claude_Ivory',(.88,.79,.65));cream=material('Claude_Cream',(.99,.94,.83));ink=material('Claude_Ink',(.055,.041,.038));copper=material('Claude_Copper',(.62,.19,.055));gold=material('Claude_Gold',(.75,.46,.15));darkgold=material('Claude_DarkGold',(.32,.16,.045))
def skin(obj,bone):
 obj.parent=rig;mod=obj.modifiers.new('Humanoid skin','ARMATURE');mod.object=rig;g=obj.vertex_groups.new(name=bone);g.add(list(range(len(obj.data.vertices))),1,'REPLACE')
def mesh(name,verts,faces,mat,bone):
 d=bpy.data.meshes.new(name);d.from_pydata(verts,[],faces);d.update();o=bpy.data.objects.new(name,d);bpy.context.scene.collection.objects.link(o);o.data.materials.append(mat)
 uv=d.uv_layers.new(name='UVMap')
 for poly in d.polygons:
  poly.use_smooth=True
  for li in poly.loop_indices:
   co=d.vertices[d.loops[li].vertex_index].co;uv.data[li].uv=(co.x*.5+.5,co.z/1.7)
 skin(o,bone);return o
# Elliptical garment rings in rig/world coordinates. Front is -Y.
def rings(name,profiles,mat,bone,pleat=0,sector=None):
 n=96 if sector is None else 32;verts=[]
 for z,rx,ry in profiles:
  for j in range(n+1):
   a=2*math.pi*j/n if sector is None else sector[0]+(sector[1]-sector[0])*j/n
   r=1+pleat*math.cos(24*a);verts.append((math.sin(a)*rx*r,-math.cos(a)*ry*r,z))
 faces=[]
 for k in range(len(profiles)-1):
  for j in range(n):
   q=k*(n+1)+j;faces.append((q,q+1,q+n+2,q+n+1))
 if profiles[-1][0]<profiles[0][0]:faces=[tuple(reversed(f)) for f in faces]
 o=mesh(name,verts,faces,mat,bone)
 solid=o.modifiers.new('Cloth thickness','SOLIDIFY');solid.thickness=.0015
 # Apply before VRM export to keep physical cloth edges.
 bpy.context.view_layer.objects.active=o;bpy.ops.object.modifier_apply(modifier=solid.name);return o

def ornament(name,location,scale,mat,bone):
 bpy.ops.mesh.primitive_uv_sphere_add(segments=16,ring_count=8,location=location);o=bpy.context.object;o.name=name;o.scale=scale;bpy.ops.object.transform_apply(location=False,rotation=False,scale=True);o.data.materials.append(mat)
 for p in o.data.polygons:p.use_smooth=True
 skin(o,bone);return o
# Hair flower and ribbon: spatial geometry, not a decal or billboard.
flower=Vector((-.105,-.055,1.555))
for i in range(10):
 a=i*math.tau/10;pos=flower+Vector((math.sin(a)*.023,-.006,math.cos(a)*.023));o=ornament('HairFlower_Petal',pos,(.008,.005,.018),gold,'J_Bip_C_Head');o.rotation_euler.y=a
ornament('HairFlower_Core',flower+Vector((0,-.013,0)),(.011,.008,.011),darkgold,'J_Bip_C_Head')
for dx in [-1,1]:
 o=ornament('HairBow',flower+Vector((dx*.027,.008,-.014)),(.030,.009,.018),ink,'J_Bip_C_Head');o.rotation_euler.y=dx*.35
# Store head-only stage before adding a costume.
if stage=='head-v1':
 bpy.ops.wm.save_as_mainfile(filepath=str(out/'character.blend'));print('HEAD_SAVED',flush=True);sys.exit()
# Remove only stock shirt and trousers; keep skin, hands, scalp, shoes and all weights.
remove={i for i,m in enumerate(body.data.materials) if m and any(t in m.name for t in ['Bottoms','Tops'])}
bm=bmesh.new();bm.from_mesh(body.data);bmesh.ops.delete(bm,geom=[f for f in bm.faces if f.material_index in remove],context='FACES');bm.to_mesh(body.data);bm.free()
# Full-length pleated dress and layered apron.
rings('Dress_Ivory',[(.97,.116,.089),(.88,.155,.115),(.72,.23,.17),(.48,.32,.235),(.20,.41,.30),(.12,.435,.32)],cream,'J_Bip_C_Hips',.018)
rings('Dress_BlackHem',[(.19,.414,.304),(.135,.436,.323),(.105,.44,.326)],ink,'J_Bip_C_Hips',.018)
rings('Dress_GoldHem',[(.19,.417,.307),(.18,.421,.310)],gold,'J_Bip_C_Hips',.018)
rings('Apron_Copper',[(.965,.121,.096),(.82,.184,.140),(.56,.294,.222),(.28,.399,.295)],copper,'J_Bip_C_Hips',.008,(-.31,.31))
for a in [-.33,.33]:rings('Apron_GoldTrim',[(.965,.124,.098),(.82,.187,.142),(.56,.297,.225),(.28,.402,.299)],gold,'J_Bip_C_Hips',0,(a-.012,a+.012))
# Outer skirt panels follow the reference's dark framing; ivory remains visible below.
for lo,hi in [(.78,2.45),(-2.45,-.78)]:
 rings('Overdress_Ink',[(.94,.133,.108),(.78,.211,.164),(.55,.312,.232),(.32,.399,.295)],ink,'J_Bip_C_Hips',.012,(lo,hi))
 for edge in [lo,hi]:rings('Overdress_GoldEdge',[(.94,.137,.112),(.78,.216,.169),(.55,.317,.237),(.32,.404,.300)],gold,'J_Bip_C_Hips',0,(edge-.009,edge+.009))
 rings('Overdress_GoldHem',[(.33,.401,.297),(.319,.405,.301)],gold,'J_Bip_C_Hips',.012,(lo,hi))
# White blouse and black structured waist, distinct surfaces.
rings('Blouse',[(.99,.120,.091),(1.08,.132,.105),(1.18,.153,.108),(1.255,.137,.080),(1.29,.065,.046)],cream,'J_Bip_C_Chest')
rings('Corset',[(.91,.151,.118),(.97,.128,.105),(1.04,.140,.115),(1.105,.150,.122)],ink,'J_Bip_C_Spine')
for z in [.93,1.08]:rings('Corset_GoldEdge',[(z,.149 if z>1 else .146,.124 if z>1 else .119),(z+.008,.149 if z>1 else .146,.124 if z>1 else .119)],gold,'J_Bip_C_Spine')
rings('ShoulderYoke',[(1.24,.165,.100),(1.275,.130,.075),(1.305,.053,.047)],cream,'J_Bip_C_UpperChest')
rings('HighCollar',[(1.275,.072,.055),(1.305,.052,.044),(1.33,.047,.042)],ivory,'J_Bip_C_UpperChest')
# Sleeves follow their actual upper/lower arm bones at rest.
for side in ['L','R']:
 upper=rig.data.bones[f'J_Bip_{side}_UpperArm'];lower=rig.data.bones[f'J_Bip_{side}_LowerArm']
 for part,b,radii in [('PuffSleeve',upper,[.055,.075,.080,.052]),('Sleeve',lower,[.052,.065,.060,.028])]:
  start=b.head_local;end=b.tail_local;axis=(end-start).normalized();u=axis.cross(Vector((0,0,1))).normalized();v=axis.cross(u).normalized();verts=[];n=32
  for k,r in enumerate(radii):
   center=start.lerp(end,k/(len(radii)-1))
   for j in range(n+1):
    a=j*math.tau/n;verts.append(center+u*(r*math.cos(a))+v*(r*math.sin(a)))
  faces=[]
  for k in range(len(radii)-1):
   for j in range(n):q=k*(n+1)+j;faces.append((q,q+1,q+n+2,q+n+1))
  mesh(side+'_'+part,verts,faces,cream,b.name)
 # Cuffs are baked to the forearm surface, never finger joints.
 for k in range(8):
  a=k*math.tau/8;pos=lower.tail_local+Vector((0,math.cos(a)*.029,math.sin(a)*.029));ornament(side+'_Cuff',pos,(.012,.012,.012),ivory,lower.name)
# Decorative buttons and corset lacing, not printed-on shading.
for i in range(5):ornament('Blouse_Button',(0,-.111,1.12+i*.025),(.004,.003,.004),gold,'J_Bip_C_Chest')
for i in range(6):
 z=.94+i*.023
 for sign in [-1,1]:ornament('Corset_Eyelet',(sign*.018,-.112,z),(.003,.003,.003),gold,'J_Bip_C_Spine')
# Neck brooch: petal construction mirrors the reference, on the collar.
for i in range(8):
 a=i*math.tau/8;pos=(math.sin(a)*.017,-.075,1.265+math.cos(a)*.017);o=ornament('CollarFlower',pos,(.005,.004,.013),gold,'J_Bip_C_UpperChest');o.rotation_euler.y=a
ornament('CollarFlower_Core',(0,-.081,1.265),(.008,.005,.008),copper,'J_Bip_C_UpperChest')
# Preserve provenance and represent the author's later explicit grant, never label CC0.
meta=rig.data.vrm_addon_extension.vrm0.meta;meta.title='Claude reference study · Blender v1';meta.author='HHU study; base PerfectSyncSample / hinzka; VRoid base pixiv';meta.license_name='Other';meta.other_license_url='https://github.com/hinzka/52blendshapes-for-VRoid-face/tree/756f5abab7d2295ad5b5dbc2cd86972c388c48d2';meta.version=stage
bpy.ops.wm.save_as_mainfile(filepath=str(out/'character.blend'))
# Original rest pose is preserved for export. Poses only exist in the review process.
result=bpy.ops.export_scene.vrm(filepath=str(out/'character.vrm'),export_invisibles=False,export_only_selections=False)
(out/'build.json').write_text(json.dumps({'stage':stage,'export_result':list(result),'shape_keys':len(face.data.shape_keys.key_blocks),'meshes':[o.name for o in bpy.data.objects if o.type=='MESH'],'note':'Reference-guided authored study; not literal image reconstruction. Back design inferred.'},indent=2));print('CHARACTER_SAVED',result,flush=True)
