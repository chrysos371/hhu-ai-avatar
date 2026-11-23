"""Import a licensed base copy and inventory authoring data before edits."""
import bpy,sys,pathlib,json
root=pathlib.Path('/data/Users/zyyh/runtime/blender-avatar')
sys.path.insert(0,str(root/'addons'));bpy.ops.preferences.addon_enable(module='io_scene_vrm')
bpy.ops.object.select_all(action='SELECT');bpy.ops.object.delete(use_global=False)
bpy.ops.import_scene.vrm(filepath=str(root/'base-female.vrm'))
info={'blender':bpy.app.version_string,'objects':[],'materials':[]}
for o in bpy.data.objects:
 item={'name':o.name,'type':o.type,'location':list(o.location)}
 if o.type=='MESH':item.update(vertices=len(o.data.vertices),materials=[m.name if m else None for m in o.data.materials],bounds=[list(min(v.co[i] for v in o.data.vertices) for i in range(3)),list(max(v.co[i] for v in o.data.vertices) for i in range(3))],shape_keys=[k.name for k in o.data.shape_keys.key_blocks] if o.data.shape_keys else [])
 if o.type=='ARMATURE':item['bones']=[{'name':b.name,'head':list(b.head_local),'tail':list(b.tail_local)} for b in o.data.bones]
 info['objects'].append(item)
for m in bpy.data.materials:
 info['materials'].append({'name':m.name,'images':[n.image.name for n in m.node_tree.nodes if n.type=='TEX_IMAGE' and n.image] if m.use_nodes else [],'mtoon':m.vrm_addon_extension.mtoon1.enabled})
bpy.ops.wm.save_as_mainfile(filepath=str(root/'base.blend'))
(root/'base-inventory.json').write_text(json.dumps(info,ensure_ascii=False,indent=2))
print('BASE_READY',[(x['name'],x['type']) for x in info['objects']])
