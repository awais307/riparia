import type { SeriesPoint, Snapshot } from "../types";

function Spark({ values, color }: { values: number[]; color: string }) {
  if (values.length < 2) return null;
  const max = Math.max(...values, 1e-9), min = Math.min(...values, 0);
  const pts = values.map((v, i) => `${(i / (values.length - 1)) * 100},${22 - ((v - min) / (max - min || 1)) * 20}`).join(" ");
  return <svg viewBox="0 0 100 24" width="100%" height="24" preserveAspectRatio="none"><polyline points={pts} fill="none" stroke={color} strokeWidth="1.5" /></svg>;
}

export default function StockPanel({ snap }: { snap: Snapshot }) {
  const s = snap.stocks;
  const prev = snap.periods.length ? snap.periods[snap.periods.length - 1] : null;
  const start = snap.periods.length > 1 ? snap.periods[snap.periods.length - 2].end_state : null;
  const series: SeriesPoint[] = snap.series;
  const delta = (now: number, before: number | undefined, goodUp: boolean, fmt: (n: number) => string) => {
    if (before === undefined) return <span className="delta flat">start</span>;
    const d = now - before;
    if (Math.abs(d) < 1e-3) return <span className="delta flat">no change</span>;
    const good = d > 0 === goodUp;
    return <span className={`delta ${good ? "up" : "dn"}`}>{d > 0 ? "▲" : "▼"} {fmt(Math.abs(d))}</span>;
  };
  const before = prev ? (start ?? undefined) : undefined;
  const rows = [
    { n: "Trust", v: s.trust.toFixed(2), pct: s.trust * 100, c: "var(--r1)", d: delta(s.trust, before?.trust, true, (x) => x.toFixed(2)),
      hint: "Kept promises raise it, broken ones lower it. Each side sees it with a delay.", spark: series.map((p) => p.trust) },
    { n: "Upstream storage", v: `${Math.round(s.storage_built * 100)}% built`, pct: s.storage_built * 100, c: "var(--r2)",
      d: delta(s.storage_built, before?.storage_built, false, (x) => `${Math.round(x * 100)}%`),
      hint: `Built by A, with a construction lag.${s.storage_pipeline.length ? " More is under construction." : ""}`, spark: series.map((p) => p.storage) },
    { n: "Downstream grievance", v: s.grievance.toFixed(1), pct: Math.min(100, (s.grievance / 5) * 100), c: "var(--b1)",
      d: delta(s.grievance, before?.grievance, false, (x) => x.toFixed(1)),
      hint: "Builds from shortfalls, fades slowly, triggers disputes.", spark: series.map((p) => p.grievance) },
    { n: "Climate drift", v: `${Math.round((s.climate_flow_multiplier - 1) * 100)}% flow`, pct: Math.max(0, (1 - s.climate_flow_multiplier) * 300), c: "var(--b2)",
      d: <span className="delta flat">set by scenario</span>, hint: "Nobody negotiates this. Dry years get more common.", spark: series.map((p) => p.flow_ratio) },
  ];
  return (
    <div className="card">
      <h3>System state{snap.periods.length ? ` · end of P${snap.periods.length}` : " · start"}</h3>
      {rows.map((r) => (
        <div className="stock" key={r.n}>
          <div className="top"><span>{r.n}</span>{r.d}</div>
          <div className="val">{r.v}</div>
          <div className="bar"><i style={{ width: `${Math.max(2, Math.min(100, r.pct))}%`, background: r.c }} /></div>
          <Spark values={r.spark} color={r.c} />
          <div className="note" style={{ margin: 0 }}>{r.hint}</div>
        </div>
      ))}
      <div className="note">Stocks carry over between periods and move each side's fallback (BATNA).</div>
    </div>
  );
}
