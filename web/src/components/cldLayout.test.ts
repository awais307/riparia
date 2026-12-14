import { describe, expect, it } from "vitest";
import { EDGES, LOOP_META, NODES, edgePath } from "./cldLayout";
import { LOOPS } from "../types";

describe("CLD layout", () => {
  it("every edge references existing nodes", () => {
    for (const e of EDGES) {
      expect(NODES[e.from]).toBeDefined();
      expect(NODES[e.to]).toBeDefined();
    }
  });
  it("each loop's edges form one closed directed cycle", () => {
    for (const loop of LOOPS) {
      const edges = EDGES.filter((e) => e.loop === loop);
      expect(edges.length).toBeGreaterThanOrEqual(2);
      const next = new Map(edges.map((e) => [e.from, e.to]));
      expect(next.size).toBe(edges.length);
      let cur = edges[0].from;
      for (let i = 0; i < edges.length; i++) cur = next.get(cur)!;
      expect(cur).toBe(edges[0].from);
    }
  });
  it("polarity product is + for reinforcing and - for balancing loops", () => {
    for (const loop of LOOPS) {
      const neg = EDGES.filter((e) => e.loop === loop && e.polarity === "-").length;
      expect(neg % 2 === 0 ? "R" : "B").toBe(loop[0]);
    }
  });
  it("has metadata and a drawable path for every loop/edge", () => {
    for (const loop of LOOPS) expect(LOOP_META[loop].name).toContain(loop);
    for (const e of EDGES) expect(edgePath(e).d).toMatch(/^M[\d.-]+,[\d.-]+ Q/);
  });
});
