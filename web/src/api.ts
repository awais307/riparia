import type { Aggregate, RoomInfo, Side, Snapshot } from "./types";

// Where the game server lives. Empty = same origin (the Docker image). A static
// copy of the site sets VITE_API_BASE=https://<game server> at build time.
const API_BASE = (import.meta.env.VITE_API_BASE ?? "").replace(/\/$/, "");

async function req<T>(path: string, init?: RequestInit): Promise<T> {
  const r = await fetch(API_BASE + path, { ...init, headers: { "Content-Type": "application/json", ...(init?.headers || {}) } });
  if (!r.ok) {
    let msg = r.statusText;
    try {
      const body = await r.json();
      msg = body.message || (Array.isArray(body.detail) ? body.detail[0]?.msg : body.detail) || msg;
    } catch {}
    throw new Error(msg);
  }
  return r.json();
}

const fac = (token: string) => ({ "X-Facilitator-Token": token });

export const api = {
  scenarios: () => req<{ key: string; name: string }[]>("/api/scenarios"),
  createRoom: (scenario: string, consent_text?: string) =>
    req<{ code: string; facilitator_token: string }>("/api/rooms", { method: "POST", body: JSON.stringify({ scenario, consent_text: consent_text || null }) }),
  practice: (scenario: string, side: Side) =>
    req<{ code: string; participant_id: string }>("/api/practice", { method: "POST", body: JSON.stringify({ scenario, side }) }),
  room: (code: string) => req<RoomInfo>(`/api/rooms/${code}`),
  join: (code: string, body: { nickname: string; role: "pair" | "solo"; side?: Side; consent: boolean }) =>
    req<{ participant_id: string; run_id: string; side: Side; mode: string }>(`/api/rooms/${code}/join`, { method: "POST", body: JSON.stringify(body) }),
  me: (code: string, pid: string) => req<{ participant: { nickname: string; consent: boolean }; snapshot: Snapshot }>(`/api/rooms/${code}/me/${pid}`),
  quiz: (code: string, participant_id: string, phase: "pre" | "post", answers: number[]) =>
    req<{ score: number }>(`/api/rooms/${code}/quiz`, { method: "POST", body: JSON.stringify({ participant_id, phase, answers }) }),
  aggregate: (code: string, token: string) => req<Aggregate>(`/api/rooms/${code}/aggregate`, { headers: fac(token) }),
  openPeriod: (code: string, token: string, period: number) =>
    req(`/api/rooms/${code}/open_period`, { method: "POST", headers: fac(token), body: JSON.stringify({ period }) }),
  forceAdvance: (code: string, token: string) => req(`/api/rooms/${code}/force_advance`, { method: "POST", headers: fac(token), body: "{}" }),
  unlockDebrief: (code: string, token: string) => req(`/api/rooms/${code}/unlock_debrief`, { method: "POST", headers: fac(token), body: "{}" }),
  reassign: (code: string, token: string, participant_id: string, run_id: string, side: Side) =>
    req(`/api/rooms/${code}/pairs`, { method: "POST", headers: fac(token), body: JSON.stringify({ participant_id, run_id, side }) }),
  toSolo: (code: string, token: string, run_id: string) =>
    req(`/api/rooms/${code}/runs/${run_id}/to_solo`, { method: "POST", headers: fac(token), body: "{}" }),
  exportUrl: (code: string, token: string) => `${API_BASE}/api/rooms/${code}/export?format=csv&token=${encodeURIComponent(token)}`,
};

export const storageKey = (code: string) => `riparia:${code}`;

export function wsUrl(path: string): string {
  if (API_BASE) return API_BASE.replace(/^http/, "ws") + path;
  const proto = location.protocol === "https:" ? "wss" : "ws";
  return `${proto}://${location.host}${path}`;
}
