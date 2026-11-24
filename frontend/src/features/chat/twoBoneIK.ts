import * as THREE from 'three';
export interface TwoBoneSolution { elbow: THREE.Vector3; wrist: THREE.Vector3; reachable: boolean; bend: number }
/** Analytic two-link IK. Pole selects the elbow plane; limits are bend angles from straight. */
export function solveTwoBone(root: THREE.Vector3, target: THREE.Vector3, pole: THREE.Vector3,
  upper: number, lower: number, minBend = .08, maxBend = 2.6): TwoBoneSolution {
  if (![...root, ...target, ...pole, upper, lower].every(Number.isFinite) || upper <= 0 || lower <= 0)
    throw new Error('IK requires finite points and positive bone lengths');
  const delta = target.clone().sub(root), requested = delta.length();
  const direction = requested > 1e-8 ? delta.divideScalar(requested) : new THREE.Vector3(0, -1, 0);
  const distanceAt = (bend: number) => Math.sqrt(Math.max(1e-12, upper ** 2 + lower ** 2 + 2 * upper * lower * Math.cos(bend)));
  const distance = THREE.MathUtils.clamp(requested, distanceAt(maxBend), distanceAt(minBend));
  const across = pole.clone().sub(root).addScaledVector(direction, -pole.clone().sub(root).dot(direction));
  if (across.lengthSq() < 1e-10) {
    across.copy(Math.abs(direction.x) < .8 ? new THREE.Vector3(1, 0, 0) : new THREE.Vector3(0, 0, 1));
    across.addScaledVector(direction, -across.dot(direction));
  }
  across.normalize();
  const along = (upper ** 2 - lower ** 2 + distance ** 2) / (2 * distance);
  const height = Math.sqrt(Math.max(0, upper ** 2 - along ** 2));
  return { elbow: root.clone().addScaledVector(direction, along).addScaledVector(across, height),
    wrist: root.clone().addScaledVector(direction, distance), reachable: Math.abs(distance - requested) < 1e-6,
    bend: Math.acos(THREE.MathUtils.clamp((distance ** 2 - upper ** 2 - lower ** 2) / (2 * upper * lower), -1, 1)) };
}
function aim(bone: THREE.Object3D, child: THREE.Object3D, target: THREE.Vector3) {
  if (!bone.parent) return;
  const origin = bone.getWorldPosition(new THREE.Vector3());
  const from = child.getWorldPosition(new THREE.Vector3()).sub(origin).normalize();
  const to = target.clone().sub(origin).normalize();
  const rotation = new THREE.Quaternion().setFromUnitVectors(from, to).multiply(bone.getWorldQuaternion(new THREE.Quaternion()));
  bone.quaternion.copy(bone.parent.getWorldQuaternion(new THREE.Quaternion()).invert().multiply(rotation));
}
export function applyTwoBoneIK(upper: THREE.Object3D, lower: THREE.Object3D, hand: THREE.Object3D,
  target: THREE.Vector3, pole: THREE.Vector3, update: () => void) {
  update(); const origin = upper.getWorldPosition(new THREE.Vector3());
  const elbow = lower.getWorldPosition(new THREE.Vector3()), wrist = hand.getWorldPosition(new THREE.Vector3());
  const solution = solveTwoBone(origin, target, pole, origin.distanceTo(elbow), elbow.distanceTo(wrist));
  aim(upper, lower, solution.elbow); update(); aim(lower, hand, solution.wrist); update();
  return { ...solution, error: hand.getWorldPosition(new THREE.Vector3()).distanceTo(target) };
}
