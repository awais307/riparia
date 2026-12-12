# riparia v1 — Systems-thinking treaty game for the IIASA Raiffa course

Date: 2026-12-11
Status: approved 2026-12-12

## 1. Intent

Turn riparia from a single-session Streamlit negotiation exercise into a
hosted, multi-participant teaching tool for the IIASA Raiffa course on
negotiation. Participants learn the Raiffa negotiation-analysis concepts
riparia already implements (BATNA, ZOPA, Pareto frontier, post-settlement
settlement, Nash / Kalai-Smorodinsky) **through a systems lens**: a treaty
is an intervention into a feedback system; the system then reshapes the next
negotiation. Causal loop diagrams (CLDs) and a small system dynamics (SD)
model make those feedbacks visible.

Core lesson: *same river, same rules, different treaty histories — because
of the feedback loops participants' choices switched on.*

## 2. Goals, non-goals, anti-goals

**Goals**
- 60–90 min facilitated session; 10–60 participants in one room.
- Two play modes: live **pairs** (A vs B, two devices) and **solo** vs a
  scripted counterpart. Mixed in the same room.
- Multi-period play (3 treaty periods), where stocks carry over and shift
  BATNAs / ZOPA.
- CLD shown live and in debrief, highlighting the dominant loop per period.
- Facilitator dashboard comparing all runs in the room.
- Pre/post concept quiz (5 items) to evidence learning.
- Consent screen at join: session data may be used, anonymised, for research
  and course evaluation; participant can opt out and still play.
- Hosted at `riparia.muhammadawais.name`.

**Non-goals (v1)**
- Calibrated model of any real basin (LIMITATIONS.md discipline continues).
- LLM counterpart, 3+ parties, participant-drawn CLDs, mediator role,
  domestic-politics stock, historical replay, parameter sandbox (see §10).
- User accounts / login.

**Anti-goals** (failure even if it works)
- CLD as decoration: every loop shown must be driven by model state.
- Black-box SD: every stock equation must be explainable on one debrief card.
- Opponent behaviour that differs per player in solo mode (breaks comparison).
- Collecting personal data beyond a self-chosen nickname.

## 3. Session flow (default ~75 min)

| min | phase | participant sees |
|---|---|---|
| 0–10 | Join + brief | Room code, nickname, consent (opt-in/out), role (A / B / solo-as-A / solo-as-B). Scenario brief. Pre-quiz. |
| 10–15 | Systems primer | Reference CLD with 4 loops explained. Quick prediction: "which loop will dominate your treaty?" |
| 15–50 | 3 treaty periods | Each period: fact-finding view (stocks, flows, current BATNA/ZOPA) → negotiate package → settlement or impasse → 10 simulated years run → stocks update. |
| 50–75 | Debrief | Personal: trajectory of stocks, loop dominance per period, own deals on Pareto frontier, PSS missed. Room: facilitator screen. Post-quiz. |

Pacing is self-paced within a facilitator-controlled gate: facilitator can
open/close periods, force-advance, and unlock debrief for the room.

## 4. Treaty system (SD model)

Annual time step, 10 years per period, 3 periods. Hydrology from existing
`hydrology.py` / `climate.py` ensemble (includes dry spells), run through
existing `system.py` each year with the period's agreed package.

**Stocks**
| Stock | Range | Inflow | Outflow |
|---|---|---|---|
| Trust `T` | 0–1 | perceived compliance (delayed) | perceived violation (delayed); dispute escalation |
| Upstream storage `S` | MCM | construction starts (pipeline delay ~3–5 yr), capped by treaty storage limit | none (v1) |
| Grievance `G` | ≥0 | downstream shortfall vs treaty entitlement | slow decay; dispute resolution |
| Climate drift `C` | exogenous | scenario trajectory: mean flow down, variability up | — |

Perception delay: first-order smoothing of actual compliance; time constant
shortened by the **data-sharing** lever.

**Loops (CLD)**
- **R1 Trust spiral**: compliance → trust → cheaper deals / higher compliance.
- **R2 Storage leverage**: storage → upstream BATNA → leverage → more storage.
- **B1 Grievance–dispute**: shortfall → grievance → dispute → trust cost + forced revision.
- **B2 Rigidity vs climate**: fixed allocation vs drifting flow → shortfall → legitimacy loss → renegotiation pressure. Adaptive allocation weakens it.

**Loop dominance**: per period, compute each loop's contribution (share of
change in its key stock attributable to its links) and label the dominant
loop. Simple, explainable attribution, not formal loop-eigenvalue analysis.

**Coupling to negotiation**
- BATNA_A = f(S, C); BATNA_B = f(G, dispute-mechanism availability, C).
  ZOPA recomputed each period from the existing enumerator.
