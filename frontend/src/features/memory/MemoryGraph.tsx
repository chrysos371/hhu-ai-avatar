import { useEffect, useId, useMemo, useRef, useState } from 'react';
import type { MemoryRow } from '../../lib/types';
import { formatTime } from '../../lib/api';
import { buildMemoryGraph, DEMO_MEMORIES, layoutMemoryGraph, MEMORY_TYPES, RELATION_LABELS } from './memoryGraph';
import type { GraphNode, MemoryGraphModel, Point } from './memoryGraph';
import './MemoryGraph.css';

type View = { x: number; y: number; k: number };
const INITIAL_VIEW: View = { x: 0, y: 0, k: 1 };
const LOBE = 'M -18 -265 C -60 -295 -115 -285 -143 -269 C -204 -287 -249 -260 -271 -228 C -330 -224 -362 -184 -355 -139 C -401 -107 -401 -47 -377 -18 C -408 26 -390 85 -359 108 C -365 163 -322 206 -279 205 C -249 251 -202 260 -163 240 C -115 272 -57 254 -25 217 C -10 170 -18 117 -16 62 C -24 11 -13 -33 -20 -85 C -12 -140 -24 -210 -18 -265 Z';

function BrainOutline() {
  return <g className="mg-brain" aria-hidden="true">
    {[-1, 1].map(side => <g key={side} transform={side === 1 ? undefined : 'scale(-1 1)'}>
      <path d={LOBE} className="mg-lobe" />
      <path d="M -143 -269 C -155 -235 -100 -220 -108 -180 S -178 -167 -188 -113 S -138 -67 -156 -13 S -217 30 -198 85 S -130 139 -163 240 M -271 -228 C -249 -190 -307 -170 -280 -125 S -205 -112 -222 -59 S -315 -25 -290 34 S -231 65 -254 120 S -302 153 -279 205 M -355 -139 Q -314 -96 -337 -60 M -108 -180 Q -51 -162 -68 -113 M -359 108 Q -308 95 -304 147 M -198 85 Q -89 71 -76 119 Q -49 153 -25 217" className="mg-fold" />
    </g>)}
    <path d="M 0 -274 L 0 245" className="mg-midline" />
  </g>;
}

