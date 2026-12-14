export interface ChartPoint { a: number; b: number; color: string; label?: string; hollow?: boolean; cross?: boolean }

export default function ParetoChart({ frontier, points, batnas, names }: {
  frontier: [number, number][]; points: ChartPoint[]; batnas?: { A: number; B: number }; names: { A: string; B: string };
}) {
  const W = 420, H = 300, p = 40;
  const all = [...frontier.map(([a, b]) => ({ a, b })), ...points];
  const minA = Math.max(0, Math.min(...all.map((x) => x.a), batnas?.A ?? 100) - 5);
  const minB = Math.max(0, Math.min(...all.map((x) => x.b), batnas?.B ?? 100) - 5);
  const maxA = Math.min(100, Math.max(...all.map((x) => x.a)) + 3);
  const maxB = Math.min(100, Math.max(...all.map((x) => x.b)) + 3);
  const X = (a: number) => p + ((a - minA) / (maxA - minA || 1)) * (W - p - 15);
  const Y = (b: number) => H - p - ((b - minB) / (maxB - minB || 1)) * (H - p - 15);
  const sorted = [...frontier].sort((x, y) => x[0] - y[0]);
  return (
    <svg viewBox={`0 0 ${W} ${H}`} width="100%">
      <line x1={p} y1={H - p} x2={W - 10} y2={H - p} stroke="#b8c4cb" />
      <line x1={p} y1={10} x2={p} y2={H - p} stroke="#b8c4cb" />
      <text x={(W + p) / 2} y={H - 8} textAnchor="middle" fontSize={11} fill="#5d6b75">Value to {names.A}</text>
      <text x={12} y={(H - p) / 2} fontSize={11} fill="#5d6b75" textAnchor="middle" transform={`rotate(-90 12 ${(H - p) / 2})`}>Value to {names.B}</text>
      {batnas && (
        <g>
          <rect x={X(batnas.A)} y={15} width={Math.max(0, W - 15 - X(batnas.A))} height={Math.max(0, Y(batnas.B) - 15)} fill="#2f8a5b" opacity={0.07} />
          <circle cx={X(batnas.A)} cy={Y(batnas.B)} r={4} fill="#5d6b75" />
          <text x={X(batnas.A) + 6} y={Y(batnas.B) + 14} fontSize={11} fill="#5d6b75">BATNAs</text>
          <text x={X(batnas.A) + 8} y={29} fontSize={11} fill="#2f8a5b">ZOPA</text>
        </g>
      )}
      <polyline points={sorted.map(([a, b]) => `${X(a)},${Y(b)}`).join(" ")} fill="none" stroke="var(--river)" strokeWidth={2.5} />
      {sorted.length > 0 && <text x={X(sorted[sorted.length - 1][0]) - 90} y={Y(sorted[sorted.length - 1][1]) - 8} fontSize={11} fill="var(--river)">Pareto frontier</text>}
      {points.map((pt, i) =>
        pt.cross ? (
          <text key={i} x={X(pt.a)} y={Y(pt.b) + 5} textAnchor="middle" fontSize={14} fill="var(--bad)">✕</text>
        ) : (
          <g key={i}>
            <circle cx={X(pt.a)} cy={Y(pt.b)} r={pt.hollow ? 6 : 6.5} fill={pt.hollow ? "#fff" : pt.color} stroke={pt.color} strokeWidth={2}
              strokeDasharray={pt.hollow ? "2 2" : undefined} opacity={pt.hollow ? 1 : 0.85} />
            {pt.label && <text x={X(pt.a) + 9} y={Y(pt.b) + 4} fontSize={11} fontWeight={700} fill={pt.color}>{pt.label}</text>}
          </g>
        ),
      )}
    </svg>
  );
}
