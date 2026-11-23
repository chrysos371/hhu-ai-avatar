"""Local-only, allowlisted diagnostic viewer for an unapproved static 3D mesh."""
import argparse, http.server, pathlib
p=argparse.ArgumentParser();p.add_argument('--run',required=True);p.add_argument('--three',required=True);a=p.parse_args()
run=pathlib.Path(a.run).resolve();three=pathlib.Path(a.three).resolve()
HTML='''<!doctype html><html lang="zh-CN"><meta charset="utf-8"><title>图片转三维 · 单图小样</title><meta name="viewport" content="width=device-width,initial-scale=1"><style>body{margin:0;background:#171b25;color:#e9ecf5;font:16px system-ui}header{padding:20px 28px}h1{font-size:22px;margin:0 0 8px}p{margin:6px 0;color:#bcc5d9}main{display:flex;gap:12px;height:75vh;padding:0 20px}img{max-width:30%;object-fit:contain;background:white;border-radius:12px}#stage{flex:1;position:relative;min-width:0;background:#252b3a;border-radius:12px}canvas{display:block}button{background:#455675;color:white;border:0;border-radius:6px;padding:8px 14px;margin:3px;cursor:pointer}footer{padding:10px 28px}#status{color:#f2ca84}@media(max-width:600px){main{height:65vh;padding:0 6px}img{max-width:25%}}</style><header><h1>图片 → 真实三维：第一关小样</h1><p>左侧处理后输入图，右侧本机重建（显示原始顶点颜色，无额外打光）。拖动旋转，滚轮缩放。可检查正面、侧面和背面。</p><p id="status">加载中…</p></header><main><img src="/source.png" alt="输入图"><div id="stage"></div></main><footer><button data-view="0">正面</button><button data-view="1.5707963">侧面</button><button data-view="3.14159265">背面</button><button id="rotate">自动旋转</button><p>研究小样 · 静态 GLB，尚无骨骼、眨眼或口型，尚未达到 VRM 入库条件。</p><small>输入：ZipZipPipe / Pixiv 148186519 p2；本地 TripoSR 重建</small></footer><script type="importmap">{"imports":{"three":"/three/build/three.module.js","three/addons/":"/three/examples/jsm/"}}</script><script type="module">
import * as THREE from 'three';import {GLTFLoader} from 'three/addons/loaders/GLTFLoader.js';import {OrbitControls} from 'three/addons/controls/OrbitControls.js';
const host=document.querySelector('#stage'),status=document.querySelector('#status'),scene=new THREE.Scene(),camera=new THREE.PerspectiveCamera(35,1,.01,100),renderer=new THREE.WebGLRenderer({antialias:true});renderer.setPixelRatio(Math.min(devicePixelRatio,2));host.append(renderer.domElement);scene.background=new THREE.Color(0x252b3a);scene.add(new THREE.AmbientLight(0xffffff,1));scene.add(new THREE.HemisphereLight(0xffffff,0x777788,2));const light=new THREE.DirectionalLight(0xffffff,2);light.position.set(3,5,4);scene.add(light);const controls=new OrbitControls(camera,renderer.domElement);controls.enableDamping=true;
let radius=3,angle=0,auto=false,frames=0,start=performance.now();window.pilot={loaded:false,frames:0};
function view(a){angle=a;camera.position.set(Math.sin(a+Math.PI/2)*radius,.1,Math.cos(a+Math.PI/2)*radius);controls.target.set(0,0,0);controls.update()}
new GLTFLoader().load('/mesh.glb',g=>{const model=g.scene;model.traverse(o=>{if(o.isMesh)o.material=new THREE.MeshBasicMaterial({vertexColors:true,side:THREE.DoubleSide})});model.rotation.x=-Math.PI/2;scene.add(model);const box=new THREE.Box3().setFromObject(model),center=box.getCenter(new THREE.Vector3()),size=box.getSize(new THREE.Vector3());model.position.sub(center);radius=Math.max(...size.toArray())*1.8;view(0);window.pilot.loaded=true;window.pilot.size=size.toArray();status.textContent='真实三维网格已加载 · 请检查侧面厚度、脸部与背面';},undefined,e=>{status.textContent='加载失败：'+e.message;window.pilot.error=String(e)});
new ResizeObserver(()=>{const w=host.clientWidth,h=host.clientHeight;renderer.setSize(w,h);camera.aspect=w/h;camera.updateProjectionMatrix()}).observe(host);document.querySelectorAll('[data-view]').forEach(b=>b.onclick=()=>{auto=false;view(Number(b.dataset.view))});document.querySelector('#rotate').onclick=()=>auto=!auto;
function tick(t){requestAnimationFrame(tick);if(auto)view(angle+.008);controls.update();renderer.render(scene,camera);frames++;window.pilot.frames=frames;window.pilot.fps=frames*1000/(t-start)}requestAnimationFrame(tick);
</script></html>'''
class Handler(http.server.BaseHTTPRequestHandler):
 def do_GET(self):
  path=self.path.split('?',1)[0]
  if path=='/': data=HTML.encode();mime='text/html; charset=utf-8'
  else:
   if path=='/mesh.glb':file=run/'mesh.glb';mime='model/gltf-binary'
   elif path=='/source.png':file=run/'input.png';mime='image/png'
   elif path.startswith('/three/'):
    file=(three/path[len('/three/'):]).resolve();mime='text/javascript'
    if not file.is_relative_to(three) or file.suffix!='.js':self.send_error(404);return
   else:self.send_error(404);return
   if not file.is_file():self.send_error(404);return
   data=file.read_bytes()
  self.send_response(200);self.send_header('Content-Type',mime);self.send_header('Content-Length',str(len(data)));self.end_headers();self.wfile.write(data)
http.server.ThreadingHTTPServer(('127.0.0.1',18769),Handler).serve_forever()