function GraphCanvas({ graph, brain, selected, onSelect, focus }: { graph: MemoryGraphModel; brain: boolean; selected?: string; onSelect: (id: string) => void; focus: boolean }) {
  const svgRef = useRef<SVGSVGElement>(null);
  const [positions, setPositions] = useState(() => layoutMemoryGraph(graph, brain));
  const [view, setView] = useState(INITIAL_VIEW);
  const [hover, setHover] = useState<string>();
  const marker = useId().replace(/:/g, '');
  const gesture = useRef<{ pointer: number; start: Point; view: View; node?: string; position?: Point; moved: boolean } | null>(null);
  const active = hover ?? selected;
  const adjacent = new Set<string>(active ? [active] : []);
  graph.edges.forEach(edge => { if (edge.source === active) adjacent.add(edge.target); if (edge.target === active) adjacent.add(edge.source); });
  const focusIds = new Set<string>(selected ? [selected] : []);
  graph.edges.forEach(edge => { if (edge.source === selected) focusIds.add(edge.target); if (edge.target === selected) focusIds.add(edge.source); });
  // A local view includes memories connected through the selected tag/source/type.
  const firstHop = new Set(focusIds);
  graph.edges.forEach(edge => { if (firstHop.has(edge.source)) focusIds.add(edge.target); if (firstHop.has(edge.target)) focusIds.add(edge.source); });
  const visible = (id: string) => !focus || !selected || focusIds.has(id);
  function point(clientX: number, clientY: number): Point {
    const svg = svgRef.current!;
    const ctm = svg.getScreenCTM?.();
    if (ctm && typeof DOMPoint !== 'undefined') return new DOMPoint(clientX, clientY).matrixTransform(ctm.inverse());
    const rect = svg.getBoundingClientRect();
    return { x: (clientX - rect.left) / (rect.width || 1040) * 1040 - 520, y: (clientY - rect.top) / (rect.height || 680) * 680 - 340 };
  }
  function zoom(factor: number, center: Point = { x: 0, y: 0 }) {
    setView(old => { const k = Math.max(.4, Math.min(3.3, old.k * factor)); return { k, x: center.x - (center.x - old.x) * k / old.k, y: center.y - (center.y - old.y) * k / old.k }; });
  }
  useEffect(() => {
    const svg = svgRef.current!;
    const wheel = (event: WheelEvent) => { event.preventDefault(); zoom(Math.exp(-Math.max(-120, Math.min(120, event.deltaY)) * .003), point(event.clientX, event.clientY)); };
    svg.addEventListener('wheel', wheel, { passive: false });
    return () => svg.removeEventListener('wheel', wheel);
  }, []);
  return <div className="mg-canvas-wrap">
    <svg ref={svgRef} className="mg-canvas" viewBox="-520 -340 1040 680" role="group" aria-label="记忆关系图，可拖动节点、拖动空白平移、滚轮缩放" tabIndex={0}
      onKeyDown={event => {
        if (event.target !== event.currentTarget) return;
        const key = event.key;
        if (key === '+' || key === '=') zoom(1.2); else if (key === '-') zoom(1 / 1.2);
        else if (key === '0') setView(INITIAL_VIEW);
        else if (['ArrowLeft','ArrowRight','ArrowUp','ArrowDown'].includes(key)) setView(old => ({ ...old, x: old.x + (key === 'ArrowLeft' ? 30 : key === 'ArrowRight' ? -30 : 0), y: old.y + (key === 'ArrowUp' ? 30 : key === 'ArrowDown' ? -30 : 0) }));
        else return;
        event.preventDefault();
      }}
      onPointerDown={event => {
        if (event.button !== 0) return;
        const target = event.target as Element;
        const node = target.closest('[data-node]')?.getAttribute('data-node') ?? undefined;
        gesture.current = { pointer: event.pointerId, start: point(event.clientX, event.clientY), view, node, position: node ? positions[node] : undefined, moved: false };
        event.currentTarget.setPointerCapture?.(event.pointerId);
      }}
      onPointerMove={event => {
        const drag = gesture.current;
        if (!drag || drag.pointer !== event.pointerId) return;
        const p = point(event.clientX, event.clientY), dx = p.x - drag.start.x, dy = p.y - drag.start.y;
        if (Math.hypot(dx,dy) > 3) drag.moved = true;
        if (!drag.moved) return;
        if (drag.node && drag.position) setPositions(old => ({ ...old, [drag.node!]: { x: drag.position!.x + dx / drag.view.k, y: drag.position!.y + dy / drag.view.k } }));
        else setView({ ...drag.view, x: drag.view.x + dx, y: drag.view.y + dy });
      }}
      onPointerUp={event => { const drag = gesture.current; if (drag && !drag.moved && drag.node) onSelect(drag.node); gesture.current = null; event.currentTarget.releasePointerCapture?.(event.pointerId); }}
      onPointerCancel={() => { gesture.current = null; }}>
      <defs>
        <radialGradient id={`${marker}-glow`}><stop offset="0" stopColor="#29425d" stopOpacity=".32" /><stop offset="1" stopColor="#111b2a" stopOpacity="0" /></radialGradient>
        <marker id={`${marker}-arrow`} markerWidth="6" markerHeight="6" refX="9" refY="3" orient="auto"><path d="M 0 0 L 6 3 L 0 6 Z" fill="#f0cf8f" /></marker>
      </defs>
      <g transform={`translate(${view.x} ${view.y}) scale(${view.k})`} data-testid="graph-viewport">
        <ellipse rx="470" ry="315" fill={`url(#${marker}-glow)`} />
        {brain && <BrainOutline />}
        <g aria-hidden="true">{graph.edges.filter(edge => visible(edge.source) && visible(edge.target)).map((edge,i) => {
          const a = positions[edge.source], b = positions[edge.target], highlighted = edge.source === active || edge.target === active;
          return <line key={i} x1={a.x} y1={a.y} x2={b.x} y2={b.y} className={`mg-link mg-link-${edge.kind}${highlighted ? ' mg-link-active' : ''}`} opacity={active && !highlighted ? .12 : undefined} markerEnd={edge.kind === 'version' ? `url(#${marker}-arrow)` : undefined}><title>{edge.label}</title></line>;
        })}</g>
        {graph.nodes.filter(node => visible(node.id)).map(node => {
          const p = positions[node.id], chosen = node.id === selected, related = adjacent.has(node.id);
          const label = node.label.length > 15 ? node.label.slice(0,15) + '…' : node.label;
          return <g key={node.id} data-node={node.id} transform={`translate(${p.x} ${p.y})`} role="button" tabIndex={0} aria-label={node.kind === 'memory' ? `记忆 #${node.memory!.id}：${node.label}` : node.label} aria-pressed={chosen}
            className={`mg-node mg-node-${node.kind}${chosen ? ' mg-node-selected' : ''}`} style={{ color: node.color, opacity: active && !related ? .22 : 1 }}
            onMouseEnter={() => setHover(node.id)} onMouseLeave={() => setHover(undefined)}
            onKeyDown={event => { if (event.key === 'Enter' || event.key === ' ') { event.preventDefault(); onSelect(node.id); } }}>
            <title>{node.label}</title>
            <circle r={node.radius + 6} className="mg-node-halo" />
            <circle r={node.radius} fill={node.color} fillOpacity={node.memory?.status === 'superseded' ? .4 : .95} stroke={node.color} strokeDasharray={node.memory && node.memory.status !== 'active' ? '2 2' : undefined} />
            {(node.kind === 'type' || chosen || hover === node.id || graph.visible < 22 || view.k > 2.5) && <text x={node.radius + 6} y="4" fill={node.color} fontSize={node.kind === 'type' ? 13 : 11}>{label}</text>}
          </g>;
        })}
      </g>
    </svg>
    <div className="mg-zoom"><button type="button" aria-label="放大图谱" onClick={() => zoom(1.25)}>＋</button><button type="button" aria-label="缩小图谱" onClick={() => zoom(.8)}>−</button><button type="button" onClick={() => setView(INITIAL_VIEW)}>复位</button><span>{Math.round(view.k * 100)}%</span></div>
    <span className="mg-canvas-hint">拖动节点 / 空白平移 · 滚轮缩放</span>
  </div>;
}

