import { describe, expect, it } from "vitest";
import { initialRoomState, reconnectDelay, roomReducer } from "./useRoom";

const snap = (period: number) => ({ period } as any);

describe("roomReducer", () => {
  it("stores snapshots and clears errors", () => {
    let s = roomReducer(initialRoomState, { type: "error", code: "x", message: "m" });
    expect(s.error?.code).toBe("x");
    s = roomReducer(s, { type: "snapshot", data: snap(1) });
    expect(s.snapshot?.period).toBe(1);
    expect(s.error).toBeNull();
  });
  it("keeps last snapshot on error", () => {
    let s = roomReducer(initialRoomState, { type: "snapshot", data: snap(2) });
    s = roomReducer(s, { type: "error", code: "stale_offer", message: "m" });
    expect(s.snapshot?.period).toBe(2);
    expect(s.error?.code).toBe("stale_offer");
  });
  it("stores preview score", () => {
    const s = roomReducer(initialRoomState, { type: "preview", score: 61.5, scores: { A: 61.5 } });
    expect(s.preview).toBe(61.5);
  });
});

describe("reconnectDelay", () => {
  it("backs off 1,2,4,8 then caps at 8 seconds", () => {
    expect([0, 1, 2, 3, 4, 9].map(reconnectDelay)).toEqual([1000, 2000, 4000, 8000, 8000, 8000]);
  });
});
