import { advanceAvatar, disposeStudyMotion } from './avatarMotion';
import * as THREE from 'three';
import { GLTFLoader } from 'three/addons/loaders/GLTFLoader.js';
import { VRMLoaderPlugin, VRMUtils, type VRM } from '@pixiv/three-vrm';
import defaultModelUrl from '../../assets/avatars/AvatarSample_B.vrm?url';
import { setStudyPose } from './studyPose';
import { avatarPose, type AvatarPoseInput } from './avatarPose';

export type RendererStatus = 'loading' | 'ready' | 'fallback' | 'lost';
export type AvatarRig = { present: (input: AvatarPoseInput) => void; dispose: () => void };

/** Select the arm rotation that lowers each hand in the loaded model's coordinate frame. */
export function relaxAvatarArms(vrm: VRM) {
  // Preserve the existing VRM1 setup; its spring solver needs no extra zero-time updates.
  if (vrm.meta?.metaVersion !== '0') {
    for (const [name, angle] of [['leftUpperArm', -1.15], ['rightUpperArm', 1.15]] as const) {
      const arm = vrm.humanoid.getNormalizedBoneNode(name);
      if (arm) arm.rotation.z = angle;
    }
    return;
  }
  for (const [name, handName, angle] of [
    ['leftUpperArm', 'leftHand', -1.15], ['rightUpperArm', 'rightHand', 1.15],
  ] as const) {
    const arm = vrm.humanoid.getNormalizedBoneNode(name);
    const hand = vrm.humanoid.getRawBoneNode(handName);
    if (!arm) continue;
    arm.rotation.z = angle;
    vrm.update(0); vrm.scene.updateMatrixWorld(true);
    if (!hand) continue;
    const firstY = hand.getWorldPosition(new THREE.Vector3()).y;
    arm.rotation.z = -angle;
    vrm.update(0); vrm.scene.updateMatrixWorld(true);
    const otherY = hand.getWorldPosition(new THREE.Vector3()).y;
    if (firstY <= otherY) arm.rotation.z = angle;
  }
  vrm.update(0);
}

/** Keep expression bindings while sharing repeated skeleton work and compacting morph buffers. */
export function optimizeAvatar(vrm: VRM) {
  VRMUtils.removeUnnecessaryVertices(vrm.scene);
  VRMUtils.combineMorphs(vrm);
  VRMUtils.combineSkeletons(vrm.scene);
}

/** Use a cheaper cel shader for this study on an explicitly detected software rasterizer. */
export function configureStudyMaterials(vrm: VRM, renderer: THREE.WebGLRenderer) {
  const gl = renderer.getContext();
  const debug = gl.getExtension('WEBGL_debug_renderer_info');
  const device = debug ? String(gl.getParameter(debug.UNMASKED_RENDERER_WEBGL)) : '';
  const study = vrm.scene.getObjectByName('Claude_Book');
  if (!study || !/swiftshader|llvmpipe|softpipe|software rasterizer/i.test(device)) {
    renderer.domElement.dataset.renderProfile = 'mtoon';
    return () => {};
  }
  const converted = new Map<THREE.Material, THREE.MeshToonMaterial>();
  type ToonSource = THREE.Material & { isOutline?: boolean; color?: THREE.Color; map?: THREE.Texture | null };
  vrm.scene.traverse(object => {
    if (!(object instanceof THREE.Mesh)) return;
    const sources = (Array.isArray(object.material) ? object.material : [object.material]) as ToonSource[];
    // Keep the original facial shader for eyelids, eyes and soft skin shading.
    if (sources.some(material => /Face_|Eye/.test(material.name))) return;
    if (sources.every(material => material.isOutline)) { object.visible = false; return; }
    // MToon outlines are extra geometry groups on the SAME mesh, not separate meshes.
    const sourceIndices = sources.flatMap((material, index) => material.isOutline ? [] : [index]);
    if (Array.isArray(object.material)) {
      const geometry = object.geometry as THREE.BufferGeometry;
      const groups = geometry.groups.filter(group => sourceIndices.includes(group.materialIndex ?? 0));
      geometry.clearGroups();
      for (const group of groups) geometry.addGroup(group.start, group.count, sourceIndices.indexOf(group.materialIndex ?? 0));
    }
    const materials = sourceIndices.map(index => {
      const source = sources[index];
      if (!converted.has(source)) {
        const material = new THREE.MeshToonMaterial({ map: source.map ?? null,
          transparent: source.transparent, alphaTest: source.alphaTest,
          opacity: source.opacity, side: source.side, depthWrite: source.depthWrite });
        if (source.color) material.color = source.color;
        converted.set(source, material);
      }
      return converted.get(source)!;
    });
    object.material = Array.isArray(object.material) ? materials : materials[0];
  });
  renderer.domElement.dataset.renderProfile = 'software-toon-face-mtoon';
  // New materials/textures are released by deepDispose; release replaced shader programs too.
  return () => { for (const source of converted.keys()) source.dispose(); };
}

