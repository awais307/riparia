import { LOOP_META } from "./cldLayout";
import { LOOPS, type Loop } from "../types";

export default function DominanceBars({ counts }: { counts: Record<string, Record<Loop, number>> }) {
  const W = 420, H = 300, p = 40;
  const periods = Object.keys(counts).sort();
  const max = Math.max(1, ...periods.map((k) => LOOPS.reduce((a, l) => a + counts[k][l], 0)));
  const unit = (H - p - 20) / max;
  return (
    <svg viewBox={`0 0 ${W} ${H}`} width="100%">
      <line x1={p} y1={H - p} x2={W - 10} y2={H - p} stroke="#b8c4cb" />
      {periods.map((k, i) => {
        let y = H - p;
        const x = p + 30 + i * 110;
        return (
          <g key={k}>
            {LOOPS.map((l) => {
              const h = counts[k][l] * unit;
              y -= h;
              return (
                <g key={l}>
                  <rect x={x} y={y} width={60} height={h} fill={LOOP_META[l].color} />
                  {counts[k][l] > 0 && h > 14 && (
                    <text x={x + 30} y={y + h / 2 + 4} textAnchor="middle" fontSize={11} fill="#fff" fontWeight={700}>{l} · {counts[k][l]}</text>
                  )}
                </g>
              );
            })}
            <text x={x + 30} y={H - p + 16} textAnchor="middle" fontSize={12}>P{k}</text>
          </g>
        );
      })}
    </svg>
  );
}
