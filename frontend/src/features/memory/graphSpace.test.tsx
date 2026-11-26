import { BRAIN_CONTOURS, cameraDeltaToWorld, orbitBy, rotatePoint, spatializeLayout } from './graphSpace';
import { buildMemoryGraph, DEMO_MEMORIES, layoutMemoryGraph } from './memoryGraph';
it('rotates actual depth around horizontal and vertical axes, including full turns', () => {
  const p={x:10,y:20,z:30};
  const side=rotatePoint(p,{yaw:Math.PI/2,pitch:0});
  expect(side.x).toBeCloseTo(30);expect(side.z).toBeCloseTo(-10);expect(side.y).toBeCloseTo(20);
  const top=rotatePoint(p,{yaw:0,pitch:Math.PI/2});
  expect(top.y).toBeCloseTo(-30);expect(top.z).toBeCloseTo(20);
  const full=rotatePoint(p,{yaw:2*Math.PI,pitch:2*Math.PI});
  expect(full.x).toBeCloseTo(p.x);expect(full.y).toBeCloseTo(p.y);expect(full.z).toBeCloseTo(p.z);
});
it('preserves camera depth when dragging a point after arbitrary rotation', () => {
  for(const orbit of [{yaw:0,pitch:0},{yaw:1.3,pitch:2.6},{yaw:-2,pitch:-1}]){
    const delta=rotatePoint(cameraDeltaToWorld({x:35,y:-22},orbit),orbit);
    expect(delta.x).toBeCloseTo(35);expect(delta.y).toBeCloseTo(-22);expect(delta.z).toBeCloseTo(0);
    const wrapped=orbitBy(orbit,1000,-1000);
    expect(Math.abs(wrapped.yaw)).toBeLessThanOrEqual(Math.PI);expect(Math.abs(wrapped.pitch)).toBeLessThanOrEqual(Math.PI);
  }
});
it('gives memories a stable volume instead of flattening them into a card', () => {
  const graph=buildMemoryGraph(DEMO_MEMORIES),layout=layoutMemoryGraph(graph);
  const world=spatializeLayout(graph,layout,true);
  expect(world).toEqual(spatializeLayout(graph,layout,true));
  const side=Object.values(world).map(p=>rotatePoint(p,{yaw:Math.PI/2,pitch:0}));
  expect(Math.max(...side.map(p=>p.x))-Math.min(...side.map(p=>p.x))).toBeGreaterThan(100);
  expect(BRAIN_CONTOURS.every(c=>c.points.every(p=>Number.isFinite(p.z)))).toBe(true);
});
