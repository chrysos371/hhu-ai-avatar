"""Read-only art/structure diagnosis of the accepted, frozen avatar."""
import bpy,sys,pathlib,json,numpy as np
r=pathlib.Path('/data/Users/zyyh/runtime/blender-avatar');out=r/'runs/art-diagnosis';out.mkdir(exist_ok=False);sys.path.insert(0,str(r/'addons'));bpy.ops.preferences.addon_enable(module='io_scene_vrm');bpy.ops.wm.open_mainfile(filepath=str(r/'baselines/hand-20261124/current/character.blend'));report={'meshes':{},'face_materials':{},'materials':{}}
for o in bpy.data.objects:
 if o.type!='MESH':continue
 points=np.array([o.matrix_world@v.co for v in o.data.vertices]);report['meshes'][o.name]={'vertices':len(points),'world_bounds':[points.min(0).tolist(),points.max(0).tolist()],'matrix_world':[list(row) for row in o.matrix_world],'materials':[m.name for m in o.data.materials],'keys':len(o.data.shape_keys.key_blocks) if o.data.shape_keys else 0}
 if o.name=='Face':
  for index,mat in enumerate(o.data.materials):
   ids=sorted({i for p in o.data.polygons if p.material_index==index for i in p.vertices});q=points[ids];report['face_materials'][mat.name]={'ids':ids,'min':q.min(0).tolist(),'max':q.max(0).tolist(),'mean':q.mean(0).tolist()}
for mat in bpy.data.materials:
 mt=mat.vrm_addon_extension.mtoon1;report['materials'][mat.name]={'diffuse':list(mat.diffuse_color),'base_factor':list(mt.pbr_metallic_roughness.base_color_factor),'shade_factor':list(mt.extensions.vrmc_materials_mtoon.shade_color_factor),'images':[{'name':n.image.name,'size':list(n.image.size)} for n in mat.node_tree.nodes if n.type=='TEX_IMAGE' and n.image] if mat.node_tree else []}
(out/'inventory.json').write_text(json.dumps(report,indent=2));print('ART_INVENTORY',len(report['meshes']),len(report['materials']),flush=True)
