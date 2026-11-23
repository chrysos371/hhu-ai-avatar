import { cleanup, fireEvent, screen, waitFor } from '@testing-library/react';
import { renderPage, response } from '../../test/render';
import { AvatarsPage } from './AvatarsPage';
import { builtinAvatar, type AvatarAsset } from '../../lib/avatars';

const image: AvatarAsset = {id:'a'.repeat(64),name:'我的立绘',kind:'image',builtin:false,author:'',size:100,has_thumbnail:true,mouth_support:false};
const originalCreate=URL.createObjectURL, originalRevoke=URL.revokeObjectURL;
beforeEach(()=>{sessionStorage.setItem('avatar-token','appearance-library-test-token');URL.createObjectURL=vi.fn(()=> 'blob:appearance-fixture');URL.revokeObjectURL=vi.fn();});
afterEach(()=>{cleanup();vi.unstubAllGlobals();URL.createObjectURL=originalCreate;URL.revokeObjectURL=originalRevoke;});

it('imports an image for preview and only activates it on an explicit selection',async()=>{
  let items=[builtinAvatar],active=builtinAvatar.id;
  const calls: string[]=[];
  const fetcher=vi.fn(async(path:string,options?:RequestInit)=>{
    calls.push((options?.method??'GET')+' '+path);
    if(path.includes('/thumbnail')||path.endsWith('/file'))return {ok:true,blob:async()=>new Blob(['fixture'],{type:'image/png'})};
    if(path.includes('/avatars/import?')){items=[builtinAvatar,image];return response({asset:image,duplicate:false});}
    if(path.endsWith('/select'))active=image.id;
    return response({items,active_id:active});
  });
  vi.stubGlobal('fetch',fetcher);renderPage(<AvatarsPage/>);
  await screen.findByRole('button',{name:'预览 紫夜 · VRoid B'});
  fireEvent.change(screen.getByLabelText(/选择本机文件/),{target:{files:[new File(['png'],'我的立绘.png',{type:'image/png'})]}});
  fireEvent.click(screen.getByRole('button',{name:'导入到形象库'}));
  await screen.findByText('导入完成。预览后可设为当前形象。');
  expect(calls.some(c=>c.includes('/select'))).toBe(false);
  expect(await screen.findByText('图片作为静态立绘显示，不会自动生成口型或眨眼。')).toBeInTheDocument();
  fireEvent.click(screen.getByRole('button',{name:'设为当前形象'}));
  await screen.findByText('已设为当前形象，对话观测会使用这个外观。');
  expect(calls).toContain('POST /api/v1/avatars/'+image.id+'/select');
});

it('confirms deletion, falls back to the built-in and retires image blob URLs',async()=>{
  let removed=false;
  const fetcher=vi.fn(async(path:string)=>{
    if(path.includes('/thumbnail')||path.endsWith('/file'))return {ok:true,blob:async()=>new Blob(['fixture'],{type:'image/png'})};
    if(path.endsWith('/delete'))removed=true;
    return response({items:removed?[builtinAvatar]:[builtinAvatar,image],active_id:removed?builtinAvatar.id:image.id});
  });
  vi.stubGlobal('fetch',fetcher);renderPage(<AvatarsPage/>);
  const button=await screen.findByRole('button',{name:'删除 我的立绘'});
  fireEvent.click(button);expect(removed).toBe(false);
  fireEvent.click(screen.getByRole('button',{name:'确认删除'}));
  await screen.findByText('形象已删除。');
  await waitFor(()=>expect(URL.revokeObjectURL).toHaveBeenCalled());
  expect(screen.queryByRole('button',{name:'删除 我的立绘'})).not.toBeInTheDocument();
  expect(screen.queryByRole('button',{name:'删除 紫夜 · VRoid B'})).not.toBeInTheDocument();
});
