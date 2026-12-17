import { useEffect, useMemo, useState } from "react";
import OfferTrack from "./OfferTrack";
import type { Loop, RoomInfo, Selections, Side, Snapshot } from "../types";

/** What each issue does, and which feedback loop it acts on. */
export const ISSUE_HELP: Record<string, { text: string; loop?: Loop }> = {
  upstream_storage_capacity: { loop: "R2", text: "How big a dam the upstream side may build. More storage helps upstream and strengthens its fallback next time." },
  filling_window: { text: "Months when the dam may fill. Filling only in the wet season protects downstream." },
  allocation_mechanism: { loop: "B2", text: "The rule for how much water must be released. Fixed amounts are simple but fail in dry years; adaptive rules move with the river." },
  data_exchange: { loop: "R1", text: "How often flow data is shared. More sharing lets each side see sooner whether promises are kept." },
  flood_early_warning: { text: "Flood alerts from upstream to downstream." },
  financing_transfer: { text: "Who pays whom each year. Useful for trading against an issue you care about more." },
  dispute_mechanism: { loop: "B1", text: "Who settles complaints. It clears grievance, but every case costs some trust." },
};
export const pretty = (s: string) => s.replace(/_/g, " ");

const KEYS = ["upstream_storage_capacity", "filling_window", "allocation_mechanism", "data_exchange", "flood_early_warning", "financing_transfer", "dispute_mechanism"];
const pkg = (...levels: string[]): Selections => Object.fromEntries(KEYS.map((k, i) => [k, levels[i]]));
/** Ready-made offers for players who don't know where to start. */
export const EXAMPLES: { label: string; offer: Record<Side, Selections> }[] = [
  {
    label: "Ask for a lot",
    offer: {
      A: pkg("large", "unrestricted", "fixed_low", "none", "none", "b_pays_a", "none"),
      B: pkg("none", "wet_season", "fixed_high", "daily_verified", "real_time", "a_pays_b", "arbitration"),
    },
  },
  {
    label: "Balanced",
    offer: {
      A: pkg("medium", "shoulder", "zonal_formula", "weekly", "seasonal", "none", "neutral_expert"),
      B: pkg("medium", "shoulder", "zonal_formula", "weekly", "seasonal", "none", "neutral_expert"),
    },
  },
  {
    label: "Cooperative",
    offer: {
      A: pkg("small", "wet_season", "adaptive_rule_curve", "daily_verified", "real_time", "joint_fund", "neutral_expert"),
      B: pkg("small", "wet_season", "adaptive_rule_curve", "daily_verified", "real_time", "joint_fund", "neutral_expert"),
    },
  },
];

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
  const batnaShift = snap.batnas_prev ? batna - (snap.batnas_prev[me] ?? batna) : null;
  const mineCount = snap.offers.filter((o) => o.party === me).length;
  const names = room.party_names;

  return (
    <div className="card">
      <h3>Your offer</h3>
      {canAct && (
        <div className="examples">
          <div>Not sure? Load an example, then change what you like:</div>
          <div className="row wrap">
            {EXAMPLES.map((e) => <button key={e.label} className="btn ghost small" onClick={() => setDraft(e.offer[me])}>{e.label}</button>)}
          </div>
        </div>
      )}
      {snap.issues.map((iss) => (
        <div className="issue" key={iss.name}>
          <label htmlFor={`issue-${iss.name}`}>
            {pretty(iss.name)}{ISSUE_HELP[iss.name]?.loop && <span className={`chip sm ${ISSUE_HELP[iss.name].loop}`}>{ISSUE_HELP[iss.name].loop}</span>}
          </label>
          <select id={`issue-${iss.name}`} value={draft[iss.name]} disabled={!canAct} onChange={(e) => setDraft({ ...draft, [iss.name]: e.target.value })}>
            {iss.levels.map((l) => <option key={l} value={l}>{pretty(l)}</option>)}
          </select>
          <div className="help">{ISSUE_HELP[iss.name]?.text ?? iss.description}</div>
        </div>
      ))}
      {room.case_studies.length > 0 && canAct && (
        <div className="note">
          Start from a real dispute:{" "}
          {room.case_studies.map((c) => (
            <button key={c.name} className="linkbtn" onClick={() => setDraft(c.openings[me])}>{c.name.split(" (")[0]}</button>
          ))}
        </div>
      )}
      <div style={{ marginTop: 10 }}>
        <b>Your score for this offer: {preview === null ? "…" : score.toFixed(0)}</b> <span className="sub">· your BATNA {batna.toFixed(0)}</span>
        <div className="meter" style={{ background: `linear-gradient(90deg,#f6dcd5 0 ${batna}%,#dcefe3 ${batna}% 100%)` }}>
          <div className="pin" style={{ left: `${score}%` }} />
          <span className="lbl" style={{ left: `${batna}%` }}>BATNA</span>
          <span className="lbl" style={{ left: `${score}%`, top: -18 }}>offer</span>
        </div>
      </div>
      {batnaShift !== null && Math.abs(batnaShift) >= 0.05 && (
        <div className="note">
          The last ten years moved your fallback (BATNA) <b>{batnaShift > 0 ? "up" : "down"} {Math.abs(batnaShift).toFixed(1)} points</b>:{" "}
          {batnaShift > 0 ? "you can hold out for more than in" : "walking away costs you more than in"} period {snap.period - 1}.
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
      <OfferTrack snap={snap} />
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
