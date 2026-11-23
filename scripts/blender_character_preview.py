"""Serve an isolated, local authoring candidate and existing-renderer integration probe."""
import http.server,pathlib,mimetypes
root=pathlib.Path('/data/Users/zyyh/runtime/blender-avatar');run=root/'runs/outfit-v4'
html='''<!doctype html><html lang="zh-CN"><meta charset="utf-8"><title>Claude · Blender 角色初稿</title><meta name="viewport" content="width=device-width,initial-scale=1"><style>body{margin:0;background:#151b29;color:#edf0fa;font:15px system-ui}header,footer{padding:18px 26px}h1{font-size:23px;margin:0 0 8px}p{margin:7px 0;color:#bdc7dd}main{display:grid;grid-template-columns:1.1fr 1fr;gap:16px;padding:0 24px}.panel{background:#252c3d;border-radius:14px;overflow:hidden}h2{font-size:16px;padding:12px 18px;margin:0}#model,#chat{height:64vh;min-height:360px}canvas{display:block}button,a{color:#f0e9da}button{background:#3e4c67;border:1px solid #60708d;border-radius:7px;padding:8px 14px;margin:3px;cursor:pointer}button.selected{background:#935324}audio{height:36px;vertical-align:middle;max-width:95%}.gallery{display:flex;gap:10px;overflow:auto}.gallery img{height:220px;border-radius:8px}@media(max-width:700px){main{grid-template-columns:1fr;padding:0 8px}#model,#chat{height:52vh}header,footer{padding:14px}}</style><header><h1>Claude · Blender 角色初稿</h1><p id="status">加载三维形象…</p><p>铜橙长发 / 灰紫眼 / 分层衣裙。当前是参考图的简化制作稿，服饰纹样、发梢和持书姿势尚未精修。</p></header><main><section class="panel"><h2>全身三维 · 拖动旋转，滚轮缩放</h2><div id="model"></div></section><section class="panel"><h2>网页对话口型 · 复用现有渲染器</h2><div id="chat"></div></section></main><footer><div><button data-view="0">正面</button><button data-view="1.5707963">侧面</button><button data-view="3.14159265">背面</button>　<button class="selected" data-mode="neutral">自然</button><button data-mode="half-blink">半闭眼</button><button data-mode="blink">闭眼</button><button data-mode="mouth">张嘴</button><button data-mode="turn">转头</button></div><p><button id="play">播放语音并驱动口型</button><audio controls src="/speech.mp3"></audio></p><p id="audio-note">加载语音口型帧…</p><p><a href="/character.vrm" download>下载 VRM</a>　<a href="/character.blend" download>下载 Blender 可编辑文件</a></p><p>制作方法：Lida / <a href="https://github.com/Lida-V/3DCharaMakeSkills-Lida">3DCharaMakeSkills-Lida</a>（分部制作、表情和审查方法）；底模：hinzka / PerfectSyncSample，VRoid base by pixiv。尚未确认加入形象库。</p><div class="gallery">'''+''.join(f'<a href="/render/{n}.png"><img src="/render/{n}.png" alt="{n}"></a>' for n in ['front','side','back','face','blink','mouth'])+'''</div></footer><script type="module" src="/app.js"></script></html>'''
class Handler(http.server.BaseHTTPRequestHandler):
 def do_GET(self):
  path=self.path.split('?',1)[0]
  if path=='/':data=html.encode();mime='text/html; charset=utf-8'
  else:
   files={'/app.js':root/'app.js','/character.vrm':run/'character-web.vrm','/character.blend':run/'character.blend','/speech.mp3':root/'speech.mp3','/speech.json':root/'speech.json'}
   files.update({f'/render/{n}.png':run/'render'/f'{n}.png' for n in ['front','side','back','face','blink','mouth','turn']})
   f=files.get(path)
   if f is None or not f.is_file():self.send_error(404);return
   data=f.read_bytes();mime=mimetypes.guess_type(f.name)[0] or 'application/octet-stream'
  self.send_response(200);self.send_header('Content-Type',mime);self.send_header('Content-Length',str(len(data)));self.end_headers()
  try:self.wfile.write(data)
  except (BrokenPipeError,ConnectionResetError):pass
http.server.ThreadingHTTPServer(('127.0.0.1',18770),Handler).serve_forever()
