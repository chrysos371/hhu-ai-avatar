import type { MemoryRow } from '../../lib/types';

export const MEMORY_TYPES: Record<string, {label: string; color: string; anchor: [number, number]}> = {
  user_profile: {label: '个人资料', color: '#6ee7e7', anchor: [-175, -140]},
  preference: {label: '喜好', color: '#c4a1ff', anchor: [175, -140]},
  fact: {label: '事实', color: '#78adff', anchor: [-190, 95]},
  episode: {label: '经历', color: '#f4c77a', anchor: [190, 95]},
  goal: {label: '目标', color: '#80dbaf', anchor: [0, 185]},
};
export type GraphNode = {id: string; kind: 'memory'|'type'|'tag'|'source'; label: string; color: string; radius: number; memory?: MemoryRow};
export type GraphEdge = {source: string; target: string; kind: 'type'|'tag'|'source'|'version'; label: string};
export type MemoryGraphModel = {nodes: GraphNode[]; edges: GraphEdge[]; total: number; visible: number; key: string};
export type Point = {x: number; y: number};
export const RELATION_LABELS = {type: '类型归属', tag: '共同标签', source: '原话来源', version: '版本变更'};

function hash(s: string) { let n=2166136261; for(const c of s)n=Math.imul(n^c.charCodeAt(0),16777619);return n>>>0; }

/** Only recorded metadata produces edges. No keyword proximity is asserted as fact. */
export function buildMemoryGraph(rows: MemoryRow[], options={tags:true,sources:true,versions:true}): MemoryGraphModel {
  const shown=[...new Map(rows.map(row=>[row.id,row])).values()].slice(0,300);
  const nodes: GraphNode[]=[], edges: GraphEdge[]=[], tags=new Map<string, Set<number>>(), sources=new Map<number, Set<number>>();
  const types=new Set<string>(),ids=new Set(shown.map(row=>row.id));
  for(const row of shown){
    const style=MEMORY_TYPES[row.memory_type]??{label:row.memory_type,color:'#9eafbf'};
    types.add(row.memory_type);
    nodes.push({id:`m:${row.id}`,kind:'memory',label:row.content,color:style.color,radius:4+Math.sqrt(Math.max(0,Math.min(1,row.strength??.5)))*3,memory:row});
    edges.push({source:`m:${row.id}`,target:`t:${row.memory_type}`,kind:'type',label:`属于${style.label}`});
    for(const tag of (row.tags??[]).filter(t=>typeof t==='string'&&t.trim()).slice(0,12)){
      const key=tag.trim();if(!tags.has(key))tags.set(key,new Set());tags.get(key)!.add(row.id);
    }
    for(const id of row.source_message_ids??[]){if(!Number.isSafeInteger(id)||id<=0)continue;if(!sources.has(id))sources.set(id,new Set());sources.get(id)!.add(row.id);}
    if(options.versions&&row.predecessor_id!=null&&row.predecessor_id!==row.id&&ids.has(row.predecessor_id))
      edges.push({source:`m:${row.predecessor_id}`,target:`m:${row.id}`,kind:'version',label:`#${row.predecessor_id} → #${row.id} 的版本变更`});
  }
  for(const type of [...types].sort()){
    const style=MEMORY_TYPES[type]??{label:type,color:'#9eafbf'};
    nodes.push({id:`t:${type}`,kind:'type',label:style.label,color:style.color,radius:12});
  }
  if(options.tags)for(const [tag,members] of [...tags].sort((a,b)=>b[1].size-a[1].size||a[0].localeCompare(b[0])).slice(0,80)){
    nodes.push({id:`g:${tag}`,kind:'tag',label:`#${tag}`,color:'#e5b5ee',radius:5});
    for(const id of members)edges.push({source:`m:${id}`,target:`g:${tag}`,kind:'tag',label:`记忆 #${id} 的标签：${tag}`});
  }
  if(options.sources)for(const [id,members] of [...sources].filter(([,m])=>m.size>1).sort((a,b)=>b[1].size-a[1].size||a[0]-b[0]).slice(0,60)){
    nodes.push({id:`s:${id}`,kind:'source',label:`原话 #${id}`,color:'#e6cb8a',radius:5});
    for(const member of members)edges.push({source:`m:${member}`,target:`s:${id}`,kind:'source',label:`记忆 #${member} 来自同一段原话 #${id}`});
  }
  return {nodes,edges,total:rows.length,visible:shown.length,key:String(hash(nodes.map(n=>n.id).join('|')+edges.map(e=>`${e.source}/${e.target}`).join('|')))};
}

