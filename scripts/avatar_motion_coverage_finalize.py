"""Fixed-outfit skin coverage: retain a hidden full body for authoring and omit covered skin from export."""
import bpy,bmesh,sys,pathlib,json
r=pathlib.Path('/data/Users/zyyh/runtime/blender-avatar');out=r/'runs/motion-v21';out.mkdir(exist_ok=False);sys.path.insert(0,str(r/'addons'));bpy.ops.preferences.addon_enable(module='io_scene_vrm');bpy.ops.wm.open_mainfile(filepath=str(r/'runs/motion-v20/character.blend'));rig=bpy.data.objects['Armature'];body=bpy.data.objects['Body'];backup=body.copy();backup.data=body.data.copy();backup.name='HHU_CoveredBody_AuthoringBackup';bpy.context.scene.collection.objects.link(backup);backup.hide_render=True;backup.hide_viewport=True;backup.hide_set(True)
groups={g.index:g.name for g in body.vertex_groups};skin={i for i,m in enumerate(body.data.materials) if 'Body_00_SKIN' in m.name};collar=bpy.data.objects['HighCollar'];neck_limit=max((collar.matrix_world@v.co).z for v in collar.data.vertices)-.006;covered=set()
for v in body.data.vertices:
 p=body.matrix_world@v.co;weights=[(groups[g.group],g.weight) for g in v.groups];owner=max(weights,key=lambda row:row[1])[0] if weights else '';side='L' if p.x>0 else 'R';wrist=abs(rig.data.bones[f'J_Bip_{side}_Hand'].head_local.x)
 torso=owner in ['J_Bip_C_Hips','J_Bip_C_Spine','J_Bip_C_Chest','J_Bip_C_UpperChest','J_Bip_L_Shoulder','J_Bip_R_Shoulder'] or (abs(p.x)<.18 and .80<p.z<1.285)
 neck=owner=='J_Bip_C_Neck' and p.z<neck_limit
 arm=owner in [f'J_Bip_{side}_UpperArm',f'J_Bip_{side}_LowerArm'] and abs(p.x)<wrist-.025
 upperleg=owner in ['J_Bip_L_UpperLeg','J_Bip_R_UpperLeg'] and p.z>.80
 if .14<p.z<neck_limit and abs(p.x)<wrist-.015:covered.add(v.index)
# Sleeve openings require clearance from the exposed wrist. Adjust only the final cuff band.
from mathutils import Vector
for side in ['L','R']:
 bone=rig.data.bones[f'J_Bip_{side}_LowerArm'];a=bone.head_local;b=bone.tail_local;axis=(b-a).normalized();length=(b-a).length;o=bpy.data.objects[f'{side}_Sleeve'];inverse=o.matrix_world.inverted()
 for v in o.data.vertices:
  p=o.matrix_world@v.co;t=(p-a).dot(axis)/length;blend=max(0,min(1,(t-.78)/.22));center=a+axis*((p-a).dot(axis));radial=p-center
  if radial.length>1e-7:v.co=inverse@(p+radial.normalized()*.003*blend*blend*(3-2*blend))
 cuff=bpy.data.objects[f'Claude_Ivory_J_Bip_{side}_LowerArm'];neighbors=[[] for _ in cuff.data.vertices]
 for e in cuff.data.edges:i,j=e.vertices;neighbors[i].append(j);neighbors[j].append(i)
 seen=set()
 for seed in range(len(neighbors)):
  if seed in seen:continue
  stack=[seed];part=[];seen.add(seed)
  while stack:
   i=stack.pop();part.append(i)
   for j in neighbors[i]:
    if j not in seen:seen.add(j);stack.append(j)
  center=sum((cuff.matrix_world@cuff.data.vertices[i].co for i in part),Vector())/len(part);radial=center-(a+axis*((center-a).dot(axis)))
  if radial.length>1e-7:
   delta=cuff.matrix_world.inverted().to_3x3()@(radial.normalized()*.003)
   for i in part:cuff.data.vertices[i].co+=delta
bm=bmesh.new();bm.from_mesh(body.data)
# Cut at coverage boundaries before omitting faces, so a coarse triangle cannot bridge into the garment.
limits=[((0,0,.14),(0,0,1)),((0,0,neck_limit),(0,0,1)),((rig.data.bones['J_Bip_L_Hand'].head_local.x-.015,0,0),(1,0,0)),((rig.data.bones['J_Bip_R_Hand'].head_local.x+.015,0,0),(1,0,0))]
for point,normal in limits:
 localpoint=body.matrix_world.inverted()@Vector(point);localnormal=body.matrix_world.to_3x3().transposed()@Vector(normal)
 bmesh.ops.bisect_plane(bm,geom=list(bm.verts)+list(bm.edges)+list(bm.faces),dist=1e-6,plane_co=localpoint,plane_no=localnormal.normalized(),clear_inner=False,clear_outer=False)
left=rig.data.bones['J_Bip_L_Hand'].head_local.x-.015;right=rig.data.bones['J_Bip_R_Hand'].head_local.x+.015
faces=[]
for f in bm.faces:
 p=body.matrix_world@f.calc_center_median()
 if f.material_index in skin and .14<p.z<neck_limit and right<p.x<left:faces.append(f)
removed=len(faces);bmesh.ops.delete(bm,geom=faces,context='FACES');bm.to_mesh(body.data);bm.free();body.data.update()
# Boundary interpolation must obey the target's same four-bone skinning budget.
for v in body.data.vertices:
 rows=sorted([(g.group,g.weight) for g in v.groups if g.weight>0],key=lambda a:a[1],reverse=True)
 if len(rows)>4:
  total=sum(w for i,w in rows[:4])
  for i,w in rows:body.vertex_groups[i].remove([v.index])
  for i,w in rows[:4]:body.vertex_groups[i].add([v.index],w/total,'REPLACE')
rig.data.vrm_addon_extension.vrm0.meta.version='motion-v21';bpy.ops.wm.save_as_mainfile(filepath=str(out/'character.blend'));(out/'humanoid-map.json').write_bytes((r/'runs/motion-v20/humanoid-map.json').read_bytes());(out/'coverage-mask.json').write_text(json.dumps({'removed_covered_skin_faces':removed,'coverage':'all skin beneath this fixed long dress/blouse/sleeves; 15 mm wrist and 6 mm collar allowances; feet/hands/exposed neck retained','cuff_clearance_m':.003,'remaining_vertices':len(body.data.vertices),'preserved':'hands, wrist allowance, exposed neck/head, hairback and shoes','hidden_authoring_backup':backup.name,'export_invisibles':False,'fixed_outfit_only':True,'physics':'body colliders unchanged; this is clothing coverage, not cloth simulation','reference':'https://vroid.pixiv.help/hc/en-us/articles/4405516267033-How-to-use-Skin-Masks'},indent=2));print('covered skin faces',removed,flush=True)

(out/'neutral-integrity.json').write_bytes((r/'runs/motion-v19/neutral-integrity.json').read_bytes())
