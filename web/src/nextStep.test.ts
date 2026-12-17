import { describe, expect, it } from "vitest";
import { facilitatorStep, nextStep } from "./nextStep";
import type { Snapshot } from "./types";

const names = { A: "India", B: "Pakistan" };
const base = {
  side: "B", status: "negotiating", period: 1, turn: "B", offers: [], partner_joined: true,
  room: { open_period: 3, debrief_unlocked: false },
} as unknown as Snapshot;
const step = (over: object) => nextStep({ ...base, ...over } as Snapshot, names);

describe("nextStep", () => {
  it("explains a closed period instead of leaving controls disabled silently", () => {
    expect(step({ room: { open_period: 0, debrief_unlocked: false } })).toMatch(/facilitator to open period 1/);
  });
  it("tells the opener to make an offer and the receiver to answer", () => {
    expect(step({})).toMatch(/opening offer/);
    expect(step({ offers: [{ party: "A" }] })).toMatch(/India has made an offer/);
  });
  it("names who we are waiting for", () => {
    expect(step({ turn: "A", offers: [{ party: "B" }] })).toMatch(/wait for India/);
    expect(step({ partner_joined: false })).toMatch(/partner to join/);
  });
  it("covers the end of a period and of the game", () => {
    expect(step({ status: "period_done" })).toMatch(/next period/);
    expect(step({ status: "finished" })).toMatch(/facilitator to open the debrief/);
  });
});

describe("facilitatorStep", () => {
  const k = { participants: 4, pairs: 1, solo: 2, open_period: 1, n_periods: 3, finished: 0, debrief_unlocked: false };
  it("walks the facilitator through the session", () => {
    expect(facilitatorStep({ ...k, participants: 0, open_period: 0 })).toMatch(/not the game/);
    expect(facilitatorStep({ ...k, open_period: 0 })).toMatch(/Open period 1/);
    expect(facilitatorStep(k)).toMatch(/Open period 2/);
    expect(facilitatorStep({ ...k, open_period: 3 })).toMatch(/Force advance/);
    expect(facilitatorStep({ ...k, open_period: 3, finished: 3 })).toMatch(/Unlock debrief/);
    expect(facilitatorStep({ ...k, finished: 3, debrief_unlocked: true })).toMatch(/Compare/);
  });
});
