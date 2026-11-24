import {chromium} from '../frontend/node_modules/playwright-core/index.mjs';
import fs from 'node:fs/promises';import path from 'node:path';import crypto from 'node:crypto';import assert from 'node:assert/strict';
const root=path.resolve(process.argv[2]??''),url=process.argv[3]??'http://127.0.0.1:18774/';
if(!root.startsWith('/data/Users/zyyh/runtime/avatar-assets/'))throw Error('explicit asset directory required');
const out=path.join(root,'browser');await fs.mkdir(out);
const b=await chromium.launch({headless:true,args:['--no-sandbox','--enable-unsafe-swiftshader']});
try{
 const p=await b.newPage({viewport:{width:1200,height:1000}}),errors=[];p.on('pageerror',e=>errors.push(String(e)));await p.goto(url);
 await p.waitForFunction(()=>window.study?.metrics.loaded||window.study?.metrics.error,null,{timeout:180000});assert.equal(await p.evaluate(()=>window.study.metrics.error),undefined);
 const model=await(await p.request.get(new URL('/character.vrm',url).href)).body();const modelSHA=crypto.createHash('sha256').update(model).digest('hex');assert.equal(modelSHA,JSON.parse(await fs.readFile(path.join(root,'source.json'),'utf8')).sha256);
 const states={};for(const label of ['正面','侧面','背面']){await p.getByRole('button',{name:label,exact:true}).click();await p.waitForTimeout(500);await p.locator('#model canvas').screenshot({path:path.join(out,`${label}.png`)});}
 await p.getByRole('button',{name:'脸部近景',exact:true}).click();await p.waitForTimeout(400);await p.locator('#model canvas').screenshot({path:path.join(out,'face.png')});
 for(const [mode,label] of [['blink','闭眼'],['mouth','张嘴'],['turn','转头']]){await p.getByRole('button',{name:label,exact:true}).click();await p.waitForTimeout(400);states[mode]=await p.evaluate(()=>window.study.probe());await p.locator('#model canvas').screenshot({path:path.join(out,mode+'.png')});}
 await p.getByRole('button',{name:'微笑',exact:true}).click();await p.waitForTimeout(300);const happy=await p.evaluate(()=>window.study.vrm.expressionManager.getValue('happy'));await p.locator('#model canvas').screenshot({path:path.join(out,'happy.png')});
 await p.getByRole('button',{name:'自然',exact:true}).click();await p.waitForTimeout(250);const resetHappy=await p.evaluate(()=>window.study.vrm.expressionManager.getValue('happy'));
 const physics=await p.evaluate(()=>{const s=window.study,v=s.vrm;s.manual(true);const h=v.humanoid.getNormalizedBoneNode('head'),rest=h.quaternion.clone();let nonfinite=0;for(let i=0;i<240;i++){h.quaternion.copy(rest);h.rotation.y+=i<120?.3*Math.sin(i/20):0;s.step(1/60);v.scene.traverse(o=>{if(o.isBone&&!o.matrixWorld.elements.every(Number.isFinite))nonfinite++})}h.quaternion.copy(rest);s.step(1/60);s.manual(false);return{steps:240,dt:1/60,nonfinite,springJoints:v.springBoneManager?.joints.size,note:'native solver finite-state check, not full surface collision validation'}});
 await p.getByRole('button',{name:'播放语音并驱动口型',exact:true}).click();await p.waitForFunction(()=>window.study.probe().chatStatus==='ready'&&!document.querySelector('audio').paused,null,{timeout:180000});
 const audio=[];for(let i=0;i<14;i++){await p.waitForTimeout(150);audio.push(await p.evaluate(()=>({probe:window.study.probe(),actualMouth:Number(document.querySelector('#chat canvas')?.dataset.mouthOpen)})))}
 await p.locator('audio').evaluate(a=>a.pause());await p.waitForTimeout(350);const paused=await p.evaluate(()=>({probe:window.study.probe(),actualMouth:Number(document.querySelector('#chat canvas')?.dataset.mouthOpen)}));await p.screenshot({path:path.join(out,'chat.png'),fullPage:true});
 await p.getByRole('button',{name:'全身三维',exact:true}).click();await p.waitForTimeout(300);await p.screenshot({path:path.join(out,'desktop.png'),fullPage:true});await p.setViewportSize({width:390,height:844});await p.waitForTimeout(400);const mobileOverflow=await p.evaluate(()=>document.documentElement.scrollWidth>innerWidth);await p.screenshot({path:path.join(out,'mobile.png'),fullPage:true});
 const report={url,modelSHA,errors,states,happy,resetHappy,physics,audio,paused,mobileOverflow};await fs.writeFile(path.join(out,'report.json'),JSON.stringify(report,null,2));
 assert.deepEqual(errors,[]);assert.equal(states.blink.blink,1);assert.equal(states.mouth.aa,.8);assert(Math.abs(states.turn.headYaw)>.3);assert.equal(happy,1);assert.equal(resetHappy,0);assert.equal(physics.nonfinite,0);assert(physics.springJoints>0);assert(audio.some(s=>s.actualMouth>0));assert.equal(paused.actualMouth,0);assert.equal(mobileOverflow,false);
 console.log(JSON.stringify({url,modelSHA,errors,physics,nonzeroAudio:audio.filter(s=>s.actualMouth>0).length,pausedMouth:paused.actualMouth,mobileOverflow}));
}finally{await b.close()}