/** Bounded deterministic force layout; the brain outline is a visual constraint only. */
export function layoutMemoryGraph(graph: MemoryGraphModel, brain=true): Record<string,Point> {
  const nodes=graph.nodes, index=new Map(nodes.map((n,i)=>[n.id,i]));
  const p=nodes.map((n,i)=>{
    const h=hash(n.id),a=(h%10000)/10000*Math.PI*2;
    const type=n.memory?.memory_type??(n.kind==='type'?n.id.slice(2):'');
    const anchor=MEMORY_TYPES[type]?.anchor??[(h%2?1:-1)*135,0];
    const r=30+Math.sqrt((h>>>8)%1000/1000)*135;
    return brain?{x:anchor[0]+(n.kind==='type'?0:Math.cos(a)*r),y:anchor[1]+(n.kind==='type'?0:Math.sin(a)*r*.8)}:{x:Math.cos(i*2.39996)*Math.sqrt((i+.5)/Math.max(1,nodes.length))*290,y:Math.sin(i*2.39996)*Math.sqrt((i+.5)/Math.max(1,nodes.length))*240};
  });
  const homes=p.map(q=>({...q})),velocity=p.map(()=>({x:0,y:0}));
  const links=graph.edges.map(e=>({a:index.get(e.source)!,b:index.get(e.target)!,length:e.kind==='type'?145:e.kind==='version'?60:85}));
  for(let step=0;step<140;step++){
    for(let i=0;i<p.length;i++)for(let j=i+1;j<p.length;j++){
      let dx=p[i].x-p[j].x,dy=p[i].y-p[j].y;if(Math.abs(dx)>100||Math.abs(dy)>100)continue;
      if(dx===0&&dy===0){dx=.1;dy=.15;}const d2=Math.max(16,dx*dx+dy*dy),f=Math.min(2,430/d2);
      const d=Math.sqrt(d2);velocity[i].x+=dx/d*f;velocity[i].y+=dy/d*f;velocity[j].x-=dx/d*f;velocity[j].y-=dy/d*f;
    }
    for(const {a,b,length} of links){const dx=p[b].x-p[a].x,dy=p[b].y-p[a].y,d=Math.max(1,Math.hypot(dx,dy)),f=(d-length)*.0009;velocity[a].x+=dx/d*f;velocity[a].y+=dy/d*f;velocity[b].x-=dx/d*f;velocity[b].y-=dy/d*f;}
    for(let i=0;i<p.length;i++){
      const home=brain?homes[i]:{x:0,y:0},pull=nodes[i].kind==='type'?.025:.012;
      velocity[i].x+=(home.x-p[i].x)*pull;velocity[i].y+=(home.y-p[i].y)*pull;
      p[i].x+=velocity[i].x*.72;p[i].y+=velocity[i].y*.72;velocity[i].x*=.7;velocity[i].y*=.7;
      if(brain&&nodes[i].kind!=='type'){
        const side=p[i].x<0?-1:1,cx=side*155,dx=(p[i].x-cx)/220,dy=(p[i].y+15)/255,d=Math.hypot(dx,dy);
        if(d>1){p[i].x=cx+dx/d*220;p[i].y=-15+dy/d*255;}
        if(Math.abs(p[i].x)<12)p[i].x=side*12;
      }else{p[i].x=Math.max(-420,Math.min(420,p[i].x));p[i].y=Math.max(-285,Math.min(285,p[i].y));}
    }
  }
  return Object.fromEntries(nodes.map((n,i)=>[n.id,p[i]]));
}

/** Fictitious, explicitly opt-in UI demonstration. Never sent to the memory API. */
export const DEMO_MEMORIES: MemoryRow[]=Array.from({length:160},(_,i)=>{
  const topics=['阅读','音乐','运动','旅行','咖啡','编程','摄影','园艺','研究','绘画','电影','烘焙','学习','作息','写作','散步'];
  const type=Object.keys(MEMORY_TYPES)[i%5],topic=topics[i%topics.length];
  return {id:-(i+1),content:`演示记忆：${topic} · ${['想尝试新的计划','记录一次经历','偏爱安静的环境','准备周末的安排','整理最近的收获'][i%5]}（${Math.floor(i/16)+1}）`,memory_type:type,status:i%17===0?'superseded':'active',created_at:1700000000+i*3600,strength:.3+(i%7)/10,tags:[topic, i%3?'日常':'探索'],source_message_ids:[1000+Math.floor(i/4)],predecessor_id:i>100&&i%9===0?-(i-80):null};
});
