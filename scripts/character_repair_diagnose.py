import bpy,numpy as np,pathlib,json,sys
root=pathlib.Path('/data/Users/zyyh/runtime/blender-avatar');out=root/'runs/repair-diagnosis';out.mkdir(exist_ok=False)
sys.path.insert(0,str(root/'addons'));bpy.ops.preferences.addon_enable(module='io_scene_vrm');bpy.ops.wm.open_mainfile(filepath=str(root/'runs/outfit-v4/character.blend'))
o=bpy.data.objects['Face'];m=o.data;m.calc_loop_triangles();rest=np.array([v.co[:] for v in m.shape_keys.key_blocks[0].data]);tris=np.array([t.vertices[:] for t in m.loop_triangles]);keys={k.name:np.array([v.co[:] for v in k.data]) for k in m.shape_keys.key_blocks}
np.savez_compressed(out/'face.npz',rest=rest,triangles=tris,**keys)
rig=bpy.data.objects['Armature'];body=bpy.data.objects['Body'];report={'meshes':{},'bones':[]}
for mesh in [body,o,bpy.data.objects['Hair001']]:
 report['meshes'][mesh.name]={'world':[list(row) for row in mesh.matrix_world],'materials':[m.name for m in mesh.data.materials],'vertices':len(mesh.data.vertices),'polygons':len(mesh.data.polygons)}
for b in rig.data.bones:
 report['bones'].append({'name':b.name,'parent':b.parent.name if b.parent else None,'head':list(b.head_local),'tail':list(b.tail_local),'matrix':[list(row) for row in b.matrix_local]})
report['secondary']=json.loads((root/'base-gltf.json').read_text())['extensions']['VRM']['secondaryAnimation']
np.savez_compressed(out/'body.npz',world=np.array([body.matrix_world@v.co for v in body.data.vertices]),vertices=np.array([v.co[:] for v in body.data.vertices]))
(out/'inventory.json').write_text(json.dumps(report,indent=2))
print('DIAGNOSED',len(rest),len(tris),flush=True)
