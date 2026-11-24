import { deformationReport } from '../src/features/chat/avatarDeformation';
import { advanceAvatar, disposeStudyMotion, studyMotion } from '../src/features/chat/avatarMotion';
import { setStudyPose, type StudyPose } from '../src/features/chat/studyPose';
import * as THREE from 'three';
import { GLTFLoader } from 'three/addons/loaders/GLTFLoader.js';
import { OrbitControls } from 'three/addons/controls/OrbitControls.js';
import { VRMLoaderPlugin, VRMUtils } from '@pixiv/three-vrm';
import { createAvatarRig, relaxAvatarArms, optimizeAvatar, configureStudyMaterials } from '../src/features/chat/threeAvatar';
const host=document.querySelector<HTMLDivElement>('#model')!;
const renderer=new THREE.WebGLRenderer({antialias:true});renderer.setPixelRatio(Math.min(devicePixelRatio,1.5));renderer.outputColorSpace=THREE.SRGBColorSpace;host.append(renderer.domElement);
const scene=new THREE.Scene();scene.background=new THREE.Color(0x252c3d);scene.add(new THREE.HemisphereLight(0xfff6ff,0x8d9fbd,2.2));const key=new THREE.DirectionalLight(0xfff4ed,2.1);key.position.set(1,3,4);scene.add(key);
const camera=new THREE.PerspectiveCamera(32,1,.01,100);camera.position.set(0,.85,3.2);const controls=new OrbitControls(camera,renderer.domElement);controls.target.set(0,.85,0);controls.enableDamping=true;
const previewConfig=(window as any).__avatarPreview??{};
const fullTarget=new THREE.Vector3(0,.85,0),headTarget=new THREE.Vector3(0,1.46,0);
let fullDistance=3.2,headDistance=.75;
const status=document.querySelector('#status')!;const audio=document.querySelector<HTMLAudioElement>('audio')!;
let mode='neutral',vrm:any=null,head:any=null,previous=0,frames:any[]=[],animation=0,disposed=false;
const rest=new THREE.Quaternion();let disposeSourceMaterials=()=>{};
let lastStudyPose='';
let chatStatus=previewConfig.startFull?'inactive':'loading';let playOnReady=false;let rig:ReturnType<typeof createAvatarRig>|null=null;let showChat=true;let previousMouthKey='';
function setStage(chat:boolean){showChat=chat;document.querySelector<HTMLElement>('#model')!.parentElement!.hidden=chat;document.querySelector<HTMLElement>('#chat')!.parentElement!.hidden=!chat;if(chat&&!rig){rig=createAvatarRig(document.querySelector<HTMLElement>('#chat')!,{mouth:null},s=>{chatStatus=s;if(s==='ready'&&playOnReady){playOnReady=false;void audio.play()}},'/character.vrm');previousMouthKey=''}else if(!chat&&rig){rig.dispose();rig=null;chatStatus='inactive'}}
setStage(!previewConfig.startFull);document.querySelector('#show-model')!.addEventListener('click',()=>setStage(false));document.querySelector('#show-chat')!.addEventListener('click',()=>setStage(true));
const loader=new GLTFLoader();loader.register(parser=>new VRMLoaderPlugin(parser));
// Reproducible authoring cameras, independent of pointer movement and damping history.
const reviewVisibility=new Map<THREE.Object3D,boolean>();
function reviewCamera(role='full',view='front') {
 for(const [o,visible] of reviewVisibility)o.visible=visible;reviewVisibility.clear();
 controls.enableDamping=false;camera.up.set(0,1,0);
 if(role==='full'||role==='head') { const a=({front:0,side:Math.PI/2,back:Math.PI,oblique:Math.PI/4} as Record<string,number>)[view]??0;const target=role==='head'?headTarget:fullTarget,distance=role==='head'?headDistance:fullDistance;controls.target.copy(target);camera.position.copy(target).add(new THREE.Vector3(Math.sin(a)*distance,0,Math.cos(a)*distance)); }
 else if(vrm) {
  const side=role==='rightHand'?'right':'left';const point=(name:string)=>vrm.humanoid.getRawBoneNode(name).getWorldPosition(new THREE.Vector3());
  const wrist=point(role),along=point(side+'MiddleProximal').sub(wrist).normalize(),lateral=point(side+'ThumbMetacarpal').sub(wrist);lateral.addScaledVector(along,-lateral.dot(along)).normalize();
  const back=(side==='left'?lateral.clone().cross(along):along.clone().cross(lateral)).normalize();
  const direction=view==='palm'?back.clone().negate():view==='thumb'?lateral.clone().addScaledVector(back,.4).normalize():back;
  // Isolated palm diagnostic: the full context remains in back/thumb/full-body views.
  if(view==='palm')vrm.scene.traverse((o:THREE.Object3D)=>{if((o as THREE.Mesh).isMesh&&!o.name.startsWith('Body')){reviewVisibility.set(o,o.visible);o.visible=false;}});
  controls.target.copy(wrist).addScaledVector(along,.055);camera.position.copy(controls.target).addScaledVector(direction,.45);camera.up.copy(along);
 }
 controls.update();camera.updateProjectionMatrix();renderer.render(scene,camera);
 return {position:camera.position.toArray(),target:controls.target.toArray(),up:camera.up.toArray(),fov:camera.fov,isolatedPalm:view==='palm'};
}
const metrics:any={loaded:false,frames:0,chatStatus:'loading',mode:'neutral',audioFrames:0};(window as any).study={metrics,deformation:(hair=false)=>vrm?deformationReport(vrm,hair):undefined,manual:(enabled:boolean)=>{if(enabled){cancelAnimationFrame(animation);animation=0}else{previous=0;animation=requestAnimationFrame(tick)}},step:(dt:number)=>{if(vrm)advanceAvatar(vrm,dt)},render:()=>renderer.render(scene,camera),motion:()=>vrm?studyMotion(vrm):undefined,focus:(role:string)=>{if(!vrm)return;const bone=vrm.humanoid.getRawBoneNode(role);if(!bone)return;const p=bone.getWorldPosition(new THREE.Vector3());controls.target.copy(p);camera.position.copy(p).add(new THREE.Vector3(.16,.07,.40));controls.update();},apply:(s:string)=>mode=s,setStage:(s:string)=>setStage(s==='chat'),probe:()=>({ ...metrics,chatStatus,blink:vrm?.expressionManager.getValue('blink'),aa:vrm?.expressionManager.getValue('aa'),headYaw:head?.rotation.y,canvas:document.querySelector('#chat canvas')?.getAttribute('data-mouth-open')})};
new ResizeObserver(()=>{const w=host.clientWidth,h=host.clientHeight;renderer.setSize(w,h);camera.aspect=w/h;camera.updateProjectionMatrix()}).observe(host);
(window as any).study.reviewCamera=reviewCamera;
fetch('/character.vrm').then(r=>r.arrayBuffer()).then(b=>loader.parseAsync(b,'')).then(g=>{vrm=g.userData.vrm;optimizeAvatar(vrm);disposeSourceMaterials=configureStudyMaterials(vrm,renderer);(window as any).study.vrm=vrm;VRMUtils.rotateVRM0(vrm);scene.add(vrm.scene);head=vrm.humanoid.getNormalizedBoneNode('head');rest.copy(head.quaternion);relaxAvatarArms(vrm);vrm.update(0);vrm.scene.updateMatrixWorld(true);if(previewConfig.autoFit){const box=new THREE.Box3().setFromObject(vrm.scene),size=box.getSize(new THREE.Vector3());fullTarget.set(0,box.min.y+size.y*.5,0);fullDistance=Math.max(size.y,size.x)*.5/Math.tan(THREE.MathUtils.degToRad(camera.fov/2))*1.12;vrm.humanoid.getRawBoneNode('head')?.getWorldPosition(headTarget);headTarget.y+=size.y*.045;headDistance=size.y*.48;reviewCamera('full','front');}metrics.loaded=true;metrics.expressions=vrm.expressionManager.expressions.map((e:any)=>e.expressionName);metrics.bones=Object.keys(vrm.humanoid.rawHumanBones).length;status.textContent=previewConfig.label??'Blender 修复候选 · 可转动查看；对话预览使用现有口型渲染器';}).catch(e=>{status.textContent=String(e);metrics.error=String(e)});
fetch('/speech.json').then(r=>r.json()).then(d=>{frames=d.frames;metrics.audioFrames=frames.length;document.querySelector('#audio-note')!.textContent='实际朗读音频 · '+frames.length+' 个声学口型帧，按播放时间驱动';});
document.querySelectorAll<HTMLButtonElement>('[data-mode]').forEach(b=>b.onclick=()=>{playOnReady=false;audio.pause();mode=b.dataset.mode!;setStage(false);document.querySelectorAll('[data-mode]').forEach(x=>x.classList.toggle('selected',x===b))});
document.querySelector<HTMLButtonElement>('#play')!.onclick=()=>{mode='neutral';playOnReady=true;setStage(true);if(chatStatus==='ready'){playOnReady=false;void audio.play()}};
document.querySelectorAll<HTMLButtonElement>('[data-view]').forEach(b=>b.onclick=()=>{setStage(false);const a=Number(b.dataset.view);controls.target.copy(fullTarget);camera.position.copy(fullTarget).add(new THREE.Vector3(Math.sin(a)*fullDistance,0,Math.cos(a)*fullDistance));controls.update()});

