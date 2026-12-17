import type { Snapshot } from "../types";

/** Your own score for every offer this period: are the two sides converging? */
export default function OfferTrack({ snap }: { snap: Snapshot }) {
  const me = snap.side;
  const pts = snap.offers.filter((o) => o.scores[me] !== undefined).map((o, i) => ({ i, mine: o.party === me, v: o.scores[me]! }));
  if (pts.length < 2) return null;
  const W = 320, H = 110, p = 22;
  const X = (i: number) => p + (i / (pts.length - 1)) * (W - 2 * p);
  const Y = (v: number) => H - 14 - (v / 100) * (H - 24);
  const line = (mine: boolean) => pts.filter((q) => q.mine === mine).map((q) => `${X(q.i)},${Y(q.v)}`).join(" ");
  const batna = snap.batnas[me] ?? 0;
  return (
    <div>
      <svg viewBox={`0 0 ${W} ${H}`} width="100%" role="img" aria-label="What each offer is worth to you, in order">
        <line x1={p} x2={W - p} y1={Y(batna)} y2={Y(batna)} stroke="#5d6b75" strokeDasharray="3 3" />
        <text x={W - p} y={Y(batna) + 12} textAnchor="end" fontSize={10} fill="#5d6b75">your BATNA</text>
        <polyline points={line(true)} fill="none" stroke="var(--river)" strokeWidth={2} />
        <polyline points={line(false)} fill="none" stroke="var(--earth)" strokeWidth={2} />
        {pts.map((q) => (
          <g key={q.i}>
            <circle cx={X(q.i)} cy={Y(q.v)} r={3.5} fill={q.mine ? "var(--river)" : "var(--earth)"} />
            <text x={X(q.i)} y={Y(q.v) - 7} textAnchor="middle" fontSize={10} fill="#1d2a33">{q.v.toFixed(0)}</text>
          </g>
        ))}
      </svg>
      <div className="note" style={{ marginTop: 0 }}>What each offer is worth to you. Blue = yours, brown = theirs. The gap closing means you are converging.</div>
    </div>
  );
}
