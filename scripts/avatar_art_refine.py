"""Reference-led art pass on the frozen moving avatar; native geometry/materials, no paid generation."""
import bpy,bmesh,sys,pathlib,json,math,numpy as np
from mathutils import Vector
r=pathlib.Path('/data/Users/zyyh/runtime/blender-avatar');name=sys.argv[sys.argv.index('--')+1];out=r/'runs'/name;out.mkdir(exist_ok=False);sys.path.insert(0,str(r/'addons'));bpy.ops.preferences.addon_enable(module='io_scene_vrm');bpy.ops.wm.open_mainfile(filepath=str(r/'baselines/hand-20261124/current/character.blend'))
rig=bpy.data.objects['Armature'];face=bpy.data.objects['Face'];hair=bpy.data.objects['Hair001'];report={'input':'hand-20261124/current','art_reference':'Claude / ZipZipPipe, local reference only','paid_services':False};inventory=json.loads((r/'runs/art-diagnosis/inventory.json').read_text())
# One smooth world-space map applied to every expression, keeping correspondence and closure.
inverse=face.matrix_world.inverted()
for key in face.data.shape_keys.key_blocks:
 for v in key.data:
  p=face.matrix_world@v.co;x,y,z=p;eye=math.exp(-((abs(x)-.045)/.046)**4-((z-1.445)/.032)**4)
  if y<-.025:
   z+=eye*(-.12*(z-1.445)+.065*(abs(x)-.045))
   cheek=math.exp(-((z-1.405)/.037)**4);x*=1-.025*cheek
   nose=math.exp(-(x/.015)**4-((z-1.414)/.022)**4);y-=.0015*nose
  v.co=inverse@Vector((x,y,z))
# Stronger, lower, slanted brows. Change only their own geometry, on all keys.
brow_ids=inventory['face_materials']['N00_000_00_FaceBrow_00_FACE']['ids']
for key in face.data.shape_keys.key_blocks:
 for i in brow_ids:
  p=face.matrix_world@key.data[i].co;p.z-=.0035+.025*(abs(p.x)-.045);key.data[i].co=inverse@p
def tint(mat_name,factor,shade=None):
 m=bpy.data.materials[mat_name];mt=m.vrm_addon_extension.mtoon1;mt.pbr_metallic_roughness.base_color_factor=(*factor,1)
 if shade:mt.extensions.vrmc_materials_mtoon.shade_color_factor=shade
 return m
tint('N00_000_00_EyeIris_00_EYE',(1,.82,.35),(.90,.67,.36));tint('N00_000_00_EyeHighlight_00_EYE',(1,.97,.86))
tint('N00_000_00_FaceBrow_00_FACE',(.30,.15,.085));tint('N00_000_00_FaceEyelash_00_FACE',(.36,.21,.15));tint('N00_000_00_FaceEyeline_00_FACE',(.46,.29,.20))
tint('N00_000_00_Face_00_SKIN',(1,.99,.97),(1,.86,.79));tint('N00_000_00_EyeWhite_00_EYE',(1,.99,.97))
# A broad copper highlight baked from a native procedural material, replacing the old regular stripes.
mat=hair.data.materials[0].copy();mat.name='Art_CopperHair';w,h=256,512;u=(np.arange(w)+.5)/w;v=(np.arange(h)+.5)/h
gain=.76+.18*np.cos((u-.23)*math.tau)[None,:]+.045*np.exp(-((v[:,None]-.70)/.13)**2)+.008*np.sin(u[None,:]*7*math.tau+v[:,None]*3);pixels=np.ones((h,w,4),np.float32);pixels[:,:,:3]=np.array([.80,.37,.155])*gain[:,:,None]
image=bpy.data.images.new('Art_CopperBroadSheen',width=w,height=h,alpha=False);image.pixels.foreach_set(pixels.ravel());image.pack();mt=mat.vrm_addon_extension.mtoon1;mt.pbr_metallic_roughness.base_color_texture.index.source=image;mt.pbr_metallic_roughness.base_color_factor=(1,1,1,1);mt.extensions.vrmc_materials_mtoon.shade_multiply_texture.index.source=image;mt.extensions.vrmc_materials_mtoon.shade_color_factor=(.78,.64,.56);mt.extensions.vrmc_materials_mtoon.outline_width_factor=.00025;hair.data.materials.clear();hair.data.materials.append(mat)
# Identify actual connected lock meshes. Keep the already validated scalp and spring chains.
neighbors=[[] for _ in hair.data.vertices]
for e in hair.data.edges:a,b=e.vertices;neighbors[a].append(b);neighbors[b].append(a)
seen=set();components=[]
for seed in range(len(neighbors)):
 if seed in seen:continue
 stack=[seed];seen.add(seed);part=[]
 while stack:
  i=stack.pop();part.append(i)
  for j in neighbors[i]:
   if j not in seen:seen.add(j);stack.append(j)
 components.append(part)
