import {buildMemoryGraph,layoutMemoryGraph,DEMO_MEMORIES} from './memoryGraph';
import type {MemoryRow} from '../../lib/types';
const row=(id:number,extra:Partial<MemoryRow>={}):MemoryRow=>({id,content:'相同文字不代表相同来源',memory_type:'fact',status:'active',created_at:1,...extra});
it('uses recorded tags, shared source IDs and directed versions without inventing semantic links',()=>{
  const g=buildMemoryGraph([row(1,{tags:['阅读'],source_message_ids:[31,31]}),row(2,{tags:['阅读'],source_message_ids:[31],predecessor_id:1}),row(3)]);
  expect(g.edges.filter(e=>e.kind==='source')).toHaveLength(2);
  expect(g.edges.filter(e=>e.kind==='tag')).toHaveLength(2);
  expect(g.edges).toContainEqual({source:'m:1',target:'m:2',kind:'version',label:'#1 → #2 的版本变更'});
  expect(g.edges.filter(e=>e.source==='m:3'||e.target==='m:3').every(e=>e.kind==='type')).toBe(true);
  const filtered=buildMemoryGraph([row(2,{predecessor_id:1})]);
  expect(filtered.edges.some(e=>e.kind==='version')).toBe(false);
});
it('bounds dense data and produces deterministic finite brain positions, including isolated memories',()=>{
  const g=buildMemoryGraph(Array.from({length:1000},(_,i)=>row(i+1,{tags:['共享'],source_message_ids:[1]})));
  expect(g.visible).toBe(300);expect(g.total).toBe(1000);expect(g.nodes.length).toBeLessThanOrEqual(445);
  const a=layoutMemoryGraph(g),b=layoutMemoryGraph(g);
  expect(a).toEqual(b);expect(Object.values(a).every(p=>Number.isFinite(p.x)&&Number.isFinite(p.y)&&Math.abs(p.x)<450&&Math.abs(p.y)<300)).toBe(true);
  expect(buildMemoryGraph([]).nodes).toEqual([]);
  expect(DEMO_MEMORIES.every(m=>m.id<0)).toBe(true);
});
