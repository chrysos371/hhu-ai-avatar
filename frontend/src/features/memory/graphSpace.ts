import type { MemoryGraphModel, Point } from './memoryGraph';

export type Point3 = Point & { z: number };
export type Orbit = { yaw: number; pitch: number };
export const INITIAL_ORBIT: Orbit = { yaw: .22, pitch: -.24 };
export const ORBIT_STEP = Math.PI / 12;

/** Orthographic camera: preserve actual depth while keeping labels readable. */
export function rotatePoint(p: Point3, orbit: Orbit): Point3 {
  const cy = Math.cos(orbit.yaw), sy = Math.sin(orbit.yaw);
  const cp = Math.cos(orbit.pitch), sp = Math.sin(orbit.pitch);
  const x = p.x * cy + p.z * sy, z = -p.x * sy + p.z * cy;
  return { x, y: p.y * cp - z * sp, z: p.y * sp + z * cp };
}

/** Move a world point in the camera plane, including after arbitrary rotation. */
export function cameraDeltaToWorld(delta: Point, orbit: Orbit): Point3 {
  const cy = Math.cos(orbit.yaw), sy = Math.sin(orbit.yaw);
  const cp = Math.cos(orbit.pitch), sp = Math.sin(orbit.pitch);
  return { x: delta.x * cy + delta.y * sp * sy, y: delta.y * cp, z: delta.x * sy - delta.y * sp * cy };
}

export function orbitBy(start: Orbit, dx: number, dy: number): Orbit {
  const wrap = (angle: number) => Math.atan2(Math.sin(angle), Math.cos(angle));
  return { yaw: wrap(start.yaw + dx), pitch: wrap(start.pitch + dy) };
}

export function spatializeLayout(graph: MemoryGraphModel, positions: Record<string, Point>, brain: boolean): Record<string, Point3> {
  return Object.fromEntries(graph.nodes.map(node => {
    const p = positions[node.id];
    let seed = 2166136261;
    for (const char of node.id) seed = Math.imul(seed ^ char.charCodeAt(0), 16777619);
    const envelope = brain ? Math.sqrt(Math.max(.08, 1 - ((p.x - (p.x < 0 ? -155 : 155)) / 220) ** 2 - ((p.y + 15) / 255) ** 2)) : 1;
    const z = node.kind === 'type' ? 0 : Math.sin((seed >>> 0) / 4294967296 * Math.PI * 2) * 145 * envelope;
    return [node.id, { ...p, z }];
  }));
}

/** Background geometry only, never counted or exposed as memory connections. */
export const BRAIN_CONTOURS = [-1, 1].flatMap(side => Array.from({ length: 22 }, (_, ring) => {
  const latitude = -.5 * Math.PI + (ring + 1) / 23 * Math.PI;
  const points = Array.from({ length: 101 }, (_, step) => {
    const t = step / 100 * Math.PI * 2;
    const fold = 1 + .025 * Math.sin(t * 5 + latitude * 6);
    return {
      x: side * (160 + Math.cos(latitude) * Math.cos(t) * 170 * fold),
      y: Math.sin(latitude) * 243 + Math.cos(latitude) * 7 * Math.sin(t * 5 + latitude * 4),
      z: Math.cos(latitude) * Math.sin(t) * 115,
    };
  });
  return { points, side, ring };
}));
