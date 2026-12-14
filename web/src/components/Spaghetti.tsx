export default function Spaghetti({ series, years, periodYears }: { series: { run_id: string; values: number[] }[]; years: number; periodYears: number }) {
  const W = 420, H = 300, p = 40;
  const X = (y: number) => p + (y / years) * (W - p - 15);
  const Y = (v: number) => H - p - v * (H - p - 15);
  return (
    <svg viewBox={`0 0 ${W} ${H}`} width="100%">
      <line x1={p} y1={H - p} x2={W - 10} y2={H - p} stroke="#b8c4cb" />
      <line x1={p} y1={10} x2={p} y2={H - p} stroke="#b8c4cb" />
      <text x={(W + p) / 2} y={H - 8} textAnchor="middle" fontSize={11} fill="#5d6b75">Year</text>
      <text x={12} y={(H - p) / 2} fontSize={11} fill="#5d6b75" textAnchor="middle" transform={`rotate(-90 12 ${(H - p) / 2})`}>Trust</text>
      {Array.from({ length: Math.floor(years / periodYears) - 1 }, (_, i) => (i + 1) * periodYears).map((y) => (
        <line key={y} x1={X(y)} y1={15} x2={X(y)} y2={H - p} stroke="#9aa6ad" strokeDasharray="4 4" />
      ))}
      {series.map((s) => {
        const last = s.values[s.values.length - 1];
        return (
          <polyline key={s.run_id} fill="none" strokeWidth={1.5} opacity={0.6} stroke={last >= 0.5 ? "var(--r1)" : "var(--bad)"}
            points={s.values.map((v, i) => `${X(i)},${Y(v)}`).join(" ")} />
        );
      })}
    </svg>
  );
}
