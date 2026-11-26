import { useEffect, useId, useMemo, useRef, useState } from 'react';
import { Brain, Network, SlidersHorizontal, RotateCcw, X, ArrowUpRight, Sparkles, Move, MousePointer2, ArrowLeft, ArrowRight, ArrowUp, ArrowDown } from 'lucide-react';
import type { MemoryRow } from '../../lib/types';
import { formatTime } from '../../lib/api';
import { buildMemoryGraph, DEMO_MEMORIES, layoutMemoryGraph, MEMORY_TYPES, RELATION_LABELS } from './memoryGraph';
import type { GraphNode, MemoryGraphModel, Point } from './memoryGraph';
import { BRAIN_CONTOURS, INITIAL_ORBIT, ORBIT_STEP, cameraDeltaToWorld, orbitBy, rotatePoint, spatializeLayout } from './graphSpace';
import type { Orbit, Point3 } from './graphSpace';
import './MemoryGraph.css';

type View = { x: number; y: number; k: number };
const INITIAL_VIEW: View = { x: 0, y: 0, k: 1 };
// Decoration shares the graph camera, while remaining separate from memory edges.
function BrainContours({ orbit }: { orbit: Orbit }) {
  const paths = useMemo(() => BRAIN_CONTOURS.map(({points, side, ring}) => ({
    d: points.map((point,i) => { const p = rotatePoint(point, orbit); return `${i ? 'L' : 'M'}${p.x.toFixed(1)},${p.y.toFixed(1)}`; }).join(' ') + 'Z', side, ring,
  })), [orbit]);
  return <g className="mg-brain" aria-hidden="true">{paths.map(({d, side, ring}) => <path key={`${side}:${ring}`} d={d} className={side < 0 ? 'mg-contour-left' : 'mg-contour-right'} />)}</g>;
}

