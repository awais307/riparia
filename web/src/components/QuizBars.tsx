export default function QuizBars({ quiz }: { quiz: Record<string, { pre_pct: number | null; post_pct: number | null; n_pre: number; n_post: number }> }) {
  const rows = Object.entries(quiz);
  return (
    <svg viewBox={`0 0 420 ${rows.length * 40 + 30}`} width="100%">
      {rows.map(([concept, q], i) => {
        const y = 10 + i * 40;
        return (
          <g key={concept}>
            <text x={0} y={y + 12} fontSize={12}>{concept}</text>
            <rect x={110} y={y} width={((q.pre_pct ?? 0) / 100) * 260} height={12} fill="#c9d3d9" />
            <rect x={110} y={y + 14} width={((q.post_pct ?? 0) / 100) * 260} height={12} fill="var(--river)" />
            <text x={115 + ((q.post_pct ?? 0) / 100) * 260} y={y + 24} fontSize={11} fill="var(--river)">
              {q.post_pct === null ? "—" : `${Math.round(q.post_pct)}%`}
            </text>
          </g>
        );
      })}
      <text x={110} y={rows.length * 40 + 24} fontSize={11} fill="#5d6b75">grey = before · blue = after · % correct</text>
    </svg>
  );
}
