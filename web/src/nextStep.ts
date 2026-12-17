import type { Aggregate, Side, Snapshot } from "./types";

/** One sentence telling the player what to do right now. */
export function nextStep(snap: Snapshot, names: Record<Side, string>): string {
  const other = names[snap.side === "A" ? "B" : "A"];
  if (snap.status === "finished") {
    return snap.room.debrief_unlocked ? "open your debrief." : "you are done. Wait for the facilitator to open the debrief.";
  }
  if (snap.status === "period_done") return "read what happened over the ten years below, then go to the next period.";
  if (snap.room.open_period < snap.period) return `wait for the facilitator to open period ${snap.period}. Use the time to read the briefing and click through the loops.`;
  if (!snap.partner_joined) return "wait for your partner to join.";
  const last = snap.offers[snap.offers.length - 1];
  if (snap.turn !== snap.side) return `wait for ${other} to answer.`;
  if (!last) return "choose a level for each issue on the right, check your score against your BATNA, and send your opening offer.";
  return `${other} has made an offer. Accept it, or change the terms on the right and send a counter-offer.`;
}

/** The same, for the person running the class. */
export function facilitatorStep(k: Aggregate["kpis"]): string {
  const runs = k.pairs + k.solo;
  if (k.participants === 0) return "this is the class dashboard, not the game. Ask participants to scan the QR code or enter the room code. To try it yourself, open the join address in another tab.";
  if (k.open_period === 0) return `${k.participants} joined. When everyone is in, press "Open period 1" so they can negotiate.`;
  if (k.debrief_unlocked) return "the debrief is open. Compare the trust paths and the settlements below.";
  if (k.finished === runs) return 'everyone has finished. Press "Unlock debrief".';
  if (k.open_period < k.n_periods) return `period ${k.open_period} is being played. When most are done, press "Open period ${k.open_period + 1}".`;
  return `the last period is being played (${k.finished} of ${runs} finished). "Force advance" ends any talks still going without a deal.`;
}
