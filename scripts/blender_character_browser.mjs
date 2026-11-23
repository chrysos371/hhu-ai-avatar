import {chromium} from '../frontend/node_modules/playwright-core/index.mjs';
import fs from 'node:fs/promises';
const root='/data/Users/zyyh/runtime/blender-avatar/runs/outfit-v3';
const browser=await chromium.launch({headless:true,args:['--no-sandbox','--enable-unsafe-swiftshader']});
try{
 const page=await browser.newPage({viewport:{width:1440,height:1100}}),errors=[];page.on('pageerror',e=>errors.push(String(e)));
 await page.goto('http://127.0.0.1:18770/');await page.waitForFunction(()=>window.study?.metrics.loaded&&window.study.probe().chatStatus==='ready',null,{timeout:180000});
 const capture=async name=>{await page.waitForTimeout(500);await page.screenshot({path:`${root}/web-${name}.png`,fullPage:true});return page.evaluate(()=>{const s=window.study,active=[];s.vrm.scene.traverse(o=>{if(o.morphTargetInfluences){const n=o.morphTargetInfluences.filter(x=>x>.01).length;if(n)active.push({mesh:o.name,count:n})}});return {probe:s.probe(),active}})};
 const states={neutral:await capture('neutral')};
 for(const mode of ['half-blink','blink','mouth','turn']){await page.getByRole('button',{name:({'half-blink':'半闭眼',blink:'闭眼',mouth:'张嘴',turn:'转头'})[mode],exact:true}).click();states[mode]=await capture(mode)}
 await page.getByRole('button',{name:'播放语音并驱动口型',exact:true}).click();const audio=[];
 for(let i=0;i<22;i++){await page.waitForTimeout(180);audio.push(await page.evaluate(()=>window.study.probe()))}
 await page.locator('audio').evaluate(a=>a.pause());await page.waitForTimeout(300);const paused=await page.evaluate(()=>window.study.probe());
 const before=await page.evaluate(()=>({frames:window.study.metrics.frames,time:performance.now()}));await page.waitForTimeout(5000);const after=await page.evaluate(()=>({frames:window.study.metrics.frames,time:performance.now()}));
 await page.setViewportSize({width:390,height:844});await page.waitForTimeout(700);await page.screenshot({path:`${root}/web-mobile.png`,fullPage:true});const overflow=await page.evaluate(()=>document.documentElement.scrollWidth>innerWidth);
 const report={errors,states,audio,paused,mobileOverflow:overflow,fps:(after.frames-before.frames)*1000/(after.time-before.time),rendererNote:'Headless Chromium software WebGL, two simultaneous VRM scenes; not user physical GPU performance'};await fs.writeFile(`${root}/browser.json`,JSON.stringify(report,null,2));console.log(JSON.stringify({errors,fps:report.fps,mobileOverflow:overflow,bones:states.neutral.probe.bones,expressions:states.neutral.probe.expressions,audioFrames:states.neutral.probe.audioFrames,nonzeroAudio:audio.filter(x=>x.mouth>0).length,pausedMouth:paused.mouth}));
}finally{await browser.close()}
