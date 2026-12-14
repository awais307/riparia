import type { Snapshot } from "../types";

export default function TrajectoryChart({ snap }: { snap: Snapshot }) {
  const W = 640, H = 280, p = 40;
  const total = snap.n_periods * snap.years_per_period;
  const X = (y: number) => p + (y / total) * (W - p - 20);
  const Y = (v: number) => H - p - Math.max(0, Math.min(1, v)) * (H - p - 20);
  const gMax = Math.max(1, ...snap.series.map((s) => s.grievance));
  const lines = [
    { k: "trust", c: "var(--r1)", f: (s: (typeof snap.series)[0]) => s.trust },
    { k: "storage built", c: "var(--r2)", f: (s: (typeof snap.series)[0]) => s.storage },
    { k: `grievance (max ${gMax.toFixed(1)})`, c: "var(--b1)", f: (s: (typeof snap.series)[0]) => s.grievance / gMax },
  ];
  return (
    <svg viewBox={`0 0 ${W} ${H}`} width="100%">
      <line x1={p} y1={H - p} x2={W - 10} y2={H - p} stroke="#b8c4cb" />
      <line x1={p} y1={10} x2={p} y2={H - p} stroke="#b8c4cb" />
      <text x={(W + p) / 2} y={H - 8} textAnchor="middle" fontSize={11} fill="#5d6b75">Year</text>
      {(snap.dry_years ?? []).map((y) => (
        <rect key={y} x={X(y - 1)} y={15} width={X(y) - X(y - 1)} height={H - p - 15} fill="#c8902a" opacity={0.12} />
      ))}
      {Array.from({ length: snap.n_periods - 1 }, (_, i) => (i + 1) * snap.years_per_period).map((y) => (
        <g key={y}>
          <line x1={X(y)} y1={15} x2={X(y)} y2={H - p} stroke="#9aa6ad" strokeDasharray="4 4" />
          <text x={X(y) + 4} y={24} fontSize={11} fill="#5d6b75">Treaty {y / snap.years_per_period + 1}</text>
        </g>
      ))}
      {snap.series.filter((s) => s.dispute).map((s) => (
        <text key={s.year} x={X(s.year)} y={H - p - 6} fontSize={12} textAnchor="middle" fill="var(--b1)">⚖</text>
      ))}
      {lines.map((l, i) => (
        <g key={l.k}>
          <polyline fill="none" stroke={l.c} strokeWidth={2.4}
            points={snap.series.map((s) => `${X(s.year)},${Y(l.f(s))}`).join(" ")} />
          <text x={W - 170} y={40 + i * 16} fontSize={12} fill={l.c} fontWeight={700}>— {l.k}</text>
        </g>
      ))}
      <text x={W - 170} y={40 + 3 * 16} fontSize={11} fill="#9a6b3f">▮ dry year · ⚖ dispute</text>
    </svg>
  );
}