/** Local, pinned VRoid model; see assets/avatars/README.md for its separate licence. */
export function createAvatarRig(host: HTMLElement, initial: AvatarPoseInput,
  onStatus: (status: RendererStatus) => void, modelUrl = defaultModelUrl): AvatarRig {
  const renderer = new THREE.WebGLRenderer({ alpha: true, antialias: true, powerPreference: 'low-power' });
  renderer.setClearColor(0x11182c, 0);
  renderer.setPixelRatio(Math.min(2, Math.max(1, window.devicePixelRatio || 1)));
  renderer.outputColorSpace = THREE.SRGBColorSpace;
  const canvas = renderer.domElement;
  canvas.setAttribute('aria-hidden', 'true');
  canvas.style.width = canvas.style.height = '100%';
  canvas.style.display = 'block';
  const scene = new THREE.Scene();
  const camera = new THREE.OrthographicCamera(-.5, .5, .37, -.37, .1, 20);
  const ambient = new THREE.HemisphereLight(0xfff6ff, 0x8d9fbd, 2.2);
  const key = new THREE.DirectionalLight(0xfff4ed, 2.1); key.position.set(1, 3, 4);
  scene.add(ambient, key);
  const controller = new AbortController();
  const reduceMotion = window.matchMedia?.('(prefers-reduced-motion: reduce)').matches ?? false;
  let disposed = false, lost = false, current = initial;
  let vrm: VRM | null = null, head: THREE.Object3D | null = null;
  let disposeSourceMaterials = () => {};
  let restHead = new THREE.Quaternion();
  let observer: ResizeObserver | null = null, animation = 0, previous = 0;
  const started = performance.now();
  let frameIntervals = 0, frameSamples = 0, softwareScale = 1;

  function draw(now: number) {
    if (disposed || lost || !vrm) return;
    const delta = previous ? Math.min(.05, Math.max(0, (now - previous) / 1000)) : 0;
    if (previous && canvas.dataset.renderProfile?.startsWith('software-')) {
      frameIntervals += now - previous; frameSamples++;
      if (frameSamples >= 30) {
        if (frameIntervals / frameSamples > 45 && softwareScale > .8) {
          softwareScale = Math.max(.8, softwareScale - .1);
          renderer.setPixelRatio(softwareScale);
          renderer.setSize(Math.max(1, host.clientWidth), Math.max(1, host.clientHeight), false);
        }
        frameIntervals = 0; frameSamples = 0;
      }
    }
    previous = now;
    const elapsed = (now - started) / 1000;
    const pose = avatarPose(current);
    const expressions = vrm.expressionManager;
    // Mouth values depend only on supplied audio frames, including pause/seek.
    for (const name of ['aa', 'ih', 'ou', 'ee', 'oh']) expressions?.setValue(name, 0);
    const vowel = current.mouth?.vowel;
    const viseme = vowel === 'i' ? 'ih' : vowel === 'u' ? 'ou' : vowel === 'e' ? 'ee' : vowel === 'o' ? 'oh' : 'aa';
    expressions?.setValue(viseme, pose.open);
    const valence = Number.isFinite(current.valence) ? Math.max(-1, Math.min(1, current.valence ?? 0)) : 0;
    expressions?.setValue('happy', Math.max(0, valence) * .3);
    expressions?.setValue('sad', Math.max(0, -valence) * .22);
    const blinkPhase = elapsed % 4.8;
    expressions?.setValue('blink', reduceMotion ? 0 : Math.max(0, 1 - Math.abs(blinkPhase - 4.5) / .1));
    if (head) {
      const idle = reduceMotion ? 0 : Math.sin(elapsed * .7) * .018;
      head.quaternion.copy(restHead).multiply(new THREE.Quaternion().setFromEuler(
        new THREE.Euler(idle * .4, idle, pose.headRoll + idle * .35)));
    }
    advanceAvatar(vrm, delta);
    try {
      renderer.render(scene, camera);
      canvas.dataset.renderCount = String(renderer.info.render.frame);
      canvas.dataset.pixelRatio = String(renderer.getPixelRatio());
      canvas.dataset.drawCalls = String(renderer.info.render.calls);
      canvas.dataset.triangles = String(renderer.info.render.triangles);
      canvas.dataset.mediaTime = String(pose.mediaTime);
      canvas.dataset.mouthOpen = pose.open.toFixed(3);
      canvas.dataset.viseme = viseme;
      canvas.dataset.model = modelUrl === defaultModelUrl ? 'AvatarSample_B' : 'imported-vrm';
    } catch { lost = true; onStatus('fallback'); }
  }
  function tick(now: number) {
    animation = 0;
    if (disposed || lost) return;
    draw(now);
    if (!lost) animation = requestAnimationFrame(tick);
  }
  function present(input: AvatarPoseInput) {
    // The single animation loop consumes the newest audio frame on the next display tick.
    current = input;
  }
  function resize() {
    if (disposed) return;
    const width = Math.max(1, Math.min(4096, host.clientWidth || 300));
    const height = Math.max(1, Math.min(4096, host.clientHeight || 360));
    camera.left = -.37 * width / height; camera.right = -camera.left;
    camera.updateProjectionMatrix(); renderer.setSize(width, height, false);
    draw(performance.now());
  }
  function contextLost(event: Event) {
    event.preventDefault(); lost = true; cancelAnimationFrame(animation); animation = 0;
    if (!disposed) onStatus('lost');
  }
  function contextRestored() {
    if (disposed) return;
    lost = false; previous = 0; draw(performance.now());
    if (!lost && vrm) { onStatus('ready'); if (!animation) animation = requestAnimationFrame(tick); }
  }
  function dispose() {
    if (disposed) return;
    disposed = true; controller.abort(); cancelAnimationFrame(animation); animation = 0;
    observer?.disconnect(); window.removeEventListener('resize', resize);
    canvas.removeEventListener('webglcontextlost', contextLost);
    canvas.removeEventListener('webglcontextrestored', contextRestored);
    if (vrm) { disposeStudyMotion(vrm); scene.remove(vrm.scene); VRMUtils.deepDispose(vrm.scene); disposeSourceMaterials(); vrm = null; }
    renderer.dispose(); renderer.forceContextLoss(); canvas.dataset.disposed = 'true';
    canvas.remove();
  }
  try {
    host.appendChild(canvas);
    canvas.addEventListener('webglcontextlost', contextLost);
    canvas.addEventListener('webglcontextrestored', contextRestored);
    if (typeof ResizeObserver !== 'undefined') { observer = new ResizeObserver(resize); observer.observe(host); }
    else window.addEventListener('resize', resize);
    resize();
    const loader = new GLTFLoader(); loader.register(parser => new VRMLoaderPlugin(parser));
    loader.manager.setURLModifier(uri => {
      if (!uri.startsWith('blob:') && !uri.startsWith('data:image/')) throw new Error('External avatar resources are not supported');
      return uri;
    });
    void fetch(modelUrl, { signal: controller.signal }).then(response => {
      if (!response.ok) throw new Error('Avatar asset unavailable');
      return response.arrayBuffer();
    }).then(bytes => {
      if (disposed) return null;
      return loader.parseAsync(bytes, '');
    }).then(gltf => {
      if (!gltf) return;
      const loaded = gltf.userData.vrm as VRM | undefined;
      if (!loaded) { VRMUtils.deepDispose(gltf.scene); throw new Error('Invalid VRM asset'); }
      if (disposed) { VRMUtils.deepDispose(loaded.scene); return; }
      vrm = loaded; optimizeAvatar(vrm); disposeSourceMaterials = configureStudyMaterials(vrm, renderer);
      if (canvas.dataset.renderProfile?.startsWith('software-')) renderer.setPixelRatio(1);
      VRMUtils.rotateVRM0(vrm);
      relaxAvatarArms(vrm); setStudyPose(vrm, 'book');
      vrm.update(0); scene.add(vrm.scene); vrm.scene.updateMatrixWorld(true);
      head = vrm.humanoid.getNormalizedBoneNode('head');
      restHead = head?.quaternion.clone() ?? new THREE.Quaternion();
      const target = new THREE.Vector3(0, 1.4, 0);
      vrm.humanoid.getRawBoneNode('head')?.getWorldPosition(target);
      camera.position.set(0, target.y - .08, 3);
      camera.lookAt(0, target.y - .08, 0); resize();
      if (!lost) { onStatus('ready'); animation = requestAnimationFrame(tick); }
    }).catch(() => { if (!disposed) { lost = true; onStatus('fallback'); } });
    return { present, dispose };
  } catch (error) { dispose(); throw error; }
}
