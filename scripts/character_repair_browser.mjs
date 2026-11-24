import {chromium} from '../frontend/node_modules/playwright-core/index.mjs';import fs from 'node:fs/promises';
const run=process.argv[2];if(!/^(repair|motion)-v[0-9]+$/.test(run||''))throw Error('explicit candidate required');
const suffix=process.argv[3];if(suffix&&!/^[a-z0-9-]+$/.test(suffix))throw Error('invalid evidence label');
const root=`/data/Users/zyyh/runtime/blender-avatar/runs/${run}${suffix?'/'+suffix:''}`;if(suffix)await fs.mkdir(root); 
try{await fs.access(`${root}/browser-check.json`);throw Error('report already exists')}catch(e){if(e.code!=='ENOENT')throw e}
const browser=await chromium.launch({headless:true,args:['--no-sandbox','--enable-unsafe-swiftshader']});
try{
 const page=await browser.newPage({viewport:{width:1280,height:1000}}),errors=[];page.on('pageerror',e=>errors.push(String(e)));
 await page.goto('http://127.0.0.1:18771/');await page.waitForFunction(()=>window.study?.probe().chatStatus==='ready'&&window.study.metrics.loaded,null,{timeout:120000});
 const states={};
 for(const [mode,label] of [['blink','闭眼'],['mouth','张嘴'],['book','持书'],['fist','握拳'],['lean','弯腰'],['leg','抬腿'],['turn','转头']]){
  await page.getByRole('button',{name:label,exact:true}).click();await page.waitForTimeout(500);
  states[mode]=await page.evaluate(()=>{const s=window.study,v=s.vrm,p=s.probe();const bones=['head','leftHand','rightHand','leftUpperLeg'];return {probe:p,bones:Object.fromEntries(bones.map(n=>{const b=v.humanoid.getRawBoneNode(n);return [n,b?b.getWorldPosition(b.position.clone()).toArray():null]})),springJoints:v.springBoneManager?.joints.size}});
  if(mode==='fist')await page.evaluate(()=>window.study.focus('leftHand'));
  await page.screenshot({path:`${root}/browser-${mode}.png`,fullPage:true});
  if(mode==='fist')await page.getByRole('button',{name:'正面',exact:true}).click();
 }
 await page.getByRole('button',{name:'自然',exact:true}).click();await page.waitForTimeout(300);
 const physics=await page.evaluate(()=>{
  const v=window.study.vrm,h=v.humanoid.getNormalizedBoneNode('head'),rest=h.quaternion.clone(),manager=v.springBoneManager,joints=[...manager.joints];const frames=[];let bad=0,maxDepth=0;
  for(let i=0;i<480;i++){
   const yaw=i<120?.35*Math.sin(i/120*Math.PI*4):0;h.quaternion.copy(rest);h.rotation.y+=yaw;v.update(1/60);v.scene.updateMatrixWorld(true);const points=[];
   for(const joint of joints){const tail=joint.initialLocalChildPosition.clone().applyMatrix4(joint.bone.matrixWorld);const xyz=tail.toArray();if(!xyz.every(Number.isFinite))bad++;points.push(xyz);for(const group of joint.colliderGroups)for(const c of group.colliders){const dist=c.shape.calculateCollision(c.colliderMatrix,tail,joint.settings.hitRadius,tail.clone());maxDepth=Math.max(maxDepth,-dist)}}
   frames.push(points);
  }
  const recent=frames.slice(-60),base=recent[0];let jitter=0,motion=0;
  for(const points of recent)for(let j=0;j<points.length;j++)jitter=Math.max(jitter,Math.hypot(...points[j].map((x,k)=>x-base[j][k])));
  for(const points of frames.slice(0,120))for(let j=0;j<points.length;j++)motion=Math.max(motion,Math.hypot(...points[j].map((x,k)=>x-frames[0][j][k])));
  h.quaternion.copy(rest);return {joints:joints.length,steps:480,dt:1/60,nonfinite:bad,maxPenetrationM:maxDepth,settlingLastSecondM:jitter,drivenMotionM:motion,note:'Actual Three VRM spring solver, 2 seconds driven yaw then 6 seconds free return, no reset at end'};
 });
 await page.getByRole('button',{name:'播放语音并驱动口型',exact:true}).click();await page.waitForFunction(()=>window.study.probe().chatStatus==='ready'&&!document.querySelector('audio').paused,null,{timeout:120000});const audio=[];for(let i=0;i<16;i++){await page.waitForTimeout(160);audio.push(await page.evaluate(()=>window.study.probe()))}await page.locator('audio').evaluate(a=>a.pause());await page.waitForTimeout(250);const paused=await page.evaluate(()=>({probe:window.study.probe(),mouth:document.querySelector('#chat canvas')?.dataset.mouthOpen,profile:document.querySelector('#chat canvas')?.dataset.renderProfile,pixelRatio:document.querySelector('#chat canvas')?.dataset.pixelRatio}));
 await page.screenshot({path:`${root}/browser-chat.png`,fullPage:true});await page.setViewportSize({width:390,height:844});await page.waitForTimeout(500);const overflow=await page.evaluate(()=>document.documentElement.scrollWidth>innerWidth);await page.screenshot({path:`${root}/browser-mobile.png`,fullPage:true});const report={errors,states,physics,audio,paused,mobileOverflow:overflow};await fs.writeFile(`${root}/browser-check.json`,JSON.stringify(report,null,2));console.log(JSON.stringify({errors,physics,nonzeroAudio:audio.filter(f=>f.mouth>0).length,pausedMouth:paused.mouth,mobileOverflow:overflow}));
}finally{await browser.close()}
