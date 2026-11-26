import {chromium} from '/data/Users/zyyh/hhu-ai-avatar-preview-2.0/frontend/node_modules/playwright-core/index.mjs';
import fs from 'node:fs/promises';
const root='/data/Users/zyyh/runtime/memory-graph-orbit-20261126';
const preview=process.argv.includes('--preview');
const token=(await fs.readFile('/data/Users/zyyh/runtime/avatar-preview-2.0/console-token','utf8')).trim();
const browser=await chromium.launch({headless:true,args:['--no-sandbox']});
try{
 const context=await browser.newContext({viewport:{width:1536,height:1080}});await context.addInitScript(t=>sessionStorage.setItem('avatar-token',t),token);
 const page=await context.newPage(),errors=[],writes=[],bad=[];
 page.on('pageerror',e=>errors.push(e.message));page.on('request',r=>{if(!['GET','HEAD'].includes(r.method()))writes.push(new URL(r.url()).pathname);});page.on('response',r=>{if(r.status()>=400)bad.push({path:new URL(r.url()).pathname,status:r.status()});});
 if(preview){await page.route('http://127.0.0.1:18768/memory',r=>r.fulfill({path:root+'/dist/index.html',contentType:'text/html'}));await page.route('**/assets/*',r=>r.fulfill({path:root+'/dist'+new URL(r.request().url()).pathname}));}
 await page.goto('http://127.0.0.1:18768/memory');await page.getByRole('button',{name:'预览脑形图谱'}).click();
 const camera=page.getByTestId('graph-viewport');
 const read=async()=>({yaw:Number(await camera.getAttribute('data-yaw')),pitch:Number(await camera.getAttribute('data-pitch')),view:await camera.getAttribute('transform'),node:await page.locator('[data-node="m:-1"]').getAttribute('transform'),contour:await page.locator('.mg-brain path').first().getAttribute('d'),edge:await page.locator('.mg-link').first().getAttribute('d')});
 const initial=await read();
 for(const name of ['向左旋转','向右旋转','向上旋转','向下旋转']){const before=await read();await page.getByRole('button',{name,exact:true}).click();const after=await read();if(after.node===before.node||after.contour===before.contour||after.edge===before.edge)throw Error(name+' did not rotate graph geometry');}
 const canvas=page.locator('.mg-canvas');const rect=await canvas.boundingBox();
 const drag=async(dx,dy,shift=false,button='left')=>{if(shift)await page.keyboard.down('Shift');await page.mouse.move(rect.x+20,rect.y+rect.height*.5);await page.mouse.down({button});await page.mouse.move(rect.x+20+dx,rect.y+rect.height*.5+dy,{steps:12});await page.mouse.up({button});if(shift)await page.keyboard.up('Shift');};
 await drag(105,70);const rotated=await read();if(rotated.yaw===initial.yaw||rotated.pitch===initial.pitch||rotated.view!==initial.view)throw Error('background drag rotation failed');
 await page.mouse.move(20,20);await page.locator('.memory-graph').screenshot({path:root+(preview?'/preview-rotated.png':'/live-rotated.png')});
 const beforePan=await read();await drag(55,30,true);const afterPan=await read();if(beforePan.yaw!==afterPan.yaw||beforePan.pitch!==afterPan.pitch||beforePan.view===afterPan.view)throw Error('shift pan failed');
 await drag(-20,10,false,'right');const rightPan=await read();if(rightPan.yaw!==afterPan.yaw||rightPan.view===afterPan.view)throw Error('right pan failed');
 await page.getByRole('button',{name:'复位',exact:true}).click();
 for(let i=0;i<4;i++)await page.getByRole('button',{name:'向右旋转',exact:true}).click();
 const node=page.locator('.mg-node-memory').last();const beforeNode=await node.getAttribute('transform');const nrect=await node.boundingBox();const cx=nrect.x+nrect.width/2,cy=nrect.y+nrect.height/2;
 await page.mouse.move(cx,cy);await page.mouse.down();await page.mouse.move(cx+45,cy+28,{steps:10});await page.mouse.up();const afterNode=await node.getAttribute('transform');
 if(beforeNode===afterNode)throw Error('rotated node drag did not move node');
 const parse=p=>p.match(/translate\(([^ ]+) ([^)]+)\)/).slice(1).map(Number);const a=parse(beforeNode),b=parse(afterNode);
 const scale=await canvas.evaluate(svg=>svg.getScreenCTM().a);const dragScreenDelta={x:(b[0]-a[0])*scale,y:(b[1]-a[1])*scale};
 if(Math.abs(dragScreenDelta.x-45)>2||Math.abs(dragScreenDelta.y-28)>2)throw Error('rotated node drag lost camera plane alignment '+JSON.stringify(dragScreenDelta));
 await node.focus();await page.keyboard.press('Enter');await page.getByRole('complementary',{name:'图谱节点详情'}).waitFor();await page.getByRole('button',{name:'关闭节点详情'}).click();
 await page.getByRole('button',{name:'放大图谱'}).click();await page.getByText('125%',{exact:true}).waitFor();await page.getByRole('button',{name:'复位',exact:true}).click();
 const reset=await read();if(reset.yaw!==initial.yaw||reset.pitch!==initial.pitch||reset.view!==initial.view)throw Error('camera reset failed');
 await page.getByRole('button',{name:'自由网络',exact:true}).click();await page.getByRole('button',{name:'向上旋转',exact:true}).click();await page.getByRole('button',{name:'脑形网络',exact:true}).click();
 await page.setViewportSize({width:390,height:844});await page.getByRole('button',{name:'向上旋转',exact:true}).click();await page.getByRole('button',{name:'向左旋转',exact:true}).click();await page.locator('.memory-graph').screenshot({path:root+(preview?'/preview-mobile.png':'/live-mobile.png')});
 const overflow=await page.evaluate(()=>document.documentElement.scrollWidth>innerWidth);if(overflow)throw Error('mobile overflow');
 const result={preview,errors,writes,bad,axesChanged:initial.yaw!==rotated.yaw&&initial.pitch!==rotated.pitch,shiftPan:true,rightPan:true,rotatedNodeDragPixels:dragScreenDelta,cameraReset:true,mobileOverflow:overflow,nodes:await page.locator('[data-node]').count(),edges:await page.locator('.mg-link').count()};
 await fs.writeFile(root+(preview?'/preview-result.json':'/live-result.json'),JSON.stringify(result,null,2));console.log(JSON.stringify(result));if(errors.length||writes.length||bad.length)throw Error('browser errors');
}finally{await browser.close();}