remove=set();changed=0
for ids in components:
 points=np.array([hair.data.vertices[i].co[:] for i in ids]);lo=points.min(0);hi=points.max(0)
 if len(ids)<400 and lo[2]>1.44 and hi[2]>1.59:remove.update(ids);continue
 front=points[:,1].mean()<0 and lo[2]<1.2 and hi[2]>1.5
 for i in ids:
  p=hair.data.vertices[i].co;x,y,z=p
  if front:
   sign=1 if x>0 else -1;upper=math.exp(-((z-1.405)/.10)**2);lower=max(0,min(1,(1.25-z)/.36));x-=sign*.022*upper;x+=sign*.020*math.sin(lower*math.pi*1.3)*lower;y-=.008*lower*math.sin(lower*math.pi)
  elif lo[2]<1.0:
   t=max(0,min(1,(1.45-z)/.78));x+=.016*math.sin(t*math.pi*1.5)*math.sin(points[:,0].mean()*31)*t;y+=.008*math.sin(t*math.pi)
  elif len(ids)>500:y=.01+(y-.01)*.93
  if (Vector((x,y,z))-p).length>1e-7:changed+=1
  p[:]=(x,y,z)
bm=bmesh.new();bm.from_mesh(hair.data);bm.verts.ensure_lookup_table();bmesh.ops.delete(bm,geom=[bm.verts[i] for i in remove],context='VERTS');bm.to_mesh(hair.data);bm.free();hair.data.update();report['hair']={'old_components':len(components),'removed_bang_vertices':len(remove),'reshaped_vertices':changed}
# Remove only the visible stock short-hair surface under the newly authored hairstyle.
body=bpy.data.objects['Body'];slots={i for i,m in enumerate(body.data.materials) if 'HairBack' in m.name};bm=bmesh.new();bm.from_mesh(body.data);old_faces=[p for p in bm.faces if p.material_index in slots];report['stock_hair_faces_removed']=len(old_faces);bmesh.ops.delete(bm,geom=old_faces,context='FACES');bm.to_mesh(body.data);bm.free();body.data.update()
def mesh(name,verts,faces,mat,bone,uvs=None):
 data=bpy.data.meshes.new(name);data.from_pydata(verts,[],faces);data.update();o=bpy.data.objects.new(name,data);bpy.context.scene.collection.objects.link(o);o.parent=rig;o.data.materials.append(mat);mod=o.modifiers.new('Armature','ARMATURE');mod.object=rig;o.vertex_groups.new(name=bone).add(list(range(len(verts))),1,'REPLACE');uv=data.uv_layers.new(name='UVMap')
 for p in data.polygons:
  p.use_smooth=True
  for li in p.loop_indices:
   co=data.vertices[data.loops[li].vertex_index].co;uv.data[li].uv=uvs[data.loops[li].vertex_index] if uvs else (co.x+.5,co.z/1.7)
 return o
def bezier(c,t):return (1-t)**3*c[0]+3*(1-t)**2*t*c[1]+3*(1-t)*t*t*c[2]+t**3*c[3]
verts=[];faces=[];uvs=[]
def lock(controls,width):
 c=list(map(Vector,controls));start=len(verts);segments=24;cross=10
 for k in range(segments+1):
  t=k/segments;p=bezier(c,t);direction=(bezier(c,min(1,t+.001))-bezier(c,max(0,t-.001))).normalized();side=direction.cross(Vector((0,-1,0))).normalized();normal=side.cross(direction).normalized();taper=(.50+.50*math.sin(t*math.pi*.9))*(1-.98*t**5)
  for j in range(cross):
   a=j*math.tau/cross;verts.append(p+side*(width*.5*taper*math.cos(a))+normal*(.0045*taper*math.sin(a)));uvs.append((j/cross,1-t))
 for k in range(segments):
  for j in range(cross):a=start+k*cross+j;b=start+k*cross+(j+1)%cross;faces.append((a,b,b+cross,a+cross))
 faces.extend([tuple(start+j for j in range(cross-1,-1,-1)),tuple(start+segments*cross+j for j in range(cross))])