- Scripted counterpart concession rate and demand for verification depend on `T`.

All parameters in scenario YAML, documented, with a LIMITATIONS.md section.

## 5. Negotiation per period

Existing issues from scenario YAML, plus three new levers:
- **Data sharing**: none / seasonal / real-time → perception delay.
- **Dispute mechanism**: none / neutral expert / arbitration → B1 path & cost.
- **Allocation type**: fixed / contingent (existing `contingent.py`) → B2 strength.

Pairs: offers alternate, single negotiating text available (existing engine
treatments retained). Max N offers per period, then impasse → BATNA outcome.
Solo: same flow vs scripted counterpart.

**Scripted counterpart** (deterministic, same for everyone given same history):
- Accepts any package ≥ own BATNA + reservation margin(T).
- Counter-offers along own value-sorted feasible list, conceding on a time
  curve whose speed rises with T.
- Low T: insists on data sharing / dispute mechanism first.
- Logic explained on a debrief card.

## 6. Architecture

Single Docker container:
- **Backend**: FastAPI (Python 3.11), reuses `src/riparia` unchanged where
  possible. New modules: `dynamics.py` (SD stocks/loops), `counterpart.py`,
  `rooms.py` (room/session lifecycle), `api/` (REST + WebSocket).
  Engine extended to multi-period `Exercise` with carried-over state.
- **Realtime**: WebSocket per room; server is source of truth; clients
  receive state snapshots on every event.
- **Storage**: SQLite on persistent volume (rooms, participants, runs,
  events, quiz answers). Existing append-only EventLog persisted per run.
- **Frontend**: React + TypeScript + Vite, built to static files served by
  FastAPI. CLD rendered as custom SVG (fixed layout per scenario, edges
  animated by polarity/strength, dominant loop highlighted). Charts via a
  light lib (e.g. visx/Recharts).
- **Hosting**: Fly.io (Render as fallback) with CNAME
  `riparia.muhammadawais.name` set in Hostinger hPanel. Portable to a VPS.
- Streamlit app kept as dev/legacy tool, not maintained for the course.

## 7. Facilitator dashboard

Create room (choose scenario, pacing, treatments) → room code + QR.
Live roster with status per participant/pair. Controls: open period, force
advance, unlock debrief, end room. Room views:
- all settlements on one Pareto chart per period,
- trust / grievance trajectories (spaghetti),
- dominant-loop counts per period,
- settled vs impasse, efficiency loss distribution,
- pre/post quiz deltas.
Export room data as CSV/JSON (anonymous nicknames only). Export excludes
opted-out participants by default (flag kept so facilitator sees counts);
consent text, version and timestamp stored per participant. Consent text is
configurable per room (institutions differ on ethics wording).

## 8. Approaches considered

1. Streamlit + shared DB with polling — fastest, but clunky for live pairs.
2. **FastAPI + React + WebSocket in one container — chosen.** "Make a proper
   one"; best UX, real-time pairs, rich CLD; reuses Python model.
3. All-in-browser (Pyodide) + hosted DB — slow load, hardest to debug.

Hosting: user's site is Hostinger shared/cloud web hosting (static, no
Python processes), so backend runs on a container host behind a subdomain.

## 9. Decided by user vs by Claude

User: teaching tool for IIASA Raiffa course; 60–90 min; individuals and
pairs both; cross-participant comparison; proper web app; hosting on own
domain; stocks/loops/levers in §4–5 accepted as first start; consent
screen for research/evaluation use of data; mockup accepted as visual
reference.

Claude's calls (correctable): generic basin as default scenario, Indus
optional; pairing auto by facilitator (join order) with manual override;
3 periods × 10 yr; self-paced with facilitator
gates; deterministic scripted counterpart; React/TS/Vite; SQLite;
Fly.io; subdomain; pre/post quiz in v1; no login; loop-dominance by
simple attribution; Streamlit kept as legacy.

## 9a. Visual reference

`docs/superpowers/specs/mockups/riparia-v1-mockup.html` — throwaway static
mockup (fake data) of the four screens: join, treaty period, debrief,
facilitator. Layout, CLD style and loop colours are the reference; code is
not reused. Consent step not in mockup; add to join screen.

## 10. Later (v2+)

Domestic-politics stock (two-level game), playable mediator, private
information revealed by data sharing, historical IWT replay, parameter
sandbox, 3-party basin, LLM counterpart, participant-drawn CLDs.

## 11. Left to the builder

SD parameter values (tuned so each loop can dominate under plausible play),
exact counterpart margins, WebSocket message schema, UI layout details,
test strategy (unit tests for dynamics/counterpart, API tests, one e2e
pair session).
