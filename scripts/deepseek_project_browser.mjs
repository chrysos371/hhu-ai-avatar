import {chromium} from '../frontend/node_modules/playwright-core/index.mjs';
import fs from 'node:fs/promises';import path from 'node:path';import assert from 'node:assert/strict';import crypto from 'node:crypto';
const root='/data/Users/zyyh/runtime/avatar-assets/deepseek-chan-3aceb037',base='http://127.0.0.1:18768';
const id='9fa455e48ee2271dc7c2b62f2f2edcd47709406ca89067b6f544979589958f42',out=path.join(root,'project-browser');await fs.mkdir(out);
const token=(await fs.readFile('/data/Users/zyyh/runtime/avatar-preview-2.0/console-token','utf8')).trim();
const browser=await chromium.launch({headless:true,args:['--no-sandbox','--enable-unsafe-swiftshader']});
try{
 const context=await browser.newContext({viewport:{width:1440,height:1000}});await context.addInitScript(value=>sessionStorage.setItem('avatar-token',value),token);
 const page=await context.newPage(),errors=[];page.on('pageerror',e=>errors.push(String(e).split(token).join('[redacted]')));
 await page.goto(base+'/chat');await page.waitForFunction(()=>document.querySelector('.avatar-stage')?.dataset.renderer==='ready'&&Number(document.querySelector('.avatar-stage canvas')?.dataset.renderCount)>3,null,{timeout:180000});
 const live=await page.evaluate(()=>({model:document.querySelector('.avatar-stage canvas')?.dataset.model,credit:document.querySelector('.avatar-stage .avatar-credit')?.textContent,profile:document.querySelector('.avatar-stage canvas')?.dataset.renderProfile}));
 assert.equal(live.model,'imported-vrm');assert(live.credit.includes('DeepSeek'));await page.locator('.avatar-stage').screenshot({path:path.join(out,'chat-avatar.png')});
 const catalog=await(await page.request.get(base+'/api/v1/avatars',{headers:{'X-Avatar-Token':token}})).json();assert.equal(catalog.data.active_id,id);
 const model=await(await page.request.get(base+'/api/v1/avatars/'+id+'/file',{headers:{'X-Avatar-Token':token}})).body();assert.equal(crypto.createHash('sha256').update(model).digest('hex'),id);
 await page.goto(base+'/avatars');await page.waitForFunction(()=>document.querySelector('.avatar-stage')?.dataset.renderer==='ready',null,{timeout:180000});
 await page.getByRole('button',{name:'预览 DeepSeek · 蓝鲸女仆',exact:true}).waitFor();assert(await page.getByRole('button',{name:'当前使用',exact:true}).isDisabled());
 const credit=await page.locator('.appearance-preview').innerText();assert(credit.includes('上善无形')&&credit.includes('ZipZipPipe')&&credit.includes('CC BY-NC-SA'));
 await page.locator('.appearance-preview').screenshot({path:path.join(out,'library-preview.png')});
 // Real UI/renderer/media path; only conversation text and TTS transport are replaced
 // in this browser. No message is sent, persisted or forwarded to an external service.
 let syntheticConversation=0,speechRequests=0,turnRequests=0;
 await page.route(/\/api\/v1\/conversation\?/,async route=>{const response=await route.fetch(),body=await response.json();body.data={...body.data,has_more:false,next_before_id:null,items:[{id:90000001,role:'assistant',text:'这是一段用于检查形象口型的本机缓存音频。',session_id:'asset-acceptance-local',created_at:Date.now()/1000,redacted:false}]};syntheticConversation++;await route.fulfill({response,json:body});});
 const speech=JSON.parse(await fs.readFile('/data/Users/zyyh/runtime/blender-avatar/speech.json','utf8')),audio=await fs.readFile('/data/Users/zyyh/runtime/blender-avatar/speech.mp3');
 await page.route(/\/api\/v1\/speech$/,route=>{speechRequests++;return route.fulfill({json:{data:{audio_id:'deepseek_cached_preview_audio_20261124',duration:7.2,frames:speech.frames,expires_at:Date.now()/1000+300,warning:null},error:null}})});
 await page.route(/\/api\/v1\/speech\/audio\//,route=>route.fulfill({contentType:'audio/mpeg',body:audio}));
 await page.route(/\/api\/v1\/speech\/cancel$/,route=>route.fulfill({json:{data:{cancelled:true},error:null}}));
 await page.route(/\/api\/v1\/turns$/,route=>{turnRequests++;return route.abort()});
 await page.goto(base+'/chat');await page.waitForFunction(()=>document.querySelector('.avatar-stage')?.dataset.renderer==='ready',null,{timeout:180000});
 await page.getByRole('button',{name:'朗读回复',exact:true}).click();await page.waitForFunction(()=>document.querySelector('audio')&&!document.querySelector('audio').paused,null,{timeout:30000});
 const samples=[];for(let i=0;i<16;i++){await page.waitForTimeout(150);samples.push(await page.evaluate(()=>({time:document.querySelector('audio').currentTime,mouth:Number(document.querySelector('.avatar-stage canvas')?.dataset.mouthOpen),viseme:document.querySelector('.avatar-stage canvas')?.dataset.viseme})));}
 await page.locator('audio').evaluate(a=>a.pause());await page.waitForTimeout(300);const paused=await page.evaluate(()=>Number(document.querySelector('.avatar-stage canvas')?.dataset.mouthOpen));await page.locator('.speech-panel').screenshot({path:path.join(out,'controlled-audio.png')});
 await page.setViewportSize({width:390,height:844});await page.waitForTimeout(500);const mobileOverflow=await page.evaluate(()=>document.documentElement.scrollWidth>innerWidth);await page.locator('.avatar-stage').screenshot({path:path.join(out,'mobile-avatar.png')});
 const finalCatalog=await(await page.request.get(base+'/api/v1/avatars',{headers:{'X-Avatar-Token':token}})).json();
 const report={active_id:finalCatalog.data.active_id,library_count:finalCatalog.data.items.length,model_sha256:id,live,errors,samples,paused,mobileOverflow,syntheticConversation,speechRequests,turnRequests,audio_scope:'Actual project useSpeechPlayer + media clock + AvatarStage, with browser-local cached TTS transport and synthetic history only; no external TTS/LLM call'};
 await fs.writeFile(path.join(out,'report.json'),JSON.stringify(report,null,2));assert.deepEqual(errors,[]);assert(samples.some(s=>s.mouth>.01));assert.equal(paused,0);assert.equal(mobileOverflow,false);assert.equal(turnRequests,0);assert.equal(finalCatalog.data.active_id,id);
 console.log(JSON.stringify({active_id:id,errors,nonzeroAudio:samples.filter(s=>s.mouth>.01).length,paused,mobileOverflow,library_count:report.library_count,no_llm_call:turnRequests===0}));
}finally{await browser.close()}
