import { useQuery } from '@tanstack/react-query';
import type { ComponentProps } from 'react';
import { apiRequest } from '../../lib/api';
import { builtinAvatar, type AvatarCatalog } from '../../lib/avatars';
import { SpeechAvatarStage } from '../chat/SpeechAvatarStage';

export function AppearanceStage(props: ComponentProps<typeof SpeechAvatarStage>) {
  const library = useQuery({queryKey:['avatar-library'], queryFn:()=>apiRequest<AvatarCatalog>('/avatars'), retry:false});
  const asset = library.data?.items?.find(a=>a.id === library.data.active_id) ?? builtinAvatar;
  return <SpeechAvatarStage key={asset.id} {...props} appearance={asset}/>;
}
