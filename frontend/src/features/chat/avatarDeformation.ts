import * as THREE from 'three';
import type { VRM } from '@pixiv/three-vrm';
const cache = new WeakMap<THREE.SkinnedMesh, { edges: [number, number][]; lengths: number[] }>();
function world(mesh: THREE.SkinnedMesh, index: number) {
  const p = new THREE.Vector3().fromBufferAttribute(mesh.geometry.getAttribute('position'), index);
  return mesh.localToWorld(mesh.applyBoneTransform(index, p));
}
function topology(mesh: THREE.SkinnedMesh) {
  let entry = cache.get(mesh); if (entry) return entry;
  const g = mesh.geometry, p = g.getAttribute('position'), indices = g.index;
  const count = indices?.count ?? p.count, pairs = new Map<string, [number, number]>();
  for (let i = 0; i < count; i += 3) {
    const tri = [0, 1, 2].map(k => indices ? indices.getX(i + k) : i + k);
    for (let k = 0; k < 3; k++) { const a = Math.min(tri[k], tri[(k + 1) % 3]), b = Math.max(tri[k], tri[(k + 1) % 3]); pairs.set(`${a}:${b}`, [a, b]); }
  }
  const edges = [...pairs.values()], lengths = edges.map(([a, b]) => new THREE.Vector3().fromBufferAttribute(p, a).distanceTo(new THREE.Vector3().fromBufferAttribute(p, b)));
  entry = { edges, lengths }; cache.set(mesh, entry); return entry;
}
/** Diagnostic only: inspect actual GPU input skinning in world space, not bone tips as mesh proxies. */
export function deformationReport(vrm: VRM, includeHair = false) {
  vrm.scene.updateMatrixWorld(true);
  const meshes: THREE.SkinnedMesh[] = []; vrm.scene.traverse(o => { if ((o as THREE.SkinnedMesh).isSkinnedMesh) meshes.push(o as THREE.SkinnedMesh); });
  const book = meshes.find(o => o.name === 'Claude_Book');
  const handIntegrity = { checkedVertices: 0, maxWristDistanceM: 0, escapedVertices: 0 };
  for (const body of meshes.filter(o => o.name.startsWith('Body'))) {
    const ids = body.geometry.getAttribute('skinIndex'), weights = body.geometry.getAttribute('skinWeight');
    for (let i = 0; i < ids.count; i++) {
      let owner = '', strongest = 0;
      for (let k = 0; k < 4; k++) if (weights.getComponent(i, k) > strongest) { strongest = weights.getComponent(i, k); owner = body.skeleton.bones[ids.getComponent(i, k)]?.name ?? ''; }
      const side = /J_Bip_([LR])_(Hand|Thumb|Index|Middle|Ring|Little)/.exec(owner); if (!side) continue;
      const wrist = vrm.humanoid.getRawBoneNode(side[1] === 'L' ? 'leftHand' : 'rightHand'); if (!wrist) continue;
      const distance = world(body, i).distanceTo(wrist.getWorldPosition(new THREE.Vector3()));
      handIntegrity.checkedVertices++; handIntegrity.maxWristDistanceM = Math.max(handIntegrity.maxWristDistanceM, distance); if (distance > .22) handIntegrity.escapedVertices++;
    }
  }
  const contact: Record<string, { nearestM: number; deepestM: number; vertices: number }> = {};
  let torsoPenetrationM = 0;
  if (book?.visible) {
    book.geometry.computeBoundingBox(); const box = book.geometry.boundingBox!.clone().expandByScalar(.003);
    const origin = book.localToWorld(book.applyBoneTransform(0, new THREE.Vector3()));
    const axes = [new THREE.Vector3(1, 0, 0), new THREE.Vector3(0, 1, 0), new THREE.Vector3(0, 0, 1)]
      .map(a => book.localToWorld(book.applyBoneTransform(0, a)).sub(origin));
    const inverse = new THREE.Matrix4().makeBasis(axes[0], axes[1], axes[2]).setPosition(origin).invert();
    const signedDistance = (p: THREE.Vector3) => {
      const x = p.applyMatrix4(inverse);
      if (box.containsPoint(x)) return -Math.min(x.x - box.min.x, box.max.x - x.x, x.y - box.min.y, box.max.y - x.y, x.z - box.min.z, box.max.z - x.z);
      return box.distanceToPoint(x);
    };
    for (const body of meshes.filter(o => o.name.startsWith('Body'))) {
      const ids = body.geometry.getAttribute('skinIndex'), weights = body.geometry.getAttribute('skinWeight');
      for (let i = 0; i < ids.count; i++) {
        let owner = '', strongest = 0;
        for (let k = 0; k < 4; k++) {
          const w = weights.getComponent(i, k), n = body.skeleton.bones[ids.getComponent(i, k)]?.name ?? '';
          if (w > strongest) { strongest = w; owner = n; }
        }
        const hand = /J_Bip_L_(Hand|Thumb|Index|Middle|Ring|Little)/.exec(owner);
        if (hand) {
          const d = signedDistance(world(body, i)), key = hand[1].replace(/[0-9]/g, '');
          const row = contact[key] ??= { nearestM: Infinity, deepestM: 0, vertices: 0 };
          row.nearestM = Math.min(row.nearestM, Math.abs(d)); row.deepestM = Math.max(row.deepestM, -d); row.vertices++;
        } else if (/Spine|Chest|Hips/.test(owner)) torsoPenetrationM = Math.max(torsoPenetrationM, -signedDistance(world(body, i)));
      }
    }
  }
  const garments: Record<string, { stretchedEdges: number; maxStretch: number; vertices: number }> = {};
  for (const mesh of meshes.filter(o => /Sleeve|Blouse|Corset|Dress|Apron|ShoulderYoke/.test(o.name))) {
    const { edges, lengths } = topology(mesh), positions = Array.from({ length: mesh.geometry.getAttribute('position').count }, (_, i) => world(mesh, i));
    let stretchedEdges = 0, maxStretch = 1;
    edges.forEach(([a, b], i) => { const d = positions[a].distanceTo(positions[b]), rest = lengths[i]; if (rest > .001) maxStretch = Math.max(maxStretch, d / rest); if (d > rest * 1.5 && d - rest > .003) stretchedEdges++; });
    garments[mesh.name] = { stretchedEdges, maxStretch, vertices: positions.length };
  }
  const hair = { checkedVertices: 0, penetratedVertices: 0, maxPenetrationM: 0, colliderCount: 0 };
  if (includeHair) {
    const colliders = new Set([...(vrm.springBoneManager?.joints ?? [])].flatMap(joint => joint.colliderGroups.flatMap(group => group.colliders)));
    hair.colliderCount = colliders.size;
    for (const mesh of meshes.filter(o => o.name.startsWith('Hair001'))) {
      const p = mesh.geometry.getAttribute('position');
      for (let i = 0; i < p.count; i++) {
        if (p.getY(i) >= 1.45) continue; // Rest scalp/root embedding is excluded explicitly.
        const point = world(mesh, i); let depth = 0; hair.checkedVertices++;
        for (const collider of colliders) depth = Math.max(depth, -collider.shape.calculateCollision(collider.colliderMatrix, point, 0, new THREE.Vector3()));
        if (depth > .001) hair.penetratedVertices++; hair.maxPenetrationM = Math.max(hair.maxPenetrationM, depth);
      }
    }
  }
  return { contact, torsoPenetrationM, garments, hair, handIntegrity, scope: 'actual skinned hand vertices vs rigid book OBB; torso vertices vs book; garment edge stretch. OBB is conservative, not full triangle collision.' };
}
