import * as THREE from 'three';
import { VRMUtils, type VRM, type VRMHumanBoneName } from '@pixiv/three-vrm';
import { VRMAnimation, VRMAnimationLoaderPlugin, createVRMAnimationClip } from '@pixiv/three-vrm-animation';
import { GLTFLoader } from 'three/addons/loaders/GLTFLoader.js';
import { applyTwoBoneIK } from './twoBoneIK';
export type StudyPose = 'rest' | 'book' | 'fist' | 'lean' | 'leg';
const instances = new WeakMap<VRM, AvatarMotion>();
const v = () => new THREE.Vector3();
const q = () => new THREE.Quaternion();
type Role = VRMHumanBoneName;
export class AvatarMotion {
  private mixer: THREE.AnimationMixer;
  private poseRoot = new THREE.Group();
  private poseNodes = new Map<Role, THREE.Object3D>();
  private base = new Map<Role, THREE.Quaternion>();
  private actions = new Map<string, THREE.AnimationAction>();
  private active: THREE.AnimationAction;
  private retiring: { action: THREE.AnimationAction; remaining: number }[] = [];
  private book: THREE.SkinnedMesh;
  private gripAxis: THREE.Vector3[];
  private dead = false;
  private loadRevision = 0;
  private ikError = 0;
  private time = 0;
  private gripPose = new Map<Role, THREE.Quaternion>();
  private gripAttached = false;
  private gripRelease = 0;
  private skirtBase?: THREE.Quaternion;
  private restLeg = new Map<string, THREE.Vector3>();
  mode: string = 'rest';
  constructor(private vrm: VRM) {
    this.book = vrm.scene.getObjectByName('Claude_Book') as THREE.SkinnedMesh;
    for (const role of Object.keys(vrm.humanoid.normalizedHumanBones) as Role[]) {
      const bone = this.node(role); if (bone && role !== 'head') this.base.set(role, bone.quaternion.clone());
    }
    for (const [role, rotation] of this.base) {
      const source = this.node(role)!; const proxy = new THREE.Object3D(); proxy.name = source.name;
      proxy.position.copy(source.position); proxy.quaternion.copy(rotation); this.poseRoot.add(proxy); this.poseNodes.set(role, proxy);
    }
    const headSource = this.node('head');
    if (headSource) { const proxy = new THREE.Object3D(); proxy.name = headSource.name; proxy.quaternion.copy(headSource.quaternion); this.poseRoot.add(proxy); this.poseNodes.set('head', proxy); }
    this.mixer = new THREE.AnimationMixer(this.poseRoot);
    const hipsInverse = this.node('hips')!.getWorldQuaternion(q()).invert();
    for (const side of ['left', 'right']) this.restLeg.set(side, this.point(side + 'LowerLeg').sub(this.point(side + 'UpperLeg')).normalize().applyQuaternion(hipsInverse));
    this.book.geometry.computeBoundingBox(); const size = this.book.geometry.boundingBox!.getSize(v());
    this.gripAxis = [new THREE.Vector3(1, 0, 0), new THREE.Vector3(0, 1, 0), new THREE.Vector3(0, 0, 1)]
      .sort((a, b) => b.dot(size) - a.dot(size));
    for (const mode of ['rest', 'book', 'fist', 'lean', 'leg'] as StudyPose[]) this.actions.set(mode, this.makeAction(mode));
    this.restore(); this.active = this.actions.get('rest')!; this.active.play(); this.mixer.update(0);
  }
  private node(role: string) { return this.vrm.humanoid.getNormalizedBoneNode(role as Role); }
  private point(role: string) { return this.node(role)?.getWorldPosition(v()) ?? v(); }
  private sync = () => { this.vrm.humanoid.update(); this.vrm.scene.updateMatrixWorld(true); };
  private restore() { for (const [role, rotation] of this.base) this.node(role)!.quaternion.copy(rotation); this.sync(); }
  private curlCheckedRig(side: 'left' | 'right', fist: boolean) {
    const profile = this.vrm.scene.userData.hhuHandRig;
    const hand = profile?.version === 1 && profile.space === 'gltf-rest-axes' ? profile.hands?.[side] : undefined;
    const fingers = ['Index', 'Middle', 'Ring', 'Little', 'Thumb'];
    if (!hand || !fingers.every(f => hand.axes?.[f]?.length === 3 && hand.axes[f].every((axis: number[]) => axis.length === 3 && axis.every(Number.isFinite) && Math.abs(Math.hypot(...axis) - 1) < .01))
      || !Array.isArray(hand.fistThumb) || hand.fistThumb.length !== 4 || !hand.fistThumb.every((n: number) => Number.isFinite(n) && n >= 0 && n <= 90)
      || !Array.isArray(hand.opposeAxis) || hand.opposeAxis.length !== 3 || !hand.opposeAxis.every(Number.isFinite) || Math.abs(Math.hypot(...hand.opposeAxis) - 1) > .01) return false;
    this.sync(); const orientation = this.vrm.humanoid.getRawBoneNode((side + 'Hand') as Role)!.getWorldQuaternion(q());
    for (const finger of fingers) {
      const parts = finger === 'Thumb' ? ['Metacarpal', 'Proximal', 'Distal'] : ['Proximal', 'Intermediate', 'Distal'];
      const bookThumb = Array.isArray(hand.bookThumb) && hand.bookThumb.length === 4 && hand.bookThumb.every((n: number) => Number.isFinite(n) && n >= 0 && n <= 90) ? hand.bookThumb : [22, 5, 5, 0];
      const angles = finger === 'Thumb' ? (fist ? hand.fistThumb : bookThumb) : (fist ? [85, 95, 60] : [{ Index: 70, Middle: 80, Ring: 78, Little: 68 }[finger as 'Index'] ?? 45, 70, 45]);
      const parentTurn = q();
      for (let i = 0; i < 3; i++) {
        const bone = this.node(side + finger + parts[i]); if (!bone?.parent) continue;
        const axis = new THREE.Vector3().fromArray(hand.axes[finger][i]).applyQuaternion(orientation).applyQuaternion(parentTurn);
        const turn = q().setFromAxisAngle(axis, THREE.MathUtils.degToRad(angles[i]));
        if (finger === 'Thumb' && i === 0 && angles[3]) {
          const oppose = new THREE.Vector3().fromArray(hand.opposeAxis).applyQuaternion(orientation);
          turn.premultiply(q().setFromAxisAngle(oppose, THREE.MathUtils.degToRad(angles[3])));
        }
        const world = turn.clone().multiply(bone.getWorldQuaternion(q()));
        bone.quaternion.copy(bone.parent.getWorldQuaternion(q()).invert().multiply(world)); this.sync(); parentTurn.premultiply(turn);
      }
    }
    return true;
  }
  private curl(side: 'left' | 'right', fist: boolean) {
    if (this.curlCheckedRig(side, fist)) return;
    this.sync(); const direction = this.point(side + 'MiddleProximal').sub(this.point(side + 'Hand')).normalize();
    const thumb = this.point(side + 'ThumbMetacarpal').sub(this.point(side + 'Hand'));
    thumb.addScaledVector(direction, -thumb.dot(direction)).normalize();
    const palm = (side === 'left' ? thumb.clone().cross(direction) : direction.clone().cross(thumb)).normalize().negate();
    for (const finger of ['Index', 'Middle', 'Ring', 'Little', 'Thumb']) {
      const parts = finger === 'Thumb' ? ['Metacarpal', 'Proximal', 'Distal'] : ['Proximal', 'Intermediate', 'Distal'];
      const start = this.point(side + finger + parts[0]);
      const along = this.point(side + finger + parts[1]).sub(start).normalize();
      const target = finger === 'Thumb' ? this.point(side + 'IndexProximal').sub(start).normalize().addScaledVector(palm, fist ? .7 : .1).normalize() : palm;
      const axis = along.cross(target).normalize();
      const angles = finger === 'Thumb' ? (fist ? [45, 45, 35] : [22, 5, 5]) : (fist ? [85, 95, 60] : [{ Index: 70, Middle: 80, Ring: 78, Little: 68 }[finger as 'Index'] ?? 45, 70, 45]);
      for (let i = 0; i < parts.length; i++) {
        const bone = this.node(side + finger + parts[i]); if (!bone?.parent) continue;
        const turn = q().setFromAxisAngle(axis, THREE.MathUtils.degToRad(angles[i]));
        const world = turn.multiply(bone.getWorldQuaternion(q()));
        bone.quaternion.copy(bone.parent.getWorldQuaternion(q()).invert().multiply(world)); this.sync();
      }
    }
  }
  private makeAction(mode: StudyPose) {
    this.restore();
    if (mode === 'book') { this.curl('left', false); for (const role of this.base.keys()) if (/^left(Thumb|Index|Middle|Ring|Little)/.test(role)) this.gripPose.set(role, this.node(role)!.quaternion.clone()); }
    if (mode === 'fist') { this.curl('left', true); this.curl('right', true); }
    if (mode === 'lean') { this.node('spine')!.rotation.x -= .22; this.node('chest')!.rotation.x -= .10; }
    if (mode === 'leg') { this.node('leftUpperLeg')!.rotation.x -= .45; this.node('leftLowerLeg')!.rotation.x += .5; }
    // Project-authored standard humanoid tracks; conversion handles VRM 0/1 coordinates.
    const animation = new VRMAnimation(); animation.duration = 4;
    for (const role of this.base.keys()) {
      const rotation = this.node(role)!.quaternion.clone(), values: number[] = [];
      for (let i = 0; i < 5; i++) {
        const value = rotation.clone();
        if (role === 'upperChest' && mode === 'rest') value.multiply(q().setFromAxisAngle(new THREE.Vector3(1, 0, 0), Math.sin(i * Math.PI / 2) * .008));
        const a = value.toArray(); if (this.vrm.meta.metaVersion === '0') { a[0] *= -1; a[2] *= -1; } values.push(...a);
      }
      animation.humanoidTracks.rotation.set(role, new THREE.QuaternionKeyframeTrack(role, [0, 1, 2, 3, 4], values));
    }
    const clip = createVRMAnimationClip(animation, this.vrm); clip.name = `authored-${mode}`;
    return this.mixer.clipAction(clip);
  }
  play(mode: StudyPose) {
    if (this.dead) return; this.loadRevision++; if (this.mode === mode) return;
    this.switchAction(mode, this.actions.get(mode)!);
  }
  private switchAction(mode: string, action: THREE.AnimationAction) {
    this.retiring = this.retiring.filter(entry => entry.action !== action);
    const previous = this.active;
    action.reset().setEffectiveTimeScale(1).setEffectiveWeight(1).play();
    previous.crossFadeTo(action, .35, false); this.retiring.push({ action: previous, remaining: .36 });
    this.active = action; this.mode = mode;
  }
  async importVRMA(bytes: ArrayBuffer) {
    if (bytes.byteLength > 25 * 1024 * 1024) throw new Error('VRMA exceeds 25 MB');
    const revision = ++this.loadRevision;
    const loader = new GLTFLoader(); loader.register(parser => new VRMAnimationLoaderPlugin(parser));
    loader.manager.setURLModifier(url => { if (!url.startsWith('data:') && !url.startsWith('blob:')) throw new Error('Motion must embed its resources'); return url; });
    const gltf = await loader.parseAsync(bytes, '');
    const animation = gltf.userData.vrmAnimations?.[0] as VRMAnimation | undefined;
    if (!animation) { VRMUtils.deepDispose(gltf.scene); throw new Error('No humanoid VRMA animation'); }
    if (this.dead || revision !== this.loadRevision) { VRMUtils.deepDispose(gltf.scene); return; }
    const clip = createVRMAnimationClip(animation, this.vrm);
    const names = new Set([...this.poseNodes.values()].map(n => n.name));
    VRMUtils.deepDispose(gltf.scene);
    clip.tracks = clip.tracks.filter(track => names.has(track.name.split('.')[0]));
    if (!clip.tracks.length) throw new Error('VRMA has no supported body tracks'); clip.name = 'imported-vrma';
    const previous = this.actions.get('imported'); if (previous && previous !== this.active) this.mixer.uncacheAction(previous.getClip());
    const action = this.mixer.clipAction(clip); this.actions.set('imported', action); this.switchAction('imported', action);
  }
  private propPoint(point: THREE.Vector3) { return this.book.localToWorld(this.book.applyBoneTransform(0, point.clone())); }
  private faceBookForward(weight: number) {
    const hand = this.node('leftHand'); if (!hand?.parent) return;
    const center = this.book.geometry.boundingBox!.getCenter(v()), c = this.propPoint(center);
    const width = this.propPoint(center.clone().add(this.gripAxis[0])).sub(c).normalize();
    const height = this.propPoint(center.clone().add(this.gripAxis[1])).sub(c).normalize();
    const normal = width.clone().cross(height).normalize(); height.copy(normal).cross(width).normalize();
    const turn = q().setFromRotationMatrix(new THREE.Matrix4().makeBasis(width, height, normal)).invert();
    const desired = turn.multiply(hand.getWorldQuaternion(q()));
    desired.premultiply(hand.parent.getWorldQuaternion(q()).invert());
    // A prop-facing goal must not fold the wrist to face the camera.
    const rest = this.base.get('leftHand')!; const angle = rest.angleTo(desired);
    if (angle > THREE.MathUtils.degToRad(55)) desired.copy(rest.clone().slerp(desired, THREE.MathUtils.degToRad(55) / angle));
    hand.quaternion.slerp(desired, weight); this.sync();
  }
  update(delta: number) {
    if (this.dead) return;
    this.time += delta; this.mixer.update(delta);
    // Mixer owns proxies; procedural IK never feeds back into the mixer's cached constant tracks.
    for (const [role, proxy] of this.poseNodes) { if (role === 'head' && this.mode !== 'imported') continue; const bone = this.node(role)!; bone.quaternion.copy(proxy.quaternion); if (role === 'hips') bone.position.copy(proxy.position); }
    this.sync();
    const skirt = this.vrm.scene.getObjectByName('HHU_SkirtFront');
    if (skirt) {
      this.skirtBase ??= skirt.quaternion.clone();
      const side = (this.node('leftUpperLeg')?.rotation.x ?? 0) < (this.node('rightUpperLeg')?.rotation.x ?? 0) ? 'left' : 'right';
      const reference = this.restLeg.get(side)!.clone().applyQuaternion(this.node('hips')!.getWorldQuaternion(q()));
      const direction = this.point(side + 'LowerLeg').sub(this.point(side + 'UpperLeg')).normalize();
      const turn = q().setFromUnitVectors(reference, direction), angle = turn.angleTo(q());
      turn.copy(q().slerp(turn, .6 * Math.min(1, .8 / Math.max(angle, 1e-8))));
      const parent = skirt.parent!.getWorldQuaternion(q());
      skirt.quaternion.copy(parent.clone().invert().multiply(turn.multiply(parent.clone().multiply(this.skirtBase))));
      skirt.updateWorldMatrix(false, true);
    }
    for (const item of this.retiring) item.remaining -= delta;
    const done = this.retiring.filter(item => item.remaining <= 0);
    for (const item of done) { item.action.stop(); if (![...this.actions.values()].includes(item.action)) this.mixer.uncacheAction(item.action.getClip()); } this.retiring = this.retiring.filter(item => item.remaining > 0);
    const bookAction = this.actions.get('book')!; const bookWeight = bookAction.isRunning() ? bookAction.getEffectiveWeight() : 0;
    // Attach only after the closing hand reaches its grip. Keep that grip until detachment,
    // then blend fingers back to the destination clip; the prop never cuts through closing fingers.
    if (this.mode === 'book' && bookWeight > .98) this.gripAttached = true;
    if (this.gripAttached && bookWeight <= .001) { this.gripAttached = false; this.gripRelease = 1; }
    this.vrm.scene.traverse(object => { if (object.name.startsWith('Claude_Book')) object.visible = this.gripAttached && bookWeight > .001; });
    if (this.gripAttached || this.gripRelease > 0) {
      for (const [role, grip] of this.gripPose) {
        const bone = this.node(role)!;
        bone.quaternion.copy(grip.clone().slerp(bone.quaternion, this.gripAttached ? 0 : 1 - this.gripRelease));
      }
      this.sync(); this.gripRelease = Math.max(0, this.gripRelease - delta / .2);
    }
    if (bookWeight > .001) {
      const upper = this.node('leftUpperArm'), lower = this.node('leftLowerArm'), hand = this.node('leftHand');
      if (upper && lower && hand) {
        // The hand grip frame is fixed in the model. IK solves the arm; there is no angle enumeration.
        const head = this.point('head'); const target = new THREE.Vector3(.14, head.y - .28, .23);
        const current = this.point('leftHand'); target.lerpVectors(current, target, bookWeight);
        const pole = new THREE.Vector3(.45, head.y - .4, .05);
        const result = applyTwoBoneIK(upper, lower, hand, target, pole, this.sync); this.ikError = result.error;
        this.faceBookForward(bookWeight);
      }
    }
  }
  snapshotClips() { return [...this.actions.entries()].filter(([name]) => name !== 'imported').map(([name, action]) => ({ name, clip: THREE.AnimationClip.toJSON(action.getClip()) })); }
  report() { return { mode: this.mode, time: this.time, transitionActions: this.retiring.length,
    bookAttached: this.gripAttached, bookWeight: this.actions.get('book')!.isRunning() ? this.actions.get('book')!.getEffectiveWeight() : 0, ikErrorM: this.ikError,
    wristAngleDeg: THREE.MathUtils.radToDeg(this.base.get('leftHand')!.angleTo(this.node('leftHand')!.quaternion)),
    authoredClips: [...this.actions.keys()].filter(k => k !== 'imported'), source: 'project-authored VRMAnimation humanoid tracks + AnimationMixer; optional VRMA loader' }; }
  dispose() { this.dead = true; this.loadRevision++; this.mixer.stopAllAction(); this.mixer.uncacheRoot(this.poseRoot); }
}
export function studyMotion(vrm: VRM) {
  if (!vrm.scene.getObjectByName('Claude_Book')) return undefined;
  let controller = instances.get(vrm); if (!controller) { controller = new AvatarMotion(vrm); instances.set(vrm, controller); } return controller;
}
export function setStudyPose(vrm: VRM, pose: StudyPose) { studyMotion(vrm)?.play(pose); }
/** Small substeps preserve VRM spring state across action transitions and slow display frames. */
export function advanceAvatar(vrm: VRM, delta: number) {
  const controller = studyMotion(vrm); if (!controller) { vrm.update(delta); return; }
  const steps = Math.max(1, Math.ceil(Math.min(.1, delta) / (1 / 90)));
  for (let i = 0; i < steps; i++) { controller?.update(Math.min(.1, delta) / steps); vrm.update(Math.min(.1, delta) / steps); }
}
export function disposeStudyMotion(vrm: VRM) { instances.get(vrm)?.dispose(); instances.delete(vrm); }