for controls,width in [([(.038,-.04,1.626),(.025,-.132,1.611),(-.01,-.135,1.52),(-.043,-.112,1.457)],.050),([(.02,-.035,1.623),(-.025,-.13,1.60),(-.057,-.134,1.52),(-.079,-.101,1.46)],.044),([(.005,-.025,1.619),(-.064,-.119,1.59),(-.104,-.115,1.51),(-.112,-.075,1.443)],.030),([(.052,-.035,1.624),(.067,-.128,1.603),(.033,-.134,1.54),(.001,-.108,1.475)],.043),([(.061,-.025,1.619),(.105,-.11,1.589),(.108,-.116,1.53),(.096,-.088,1.48)],.035),([(.027,-.043,1.626),(.005,-.14,1.604),(-.028,-.141,1.53),(-.025,-.117,1.471)],.021)]:lock(controls,width)
mesh('Art_Fringe',verts,faces,mat,'J_Bip_C_Head',uvs)
# Distinct, restrained native MToon materials for new folded fabric and floral volumes.
def material(name,color):
 m=bpy.data.materials.new(name);m.use_nodes=True;m.vrm_addon_extension.mtoon1.enabled=True;mt=m.vrm_addon_extension.mtoon1;mt.pbr_metallic_roughness.base_color_factor=(*color,1);mt.extensions.vrmc_materials_mtoon.shade_color_factor=tuple(v*.72 for v in color);mt.extensions.vrmc_materials_mtoon.outline_width_mode='worldCoordinates';mt.extensions.vrmc_materials_mtoon.outline_width_factor=.0003;return m
cream=material('Art_WarmSilk',(.96,.91,.81));amber=material('Art_FlowerAmber',(.68,.29,.085));light=material('Art_FlowerLight',(.87,.52,.23));dark=material('Art_FlowerCore',(.24,.10,.035));ink=bpy.data.materials['Claude_Ink'];gold=bpy.data.materials['Claude_Gold']
for old in ['Claude_Gold_J_Bip_C_Head','Claude_Ink_J_Bip_C_Head','Claude_Gold_J_Bip_C_UpperChest','CollarFlower_Core','Claude_Ivory_J_Bip_L_LowerArm','Claude_Ivory_J_Bip_R_LowerArm']:
 if old in bpy.data.objects:bpy.data.objects.remove(bpy.data.objects[old],do_unlink=True)
parts=[]
def sphere(name,center,scale,mat,bone,angle=0):
 bpy.ops.mesh.primitive_uv_sphere_add(segments=12,ring_count=8,location=center);o=bpy.context.object;o.name=name;o.scale=scale;o.rotation_euler.y=angle;bpy.ops.object.transform_apply(location=True,rotation=True,scale=True);o.data.materials.append(mat);o.parent=rig;o.modifiers.new('Armature','ARMATURE').object=rig;o.vertex_groups.new(name=bone).add(list(range(len(o.data.vertices))),1,'REPLACE')
 for p in o.data.polygons:p.use_smooth=True
 uv=o.data.uv_layers
 if not uv:uv.new(name='UVMap')
 parts.append(o)
def flower(center,radius,bone):
 c=Vector(center)
 for layer in range(2):
  for k in range(12):
   a=(k+.5*layer)*math.tau/12;p=c+Vector((math.sin(a)*radius*(.69 if layer==0 else .43),-.002*layer,math.cos(a)*radius*(.69 if layer==0 else .43)));sphere('Art_FlowerPetal',p,(radius*.18,.0025,radius*(.48 if layer==0 else .34)),amber if layer==0 else light,bone,a)
 sphere('Art_FlowerCenter',c+Vector((0,-.006,0)),(radius*.25,.004,radius*.25),dark,bone)
flower((.115,-.084,1.557),.031,'J_Bip_C_Head');flower((0,-.094,1.274),.021,'J_Bip_C_UpperChest')
# Closed folded ribbons, with center ridge rather than ellipsoid bow lobes.
def ribbon(name,polygon,mat,bone):
 points=[Vector(p) for p in polygon];center=sum(points,Vector())/len(points);center.y-=.003;vv=points+[center];ff=[(i,(i+1)%len(points),len(points)) for i in range(len(points))];o=mesh(name,vv,ff,mat,bone);bpy.context.view_layer.objects.active=o;mod=o.modifiers.new('Fabric thickness','SOLIDIFY');mod.thickness=.0012;bpy.ops.object.modifier_apply(modifier=mod.name);parts.append(o)
