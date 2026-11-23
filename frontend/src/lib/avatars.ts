import { useEffect, useState } from 'react';
import { ApiError, readToken } from './api';
import builtinPortrait from '../assets/avatars/AvatarSample_B.png';

export type AvatarAsset = { id: string; name: string; kind: 'vrm' | 'image'; builtin: boolean;
  author: string; size: number; has_thumbnail: boolean; mouth_support: boolean; license_url?: string; source_url?: string; license_note?: string };
export type AvatarCatalog = { items: AvatarAsset[]; active_id: string };
export const builtinAvatar: AvatarAsset = { id: 'builtin-vroid-b', name: '紫夜 · VRoid B', kind: 'vrm',
  builtin: true, author: 'VRoid Project / pixiv', size: 21047556, has_thumbnail: true, mouth_support: true };
export async function importAvatar(file: File, name: string) {
  const image = /\.(png|jpe?g|webp)$/i.test(file.name);
  if (!/\.(vrm|png|jpe?g|webp)$/i.test(file.name) || !file.size || file.size > (image ? 10 : 64) * 1024 * 1024)
    throw new Error('请选择64 MiB以内的VRM，或10 MiB以内的PNG、JPG、WebP图片。');
  const response = await fetch('/api/v1/avatars/import?filename=' + encodeURIComponent(file.name) + '&name=' + encodeURIComponent(name.trim()), {
    method: 'POST', headers: { 'Content-Type': 'application/octet-stream', 'X-Avatar-Token': readToken() }, body: file,
  });
  const result = await response.json();
  if (!response.ok || result.error) throw new ApiError(response.status, result.error?.code ?? 'import_failed', result.error?.message ?? '导入失败，请检查文件。');
  return result.data as {asset: AvatarAsset; duplicate: boolean};
}

/** Blob URLs keep account tokens out of asset URLs and are retired on switch/unmount. */
export function useAvatarResource(asset?: AvatarAsset, thumbnail = false, enabled = true) {
  const key = (asset?.id ?? 'builtin') + (thumbnail ? ':thumb' : ':file');
  const [state, setState] = useState<{key: string; url?: string; error?: string}>({key: ''});
  useEffect(() => {
    if (!asset || asset.builtin || !enabled) return;
    const controller = new AbortController(); let active = true, objectUrl: string | undefined;
    void Promise.resolve().then(()=>fetch('/api/v1/avatars/' + asset.id + (thumbnail ? '/thumbnail' : '/file'), {
      headers: {'X-Avatar-Token': readToken()}, signal: controller.signal, cache: 'no-store',
    })).then(async response => {
      if (!response.ok) throw new Error('形象文件不可用，请在形象库重新导入或选择其他形象。');
      return response.blob();
    }).then(blob => {
      if (!active) return;
      objectUrl = URL.createObjectURL(blob); setState({key, url: objectUrl});
    }).catch(error => { if (active && error.name !== 'AbortError') setState({key, error: String(error.message)}); });
    return () => { active = false; controller.abort(); if (objectUrl) URL.revokeObjectURL(objectUrl); };
  }, [asset, key, thumbnail, enabled]);
  if (!asset || asset.builtin) return {url: thumbnail ? builtinPortrait : undefined, loading: false, error: undefined};
  if (!enabled) return {url: undefined, loading: false, error: undefined};
  return state.key === key ? {...state, loading: false} : {url: undefined, loading: true, error: undefined};
}
