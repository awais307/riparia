import { useState } from "react";
import { Link } from "react-router-dom";
import { LOOP_META } from "../components/cldLayout";
import { pretty } from "../components/OfferPanel";
import ParetoChart, { type ChartPoint } from "../components/ParetoChart";
import TrajectoryChart from "../components/TrajectoryChart";
import type { RoomInfo, Snapshot } from "../types";

export default function Debrief({ snap, room, nickname, practice }: { snap: Snapshot; room: RoomInfo; nickname: string; practice?: boolean }) {
  const [period, setPeriod] = useState(1);
  const names = room.party_names;
  const pv = snap.periods[period - 1];
  const disputes = snap.series.filter((s) => s.dispute).length;
  const settled = snap.periods.filter((p) => p.settled).length;
  const points: ChartPoint[] = [];
  if (pv?.agreement) points.push({ a: pv.agreement.scores.A!, b: pv.agreement.scores.B!, color: LOOP_META[pv.dominant_loop].color, label: `P${period} deal` });
  if (pv && !pv.agreement && pv.batnas) points.push({ a: pv.batnas.A, b: pv.batnas.B, color: "var(--bad)", cross: true });
  if (pv?.pss?.[0]) points.push({ a: pv.pss[0].scores.A, b: pv.pss[0].scores.B, color: "#1d2a33", hollow: true, label: "missed" });
  if (pv?.nash) points.push({ a: pv.nash.scores.A, b: pv.nash.scores.B, color: "#9a6b3f", hollow: true, label: "Nash" });
  const me = snap.side;

  return (
    <>
      <h2>Your treaty history · {practice ? "practice" : nickname} ({names[me]}, {snap.mode})</h2>
      <div className="sub" style={{ marginBottom: 12 }}>
        {snap.n_periods * snap.years_per_period} simulated years · {settled} treaties · {snap.n_periods - settled} no-deal periods · {disputes} dispute year(s)
      </div>
      <div className="grid deb">
        <div className="card">
          <h3>Stocks over time · treaty signings marked</h3>
          <TrajectoryChart snap={snap} />
          <div className="row" style={{ alignItems: "stretch", marginTop: 6 }}>
            {snap.periods.map((p) => (
              <div key={p.period} className="explain" style={{ flex: 1, margin: 0 }}>
                <b>P{p.period} · <span className={`chip ${p.dominant_loop}`}>{LOOP_META[p.dominant_loop].name}</span></b>
                <div className="sub" style={{ fontSize: 12, margin: "4px 0" }}>{p.settled ? "Agreement" : "No agreement"}</div>
                {p.story}
              </div>
            ))}
          </div>
        </div>
        <div className="card">
          <div className="spread">
            <h3 style={{ margin: 0 }}>Your deals vs the efficient frontier</h3>
            <select value={period} onChange={(e) => setPeriod(Number(e.target.value))}>
              {snap.periods.map((p) => <option key={p.period} value={p.period}>Period {p.period}</option>)}
            </select>
          </div>
          {pv?.frontier && <ParetoChart frontier={pv.frontier} points={points} batnas={pv.batnas as any} names={names} />}
          {pv && !pv.agreement && (
            <div className="explain"><b>No agreement in P{period}.</b> Both sides fell back to their BATNAs, and the no-deal package ran the river for ten years.</div>
          )}
          {pv?.agreement && (
            <div className="explain">
              <b>Scores:</b> {names.A} {pv.agreement.scores.A?.toFixed(0)} · {names.B} {pv.agreement.scores.B?.toFixed(0)}
              {pv.efficiency_loss && <> · <b>joint value left on the table:</b> {pv.efficiency_loss.joint_score_shortfall.toFixed(1)} points</>}
            </div>
          )}
          {pv?.pss?.[0] && (
            <div className="explain">
              <b>Better for both (post-settlement):</b> {Object.entries(pv.pss[0].package).map(([k, v]) => `${pretty(k)}: ${pretty(v)}`).join(" · ")}{" "}
              — {names.A} +{(pv.pss[0].scores.A - pv.agreement!.scores.A!).toFixed(1)}, {names.B} +{(pv.pss[0].scores.B - pv.agreement!.scores.B!).toFixed(1)}
            </div>
          )}
          {snap.mode === "solo" && pv && (
            <div className="explain">
              <b>How the scripted {names[snap.counterpart_side ?? "A"]} decided:</b> it accepts once an offer beats its BATNA plus a safety
              margin that shrinks as trust rises, and it concedes faster when trust is high. At the start of P{period} trust was{" "}
              {pv.trust_at_start?.toFixed(2)}; below 0.40 it insisted on weekly data and a dispute mechanism.
            </div>
          )}
        </div>
        <div className="card">
          <h3>Think about</h3>
          <ul className="plain">
            <li>Which loop drove each period, and which term of your treaty switched it on?</li>
            <li>Where did your fallback move between periods? Did you notice at the time?</li>
            <li>Compare the deal you signed with the one you missed. What stopped you finding it?</li>
            <li>What would you change in the first treaty, knowing the third?</li>
          </ul>
          {practice && <Link className="btn" to="/">Play again with another treaty</Link>}
        </div>
        {room.case_studies.length > 0 && (
          <div className="card">
            <h3>What happened in the real disputes</h3>
            {room.case_studies.map((c) => <details key={c.name}><summary>{c.name}</summary><p>{c.historical_outcome}</p></details>)}
          </div>
        )}
      </div>
    </>
  );
}
