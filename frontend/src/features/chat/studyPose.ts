import * as THREE from 'three';
import type { VRM, VRMHumanBoneName } from '@pixiv/three-vrm';
export type StudyPose = 'rest' | 'book' | 'fist' | 'lean' | 'leg';
const controllers = new WeakMap<VRM, (pose: StudyPose) => void>();
/** Study-specific prop pose; ordinary imported avatars keep their existing presentation. */
export function setStudyPose(vrm: VRM, pose: StudyPose) {
  if (!vrm.scene.getObjectByName('Claude_Book')) return;
  let apply = controllers.get(vrm);
  if (!apply) {
    const rest = new Map<THREE.Object3D, THREE.Quaternion>();
    for (const role of Object.keys(vrm.humanoid.normalizedHumanBones) as VRMHumanBoneName[]) {
      const bone = vrm.humanoid.getNormalizedBoneNode(role);
      if (bone) rest.set(bone, bone.quaternion.clone());
    }
    const update = () => { vrm.humanoid.update(); vrm.scene.updateMatrixWorld(true); };
    const node = (name: string) => vrm.humanoid.getNormalizedBoneNode(name as VRMHumanBoneName);
    const point = (name: string) => node(name)?.getWorldPosition(new THREE.Vector3()) ?? new THREE.Vector3();
    function curl(side: 'left' | 'right', fist: boolean) {
      update();
      const origin = point(side + 'Hand');
      const direction = point(side + 'MiddleProximal').sub(origin).normalize();
      const thumb = point(side + 'ThumbMetacarpal').sub(origin);
      thumb.addScaledVector(direction, -thumb.dot(direction)).normalize();
      const back = side === 'left' ? thumb.clone().cross(direction) : direction.clone().cross(thumb);
      const palm = back.normalize().negate();
      for (const finger of ['Index', 'Middle', 'Ring', 'Little', 'Thumb']) {
        const parts = finger === 'Thumb' ? ['Metacarpal', 'Proximal', 'Distal'] : ['Proximal', 'Intermediate', 'Distal'];
        const start = point(side + finger + parts[0]);
        const along = point(side + finger + parts[1]).sub(start).normalize();
        const target = finger === 'Thumb'
          ? point(side + (fist ? 'RingProximal' : 'IndexProximal')).sub(start).normalize().addScaledVector(palm, .4).normalize() : palm;
        const axis = along.clone().cross(target).normalize();
        const angles = finger === 'Thumb' ? (fist ? [50, 55, 40] : [8, 20, 15])
          : (fist ? [75, 85, 45] : [24, 32, 20]);
        for (let i = 0; i < parts.length; i++) {
          const bone = node(side + finger + parts[i]); if (!bone?.parent) continue;
          const world = bone.getWorldQuaternion(new THREE.Quaternion());
          const parent = bone.parent.getWorldQuaternion(new THREE.Quaternion()).invert();
          const turn = new THREE.Quaternion().setFromAxisAngle(axis, angles[i] * Math.PI / 180);
          bone.quaternion.copy(parent.multiply(turn.multiply(world))); update();
        }
      }
    }
    apply = (next: StudyPose) => {
      for (const [bone, rotation] of rest) bone.quaternion.copy(rotation);
      vrm.scene.traverse(object => { if (object.name.startsWith('Claude_Book')) object.visible = next === 'book'; });
      update();
      if (next === 'book') {
        const lower = node('leftLowerArm');
        if (lower) {
          const head = point('head'); const hand = node('leftHand'); const upper = node('leftUpperArm');
          const book = vrm.scene.getObjectByName('Claude_Book') as THREE.SkinnedMesh | undefined;
          if (hand?.parent && upper && book?.isSkinnedMesh) {
            book.geometry.computeBoundingBox(); const box = book.geometry.boundingBox!;
            const center = box.getCenter(new THREE.Vector3()); const size = box.getSize(new THREE.Vector3());
            const axes = [new THREE.Vector3(1, 0, 0), new THREE.Vector3(0, 1, 0), new THREE.Vector3(0, 0, 1)]
              .sort((a, b) => b.dot(size) - a.dot(size));
            const world = (p: THREE.Vector3) => book.localToWorld(book.applyBoneTransform(0, p.clone()));
            const faceForward = () => {
              const c = world(center);
              const w = world(center.clone().add(axes[0])).sub(c).normalize();
              const h = world(center.clone().add(axes[1])).sub(c).normalize();
              const n = w.clone().cross(h).normalize(); h.copy(n).cross(w).normalize();
              const basis = new THREE.Matrix4().makeBasis(w, h, n);
              const turn = new THREE.Quaternion().setFromRotationMatrix(basis).invert();
              turn.premultiply(new THREE.Quaternion().setFromAxisAngle(new THREE.Vector3(0, 1, 0), Math.PI));
              const rotation = turn.multiply(hand.getWorldQuaternion(new THREE.Quaternion()));
              hand.quaternion.copy(hand.parent!.getWorldQuaternion(new THREE.Quaternion()).invert().multiply(rotation));
              update();
            };
            const target = new THREE.Vector3(.08 * Math.sign(point('leftHand').x || 1), head.y - .28, .16);
            let cost = Infinity; const best = lower.quaternion.clone(), wrist = hand.quaternion.clone(), shoulder = upper.quaternion.clone();
            for (const z of [-2.7, -2.4, -2, -1.7, -1.4, -1.1, -.8, -.5, .5, .8, 1.1, 1.4, 1.7, 2, 2.4, 2.7]) {
              for (const shoulderX of [-.5, 0, .5]) for (const x of [-1.2, -.8, -.4, 0, .4, .8, 1.2]) {
                upper.rotation.x = shoulderX; lower.rotation.set(x, 0, z); update(); faceForward();
                const error = world(center).distanceToSquared(target);
                if (error < cost) { cost = error; best.copy(lower.quaternion); wrist.copy(hand.quaternion); shoulder.copy(upper.quaternion); }
              }
            }
            upper.quaternion.copy(shoulder); lower.quaternion.copy(best); hand.quaternion.copy(wrist); update(); curl('left', false);
          }
        }
      } else if (next === 'fist') { curl('left', true); curl('right', true); }
      else if (next === 'lean') { const spine = node('spine'); if (spine) spine.rotation.x = .35; }
      else if (next === 'leg') { const leg = node('leftUpperLeg'); if (leg) leg.rotation.x = -.55; }
      update(); vrm.springBoneManager?.reset();
    };
    controllers.set(vrm, apply);
  }
  apply(pose);
}