export function MemoryGraph({ rows, onOpenMemory }: { rows: MemoryRow[]; onOpenMemory: (row: MemoryRow) => void }) {
  const [demo, setDemo] = useState(false), [brain, setBrain] = useState(true), [epoch, setEpoch] = useState(0);
  const [options, setOptions] = useState({ tags: true, sources: true, versions: true });
  const [selection, setSelection] = useState<string>(), [focus, setFocus] = useState(false);
  const graph = useMemo(() => buildMemoryGraph(demo ? DEMO_MEMORIES : rows, options), [demo,rows,options]);
  const selected = graph.nodes.find(node => node.id === selection);
  const neighbors = new Set(graph.edges.flatMap(edge => edge.source === selection ? [edge.target] : edge.target === selection ? [edge.source] : []));
  const related = graph.nodes.filter(node => neighbors.has(node.id));
  function changeDemo(value: boolean) { setDemo(value); setSelection(undefined); setFocus(false); }
  function renderNode(node: GraphNode) { return <button key={node.id} className="mg-related" onClick={() => setSelection(node.id)}><i style={{ background: node.color }} />{node.label}</button>; }
  return <section className="memory-graph" aria-label="记忆网络">
    <div className="mg-toolbar">
      <div className="mg-segment" aria-label="图谱布局"><button aria-pressed={brain} onClick={() => setBrain(true)}>脑形网络</button><button aria-pressed={!brain} onClick={() => setBrain(false)}>自由网络</button></div>
      <div className="mg-relations">{(['tags','sources','versions'] as const).map(key => <label key={key}><input type="checkbox" checked={options[key]} onChange={event => setOptions(old => ({ ...old, [key]: event.target.checked }))} />{{tags:'标签',sources:'原话',versions:'版本'}[key]}</label>)}</div>
      <button className="button secondary small" onClick={() => setEpoch(old => old + 1)}>重新布局</button>
      <label className="mg-focus"><input type="checkbox" checked={focus} disabled={!selected} onChange={event => setFocus(event.target.checked)} />局部关系</label>
      <button className="button secondary small mg-demo-toggle" onClick={() => changeDemo(!demo)}>{demo ? '返回真实记忆' : '查看图谱演示'}</button>
    </div>
    {demo && <div className="mg-demo" role="status">演示模式 · 160 条虚构记忆，仅展示交互效果，不会写入记忆库。</div>}
    <div className="mg-workspace">
      <div className="mg-stage">
        <GraphCanvas key={`${demo}:${graph.key}:${brain}:${epoch}`} graph={graph} brain={brain} selected={selected?.id} onSelect={setSelection} focus={focus} />
        {!graph.visible && <div className="mg-empty"><span>MEMORY NETWORK</span><h2>让记忆慢慢连接起来</h2><p>当前筛选下没有记忆。聊天产生记忆后，会在这里形成网络。</p><button className="button" onClick={() => changeDemo(true)}>预览脑形图谱</button></div>}
        <div className="mg-count">{graph.visible} 条记忆 · {graph.nodes.length - graph.visible} 个关联节点 · {graph.edges.length} 条连线</div>
      </div>
      <aside className="mg-inspector" aria-label="图谱节点详情">
        <span className="mg-eyebrow">{demo ? 'DEMO EXPLORER' : 'MEMORY EXPLORER'}</span>
        {selected ? <>
          <div className="mg-node-type"><i style={{background:selected.color}} />{selected.memory ? MEMORY_TYPES[selected.memory.memory_type]?.label ?? selected.memory.memory_type : {type:'类型节点',tag:'标签节点',source:'原话节点'}[selected.kind as 'type'|'tag'|'source']}</div>
          <h3>{selected.label}</h3>
          {selected.memory && <><p className="muted">{demo ? '虚构演示' : `记忆 #${selected.memory.id}`} · {selected.memory.status === 'active' ? '当前版本' : '历史版本'}<br />{formatTime(selected.memory.created_at)}</p>{!demo && <button className="button secondary small" onClick={() => onOpenMemory(selected.memory!)}>查看来源 / 纠错</button>}</>}
          <h4>直接关联 · {related.length}</h4>
          <div className="mg-related-list">{related.map(renderNode)}</div>
        </> : <><h3>每一段记忆，<br />都有来处。</h3><p>点击一个光点查看记忆，沿连线探索它的标签、原话和版本。</p><p className="muted">悬停聚焦关联，拖动整理布局。选中节点后可开启局部关系。</p></>}
        <div className="mg-legend">{Object.values(MEMORY_TYPES).map(type => <span key={type.label}><i style={{background:type.color}} />{type.label}</span>)}</div>
      </aside>
    </div>
    <p className="mg-note">连线依据已有标签、原话来源和版本记录；类型节点用于归组。脑形轮廓用于展示，不表示真实脑区。{graph.total > graph.visible && ` 为保持流畅，图谱显示前 ${graph.visible} 条；可缩小筛选范围，或在列表查看全部 ${graph.total} 条。`}</p>
    <div className="mg-edge-legend">{Object.entries(RELATION_LABELS).map(([key,label]) => <span key={key}><i className={`mg-edge-sample mg-link-${key}`} />{label}</span>)}</div>
  </section>;
}
