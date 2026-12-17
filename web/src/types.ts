export type Side = "A" | "B";
export type Loop = "R1" | "R2" | "B1" | "B2";
export const LOOPS: Loop[] = ["R1", "R2", "B1", "B2"];
export type Selections = Record<string, string>;
export type Scores = Partial<Record<Side, number>>;

export interface Issue { name: string; description: string; levels: string[] }
export interface Offer { index: number; party: Side; package: Selections; scores: Scores; message: string }
export interface Point { package: Selections; scores: Record<Side, number> }
export interface StateDict {
  year: number; trust: number; perceived_compliance: number; storage_built: number;
  storage_pipeline: [number, number][]; grievance: number; climate_flow_multiplier: number;
}
export interface SeriesPoint { year: number; trust: number; storage: number; grievance: number; flow_ratio: number; dispute: boolean }
export interface PeriodView {
  period: number; settled: boolean; package: Selections;
  agreement: { package: Selections; scores: Scores } | null;
  dominant_loop: Loop; loop_totals: Record<Loop, number>; end_state: StateDict;
  story?: string;
  batnas?: Record<Side, number>; trust_at_start?: number; frontier?: [number, number][];
  nash?: Point; kalai_smorodinsky?: Point;
  efficiency_loss?: { joint_score_shortfall: number; foregone_gain: Record<Side, number> } | null;
  pss?: Point[];
}
export interface Snapshot {
  mode: "pair" | "solo"; human_sides: Side[]; counterpart_side: Side | null; viewer: Side | null;
  period: number; n_periods: number; years_per_period: number;
  status: "negotiating" | "period_done" | "finished"; turn: Side | null; max_offers: number;
  issues: Issue[]; stocks: StateDict; series: SeriesPoint[]; dry_years?: number[];
  batnas: Scores; batnas_prev: Scores | null; zopa_size: number; zopa_size_prev: number | null;
  offers: Offer[]; periods: PeriodView[];
  room: { open_period: number; debrief_unlocked: boolean };
  run_id: string; side: Side; partner_joined: boolean; partner_connected: boolean;
}
export interface QuizItem { id: string; concept: string; prompt: string; options: string[] }
export interface CaseStudy { name: string; summary: string; openings: Record<Side, Selections>; historical_outcome: string }
export interface RoomInfo {
  code: string; scenario: string; scenario_name: string; description: string; factsheet: string;
  party_names: Record<Side, string>; consent_text: string; consent_version: string;
  open_period: number; debrief_unlocked: boolean; quiz: QuizItem[]; case_studies: CaseStudy[];
}
export interface RosterRow {
  run_id: string; nicknames: string[]; seats: Partial<Record<Side, string | null>>; mode: "pair" | "solo";
  period: number; status: string; trust: number; efficiency_loss: number | null;
}
export interface Aggregate {
  code: string; scenario: string;
  kpis: { participants: number; pairs: number; solo: number; open_period: number; debrief_unlocked: boolean; n_periods: number; finished: number };
  roster: RosterRow[];
  frontier_by_period: Record<string, [number, number][]>;
  points_by_period: Record<string, { run_id: string; a: number; b: number; mode: string; impasse: boolean }[]>;
  trust_series: { run_id: string; values: number[] }[];
  dominant_counts: Record<string, Record<Loop, number>>;
  quiz: Record<string, { pre_pct: number | null; post_pct: number | null; n_pre: number; n_post: number }>;
}
export type ServerMsg =
  | { type: "snapshot"; data: Snapshot }
  | { type: "error"; code: string; message: string }
  | { type: "preview"; score: number; scores: Scores }
  | { type: "pong" };
