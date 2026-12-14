import { useEffect, useMemo, useState } from "react";
import type { RoomInfo, Selections, Snapshot } from "../types";

const NEW = new Set(["data_exchange", "dispute_mechanism", "allocation_mechanism"]);
export const pretty = (s: string) => s.replace(/_/g, " ");

interface Props { snap: Snapshot; room: RoomInfo; send: (m: object) => void; preview: number | null; canAct: boolean }

export default function OfferPanel({ snap, room, send, preview, canAct }: Props) {
  const me = snap.side;
  const lastMine = [...snap.offers].reverse().find((o) => o.party === me);
  const lastAny = snap.offers[snap.offers.length - 1];
  const initial = useMemo<Selections>(
    () => ({ ...Object.fromEntries(snap.issues.map((i) => [i.name, i.levels[0]])), ...(lastAny?.package || {}), ...(lastMine?.package || {}) }),
    // reset the draft when the period changes
    // eslint-disable-next-line react-hooks/exhaustive-deps
    [snap.period],
  );
  const [draft, setDraft] = useState<Selections>(initial);
  useEffect(() => setDraft(initial), [initial]);
  useEffect(() => { send({ type: "preview", package: draft }); }, [draft, send, snap.period]);

  const batna = snap.batnas[me] ?? 0;
  const score = preview ?? 0;
  const myTurn = canAct && snap.turn === me;
  const acceptable = canAct && lastAny && lastAny.party !== me && snap.status === "negotiating";
  const zopaDelta = snap.zopa_size_prev ? Math.round(((snap.zopa_size - snap.zopa_size_prev) / snap.zopa_size_prev) * 100) : null;
  const mineCount = snap.offers.filter((o) => o.party === me).length;
  const names = room.party_names;

  return (
    <div className="card">
      <h3>Your offer</h3>
      {snap.issues.map((iss) => (
        <div className="issue" key={iss.name}>
          <label title={iss.description}>{pretty(iss.name)}{NEW.has(iss.name) && <small>SYSTEM LEVER</small>}</label>
          <select value={draft[iss.name]} disabled={!canAct} onChange={(e) => setDraft({ ...draft, [iss.name]: e.target.value })}>
            {iss.levels.map((l) => <option key={l} value={l}>{pretty(l)}</option>)}
          </select>
        </div>
      ))}
      <div style={{ marginTop: 10 }}>
        <b>Your score for this offer: {preview === null ? "…" : score.toFixed(0)}</b> <span className="sub">· your BATNA {batna.toFixed(0)}</span>
        <div className="meter" style={{ background: `linear-gradient(90deg,#f6dcd5 0 ${batna}%,#dcefe3 ${batna}% 100%)` }}>
          <div className="pin" style={{ left: `${score}%` }} />
          <span className="lbl" style={{ left: `${batna}%` }}>BATNA</span>
          <span className="lbl" style={{ left: `${score}%`, top: -18 }}>offer</span>
        </div>
      </div>
      {zopaDelta !== null && (
        <div className="note">
          Zone of possible agreement is <b style={{ color: zopaDelta < 0 ? "var(--bad)" : "var(--good)" }}>
            {Math.abs(zopaDelta)}% {zopaDelta < 0 ? "narrower" : "wider"}</b> than in P{snap.period - 1}.
        </div>
      )}
      <div className="row" style={{ margin: "10px 0" }}>
        <button className="btn" disabled={!myTurn} onClick={() => send({ type: "offer", package: draft })}>Send offer</button>
        <button className="btn ghost" disabled={!acceptable} onClick={() => send({ type: "accept", offer_index: lastAny!.index })}>
          Accept {lastAny && lastAny.party !== me ? `${names[lastAny.party]}'s offer` : "offer"}
        </button>
      </div>
      <div className="sub" style={{ fontSize: 12 }}>
        {snap.status === "negotiating" ? (myTurn ? "Your move." : canAct ? `Waiting for ${names[snap.turn ?? "A"]}.` : "") : ""}
        {" "}Offers used: {mineCount} of {snap.max_offers}. If both sides run out, talks fail and the no-deal outcome applies.
      </div>
      <h3 style={{ marginTop: 14 }}>Exchange</h3>
      {snap.offers.length === 0 && <div className="sub">No offers yet. {names.A} opens.</div>}
      {[...snap.offers].reverse().map((o) => (
        <div key={o.index} className={`msg ${o.party === me ? "me" : "them"}`}>
          <b>{o.party === me ? "You" : names[o.party]}:</b> {o.message && <span>{o.message} </span>}
          <span className="sub">{Object.entries(o.package).map(([k, v]) => `${pretty(k)}: ${pretty(v)}`).join(" · ")}</span>
          {o.scores[me] !== undefined && <div style={{ fontSize: 12, marginTop: 4 }}>Your score: <b>{o.scores[me]!.toFixed(0)}</b></div>}
        </div>
      ))}
    </div>
  );
}
