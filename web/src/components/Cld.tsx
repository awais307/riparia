import { EDGES, LOOP_META, NODES, edgeColor, edgePath, type NodeId } from "./cldLayout";
import { LOOPS, type Loop } from "../types";

interface Props {
  selected: Loop;
  onSelect: (l: Loop) => void;
  dominant?: Loop | null;
  shares?: Partial<Record<Loop, number>>; // 0..1 activity of each loop last period
}

export default function Cld({ selected, onSelect, dominant, shares }: Props) {
  const strength = (l: Loop) => 0.35 + 0.65 * (shares?.[l] ?? 0);
  return (
    <div>
      <svg viewBox="0 0 800 480" width="100%" role="img" aria-label="Causal loop diagram of the treaty system">
        <defs>
          {[...LOOPS, "link" as const].map((k) => (
            <marker key={k} id={`ar-${k}`} viewBox="0 0 10 10" refX="9" refY="5" markerWidth="7" markerHeight="7" orient="auto-start-reverse">
              <path d="M0,0 L10,5 L0,10 z" fill={k === "link" ? "#8a979f" : LOOP_META[k].color} />
            </marker>
          ))}
        </defs>
        {EDGES.map((e, i) => {
          const { d, labelX, labelY } = edgePath(e);
          const on = e.loop === selected;
          const base = e.loop === "link" ? 0.25 : 0.2 + 0.25 * strength(e.loop);
          return (
            <g key={i} style={{ transition: "opacity .3s" }} opacity={on ? 1 : base}>
              <path d={d} fill="none" stroke={edgeColor(e)} strokeWidth={on ? 3 : 1.6} markerEnd={`url(#ar-${e.loop})`} />
              <text x={labelX} y={labelY} textAnchor="middle" fontSize={13} fontWeight={700} fill={edgeColor(e)}>
                {e.polarity === "-" ? "−" : "+"}
              </text>
            </g>
          );
        })}
        {(Object.keys(NODES) as NodeId[]).map((k) => {
          const n = NODES[k];
          const w = n.label.length * 7.2 + 14;
          return (
            <g key={k}>
              <rect x={n.x - w / 2} y={n.y - 13} width={w} height={26} rx={13}
                fill={n.exogenous ? "#fff8ea" : "#fff"} stroke={n.exogenous ? "#c8902a" : "#c9d3d9"} strokeDasharray={n.exogenous ? "4 3" : undefined} />
              <text x={n.x} y={n.y + 4} textAnchor="middle" fontSize={13} fontWeight={600}>{n.label}</text>
            </g>
          );
        })}
        {LOOPS.map((l) => {
          const m = LOOP_META[l];
          return (
            <g key={l} onClick={() => onSelect(l)} style={{ cursor: "pointer" }}>
              <circle cx={m.pos[0]} cy={m.pos[1]} r={l === dominant ? 21 : 17} fill={l === dominant ? m.color : "#fff"} stroke={m.color} strokeWidth={2} />
              <text x={m.pos[0]} y={m.pos[1] + 4} textAnchor="middle" fontWeight={800} fontSize={12} fill={l === dominant ? "#fff" : m.color}>{l}</text>
            </g>
          );
        })}
      </svg>
      <div className="loopbtns">
        {LOOPS.map((l) => (
          <button key={l} onClick={() => onSelect(l)}
            style={l === selected ? { background: LOOP_META[l].color, color: "#fff", borderColor: LOOP_META[l].color } : undefined}>
            {LOOP_META[l].name}{l === dominant ? " ★" : ""}
          </button>
        ))}
      </div>
      <div className="explain">
        <b style={{ color: LOOP_META[selected].color }}>{LOOP_META[selected].name}</b>
        {selected === dominant && <i> · drove the last period</i>}
        <br />{LOOP_META[selected].text} <i>Lever: {LOOP_META[selected].lever}</i>
      </div>
    </div>
  );
}
