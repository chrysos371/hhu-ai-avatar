import { useRef, useState } from 'react';
import { useMutation, useQuery, useQueryClient } from '@tanstack/react-query';
import { Check, Plus, Trash2, Eye, Upload } from 'lucide-react';
import { apiRequest } from '../../lib/api';
import { builtinAvatar, importAvatar, type AvatarCatalog } from '../../lib/avatars';
import { ErrorMessage, PageHeading } from '../../components/QueryState';
import { AvatarStage } from '../chat/AvatarStage';
import { AvatarThumbnail } from './AvatarThumbnail';

export function AvatarsPage() {
  const client = useQueryClient();
  const catalog = useQuery({queryKey:['avatar-library'], queryFn:()=>apiRequest<AvatarCatalog>('/avatars'), retry:false});
  const [previewId, setPreviewId] = useState('');
  const [file, setFile] = useState<File | null>(null), [name, setName] = useState('');
  const [notice, setNotice] = useState(''), [deleting, setDeleting] = useState('');
  const input = useRef<HTMLInputElement>(null);
  const assets = catalog.data?.items ?? [builtinAvatar];
  const active = catalog.data?.active_id ?? builtinAvatar.id;
  const preview = assets.find(a=>a.id === (previewId || active)) ?? builtinAvatar;
  const upload = useMutation({mutationFn:()=> {
    if (!file) throw new Error('请先选择一个形象文件。');
    return importAvatar(file, name);
  }, onSuccess: async result => {
    await client.invalidateQueries({queryKey:['avatar-library']});
    setPreviewId(result.asset.id); setNotice(result.duplicate ? '此文件已在形象库中，已打开预览。' : '导入完成。预览后可设为当前形象。');
    setFile(null); setName(''); if (input.current) input.current.value='';
  }});
  const change = useMutation({mutationFn:({id, action}:{id:string;action:'select'|'delete'})=>apiRequest<AvatarCatalog>('/avatars/'+id+'/'+action,{method:'POST',body:{}}),
    onSuccess: (result,variables) => {
      client.setQueryData(['avatar-library'],result); setDeleting('');
      if (variables.action === 'delete') setPreviewId(result.active_id);
      setNotice(variables.action === 'select' ? '已设为当前形象，对话观测会使用这个外观。' : '形象已删除。');
    }});
  const busy = upload.isPending || change.isPending;
  return <section>
    <PageHeading title="形象库" description="选择角色外观，或导入自己的文件。外观与当前人设、聊天记忆分别保存。"/>
    <div className="appearance-workspace">
      <article className="panel appearance-preview">
        <div className="section-top"><h2>形象预览</h2><span className="appearance-chip">{preview.kind === 'vrm' ? '可动 3D' : '静态 2D'}</span></div>
        <AvatarStage key={preview.id} appearance={preview} name={preview.name} mouth={null}/>
        <h3>{preview.name}</h3>
        <p className="muted">{preview.kind === 'image' ? '图片作为静态立绘显示，不会自动生成口型或眨眼。' : preview.mouth_support ? '支持已有口型与表情驱动，具体效果取决于模型绑定。' : '该模型未声明标准口型表情，可预览骨骼形象。'}</p>
        {preview.author && <p className="muted">作者：{preview.author}</p>}
        {preview.license_url && <a href={preview.license_url} target="_blank" rel="noreferrer">查看模型使用条款</a>}
        {preview.source_url && <p><a href={preview.source_url} target="_blank" rel="noreferrer">查看作品来源</a></p>}
        {preview.license_note && <p className="muted">{preview.license_note}</p>}
        <div className="actions"><button className="button" disabled={busy || active===preview.id || !catalog.data} onClick={()=>change.mutate({id:preview.id,action:'select'})}>
          {active===preview.id ? <><Check size={16}/>当前使用</> : '设为当前形象'}</button></div>
        <a className="muted" href="/chat">前往对话观测 →</a>
      </article>
      <div>
        <article className="panel appearance-import">
          <h2><Plus size={18}/>导入形象</h2>
          <p className="muted">VRM 0.x / 1.0（最多64 MiB），或 PNG、JPG、WebP（最多10 MiB）。VRM需包含贴图与人形骨骼。</p>
          <label className="appearance-file" htmlFor="avatar-file"><Upload size={26}/><strong>{file?.name ?? '选择本机文件'}</strong><span>可动形象选 VRM · 静态立绘选图片</span></label>
          <input ref={input} id="avatar-file" type="file" accept=".vrm,.png,.jpg,.jpeg,.webp" disabled={busy}
            onChange={e=>{const selected=e.target.files?.[0]??null;setFile(selected);setName(selected?.name.replace(/\.[^.]+$/,'').slice(0,80)??'');upload.reset();setNotice('');}}/>
          <label htmlFor="avatar-name">形象名称</label><input id="avatar-name" value={name} maxLength={80} placeholder="例如：小海 · 日常" disabled={busy} onChange={e=>setName(e.target.value)}/>
          <button className="button" disabled={!file||busy||!name.trim()} onClick={()=>upload.mutate()}>{upload.isPending ? '正在校验并导入…' : '导入到形象库'}</button>
          <ErrorMessage error={upload.error}/>
        </article>
        <div className="section-top appearance-list-heading"><h2>我的形象 <small>{assets.length}</small></h2><button className="button secondary" disabled={busy} onClick={()=>void catalog.refetch()}>刷新形象库</button></div>
        <ErrorMessage error={catalog.error}/><ErrorMessage error={change.error}/>
        {notice && <p className="notice" role="status">{notice}</p>}
        <div className="appearance-grid">{assets.map(asset=><article className={'appearance-card'+(asset.id===preview.id?' selected':'')} key={asset.id}>
          <button className="appearance-card-preview" aria-label={'预览 '+asset.name} onClick={()=>{setPreviewId(asset.id);setDeleting('');}}>
            <AvatarThumbnail asset={asset}/><div className="appearance-card-title"><strong>{asset.name}</strong>{active===asset.id&&<span><Check size={12}/>使用中</span>}</div>
          </button>
          <div className="appearance-card-actions"><button className="button secondary" onClick={()=>{setPreviewId(asset.id);setDeleting('');}}><Eye size={14}/>预览</button>
            {!asset.builtin&&<button className="button secondary" aria-label={'删除 '+asset.name} disabled={busy} onClick={()=>setDeleting(asset.id)}><Trash2 size={14}/></button>}</div>
          {deleting===asset.id&&<div className="notice" role="alert"><p>删除“{asset.name}”？{asset.id===active?'当前外观会恢复为内置形象。':'导入文件将从形象库移除。'}</p><button disabled={busy} onClick={()=>change.mutate({id:asset.id,action:'delete'})}>确认删除</button> <button disabled={busy} onClick={()=>setDeleting('')}>取消</button></div>}
        </article>)}</div>
      </div>
    </div>
  </section>;
}
