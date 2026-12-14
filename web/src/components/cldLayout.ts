import type { Loop } from "../types";

export type NodeId =
  | "dealEase" | "trust" | "compliance" | "storage" | "batnaA" | "leverage"
  | "shortfall" | "grievance" | "dispute" | "reneg" | "fit" | "climate";

export interface CldNode { x: number; y: number; label: string; exogenous?: boolean }
export interface CldEdge { from: NodeId; to: NodeId; polarity: "+" | "-"; loop: Loop | "link"; bend: number }

export const NODES: Record<NodeId, CldNode> = {
  dealEase: { x: 140, y: 80, label: "Ease of agreement" },
  trust: { x: 270, y: 200, label: "Trust" },
  compliance: { x: 120, y: 300, label: "Compliance" },
  storage: { x: 560, y: 55, label: "Upstream storage" },
  batnaA: { x: 710, y: 160, label: "A's BATNA" },
  leverage: { x: 530, y: 175, label: "A's leverage" },
  shortfall: { x: 480, y: 330, label: "Downstream shortfall" },
  grievance: { x: 700, y: 330, label: "Grievance" },
  dispute: { x: 610, y: 440, label: "Disputes" },
  reneg: { x: 310, y: 390, label: "Renegotiation pressure" },
  fit: { x: 110, y: 440, label: "Allocation fit" },
  climate: { x: 360, y: 470, label: "Climate drift", exogenous: true },
};

export const EDGES: CldEdge[] = [
  { from: "trust", to: "dealEase", polarity: "+", loop: "R1", bend: -40 },
  { from: "dealEase", to: "compliance", polarity: "+", loop: "R1", bend: -40 },
  { from: "compliance", to: "trust", polarity: "+", loop: "R1", bend: -30 },
  { from: "storage", to: "batnaA", polarity: "+", loop: "R2", bend: 30 },
  { from: "batnaA", to: "leverage", polarity: "+", loop: "R2", bend: 30 },
  { from: "leverage", to: "storage", polarity: "+", loop: "R2", bend: 30 },
  { from: "leverage", to: "trust", polarity: "-", loop: "link", bend: 20 },
  { from: "shortfall", to: "grievance", polarity: "+", loop: "B1", bend: -30 },
  { from: "grievance", to: "dispute", polarity: "+", loop: "B1", bend: -30 },
  { from: "dispute", to: "shortfall", polarity: "-", loop: "B1", bend: -30 },
  { from: "dispute", to: "trust", polarity: "-", loop: "link", bend: -60 },
  { from: "compliance", to: "shortfall", polarity: "-", loop: "link", bend: 20 },
  { from: "shortfall", to: "reneg", polarity: "+", loop: "B2", bend: 30 },
  { from: "reneg", to: "fit", polarity: "+", loop: "B2", bend: 30 },
  { from: "fit", to: "shortfall", polarity: "-", loop: "B2", bend: -60 },
  { from: "climate", to: "fit", polarity: "-", loop: "link", bend: 20 },
];

export const LOOP_META: Record<Loop, { name: string; color: string; pos: [number, number]; text: string; lever: string }> = {
  R1: {
    name: "R1 · Trust spiral", color: "#2f8a5b", pos: [180, 200],
    text: "Reinforcing. Kept promises raise trust, deals get easier, compliance rises. It also runs in reverse: visible shortfalls start a downward spiral.",
    lever: "Data sharing shortens the delay before each side sees compliance.",
  },
  R2: {
    name: "R2 · Storage leverage", color: "#7a4fb3", pos: [600, 125],
    text: "Reinforcing. More upstream storage improves A's fallback, giving A more leverage to secure room for more storage. Dams take years to build.",
    lever: "The storage cap limits what can be built.",
  },
  B1: {
    name: "B1 · Grievance–dispute", color: "#c2513a", pos: [600, 370],
    text: "Balancing. Shortfalls build grievance until a formal dispute forces a fix. The fix costs trust, which feeds R1.",
    lever: "A dispute mechanism resolves grievance; with none it festers.",
  },
  B2: {
    name: "B2 · Rigidity vs climate", color: "#c8902a", pos: [290, 445],
    text: "Balancing, with a long delay. A fixed allocation written for the average river fails in dry years; the pressure builds until the treaty is renegotiated — by you, next period.",
    lever: "A flow-contingent allocation closes the gap automatically.",
  },
};

export function edgeColor(e: CldEdge): string {
  return e.loop === "link" ? "#8a979f" : LOOP_META[e.loop].color;
}

export function edgePath(e: CldEdge): { d: string; labelX: number; labelY: number } {
  const a = NODES[e.from], b = NODES[e.to];
  const dx = b.x - a.x, dy = b.y - a.y, L = Math.hypot(dx, dy), ux = dx / L, uy = dy / L;
  const sx = a.x + ux * 40, sy = a.y + uy * 18, ex = b.x - ux * 44, ey = b.y - uy * 20;
  const mx = (sx + ex) / 2 - uy * e.bend, my = (sy + ey) / 2 + ux * e.bend;
  const t = 0.8;
  const px = (1 - t) ** 2 * sx + 2 * (1 - t) * t * mx + t * t * ex;
  const py = (1 - t) ** 2 * sy + 2 * (1 - t) * t * my + t * t * ey;
  const r = (n: number) => Math.round(n * 10) / 10;
  return { d: `M${r(sx)},${r(sy)} Q${r(mx)},${r(my)} ${r(ex)},${r(ey)}`, labelX: px - uy * 12, labelY: py + ux * 12 + 4 };
}