function tick(t:number){if(disposed)return;animation=requestAnimationFrame(tick);const delta=previous?Math.min(.05,(t-previous)/1000):0;previous=t;metrics.frames++;metrics.mode=mode;metrics.audioTime=audio.currentTime;metrics.paused=audio.paused;
 let mouth:any=null;if(!audio.paused){for(const f of frames){if(f.time>audio.currentTime)break;mouth=f}}else if(mode==='mouth')mouth={time:0,mouth_open:.8,vowel:'a',energy:1};
 const mouthKey=JSON.stringify(mouth)+'|'+audio.paused;if(rig&&mouthKey!==previousMouthKey){rig.present({mouth,speaking:!audio.paused});previousMouthKey=mouthKey;}
 if(vrm&&!showChat){const nextPose:StudyPose=(['book','fist','lean','leg'].includes(mode)?mode:'rest') as StudyPose;if(mode!=='imported'&&nextPose!==lastStudyPose){setStudyPose(vrm,nextPose);lastStudyPose=nextPose;}const expr=vrm.expressionManager;for(const n of ['aa','ih','ou','ee','oh','blink'])expr.setValue(n,0);expr.setValue('blink',mode==='blink'?1:mode==='half-blink'?.5:0);if(mouth){const n=({a:'aa',i:'ih',u:'ou',e:'ee',o:'oh'} as any)[mouth.vowel]||'aa';expr.setValue(n,mouth.mouth_open)}head.quaternion.copy(rest).multiply(new THREE.Quaternion().setFromEuler(new THREE.Euler(0,mode==='turn'?.5:0,0)));advanceAvatar(vrm,delta);controls.update();if(!showChat)renderer.render(scene,camera);}metrics.mouth=mouth?.mouth_open??0;metrics.mediaTime=mouth?.time??null;}
animation=requestAnimationFrame(tick);
window.addEventListener('pagehide',()=>{disposed=true;cancelAnimationFrame(animation);audio.pause();rig?.dispose();controls.dispose();if(vrm){disposeStudyMotion(vrm);VRMUtils.deepDispose(vrm.scene)};disposeSourceMaterials();renderer.dispose();renderer.forceContextLoss()},{once:true});

document.querySelector<HTMLInputElement>('#motion-file')?.addEventListener('change',async event=>{const file=(event.target as HTMLInputElement).files?.[0];if(!file||!vrm)return;try{setStage(false);mode='imported';lastStudyPose='imported';await studyMotion(vrm)?.importVRMA(await file.arrayBuffer());status.textContent='已导入 VRMA 动作；点击自然可停止';}catch(e){status.textContent='动作导入失败：'+String(e)}});
