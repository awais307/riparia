import QRCode from "qrcode";
import { useEffect, useState } from "react";
import { useParams, useSearchParams } from "react-router-dom";
import { TopBar } from "../App";
import { api, wsUrl } from "../api";
import DominanceBars from "../components/DominanceBars";
import ParetoChart from "../components/ParetoChart";
import QuizBars from "../components/QuizBars";
import Spaghetti from "../components/Spaghetti";
import { facilitatorStep } from "../nextStep";
import { reconnectDelay } from "../useRoom";
import { facilitatorKey } from "../session";
import type { Aggregate, RoomInfo, Side } from "../types";

export default function Facilitator() {
  const { code = "" } = useParams();
  const [params] = useSearchParams();
  const token = params.get("token") || localStorage.getItem(facilitatorKey(code)) || "";
  const [agg, setAgg] = useState<Aggregate | null>(null);
  const [room, setRoom] = useState<RoomInfo | null>(null);
  const [qr, setQr] = useState("");
  const [period, setPeriod] = useState("1");
  const [error, setError] = useState<string | null>(null);
  const [connected, setConnected] = useState(false);
  const joinUrl = `${location.origin}${import.meta.env.BASE_URL}?room=${code}`;

  useEffect(() => {
    if (token) localStorage.setItem(facilitatorKey(code), token);
    api.room(code).then(setRoom).catch((e) => setError(e.message));
    QRCode.toDataURL(joinUrl, { margin: 1, width: 160 }).then(setQr).catch(() => {});
  }, [code, token, joinUrl]);

  useEffect(() => {
    let closed = false, attempt = 0, timer: number | undefined;
    const connect = () => {
      const ws = new WebSocket(wsUrl(`/ws/${code}/facilitator?token=${encodeURIComponent(token)}`));
      ws.onopen = () => { attempt = 0; setConnected(true); };
      ws.onmessage = (ev) => { const m = JSON.parse(ev.data); if (m.type === "room") setAgg(m.data); };
      ws.onclose = (ev) => {
        setConnected(false);
        if (ev.code === 4403) { setError("This link's facilitator token is not valid for this room."); return; }
        if (!closed) timer = window.setTimeout(connect, reconnectDelay(attempt++));
      };
      return ws;
    };
    const ws = connect();
    return () => { closed = true; window.clearTimeout(timer); ws.close(); };
  }, [code, token]);

  const run = async (f: () => Promise<unknown>) => {
    setError(null);
    try { await f(); } catch (e) { setError((e as Error).message); }
  };

  if (!agg || !room) {
    return (<><TopBar /><main><div className="narrow card">{error ?? "Connecting…"}</div></main></>);
  }
  const k = agg.kpis;
  const names = room.party_names;
  const nextPeriod = Math.min(k.n_periods, k.open_period + 1);
  const pts = (agg.points_by_period[period] || []).map((p) => ({
    a: p.a, b: p.b, color: p.mode === "pair" ? "var(--river)" : "var(--earth)", cross: p.impasse,
  }));
  const freePairSeats = agg.roster.filter((r) => r.mode === "pair").flatMap((r) =>
    (["A", "B"] as Side[]).filter((s) => !r.seats[s]).map((s) => ({ run: r.run_id, side: s })));

  return (
    <>
      <TopBar right={<><span className={`dot ${connected ? "on" : ""}`} /><span>Facilitator · {room.scenario_name}</span></>} />
      <main>
        {error && <div className="banner err">{error}</div>}
        <div className="next" role="status"><b>Now:</b> {facilitatorStep(k)}</div>
        <div className="spread" style={{ marginBottom: 12 }}>
          <div className="row">
            {qr && <img src={qr} width={110} height={110} alt={`QR code to join ${code}`} />}
            <div><h3 style={{ margin: 0 }}>Room</h3><div className="big">{code}</div><div className="sub">{joinUrl}</div></div>
          </div>
          <div className="kpi">
            <div><b>{k.participants}</b>participants</div><div><b>{k.pairs}</b>pairs</div><div><b>{k.solo}</b>solo</div>
            <div><b>{k.open_period ? `P${k.open_period}` : "—"}</b>open</div><div><b>{k.finished}</b>finished</div>
          </div>
          <div className="row" style={{ flexWrap: "wrap", justifyContent: "flex-end" }}>
            <button className="btn" disabled={k.open_period >= k.n_periods} onClick={() => run(() => api.openPeriod(code, token, nextPeriod))}>
              Open period {nextPeriod}
            </button>
            <button className="btn ghost" disabled={!k.open_period} onClick={() => run(() => api.forceAdvance(code, token))}>Force advance</button>
            <button className="btn ghost" disabled={k.debrief_unlocked} onClick={() => run(() => api.unlockDebrief(code, token))}>
              {k.debrief_unlocked ? "Debrief open" : "Unlock debrief"}
            </button>
            <a className="btn ghost" href={api.exportUrl(code, token)} style={{ textDecoration: "none" }}>Export CSV</a>
          </div>
        </div>
        <div className="grid fac">
          <div className="card">
            <div className="spread">
              <h3 style={{ margin: 0 }}>Settlements on the frontier</h3>
              <select value={period} onChange={(e) => setPeriod(e.target.value)}>
                {Array.from({ length: k.n_periods }, (_, i) => <option key={i} value={String(i + 1)}>Period {i + 1}</option>)}
              </select>
            </div>
            <ParetoChart frontier={agg.frontier_by_period[period] || []} points={pts} names={names} />
            <div className="note">Blue = pair · brown = solo · ✕ = no deal (BATNA outcome)</div>
          </div>
          <div className="card">
            <h3>Trust trajectories · whole room</h3>
            <Spaghetti series={agg.trust_series} years={k.n_periods * 10} periodYears={10} />
            <div className="note">Same river, same rules: {agg.roster.length} different histories.</div>
          </div>
          <div className="card"><h3>Dominant loop by period</h3><DominanceBars counts={agg.dominant_counts} /></div>
          <div className="card" style={{ gridColumn: "span 2" }}>
            <h3>Roster</h3>
            <table>
              <thead><tr><th>Run</th><th>Mode</th><th>Period</th><th>Status</th><th>Trust</th><th>Avg value left (pts)</th><th>Actions</th></tr></thead>
              <tbody>
                {agg.roster.map((r) => {
                  const lonely = r.mode === "pair" && Object.values(r.seats).filter(Boolean).length === 1;
                  return (
                    <tr key={r.run_id}>
                      <td>{r.nicknames.join(" + ") || "—"}</td>
                      <td>{r.mode}</td>
                      <td>P{r.period}</td>
                      <td>{r.status.replace("_", " ")}{lonely ? " · waiting for partner" : ""}</td>
                      <td style={{ color: r.trust >= 0.5 ? "var(--good)" : "var(--bad)" }}>{r.trust.toFixed(2)}</td>
                      <td>{r.efficiency_loss === null ? "—" : r.efficiency_loss.toFixed(1)}</td>
                      <td className="row">
                        {r.mode === "pair" && (
                          <button className="btn warn" style={{ padding: "3px 8px", fontSize: 12 }}
                            onClick={() => run(() => api.toSolo(code, token, r.run_id))}>Partner gone → solo</button>
                        )}
                        {lonely && freePairSeats.filter((f) => f.run !== r.run_id).length > 0 && (
                          <select defaultValue="" style={{ fontSize: 12 }} onChange={(e) => {
                            const [runId, side] = e.target.value.split(":");
                            const pid = Object.values(r.seats).find(Boolean)!;
                            if (runId) run(() => api.reassign(code, token, pid, runId, side as Side));
                          }}>
                            <option value="">Pair with…</option>
                            {freePairSeats.filter((f) => f.run !== r.run_id).map((f) => {
                              const other = agg.roster.find((x) => x.run_id === f.run)!;
                              return <option key={`${f.run}:${f.side}`} value={`${f.run}:${f.side}`}>{other.nicknames.join(" + ")} as {names[f.side]}</option>;
                            })}
                          </select>
                        )}
                      </td>
                    </tr>
                  );
                })}
              </tbody>
            </table>
          </div>
          <div className="card"><h3>Concept quiz · before → after</h3><QuizBars quiz={agg.quiz} /></div>
        </div>
      </main>
    </>
  );
}
