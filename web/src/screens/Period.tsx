import { useEffect, useState } from "react";
import Briefing from "../components/Briefing";
import Cld from "../components/Cld";
import { LOOP_META } from "../components/cldLayout";
import OfferPanel from "../components/OfferPanel";
import StockPanel from "../components/StockPanel";
import { nextStep } from "../nextStep";
import { LOOPS, type Loop, type RoomInfo, type Snapshot } from "../types";

interface Props { snap: Snapshot; room: RoomInfo; send: (m: object) => void; preview: number | null; practice?: boolean }

export default function Period({ snap, room, send, preview, practice }: Props) {
  const last = snap.periods[snap.periods.length - 1];
  const dominant = last?.dominant_loop ?? null;
  const [selected, setSelected] = useState<Loop>(dominant ?? "R1");
  useEffect(() => { if (dominant) setSelected(dominant); }, [dominant, snap.periods.length]);

  const total = last ? LOOPS.reduce((a, l) => a + last.loop_totals[l], 0) || 1 : 1;
  const shares = last ? Object.fromEntries(LOOPS.map((l) => [l, last.loop_totals[l] / total])) : undefined;
  const y0 = (snap.period - 1) * snap.years_per_period + 1;
  const gateClosed = snap.status === "negotiating" && snap.room.open_period < snap.period;
  const waitingPartner = snap.mode === "pair" && !snap.partner_joined;
  const canAct = snap.status === "negotiating" && !gateClosed && !waitingPartner;
  const names = room.party_names;
  const finished = snap.status === "finished";

  return (
    <>
      <div className="spread" style={{ marginBottom: 10, alignItems: "end" }}>
        <div>
          <h2>{finished ? "All treaty periods complete" : `Treaty period ${snap.period} of ${snap.n_periods} · years ${y0}–${y0 + snap.years_per_period - 1}`}</h2>
          <div className="sub">You are <b>{names[snap.side]}</b> ({snap.side === "A" ? "upstream" : "downstream"}) ·{" "}
            {snap.mode === "solo" ? `solo vs scripted ${names[snap.counterpart_side ?? "A"]}` : "live pair"}</div>
        </div>
        <div className="timeline" style={{ width: 420 }}>
          {Array.from({ length: snap.n_periods }, (_, i) => {
            const p = snap.periods[i];
            const now = !finished && i + 1 === snap.period;
            return (
              <div key={i} className={now ? "now" : ""}>
                P{i + 1} · {p ? (p.settled ? "settled" : "no deal") : now ? "negotiating" : "—"}
                {p && <><br /><span className={`chip ${p.dominant_loop}`}>{p.dominant_loop}</span></>}
              </div>
            );
          })}
        </div>
      </div>
      <div className="next" role="status"><b>Now:</b> {nextStep(snap, names)}</div>
      <Briefing snap={snap} room={room} practice={!!practice} />
      {gateClosed && <div className="banner">Waiting for the facilitator to open period {snap.period}. Look at the system state and the loops meanwhile.</div>}
      {waitingPartner && <div className="banner">Waiting for your partner to join.</div>}
      {snap.mode === "pair" && snap.partner_joined && !snap.partner_connected && <div className="banner">Your partner is disconnected. They can rejoin from the same device.</div>}
      {snap.status === "period_done" && last && (
        <div className="banner spread">
          <span>
            Period {last.period} {last.settled ? "ended with an agreement" : "ended without agreement"}. Ten years ran:{" "}
            <b style={{ color: LOOP_META[last.dominant_loop].color }}>{LOOP_META[last.dominant_loop].name}</b> drove the system. {last.story ?? ""}
          </span>
          <button className="btn" onClick={() => send({ type: "ready_next" })}>Go to period {snap.period + 1} →</button>
        </div>
      )}
      {finished && !snap.room.debrief_unlocked && <div className="banner">All three periods are done. Your facilitator will open the debrief.</div>}
      <div className="grid period">
        <StockPanel snap={snap} />
        <div className="card">
          <h3>Treaty system · causal loop diagram</h3>
          <Cld selected={selected} onSelect={setSelected} dominant={dominant} shares={shares} />
        </div>
        <OfferPanel snap={snap} room={room} send={send} preview={preview} canAct={canAct} />
      </div>
    </>
  );
}
