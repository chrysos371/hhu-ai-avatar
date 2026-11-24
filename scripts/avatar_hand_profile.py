"""Export the checked rig's hinge axes as glTF extras, preserving its binary skin/morph buffers."""
import bpy,sys,pathlib,json,struct,importlib.util,hashlib,numpy as np
r=pathlib.Path('/data/Users/zyyh/runtime/blender-avatar');name=sys.argv[sys.argv.index('--')+1];run=r/'runs'/name;assert not (run/'hand-rig.json').exists();sys.path.insert(0,str(r/'addons'));bpy.ops.preferences.addon_enable(module='io_scene_vrm');bpy.ops.wm.open_mainfile(filepath=str(run/'character.blend'))
spec=importlib.util.spec_from_file_location('adapter',pathlib.Path.cwd()/'scripts/lida_hand_sparse_adapter.py');a=importlib.util.module_from_spec(spec);spec.loader.exec_module(a);m=a.mod;profile={'version':1,'space':'gltf-rest-axes','hands':{},'sourceBlendSHA':hashlib.sha256((run/'character.blend').read_bytes()).hexdigest()}
for side in ['left','right']:
 hand,names,axes,weights,model=m._pose_model(bpy.data.objects['Body'],bpy.data.objects['Armature'],m.read_bone_map(r/'runs/outfit-v4/hand-bones.json'),side,m.resolve_options({}));fist,_,_=m.fit_thumb(model,'fist');convert=lambda a:[-float(a[0]),float(a[2]),float(a[1])]
 profile['hands'][side]={'axes':{finger:[convert(axis) for axis in rows] for finger,rows in axes.items()},'fistThumb':list(fist),'opposeAxis':convert(hand['oppose_axis'])}
path=run/'character-web.vrm';blob=path.read_bytes();length,kind=struct.unpack_from('<II',blob,12);g=json.loads(blob[20:20+length]);assert g['asset']['version']=='2.0'
for node in g['nodes']:
 if any(node.get('name')==f'J_Bip_{side}_{finger}{k}' for side in ['L','R'] for finger in m.FINGERS for k in [1,2,3]):assert np.allclose(node.get('rotation',[0,0,0,1]),[0,0,0,1]),node['name']
g['scenes'][g.get('scene',0)].setdefault('extras',{})['hhuHandRig']=profile;encoded=json.dumps(g,separators=(',',':'),ensure_ascii=False).encode();encoded+=b' '*((-len(encoded))%4);tail=blob[20+length:];updated=struct.pack('<III',0x46546c67,2,20+len(encoded)+len(tail))+struct.pack('<II',len(encoded),kind)+encoded+tail;assert updated[20+len(encoded):]==tail;path.write_bytes(updated);(run/'hand-rig.json').write_text(json.dumps(profile,indent=2));print('Checked hinge frames embedded; binary mesh and morph chunks unchanged',flush=True)
