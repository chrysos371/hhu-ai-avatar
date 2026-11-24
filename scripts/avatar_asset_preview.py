"""Local read-only preview of the pinned Nike DeepSeek model, with its own attribution."""
import argparse,http.server,pathlib,mimetypes
p=argparse.ArgumentParser();p.add_argument('--directory',required=True,type=pathlib.Path);p.add_argument('--port',type=int,default=18774);args=p.parse_args();root=args.directory.resolve();speech=pathlib.Path('/data/Users/zyyh/runtime/blender-avatar')
if not root.is_relative_to(pathlib.Path('/data/Users/zyyh/runtime/avatar-assets')):p.error('asset directory required')
html='''<!doctype html><html lang="zh-CN"><meta charset="utf-8"><meta name="viewport" content="width=device-width,initial-scale=1"><title>DeepSeek 娘 · 成品模型预览</title><style>
*{box-sizing:border-box}body{margin:0;background:#151b29;color:#edf0fa;font:16px/1.6 system-ui}header,footer{max-width:1000px;margin:auto;padding:20px}h1{margin:0;font-size:25px}p{margin:8px 0;color:#c2cce0}a{color:#bad8ff}main{max-width:700px;margin:auto;padding:0 16px}.panel{border-radius:16px;overflow:hidden;background:#252c3d}.panel[hidden]{display:none}h2{margin:12px 18px;font-size:17px}#model,#chat{height:620px;min-height:320px}canvas{display:block;width:100%;height:100%}.toolbar{max-width:1000px;margin:12px auto;padding:0 16px;text-align:center}button{padding:9px 14px;margin:4px;background:#344b70;color:#eff4ff;border:1px solid #7892b5;border-radius:8px;font:inherit;cursor:pointer}button.selected{background:#435ec0}audio{max-width:100%;height:36px}details img{width:100%;margin-top:12px;border-radius:8px}@media(max-width:700px){#model,#chat{height:58vh}header,footer{padding:16px}}
</style><header><h1>DeepSeek 娘 · 成品模型预览</h1><p id="status">加载作者的原版 VRM…</p><p>拖动旋转，滚轮缩放。可查看全身、脸部、表情，以及现有网页渲染器中的语音口型。</p></header>
<div class="toolbar"><button id="show-model">全身三维</button><button id="head-focus">脸部近景</button><button id="show-chat">对话口型预览</button></div>
<main><section class="panel"><h2>三维模型 · 保留原版材质</h2><div id="model"></div></section><section class="panel"><h2>对话口型 · 现有网页渲染器</h2><div id="chat"></div></section></main>
<div class="toolbar"><button data-view="0">正面</button><button data-view="1.5707963">侧面</button><button data-view="3.14159265">背面</button><button data-mode="neutral" class="selected">自然</button><button data-mode="half-blink">半闭眼</button><button data-mode="blink">闭眼</button><button data-mode="mouth">张嘴</button><button data-mode="turn">转头</button><button id="happy">微笑</button></div>
<footer><p><button id="play">播放语音并驱动口型</button> <audio controls src="/speech.mp3"></audio></p><p id="audio-note">准备音频口型帧…</p><p><strong>3D 模型：Nike（ニケ）。</strong>原作角色「溟月」：上善无形；女仆版设计：ZipZipPipe。</p><p><a href="https://github.com/tegnike/deepseek-chan-vrm">作者项目与 Blender 源文件</a> · <a href="/README.zh-CN.md">完整署名与条款</a> · <a href="/LICENSE">CC BY-NC-SA 4.0</a> · <a href="/character.vrm" download="DeepSeek-chan.vrm">下载原版 VRM</a></p><p>非官方同人模型。本机非商业预览，尚未替换默认形象；转载或改编需署名、非商业并以相同许可分享。</p><details><summary>查看作者发布的模型预览</summary><img src="/author-preview.png" alt="作者发布的正面、斜面与背面模型预览"></details></footer>
<script>window.__avatarPreview={startFull:true,autoFit:true,label:'DeepSeek 娘 · Nike 原版 VRM 1.0 · 可拖动旋转'};</script><script type="module" src="/app.js"></script><script>
document.querySelector('#head-focus').onclick=()=>{if(window.study?.metrics.loaded){window.study.setStage('model');window.study.reviewCamera('head','front')}};
document.querySelector('#show-model').addEventListener('click',()=>{if(window.study?.metrics.loaded)window.study.reviewCamera('full','front')});
document.querySelector('#happy').onclick=()=>{if(window.study?.metrics.loaded){window.study.setStage('model');const e=window.study.vrm.expressionManager;e.setValue('happy',e.getValue('happy')>.5?0:1)}};
document.querySelectorAll('[data-mode]').forEach(b=>b.addEventListener('click',()=>window.study?.vrm?.expressionManager.setValue('happy',0)));
</script></html>'''
files={'/app.js':root/'app.js','/character.vrm':root/'DeepSeek-chan.vrm','/README.zh-CN.md':root/'README.zh-CN.md','/LICENSE':root/'LICENSE','/source.json':root/'source.json','/author-preview.png':root/'author-preview.png','/speech.mp3':speech/'speech.mp3','/speech.json':speech/'speech.json'}
class Handler(http.server.BaseHTTPRequestHandler):
 def do_GET(self):
  path=self.path.split('?',1)[0]
  if path=='/':data=html.encode();mime='text/html; charset=utf-8'
  else:
   f=files.get(path)
   if f is None or not f.is_file():self.send_error(404);return
   data=f.read_bytes();mime=mimetypes.guess_type(f.name)[0] or 'application/octet-stream'
  self.send_response(200);self.send_header('Content-Type',mime);self.send_header('Content-Length',str(len(data)));self.end_headers()
  try:self.wfile.write(data)
  except (BrokenPipeError,ConnectionResetError):pass
print(f'DeepSeek model preview: http://127.0.0.1:{args.port}/',flush=True)
http.server.ThreadingHTTPServer(('127.0.0.1',args.port),Handler).serve_forever()
