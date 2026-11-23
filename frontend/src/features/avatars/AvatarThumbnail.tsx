import { useEffect, useRef, useState } from 'react';
import { Box, Image as ImageIcon } from 'lucide-react';
import { useAvatarResource, type AvatarAsset } from '../../lib/avatars';

export function AvatarThumbnail({asset}: {asset: AvatarAsset}) {
  const ref = useRef<HTMLDivElement>(null);
  const [visible, setVisible] = useState(false);
  useEffect(() => {
    if (!ref.current || typeof IntersectionObserver === 'undefined') { setVisible(true); return; }
    const observer = new IntersectionObserver(entries => {
      if (entries.some(e => e.isIntersecting)) { setVisible(true); observer.disconnect(); }
    }, {rootMargin:'200px'});
    observer.observe(ref.current); return () => observer.disconnect();
  }, []);
  const resource = useAvatarResource(asset, true, visible && asset.has_thumbnail);
  return <div ref={ref} className="appearance-thumbnail">
    {resource.url ? <img src={resource.url} alt={asset.name} loading="lazy" /> : asset.kind === 'vrm' ? <Box size={44}/> : <ImageIcon size={44}/>}
    <span className="appearance-kind">{asset.kind === 'vrm' ? '3D · VRM' : '2D · 静态立绘'}</span>
  </div>;
}