function GraphCanvas({ graph, brain, selected, onSelect, focus }: { graph: MemoryGraphModel; brain: boolean; selected?: string; onSelect: (id: string) => void; focus: boolean }) {
  const svgRef = useRef<SVGSVGElement>(null);
  const [positions, setPositions] = useState(() => spatializeLayout(graph, layoutMemoryGraph(graph, brain), brain));
  const [orbit, setOrbit] = useState(INITIAL_ORBIT);
  const projected = useMemo(() => Object.fromEntries(Object.entries(positions).map(([id, p]) => [id, rotatePoint(p, orbit)])), [positions, orbit]);
  const [view, setView] = useState(INITIAL_VIEW);
  const [hover, setHover] = useState<string>();
  const marker = useId().replace(/:/g, '');
  const gesture = useRef<{ pointer: number; start: Point; view: View; orbit: Orbit; mode: 'node' | 'pan' | 'rotate'; node?: string; position?: Point3; moved: boolean } | null>(null);
  function resetCamera() { setView(INITIAL_VIEW); setOrbit(INITIAL_ORBIT); }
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
    <svg ref={svgRef} className="mg-canvas" viewBox="-520 -340 1040 680" role="group" aria-label="记忆关系图，拖动空白旋转，Shift加拖动平移，拖动节点，滚轮缩放" tabIndex={0}
      onKeyDown={event => {
        if (event.target !== event.currentTarget) return;
        const key = event.key;
        if (key === '+' || key === '=') zoom(1.2); else if (key === '-') zoom(1 / 1.2);
        else if (key === '0') resetCamera();
        else if (['ArrowLeft','ArrowRight','ArrowUp','ArrowDown'].includes(key)) {
          if (event.shiftKey) setView(old => ({ ...old, x: old.x + (key === 'ArrowLeft' ? 30 : key === 'ArrowRight' ? -30 : 0), y: old.y + (key === 'ArrowUp' ? 30 : key === 'ArrowDown' ? -30 : 0) }));
          else setOrbit(old => orbitBy(old, key === 'ArrowLeft' ? -ORBIT_STEP : key === 'ArrowRight' ? ORBIT_STEP : 0, key === 'ArrowUp' ? -ORBIT_STEP : key === 'ArrowDown' ? ORBIT_STEP : 0));
        }
        else return;
        event.preventDefault();
      }}
      onContextMenu={event => event.preventDefault()}
      onPointerDown={event => {
        if ((event.button !== 0 && event.button !== 2) || gesture.current || event.isPrimary === false) return;
        const target = event.target as Element;
        const node = target.closest('[data-node]')?.getAttribute('data-node') ?? undefined;
        const mode = event.shiftKey || event.button === 2 ? 'pan' : node ? 'node' : 'rotate';
        gesture.current = { pointer: event.pointerId, start: point(event.clientX, event.clientY), view, orbit, mode, node, position: node ? positions[node] : undefined, moved: false };
        setHover(undefined);
        event.currentTarget.setPointerCapture?.(event.pointerId);
      }}
      onPointerMove={event => {
        const drag = gesture.current;
        if (!drag || drag.pointer !== event.pointerId) return;
        const p = point(event.clientX, event.clientY), dx = p.x - drag.start.x, dy = p.y - drag.start.y;
        if (Math.hypot(dx,dy) > 3) drag.moved = true;
        if (!drag.moved) return;
        if (drag.mode === 'node' && drag.node && drag.position) {
          const delta = cameraDeltaToWorld({ x: dx / drag.view.k, y: dy / drag.view.k }, drag.orbit);
          const origin = drag.position;
          setPositions(old => ({ ...old, [drag.node!]: { x: origin.x + delta.x, y: origin.y + delta.y, z: origin.z + delta.z } }));
        } else if (drag.mode === 'rotate') setOrbit(orbitBy(drag.orbit, dx * .007, dy * .007));
        else setView({ ...drag.view, x: drag.view.x + dx, y: drag.view.y + dy });
      }}
      onPointerUp={event => { const drag = gesture.current; if (drag?.pointer !== event.pointerId) return; if (!drag.moved && drag.mode === 'node' && drag.node) onSelect(drag.node); gesture.current = null; event.currentTarget.releasePointerCapture?.(event.pointerId); }}
      onPointerCancel={event => { if (gesture.current?.pointer === event.pointerId) gesture.current = null; }}
      onLostPointerCapture={() => { gesture.current = null; }}>
      <defs>
        <radialGradient id={`${marker}-glow`}><stop offset="0" stopColor="#69519c" stopOpacity=".16" /><stop offset="1" stopColor="#0d1019" stopOpacity="0" /></radialGradient>
        <marker id={`${marker}-arrow`} markerWidth="6" markerHeight="6" refX="9" refY="3" orient="auto"><path d="M 0 0 L 6 3 L 0 6 Z" fill="#c7b6ee" /></marker>
      </defs>
      <g transform={`translate(${view.x} ${view.y}) scale(${view.k})`} data-testid="graph-viewport" data-yaw={orbit.yaw} data-pitch={orbit.pitch}>
        <ellipse rx="470" ry="315" fill={`url(#${marker}-glow)`} />
        {brain && <BrainContours orbit={orbit} />}
        <g aria-hidden="true">{graph.edges.filter(edge => visible(edge.source) && visible(edge.target)).map((edge,i) => {
          const a = projected[edge.source], b = projected[edge.target], highlighted = edge.source === active || edge.target === active;
          const bend = edge.kind === 'version' ? .13 : .06;
          return <path key={i} d={`M${a.x},${a.y} Q${(a.x+b.x)/2-(b.y-a.y)*bend},${(a.y+b.y)/2+(b.x-a.x)*bend} ${b.x},${b.y}`} fill="none" className={`mg-link mg-link-${edge.kind}${highlighted ? ' mg-link-active' : ''}`} opacity={active && !highlighted ? .08 : undefined} markerEnd={edge.kind === 'version' ? `url(#${marker}-arrow)` : undefined}><title>{edge.label}</title></path>;
        })}</g>
        {graph.nodes.filter(node => visible(node.id)).sort((a,b) => projected[a.id].z - projected[b.id].z).map(node => {
          const p = projected[node.id], chosen = node.id === selected, related = adjacent.has(node.id);
          const depthScale = Math.max(.65, Math.min(1.3, 1 + p.z / 900));
          const radius = (node.kind === 'memory' ? node.radius * .55 : node.kind === 'type' ? 5 : 2.3) * depthScale;
          const label = node.label.length > 15 ? node.label.slice(0,15) + '…' : node.label;
          return <g key={node.id} data-node={node.id} transform={`translate(${p.x} ${p.y})`} role="button" tabIndex={0} aria-label={node.kind === 'memory' ? `记忆 #${node.memory!.id}：${node.label}` : node.label} aria-pressed={chosen}
            className={`mg-node mg-node-${node.kind}${chosen ? ' mg-node-selected' : ''}`} style={{ color: node.color, opacity: (active && !related ? .16 : 1) * Math.max(.45, Math.min(1, .8 + p.z / 900)) }}
            onMouseEnter={() => setHover(node.id)} onMouseLeave={() => setHover(undefined)}
            onKeyDown={event => { if (event.key === 'Enter' || event.key === ' ') { event.preventDefault(); onSelect(node.id); } }}>
            <title>{node.label}</title>
            <circle r={Math.max(12, radius + 7)} className="mg-node-hit" /><circle r={radius + 6} className="mg-node-halo" /><circle r={radius + 2.5} className="mg-node-bloom" />
            <circle r={radius} fill={node.color} fillOpacity={node.memory?.status === 'superseded' ? .35 : .9} stroke={node.color} strokeDasharray={node.memory && node.memory.status !== 'active' ? '2 2' : undefined} />
            {(node.kind === 'type' || chosen || hover === node.id || (graph.visible < 12 && node.kind === 'memory') || view.k > 2.8) && <text x={radius + 10} y="4" fill={node.color} fontSize={node.kind === 'type' ? 12 : 11}>{label}</text>}
          </g>;
        })}
      </g>
    </svg>
    <div className="mg-zoom"><button type="button" aria-label="放大图谱" onClick={() => zoom(1.25)}>＋</button><button type="button" aria-label="缩小图谱" onClick={() => zoom(.8)}>−</button><button type="button" onClick={resetCamera} aria-label="复位"> <RotateCcw size={14} /></button><span>{Math.round(view.k * 100)}%</span></div>
    <div className="mg-orbit" role="group" aria-label="旋转图谱">
      <button aria-label="向左旋转" onClick={() => setOrbit(old => orbitBy(old, -ORBIT_STEP, 0))}><ArrowLeft size={13} /></button>
      <button aria-label="向上旋转" onClick={() => setOrbit(old => orbitBy(old, 0, -ORBIT_STEP))}><ArrowUp size={13} /></button>
      <button aria-label="向下旋转" onClick={() => setOrbit(old => orbitBy(old, 0, ORBIT_STEP))}><ArrowDown size={13} /></button>
      <button aria-label="向右旋转" onClick={() => setOrbit(old => orbitBy(old, ORBIT_STEP, 0))}><ArrowRight size={13} /></button>
    </div>
    <span className="mg-canvas-hint"><Move size={12} /> 拖动旋转 <span>·</span> Shift＋拖动平移 <span>·</span> 滚轮缩放</span>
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
    <header className="mg-toolbar">
      <div className="mg-title"><span className="mg-eyebrow">MEMORY ATLAS</span><h2>记忆的脉络<span>让每个念头，找到连接。</span></h2></div>
      <div className="mg-actions">
        <div className="mg-segment" aria-label="图谱布局"><button aria-pressed={brain} onClick={() => setBrain(true)}><Brain size={14} />脑形网络</button><button aria-pressed={!brain} onClick={() => setBrain(false)}><Network size={14} />自由网络</button></div>
        <details className="mg-display"><summary><SlidersHorizontal size={14} />显示</summary><div className="mg-display-panel">
          <span className="mg-eyebrow">连线与视图</span>
          <div className="mg-relations">{(['tags','sources','versions'] as const).map(key => <label key={key}><input type="checkbox" checked={options[key]} onChange={event => setOptions(old => ({ ...old, [key]: event.target.checked }))} />{{tags:'标签',sources:'原话',versions:'版本'}[key]}</label>)}</div>
          <label className="mg-focus"><input type="checkbox" checked={focus} disabled={!selected} onChange={event => setFocus(event.target.checked)} />局部关系</label>
          <button onClick={() => setEpoch(old => old + 1)}><RotateCcw size={13} />重新布局</button>
        </div></details>
      </div>
    </header>
    <div className={`mg-workspace${selected ? ' mg-has-selection' : ''}${!graph.visible ? ' mg-is-empty' : ''}`}>
      <div className="mg-stage">
        <GraphCanvas key={`${demo}:${graph.key}:${brain}:${epoch}`} graph={graph} brain={brain} selected={selected?.id} onSelect={setSelection} focus={focus} />
        <div className="mg-stage-heading"><span className="mg-live-dot" /><span>{demo ? '演示空间' : '个人记忆空间'}</span><span className="mg-stage-divider">/</span><span>{brain ? '脑形视图' : '关系视图'}</span></div>
        {demo && <div className="mg-demo" role="status"><Sparkles size={12} /><span>160 条虚构记忆 · 不会写入记忆库</span></div>}
        {!graph.visible && <div className="mg-empty"><span className="mg-empty-icon"><Brain size={23} strokeWidth={1} /></span><h3>让记忆慢慢连接起来</h3><p>这里还没有匹配的记忆。<br />先走进一片演示网络，看看念头如何相连。</p><button onClick={() => changeDemo(true)}>预览脑形图谱<ArrowUpRight size={14} /></button></div>}
        {!selected && graph.visible > 0 && <div className="mg-explore-hint"><MousePointer2 size={14} /><span>选择一个光点，展开它的故事。</span></div>}
      </div>
      {selected && <aside className="mg-inspector" aria-label="图谱节点详情">
        <div className="mg-inspector-heading"><span className="mg-eyebrow">{demo ? 'DEMO MEMORY' : 'MEMORY DETAIL'}</span><button aria-label="关闭节点详情" onClick={() => {setSelection(undefined); setFocus(false);}}><X size={15} /></button></div>
        <div className="mg-node-type"><i style={{background:selected.color}} />{selected.memory ? MEMORY_TYPES[selected.memory.memory_type]?.label ?? selected.memory.memory_type : {type:'类型节点',tag:'标签节点',source:'原话节点'}[selected.kind as 'type'|'tag'|'source']}</div>
        <h3>{selected.label}</h3>
        {selected.memory && <><p className="muted">{demo ? '虚构演示' : `记忆 #${selected.memory.id}`} · {selected.memory.status === 'active' ? '当前版本' : '历史版本'}<br />{formatTime(selected.memory.created_at)}</p>{!demo && <button className="mg-open-source" onClick={() => onOpenMemory(selected.memory!)}>查看来源 / 纠错<ArrowUpRight size={13} /></button>}</>}
        <h4>直接关联<span>{related.length}</span></h4>
        <div className="mg-related-list">{related.map(renderNode)}</div>
      </aside>}
    </div>
    <footer className="mg-footer">
      <div className="mg-count"><strong>{graph.visible}</strong> 条记忆<span>·</span>{graph.edges.length} 条连接</div>
      <div className="mg-legend">{Object.values(MEMORY_TYPES).map(type => <span key={type.label}><i style={{background:type.color}} />{type.label}</span>)}</div>
      <button className="mg-demo-toggle" onClick={() => changeDemo(!demo)}>{demo ? '返回真实记忆' : '查看图谱演示'}<ArrowUpRight size={12} /></button>
    </footer>
    <details className="mg-about"><summary>关于这些连接</summary><p className="mg-note">连线依据已有标签、原话来源和版本记录；类型节点用于归组。脑形线框仅为装饰轮廓，不代表真实脑区或记忆关系。{graph.total > graph.visible && ` 图谱显示前 ${graph.visible} 条；可缩小筛选范围，或在列表查看全部 ${graph.total} 条。`}</p><div className="mg-edge-legend">{Object.entries(RELATION_LABELS).map(([key,label]) => <span key={key}><i className={`mg-edge-sample mg-link-${key}`} />{label}</span>)}</div></details>
    {graph.total > graph.visible && <p className="mg-limit">已显示前 {graph.visible} 条记忆。缩小筛选范围可查看其他记忆，列表可查看全部 {graph.total} 条。</p>}
  </section>;
}
