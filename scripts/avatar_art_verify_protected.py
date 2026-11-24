"""Prove art changes retain accepted skin/hand data, garment deformation meshes and rest skeleton."""
import bpy,sys,pathlib,json,hashlib,numpy as np
r=pathlib.Path('/data/Users/zyyh/runtime/blender-avatar');name=sys.argv[sys.argv.index('--')+1];run=r/'runs'/name;target=run/'protected-integrity.json';assert not target.exists();sys.path.insert(0,str(r/'addons'));bpy.ops.preferences.addon_enable(module='io_scene_vrm')
def body_signature(o):
 records=[];layer=o.data.uv_layers.active
 for p in o.data.polygons:
  mat=o.data.materials[p.material_index].name
  if 'HairBack' in mat:continue
  row=[]
  for li in p.loop_indices:
   v=o.data.vertices[o.data.loops[li].vertex_index];groups=tuple(sorted((o.vertex_groups[g.group].name,round(g.weight,7)) for g in v.groups if g.weight>1e-7));row.append((tuple(v.co),groups,tuple(layer.data[li].uv)))
  # A mesh roundtrip may rotate the starting loop without changing geometry or winding.
  rotations=[tuple(row[k:]+row[:k]) for k in range(len(row))];records.append((mat,min(rotations)))
 return hashlib.sha256(repr(sorted(records)).encode()).hexdigest(),len(records)
def mesh_signature(o):
 h=hashlib.sha256();h.update(np.array([v.co[:] for v in o.data.vertices],dtype='f4').tobytes());h.update(repr([tuple(p.vertices) for p in o.data.polygons]).encode());h.update(repr([[(o.vertex_groups[g.group].name,round(g.weight,7)) for g in v.groups if g.weight>1e-7] for v in o.data.vertices]).encode());return h.hexdigest()
def capture():
 return {'body':body_signature(bpy.data.objects['Body']),'rig':{b.name:np.array(b.matrix_local) for b in bpy.data.objects['Armature'].data.bones},'garments':{n:mesh_signature(bpy.data.objects[n]) for n in ['Blouse','Corset','Dress_Ivory','Apron_Copper','L_Sleeve','R_Sleeve','L_PuffSleeve','R_PuffSleeve']}}
bpy.ops.wm.open_mainfile(filepath=str(r/'baselines/hand-20261124/current/character.blend'));old=capture();bpy.ops.wm.open_mainfile(filepath=str(run/'character.blend'));new=capture();report={'input':'frozen hand-20261124','candidate':name,'body_non_stock_hair_faces':new['body'][1],'skin_hands_shoes_positions_uvs_weights_exact':old['body']==new['body'],'deformation_garments_exact':old['garments']==new['garments'],'rest_bones_unchanged':set(old['rig'])==set(new['rig']) and all(np.max(abs(v-new['rig'][n]))<1e-6 for n,v in old['rig'].items()),'face_keys':len(bpy.data.objects['Face'].data.shape_keys.key_blocks),'allowed':'face/hair meshes, new rigid details and reference palette; visible stock HairBack omitted'};target.write_text(json.dumps(report,indent=2));print(json.dumps(report),flush=True);assert report['skin_hands_shoes_positions_uvs_weights_exact'];assert report['deformation_garments_exact'];assert report['rest_bones_unchanged'];assert report['face_keys']==125
