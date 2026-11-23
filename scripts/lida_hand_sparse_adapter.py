# SPDX-License-Identifier: GPL-3.0-or-later
# License text: scripts/licenses/Lida-GPL-3.0-or-later.txt
# Upstream: https://github.com/Lida-V/3DCharaMakeSkills-Lida
# Adapter for Lida's GPL-3.0-or-later hand checker, copyright (C) 2026 Lida.
"""Fix a sparse-sampling empty-mean error; retain original pose checks and thresholds."""
import importlib.util,inspect,pathlib,sys
p=pathlib.Path('/data/Users/zyyh/skills/lida-avatar-workflow/scripts/lida_hand_rig.py');spec=importlib.util.spec_from_file_location('lida_hand_original',p);mod=importlib.util.module_from_spec(spec);spec.loader.exec_module(mod)
def branch_base(points,distance,branch,warnings):
 members=branch['members'];near=members[distance[members]<branch['web']+.08*branch['extent']]
 if not len(near):
  near=members[[distance[members].argmin()]]
  warnings.append('Sparse branch-base band has no vertex; used nearest geodesic sample (estimated base), unchanged joint/pose thresholds')
 return points[near].mean(0)
mod.branch_base=branch_base
old='base = [points[b["members"][distance[b["members"]] < b["web"] + 0.08 * b["extent"]]].mean(0) for b in branches]';source=inspect.getsource(mod.measure_hand);assert old in source;source=source.replace(old,'base = [branch_base(points, distance, b, warnings) for b in branches]');exec(compile(source,str(p)+'::sparse-adapter','exec'),mod.__dict__)
# For headless evidence use the CPU renderer, retaining the exact posed geometry.
render_source=inspect.getsource(mod.render_views).replace('scene.render.engine = \"BLENDER_WORKBENCH\"', 'scene.render.engine = \"CYCLES\"; scene.cycles.device = \"CPU\"; scene.cycles.samples = 4')
exec(compile(render_source,str(p)+'::cpu-review','exec'),mod.__dict__)
if __name__=='__main__':
 args=sys.argv[sys.argv.index('--')+1:] if '--' in sys.argv else sys.argv[1:];raise SystemExit(mod.main(args))
