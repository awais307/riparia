import { useState } from "react";
import type { RoomInfo, Snapshot } from "../types";

const paragraphs = (s: string) => s.split(/\n+/).map((x) => x.trim()).filter(Boolean);

export default function Briefing({ snap, room, practice }: { snap: Snapshot; room: RoomInfo; practice: boolean }) {
  const [open, setOpen] = useState(snap.period === 1 && snap.offers.filter((o) => o.party === snap.side).length === 0 && snap.status === "negotiating");
  const names = room.party_names;
  const up = snap.side === "A";
  return (
    <details className="card briefing" open={open} onToggle={(e) => setOpen(e.currentTarget.open)}>
      <summary>Briefing: your role and how a period works</summary>
      <div className="cols">
        <div>
          <p>
            You negotiate for <b>{names[snap.side]}</b>, the {up ? "upstream" : "downstream"} country.{" "}
            {up
              ? "You want storage, hydropower and freedom over when to fill your dam. Your neighbour depends on what you release."
              : "Your farms depend on water arriving in the dry season. Your neighbour controls the timing."}
          </p>
          <p><b>Your goal:</b> get a deal that is good for your country now and still works for it in period {snap.n_periods}.</p>
          <ol>
            <li>Agree one package covering all {snap.issues.length} issues. Your score shows what it is worth to you, from 0 to 100.</li>
            <li>Never accept less than your <b>BATNA</b>: what you get if talks fail.</li>
            <li>When you settle, or run out of offers ({snap.max_offers} each), the river runs for {snap.years_per_period} years.</li>
            <li>Trust, storage and grievance carry over and change the next negotiation. There are {snap.n_periods} periods.</li>
          </ol>
        </div>
        <div>
          <p>
            <b>Look for trades.</b> You and {names[up ? "B" : "A"]} do not value the issues equally. Give on what matters less to you and
            ask for what matters more.
          </p>
          <p>
            <b>Look past the score.</b> A deal that scores well today can start a loop that hurts you in period 3. Coloured tags mark the
            issues that act directly on a loop in the diagram.
          </p>
          <p className="sub">
            {practice ? "Practice game: nothing here is used for research, and you can start again at any time. " : ""}
            All numbers are illustrative. They are not a forecast for any real river.
          </p>
        </div>
      </div>
      {room.case_studies.length > 0 && (
        <>
          <h3>Background: the real treaty</h3>
          <details><summary>Indus Waters Treaty factsheet</summary>{paragraphs(room.factsheet).map((p, i) => <p key={i}>{p}</p>)}</details>
          {room.case_studies.map((c) => <details key={c.name}><summary>{c.name}</summary><p>{c.summary}</p></details>)}
        </>
      )}
    </details>
  );
}