for sign in [-1,1]:ribbon('Art_HairBow',[(.115,-.075,1.556),(.115+sign*.038,-.063,1.584),(.115+sign*.043,-.06,1.543),(.115,-.075,1.547)],ink,'J_Bip_C_Head')
ribbon('Art_HairRibbon',[(.11,-.065,1.55),(.133,-.05,1.548),(.151,-.035,1.423),(.134,-.043,1.433),(.12,-.04,1.411)],ink,'J_Bip_C_Head')
ribbon('Art_HairRibbon',[(.123,-.056,1.55),(.141,-.043,1.55),(.169,-.023,1.46),(.15,-.03,1.468)],ink,'J_Bip_C_Head')
ribbon('Art_ChestCravat',[(-.007,-.096,1.274),(.007,-.096,1.274),(.031,-.139,1.18),(0,-.146,1.17),(-.031,-.139,1.18)],ink,'J_Bip_C_UpperChest')
def frill(name,center,axis,u,v,radius,length,bone,waves=24):
 vv=[];ff=[];n=96
 for k in range(4):
  t=k/3
  for j in range(n+1):
   a=j*math.tau/n;rr=radius*(1+.24*t)+.0022*t*math.cos(waves*a);p=center+axis*(length*t+.002*t*math.cos(waves*a))+u*(rr*math.cos(a))+v*(rr*math.sin(a));vv.append(p)
 for k in range(3):
  for j in range(n):a=k*(n+1)+j;ff.append((a,a+1,a+n+2,a+n+1))
 o=mesh(name,vv,ff,cream,bone);bpy.context.view_layer.objects.active=o;mod=o.modifiers.new('Fabric thickness','SOLIDIFY');mod.thickness=.0008;bpy.ops.object.modifier_apply(modifier=mod.name);parts.append(o)
frill('Art_CollarFrill',Vector((0,0,1.33)),Vector((0,0,1)),Vector((1,0,0)),Vector((0,.87,0)),.046,.014,'J_Bip_C_UpperChest')
for side in ['L','R']:
 b=rig.data.bones[f'J_Bip_{side}_LowerArm'];axis=(b.tail_local-b.head_local).normalized();u=axis.cross(Vector((0,0,1))).normalized();v=axis.cross(u).normalized();frill('Art_Cuff_'+side,b.tail_local-axis*.018,axis,u,v,.034,.021,b.name,16)
# Small overlapping white jabot folds, matching the reference's neck detail.
for k in range(4):
 z=1.245-k*.025;width=.042-k*.004;ribbon('Art_Jabot',[(-width,-.135,z),(-width*.45,-.146,z-.018),(0,-.150,z-.026),(width*.45,-.146,z-.018),(width,-.135,z),(0,-.138,z+.008)],cream,'J_Bip_C_UpperChest')
# Merge detail pieces sharing one rigid bone/material, keeping draw calls practical.
groups={}
for o in parts:
 key=(o.vertex_groups[0].name,o.data.materials[0].name);groups.setdefault(key,[]).append(o)
for (bone,mat_name),objects in groups.items():
 bpy.ops.object.select_all(action='DESELECT')
 for o in objects:o.select_set(True)
 bpy.context.view_layer.objects.active=objects[0]
 if len(objects)>1:bpy.ops.object.join()
 objects[0].name='Art_Detail_'+bone+'_'+mat_name
tint('Claude_Copper',(.52,.145,.045),(.34,.085,.026));tint('Claude_Ink',(.040,.028,.026),(.025,.018,.017))
report['face']={'shared_key_map_count':len(face.data.shape_keys.key_blocks),'eye':'narrowed/tilted opening, amber tint, dark brown brows/lashes','neutral_mesh_topology':'preserved'};report['new_details']='layered sunflower, folded dark ribbons/cravat, collar/cuff frills, white jabot';rig.data.vrm_addon_extension.vrm0.meta.version=name;bpy.ops.wm.save_as_mainfile(filepath=str(out/'character.blend'));(out/'art-changes.json').write_text(json.dumps(report,indent=2));(out/'humanoid-map.json').write_bytes((r/'runs/motion-v37/humanoid-map.json').read_bytes());print(json.dumps(report),flush=True)
