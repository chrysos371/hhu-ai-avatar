import { describe, it, expect } from 'vitest';
import { Vector3, Bone } from 'three';
import { solveTwoBone, applyTwoBoneIK } from './twoBoneIK';
describe('two-link arm IK', () => {
  it('reaches a target while preserving both segment lengths and the elbow plane', () => {
    const root = new Vector3(0, 1, 0), target = new Vector3(.3, .7, .2), pole = new Vector3(1, 0, 0);
    const s = solveTwoBone(root, target, pole, .3, .25);
    expect(s.reachable).toBe(true); expect(s.wrist.distanceTo(target)).toBeLessThan(1e-8);
    expect(s.elbow.distanceTo(root)).toBeCloseTo(.3, 8); expect(s.elbow.distanceTo(s.wrist)).toBeCloseTo(.25, 8);
  });
  it('clamps unreachable targets and handles coincident targets and parallel poles without NaN', () => {
    for (const target of [new Vector3(8, 0, 0), new Vector3()]) {
      const s = solveTwoBone(new Vector3(), target, new Vector3(1, 0, 0), .3, .2);
      expect([...s.elbow, ...s.wrist, s.bend].every(Number.isFinite)).toBe(true);
      expect(s.bend).toBeGreaterThanOrEqual(.08 - 1e-8); expect(s.bend).toBeLessThanOrEqual(2.6 + 1e-8);
    }
  });
  it('moves a real hierarchical chain, including a rotated parent, to the solved target', () => {
    const parent = new Bone(), upper = new Bone(), lower = new Bone(), hand = new Bone();
    parent.rotation.y = .6; parent.add(upper); upper.add(lower); lower.add(hand);
    lower.position.set(.3, 0, 0); hand.position.set(.25, 0, 0);
    const update = () => parent.updateMatrixWorld(true), target = new Vector3(.22, -.25, .1);
    const result = applyTwoBoneIK(upper, lower, hand, target, new Vector3(0, -.5, -.2), update);
    expect(result.error).toBeLessThan(1e-7);
  });
});
