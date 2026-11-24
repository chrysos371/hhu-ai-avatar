"""Local anatomical thumb correction; preserve non-thumb mesh, face, materials and wrist joints."""
import bpy,sys,pathlib,importlib.util,json,numpy as np,math
from mathutils import Vector,Matrix
r=pathlib.Path('/data/Users/zyyh/runtime/blender-avatar');args=sys.argv[sys.argv.index('--')+1:];out=r/'runs'/args[0];out.mkdir(exist_ok=False)
sys.path.insert(0,str(r/'addons'));bpy.ops.preferences.addon_enable(module='io_scene_vrm');bpy.ops.wm.open_mainfile(filepath=str(r/'runs/motion-v21/character.blend'))
rig=bpy.data.objects['Armature'];body=bpy.data.objects['Body'];angle=math.radians(float(args[1]));scale=float(args[2]);report={};changes={}
def world(o):
 return world(o.parent)@o.matrix_parent_inverse@o.matrix_basis if o.parent else o.matrix_basis.copy()
for side in ['L','R']:
 names=[f'J_Bip_{side}_Thumb{k}' for k in [1,2,3]];root=rig.data.bones[names[0]].head_local.copy();back=Vector((0,0,1));rotation=Matrix.Rotation(angle*(1 if side=='L' else -1),3,back);linear=rotation*scale;shift=Vector(tuple(float(x)*.001 for x in args[3:6])) if len(args)>=6 else Vector();shift.x*=1 if side=='L' else -1
 def deform(o):
  to_arm=world(rig).inverted()@world(o);to_local=to_arm.inverted();group={g.index for g in o.vertex_groups if g.name in names};changed=[];maxdelta=0.
  for v in o.data.vertices:
   weight=sum(g.weight for g in v.groups if g.group in group)
   if weight<1e-7:continue
   p=to_arm@v.co;target=root+linear@(p-root)+shift;delta=(target-p)*weight;v.co=to_local@(p+delta);changed.append(v.index);maxdelta=max(maxdelta,delta.length)
  return {'changed_vertices':changed,'max_displacement_m':maxdelta}
 report[side]={'rotation_degrees':float(args[1]),'length_scale':scale,'base_shift_m':list(shift),'Body':deform(body),'authoring_backup':deform(bpy.data.objects['HHU_CoveredBody_AuthoringBackup'])}
 changes[side]=[(n,root+linear@(rig.data.bones[n].head_local-root)+shift,root+linear@(rig.data.bones[n].tail_local-root)+shift,rotation@(rig.data.bones[n].matrix_local.to_3x3()@Vector((0,0,1)))) for n in names]
bpy.context.view_layer.objects.active=rig;rig.select_set(True);bpy.ops.object.mode_set(mode='EDIT')
for side,rows in changes.items():
 for name,head,tail,z in rows:
  bone=rig.data.edit_bones[name];bone.use_connect=False;bone.head=head;bone.tail=tail;bone.align_roll(z)
bpy.ops.object.mode_set(mode='OBJECT');rig.data.vrm_addon_extension.vrm0.meta.version=args[0];bpy.ops.wm.save_as_mainfile(filepath=str(out/'character.blend'))
(out/'humanoid-map.json').write_bytes((r/'runs/motion-v21/humanoid-map.json').read_bytes());(out/'thumb-structure.json').write_text(json.dumps(report,indent=2));print(json.dumps({s:{k:v for k,v in d.items() if k not in ['Body','authoring_backup']}|{'max_delta':d['Body']['max_displacement_m']} for s,d in report.items()}),flush=True)
