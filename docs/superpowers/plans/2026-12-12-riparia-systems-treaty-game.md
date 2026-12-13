# riparia v1 Systems Treaty Game Implementation Plan

> **For agentic workers:** REQUIRED SUB-SKILL: Use superpowers:subagent-driven-development (recommended) or superpowers:executing-plans to implement this plan task-by-task. Steps use checkbox (`- [ ]`) syntax for tracking.

**Goal:** Turn riparia into a hosted, multi-participant, multi-period treaty negotiation game (pairs + scripted solo) with a system-dynamics layer, live CLD, debrief, facilitator dashboard, consent and pre/post quiz.

**Architecture:** Pure-Python model layer (`src/riparia/`: new `dynamics.py`, `counterpart.py`, `game.py` on top of the existing engine) is the single source of truth. A FastAPI app (`src/riparia/server/`) holds live games per room in memory, persists rooms/participants/events/snapshots in SQLite, and pushes JSON snapshots over WebSockets. A React + TypeScript + Vite frontend (`web/`) is built to static files that FastAPI serves; one Docker image runs everything.

**Tech Stack:** Python 3.11+, numpy/pandas/scipy/pydantic (existing), FastAPI, uvicorn, stdlib `sqlite3`, httpx (tests); Node 20+, React 18, TypeScript, Vite, Vitest; Docker; Fly.io.

**Spec:** `docs/superpowers/specs/2026-12-11-riparia-systems-treaty-game-design.md` (visual reference: `docs/superpowers/specs/mockups/riparia-v1-mockup.html`)

## Global Constraints

- 3 treaty periods × 10 simulated years, annual SD time step.
- Two modes in one room: pair (A vs B, two devices) and solo vs scripted counterpart (player chooses side A or B).
- Scripted counterpart is deterministic: same history ⇒ same response, for every participant.
- Climate trajectory and drought years are seeded per scenario, identical for every run in a room.
- Every CLD loop shown must be driven by model state (no decorative loops); every stock equation must be explainable on one debrief card.
- No accounts. Self-chosen nickname only. No other personal data.
- Consent screen at join: data may be used, anonymised, for research and course evaluation; participant can opt out and still play. Store consent text version + timestamp. Export excludes opted-out participants by default. Consent text configurable per room.
- Default scenario: generic basin; Indus optional.
- Pairing: automatic by join order, facilitator can override.
- Self-paced within facilitator gates (open period, force advance, unlock debrief).
- Hosting: single Docker container; target `riparia.muhammadawais.name` (CNAME from Hostinger hPanel to Fly.io).
- Existing Streamlit app (`app/facilitator.py`) stays as a legacy dev tool and must keep working (existing tests stay green).
- All new SD parameters live in scenario YAML and are documented in LIMITATIONS.md.
- Loop colours from mockup: R1 `#2f8a5b`, R2 `#7a4fb3`, B1 `#c2513a`, B2 `#c8902a`.

## Prerequisite (environment)

PyPI was unreachable from the dev machine on 2026-12-12 (`pip install` timed out; `No matching distribution found for setuptools>=68`). Before Task 1: `.venv/bin/pip install --timeout 120 -e ".[dev]"` must succeed and `.venv/bin/pytest` must pass on `main`. `npm` registry access is needed from Task 9.

## Review Focus

1. **Pair partner disconnects / closes tab mid-period** — partner sees "waiting for partner"; on reconnect with same participant id the player resumes exactly where they were (snapshot from server). Facilitator can convert the orphaned seat to solo. Test in Task 7.
2. **Two offers / accept arriving at the same time from A and B** (double-click, race) — server processes events serially per run; second action against a stale offer is rejected with `stale_offer`, state never forks. Test in Task 7.
3. **Server restart mid-session** (deploy, crash) — rooms and runs rehydrate from SQLite snapshots; participants reconnect with stored id from `localStorage`. Test in Task 6.
4. **Player tries to act beyond the facilitator gate or after debrief unlock** (e.g. send offer for period 3 while only period 2 open) — rejected with `period_closed`, UI shows waiting state. Test in Task 7.
5. **Impasse in every period** — dynamics still run on the scenario's `impasse_package`, debrief renders with no settlements (no Pareto dot, PSS card says "no agreement"), export rows still valid. Test in Task 5.

---

## File Structure

```
src/riparia/
  config_schema.py            MODIFY: DynamicsConfig, QuizConfig, ScenarioConfig fields
  config/generic_basin_v1.yaml MODIFY: dispute_mechanism issue, dynamics:, quiz:
  config/indus_basin_v1.yaml   MODIFY: same
  scoring.py                  CREATE: hydro-keyed cached scoring of the full package space per flow trace
  dynamics.py                 CREATE: SystemState, step_year, run_period, loop attribution, period context (flow + BATNAs)
  counterpart.py              CREATE: deterministic scripted counterpart
  game.py                     CREATE: TreatyGame — multi-period orchestration, serialisable snapshot
  server/__init__.py
  server/app.py               CREATE: FastAPI app factory, static mount, routes
  server/store.py             CREATE: SQLite persistence
  server/rooms.py             CREATE: in-memory room registry, pairing, gates, per-run locks
  server/ws.py                CREATE: WebSocket protocol
  server/aggregate.py         CREATE: facilitator aggregates + export
tests/
  test_scoring.py test_dynamics.py test_counterpart.py test_game.py
  server/test_store.py server/test_rooms_api.py server/test_ws.py server/test_aggregate.py server/test_e2e.py
web/
  package.json vite.config.ts tsconfig.json index.html
  src/main.tsx src/App.tsx src/api.ts src/useRoom.ts src/types.ts src/theme.css
  src/screens/Join.tsx Period.tsx Debrief.tsx Facilitator.tsx
  src/components/Cld.tsx cldLayout.ts StockPanel.tsx OfferPanel.tsx ParetoChart.tsx TrajectoryChart.tsx Spaghetti.tsx DominanceBars.tsx QuizBars.tsx Quiz.tsx Consent.tsx
  src/components/cldLayout.test.ts src/useRoom.test.ts
Dockerfile  fly.toml  .dockerignore
docs/METHODOLOGY.md  LIMITATIONS.md  README.md   MODIFY
pyproject.toml                 MODIFY: deps, package data
```

---

### Task 1: Scenario config — dispute issue, dynamics and quiz blocks

**Files:**
- Modify: `src/riparia/config_schema.py`, `src/riparia/config/generic_basin_v1.yaml`, `src/riparia/config/indus_basin_v1.yaml`
- Test: `tests/test_config_dynamics.py`

**Interfaces:**
- Produces:
  - Issue `dispute_mechanism` with levels `none`, `neutral_expert`, `arbitration` in both scenarios (no hydrology params; scored via `issue_scores` only). Both parties' `weights` gain `dispute_mechanism` and still sum to 1.0 (take the weight from `flood_early_warning`/`financing_transfer`; builder picks values; A prefers `none`, B prefers `arbitration`).
  - `DynamicsConfig` (pydantic) on `ScenarioConfig.dynamics` with fields:
    `n_periods: int = 3`, `years_per_period: int = 10`, `seed: int`,
    `initial: {trust: float, storage_fraction: float, grievance: float}` (`trust` default 0.6, `storage_fraction` 0.2, `grievance` 0.2),
    `period_flow_multiplier: list[float]` (len == n_periods; generic `[1.0, 0.95, 0.9]`),
    `period_variance_multiplier: list[float]` (generic `[1.0, 1.1, 1.25]`),
    `perception_delay_years: dict[str, float]` keyed by `data_exchange` level (`none: 3.0, monthly: 2.0, weekly: 1.5, daily_verified: 1.0`),
    `trust: {build_rate, erode_rate, compliance_threshold, unresolved_grievance_cost}`,
    `grievance: {inflow_per_shortfall, decay_years, dispute_threshold}`,
    `dispute: {resolve_fraction: dict[level,float], trust_cost: dict[level,float]}` (`none` resolves 0.0 / costs 0.0; `neutral_expert` 0.5 / 0.05; `arbitration` 0.8 / 0.12),
    `storage: {construction_delay_years: int = 4, leverage_build_gain: float}`,
    `rigidity: dict[allocation_mechanism level, float]` (`fixed_low: 1.0, fixed_high: 1.0, zonal_formula: 0.5, percentage_of_flow: 0.4, adaptive_rule_curve: 0.2`),
    `batna_shift: {a_per_storage: float, b_per_storage: float, b_per_grievance: float}`,
    `counterpart: {max_offers: int = 6, margin_max: float = 15.0, low_trust_threshold: float = 0.4}`,
    `impasse_package: dict[str, str]` (generic: storage `large`, window `unrestricted`, allocation `fixed_low`, data `none`, flood `none`, financing `none`, dispute `none`).
  - `QuizConfig` on `ScenarioConfig.quiz`: `items: list[{id: str, concept: str, prompt: str, options: list[str], correct: int}]`, exactly 5 items with concepts `BATNA`, `ZOPA`, `Pareto`, `Feedback loop`, `Delay`.
  - Validators: `impasse_package` must be a feasible full package; dict keys of `perception_delay_years`/`rigidity`/`dispute.*` must equal the issue's level labels; list lengths equal `n_periods`.

- [ ] **Step 1: Write failing tests**

```python
from riparia.config_schema import load_config
import pytest

@pytest.mark.parametrize("path", ["src/riparia/config/generic_basin_v1.yaml", "src/riparia/config/indus_basin_v1.yaml"])
def test_scenarios_have_dynamics_quiz_and_dispute_issue(path):
    cfg = load_config(path)
    assert cfg.dynamics.n_periods == 3 and cfg.dynamics.years_per_period == 10
    assert len(cfg.dynamics.period_flow_multiplier) == 3
    names = [i.name for i in cfg.issues.definitions]
    assert "dispute_mechanism" in names
    assert [q.concept for q in cfg.quiz.items] == ["BATNA", "ZOPA", "Pareto", "Feedback loop", "Delay"]
    for p in cfg.parties.values():
        assert abs(sum(p.weights.values()) - 1.0) < 1e-9

def test_rigidity_keys_must_match_allocation_levels(tmp_path): ...  # copy generic YAML, drop one rigidity key, expect ValueError
def test_impasse_package_must_be_feasible(tmp_path): ...          # set impasse storage to "huge", expect ValueError
```

- [ ] **Step 2:** Run `.venv/bin/pytest tests/test_config_dynamics.py -v` → FAIL (`AttributeError: dynamics`).
- [ ] **Step 3:** Implement schema + YAML edits. Choose the remaining numeric defaults (rates, thresholds, batna shifts) so Task 3's directional tests pass; leave a `# tunable` comment beside each.
- [ ] **Step 4:** Run `.venv/bin/pytest -v` (whole suite) → all PASS. Existing `FULL_PACKAGE` dicts in tests now lack `dispute_mechanism`: add `"dispute_mechanism": "none"` where whole-package validation requires it.
- [ ] **Step 5:** Commit `feat(config): dispute issue, dynamics and quiz scenario blocks`.

---

### Task 2: Cached scoring of the package space

**Files:**
- Create: `src/riparia/scoring.py`
- Test: `tests/test_scoring.py`

**Interfaces:**
- Consumes: `enumerate_packages`, `run_basin`, `score`, `ScoredPackage`.
- Produces:
  - `HYDRO_ISSUES = ("upstream_storage_capacity", "filling_window", "allocation_mechanism")`
  - `def hydro_key(package: Package) -> tuple[str, str, str]`
  - `def score_space(packages: list[Package], basin_config: BasinConfig, flow_trace: pd.Series, value_functions: dict[str, ValueFunction]) -> list[ScoredPackage]` — calls `run_basin` once per distinct `hydro_key`, reuses outputs.
  - `def score_one(package, basin_config, flow_trace, value_functions) -> ScoredPackage`

- [ ] **Step 1: Failing tests**

```python
def test_score_space_matches_uncached_scores_on_sample():
    # pick 25 packages from enumerate_packages; compare to payoffs.score_all_packages
    for a, b in zip(cached_sample, reference_sample):
        assert a.scores == pytest.approx(b.scores)

def test_score_space_calls_run_basin_once_per_hydro_key(monkeypatch):
    calls = count run_basin calls via monkeypatch on riparia.scoring.run_basin
    score_space(all_packages, ...)
    assert calls == len({hydro_key(p) for p in all_packages})  # 80 for generic
```

- [ ] **Step 2:** Run `.venv/bin/pytest tests/test_scoring.py -v` → FAIL (module missing).
- [ ] **Step 3:** Implement with a dict cache keyed by `hydro_key`.
- [ ] **Step 4:** Run → PASS. Also `time` the generic full space once; it must finish in < 10 s on a laptop (print in test output with `-s`, no assertion).
- [ ] **Step 5:** Commit `feat(scoring): hydro-keyed cached package scoring`.

---

### Task 3: System dynamics core

**Files:**
- Create: `src/riparia/dynamics.py`
- Test: `tests/test_dynamics.py`

**Interfaces:**
- Consumes: `DynamicsConfig`, `ScenarioConfig`, `generate_climatology`, `ClimateTrend`, `generate_climate_ensemble`, `run_basin`, `BasinConfig`, `Package`.
- Produces:

```python
LOOPS = ("R1", "R2", "B1", "B2")

@dataclass(frozen=True)
class SystemState:
    year: int                  # 0..30
    trust: float               # 0..1
    perceived_compliance: float# 0..1
    storage_built: float       # fraction 0..1 of 'large' live storage
    storage_pipeline: tuple[tuple[int, float], ...]  # (completion_year, fraction)
    grievance: float           # >= 0
    climate_flow_multiplier: float
    def to_dict(self) -> dict; @classmethod from_dict(cls, d) -> "SystemState"

@dataclass(frozen=True)
class YearRecord:
    year: int; state: SystemState
    shortfall_fraction: float; compliance: float
    dispute_fired: bool; contributions: dict[str, float]  # keys == LOOPS

@dataclass(frozen=True)
class PeriodResult:
    period: int; package: Package; settled: bool
    years: list[YearRecord]; end_state: SystemState
    dominant_loop: str; loop_totals: dict[str, float]

def initial_state(cfg: ScenarioConfig) -> SystemState
def period_flow_traces(cfg: ScenarioConfig, period: int) -> list[pd.Series]   # 10 monthly yearly traces, seeded by (dynamics.seed, period)
def period_representative_trace(cfg: ScenarioConfig, period: int) -> pd.Series # climatology × period multiplier, 3 years; used for scoring the space
def step_year(state: SystemState, package: Package, outputs: BasinOutputs, cfg: ScenarioConfig) -> YearRecord
def run_period(state: SystemState, package: Package, settled: bool, period: int, cfg: ScenarioConfig, basin_config: BasinConfig) -> PeriodResult
def period_batnas(state: SystemState, cfg: ScenarioConfig) -> dict[str, float]  # base party.batna shifted, clamped 0..100
```

Equations (this is the model the debrief cards explain; keep exactly this structure, tune only YAML numbers):

```
compliance         = 1 - outputs.shortfall_fraction
tau                = perception_delay_years[package.data_exchange]
perceived         += (compliance - perceived) / tau
gap                = perceived - trust.compliance_threshold
dTrust_R1          = build_rate*gap*(1-trust) if gap>=0 else erode_rate*gap*trust
mismatch           = abs(climate_flow_multiplier - 1.0)
b2_inflow          = rigidity[package.allocation_mechanism] * mismatch * grievance.inflow_per_shortfall
g_inflow           = inflow_per_shortfall*shortfall_fraction + b2_inflow
grievance         += g_inflow - grievance/decay_years
dispute_fired      = grievance > dispute_threshold
if dispute_fired:  grievance *= (1 - resolve_fraction[level]); trust -= trust_cost[level]
                   if level == "none": trust -= unresolved_grievance_cost
leverage           = max(0, batnaA - batnaB)/100        # from period_batnas(state)
cap                = storage fraction of package.upstream_storage_capacity (none 0, small 1/3, medium 2/3, large 1)
start              = max(0, cap - storage_built - pipeline_total) * (0.25 + leverage_build_gain*leverage)
pipeline          += (year + construction_delay_years, start); completed entries move into storage_built
contributions      = {R1: |dTrust_R1|, R2: |Δstorage_built|, B1: |Δgrievance from dispute| + dispute trust cost, B2: b2_inflow}
period_batnas:     A = base_A + a_per_storage*storage_built
                   B = base_B - b_per_storage*storage_built + b_per_grievance*min(grievance, 3)
```

`dominant_loop` = argmax of `loop_totals` (sum of contributions over the period), each loop total divided by a per-loop scale from YAML `dynamics.loop_scale` (add that dict in Task 1 if missing; default all 1.0). Ties broken by `LOOPS` order.

- [ ] **Step 1: Failing tests** (directional, the teaching claims):

```python
def test_trust_rises_with_full_compliance_and_falls_with_shortfall(): ...
def test_daily_verified_data_moves_perceived_compliance_faster_than_none():
    # same compliance drop; after 1 year |Δperceived| with daily_verified > with none
def test_storage_completes_only_after_construction_delay():
    # large cap from storage 0: storage_built unchanged for years 1..3, > 0 by year 4
def test_dispute_with_arbitration_cuts_grievance_and_costs_trust(): ...
def test_no_dispute_mechanism_lets_grievance_persist_and_erodes_trust_more(): ...
def test_adaptive_allocation_gives_smaller_b2_than_fixed_under_drift():
    # period 3 (multiplier 0.9): loop_totals["B2"] adaptive < fixed_low
def test_run_period_is_deterministic(): same inputs ⇒ identical PeriodResult.to_dict()
def test_dominant_loop_is_one_of_LOOPS_and_state_bounded(): trust in [0,1], grievance >= 0, storage in [0,1]
def test_each_loop_can_dominate():
    # four hand-built package/state setups, one per loop, each yields that dominant_loop
def test_period_batnas_move_with_storage_and_grievance(): A up with storage; B up with grievance
```

- [ ] **Step 2:** Run `.venv/bin/pytest tests/test_dynamics.py -v` → FAIL.
- [ ] **Step 3:** Implement. `period_flow_traces` uses `generate_climate_ensemble` with `ClimateTrend(mean_flow_multiplier=period_flow_multiplier[p], variance_multiplier=period_variance_multiplier[p], timing_shift_months=0)`, `n_years=years_per_period`, `seed=dynamics.seed*10+period`, and the scenario's ensemble probabilities. Each year: `run_basin(basin_config, package, one_year_trace)`, then `step_year`.
- [ ] **Step 4:** Run → PASS; tune YAML numbers (Task 1 files) until `test_each_loop_can_dominate` passes; full suite green.
- [ ] **Step 5:** Commit `feat(dynamics): treaty system stocks, loops and period runner`.

---

### Task 4: Scripted counterpart

**Files:**
- Create: `src/riparia/counterpart.py`
- Test: `tests/test_counterpart.py`

**Interfaces:**
- Consumes: `ScoredPackage`, `CounterpartConfig` (from `cfg.dynamics.counterpart`).
- Produces:

```python
@dataclass(frozen=True)
class CounterpartMove:
    kind: Literal["accept", "counter"]
    package: Package           # the accepted offer or the counter-offer
    message: str               # shown in the exchange panel
    target_score: float        # debrief card: what it needed

def respond(side: str, offer: Package, offer_index: int, trust: float,
            space: list[ScoredPackage], batnas: dict[str, float],
            cfg: CounterpartConfig) -> CounterpartMove
def opening_offer(side, trust, space, batnas, cfg) -> CounterpartMove
```

Rule (deterministic):
```
other        = "B" if side == "A" else "A"
reservation  = batnas[side] + margin_max*(1 - trust)
aspiration   = max own score over space
beta         = 0.5 + 1.5*trust
target       = reservation + (aspiration - reservation) * (1 - offer_index/max_offers) ** beta
accept  if own_score(offer) >= target
else counter = among space with own >= target (if low trust: also data_exchange in {weekly, daily_verified}
               and dispute_mechanism != none, when any such package exists) the one maximising other's score;
               ties → lexicographic Package.as_tuple()
message: templated, names the binding condition ("Trust is low (0.42). We need weekly or better data sharing…")
```

- [ ] **Step 1: Failing tests**

```python
def test_accepts_offer_above_target(): ...
def test_never_accepts_below_batna(): for all offer_index in range(max_offers)
def test_concedes_over_time(): target(index=5) < target(index=0)
def test_high_trust_concedes_faster_than_low_trust(): target at index 3 lower with trust 0.9 than 0.2
def test_low_trust_counter_requires_verification(): counter.package["data_exchange"] in {"weekly","daily_verified"} and dispute != "none"
def test_deterministic(): same args twice ⇒ equal CounterpartMove
```

- [ ] **Step 2:** Run → FAIL. **Step 3:** Implement. **Step 4:** Run → PASS.
- [ ] **Step 5:** Commit `feat(counterpart): deterministic trust-sensitive scripted counterpart`.

---

### Task 5: TreatyGame — multi-period orchestration

**Files:**
- Create: `src/riparia/game.py`
- Test: `tests/test_game.py`

**Interfaces:**
- Consumes: `Exercise` (existing, one per period, for offers/settle/frontier/PSS), `score_space`, `dynamics.*`, `counterpart.respond/opening_offer`.
- Produces:

```python
class Mode(str, Enum): PAIR = "pair"; SOLO = "solo"
class GameStatus(str, Enum): NEGOTIATING="negotiating"; PERIOD_DONE="period_done"; FINISHED="finished"

@dataclass
class OfferRecord: period: int; index: int; party: str; package: Package; scores: dict[str,float]; message: str = ""

@dataclass
class TreatyGame:
    cfg: ScenarioConfig; mode: Mode; human_sides: tuple[str, ...]  # ("A","B") pair, ("A",) or ("B",) solo
    period: int = 1; status: GameStatus = GameStatus.NEGOTIATING
    state: SystemState; history: list[PeriodResult]; offers: list[OfferRecord]
    settlements: dict[int, SettlementRecord | None]

    @classmethod
    def new(cls, cfg, mode: Mode, human_sides: tuple[str, ...]) -> "TreatyGame"
    def space(self) -> list[ScoredPackage]          # score_space on period_representative_trace(period); module-level cache keyed (cfg.name, period)
    def batnas(self) -> dict[str, float]            # period_batnas(self.state)
    def zopa_size(self) -> int
    def submit_offer(self, party: str, package: Package) -> list[OfferRecord]   # returns new records incl. counterpart reply in solo
    def accept(self, party: str, offer_index: int) -> PeriodResult              # raises StaleOffer if offer_index != last offer index or offer is own
    def declare_impasse(self) -> PeriodResult                                    # automatic once each side has made max_offers
    def next_period(self) -> None                                                # PERIOD_DONE → NEGOTIATING (period+1) or FINISHED
    def snapshot(self, viewer: str | None) -> dict  # JSON-safe; viewer hides the other side's value function until FINISHED
    def to_dict(self) -> dict; @classmethod from_dict(cls, cfg, d) -> "TreatyGame"
class StaleOffer(Exception); class NotYourTurn(Exception); class GameOver(Exception)
```

Turn rule: offers alternate A, B, A…; solo: if human is B the counterpart opens. Settlement: `accept` settles the period's `Exercise` with that package, then `run_period(... settled=True)`. Impasse: `run_period(impasse_package, settled=False)`. `snapshot` contains: period, status, stocks (current + per-year series), batnas, zopa_size, issues + levels, offers (with own score; other side's score only after FINISHED), dominant loops per finished period, loop_totals, and — after FINISHED — per-period frontier points `(A,B)`, agreement points, PSS top 3, Nash point, counterpart debrief text.

- [ ] **Step 1: Failing tests**

```python
def test_pair_game_three_settlements_reaches_finished(): ...
def test_solo_as_B_counterpart_opens_and_replies(): ...
def test_offers_must_alternate(): NotYourTurn
def test_accept_stale_offer_raises(): accept index 0 after index 1 exists ⇒ StaleOffer
def test_cannot_accept_own_offer(): StaleOffer
def test_auto_impasse_after_max_offers_each(): ...
def test_all_impasse_game_finishes_with_empty_settlements_and_valid_snapshot():   # Review Focus 5
    snap = g.snapshot(None); assert snap["status"] == "finished"; assert all(p["agreement"] is None for p in snap["periods"])
def test_snapshot_hides_other_value_function_until_finished(): ...
def test_to_dict_from_dict_roundtrip_mid_period(): equal snapshot after roundtrip
def test_stocks_carry_over_between_periods(): period 2 initial state == period 1 end_state
def test_snapshot_is_json_serialisable(): json.dumps(snapshot) succeeds
```

- [ ] **Step 2:** Run → FAIL. **Step 3:** Implement. **Step 4:** Run → PASS, full suite green.
- [ ] **Step 5:** Commit `feat(game): multi-period TreatyGame with solo and pair modes`.

---

### Task 6: Server skeleton, SQLite store, rooms and join API

**Files:**
- Modify: `pyproject.toml` (deps `fastapi>=0.115`, `uvicorn[standard]>=0.30`; dev `httpx>=0.27`; include `config/*.yaml` as package data)
- Create: `src/riparia/server/__init__.py`, `server/app.py`, `server/store.py`, `server/rooms.py`
- Test: `tests/server/test_store.py`, `tests/server/test_rooms_api.py`

**Interfaces:**
- Produces:
  - `store.Store(path: str)` with tables `rooms(code PK, scenario, facilitator_token, consent_text, consent_version, open_period, debrief_unlocked, created_at)`, `participants(id PK uuid, room_code, nickname, role, side, run_id, consent bool, consent_version, consent_at, joined_at)`, `runs(id PK, room_code, mode, sides, snapshot_json, updated_at)`, `events(id PK autoinc, room_code, run_id, participant_id, type, payload_json, at)`, `quiz(participant_id, phase 'pre'|'post', answers_json, score, at)`. Methods: `create_room`, `get_room`, `update_room`, `add_participant`, `get_participant`, `list_participants`, `save_run`, `load_runs(room_code)`, `append_event`, `save_quiz`, `list_quiz(room_code)`.
  - `rooms.RoomRegistry(store, scenarios: dict[str, ScenarioConfig])`: `create_room(scenario, consent_text) -> (code, facilitator_token)` (code format `RIP-` + 4 digits), `join(code, nickname, role: Literal["pair","solo"], side: Literal["A","B"] | None, consent: bool) -> Participant`, `pair_waiting(code)` (auto-pair by join order: next pair joiner takes the free side of the oldest half-filled pair run), `reassign(code, participant_id, run_id, side)`, `convert_to_solo(code, run_id)`, `get_game(run_id) -> TreatyGame`, `lock(run_id) -> asyncio.Lock`, `rehydrate()` (rebuild games from `runs.snapshot_json` on startup).
  - REST (`app.create_app(db_path: str, static_dir: str | None) -> FastAPI`):
    - `POST /api/rooms {scenario, consent_text?}` → `{code, facilitator_token}`
    - `POST /api/rooms/{code}/join {nickname, role, side?, consent}` → `{participant_id, run_id, side, mode}`
    - `GET /api/rooms/{code}/me/{participant_id}` → current snapshot for that viewer
    - `POST /api/rooms/{code}/quiz {participant_id, phase, answers}` → `{score}`
    - `GET /api/scenarios` → `[{key, name}]` (`generic`, `indus`)
    - Default consent text (version `v1`): "Your choices and quiz answers in this session may be used, without your name, for research on negotiation teaching and for evaluating this course. You can say no and still play."

- [ ] **Step 1: Failing tests**

```python
def test_create_room_returns_code_and_token(client): r = post /api/rooms; assert re.fullmatch(r"RIP-\d{4}", r["code"])
def test_join_records_consent_version_and_time(client): ...
def test_join_without_consent_still_plays(client): consent False ⇒ 200, participant stored consent=False
def test_two_pair_joins_share_one_run_with_opposite_sides(client): ...
def test_solo_join_creates_solo_run(client): ...
def test_unknown_room_404(client): ...
def test_nickname_required_and_max_24_chars(client): 422
def test_rehydrate_after_restart(tmp_path):   # Review Focus 3
    app1 = create_app(db); join, submit an offer via registry; app2 = create_app(same db); snapshot equal
```

- [ ] **Step 2:** Run `.venv/bin/pytest tests/server -v` → FAIL. **Step 3:** Implement. **Step 4:** Run → PASS.
- [ ] **Step 5:** Commit `feat(server): FastAPI app, SQLite store, rooms, join and consent`.

---

### Task 7: WebSocket game protocol and facilitator gates

**Files:**
- Create: `src/riparia/server/ws.py`; modify `server/app.py`, `server/rooms.py`
- Test: `tests/server/test_ws.py`

**Interfaces:**
- Produces:
  - `WS /ws/{code}/{participant_id}`. Client → server messages:
    `{"type":"offer","package":{...}}`, `{"type":"accept","offer_index":int}`, `{"type":"ready_next"}`, `{"type":"ping"}`.
    Server → client: `{"type":"snapshot","data":<TreatyGame.snapshot(viewer)> + {"room":{open_period, debrief_unlocked}, "partner_connected":bool}}` after every state change to every connection of that run; `{"type":"error","code":"stale_offer"|"not_your_turn"|"period_closed"|"game_over"|"bad_package","message":str}` to the sender only.
  - All actions on a run run under `registry.lock(run_id)`; each action appends an `events` row and saves the run snapshot.
  - Facilitator REST (header `X-Facilitator-Token`): `POST /api/rooms/{code}/open_period {period}`, `POST /api/rooms/{code}/force_advance` (impasse every run still negotiating in the open period), `POST /api/rooms/{code}/unlock_debrief`, `POST /api/rooms/{code}/pairs {participant_id, run_id, side}`, `POST /api/rooms/{code}/runs/{run_id}/to_solo`. Gate changes broadcast a snapshot to all connections in the room.
  - `ws /ws/{code}/facilitator?token=` receives `{"type":"room","data":aggregate}` (Task 8) on every room change.

- [ ] **Step 1: Failing tests** (Starlette `TestClient.websocket_connect`)

```python
def test_pair_offer_reaches_partner_snapshot(): ...
def test_solo_offer_gets_counterpart_reply_in_same_snapshot(): ...
def test_simultaneous_accept_and_offer_one_wins_other_gets_stale_offer():   # Review Focus 2
    # B sends accept(index n) and A sends new offer concurrently (two threads); final state has exactly one of: settlement or offer n+1; the loser receives error stale_offer or not_your_turn
def test_offer_beyond_open_period_rejected_period_closed():                 # Review Focus 4
def test_actions_after_finished_rejected_game_over(): ...
def test_partner_disconnect_and_reconnect_resumes_same_state():             # Review Focus 1
    # A disconnects; B snapshot shows partner_connected False; A reconnects; A snapshot equals pre-disconnect + partner_connected True
def test_facilitator_to_solo_converts_orphaned_seat(): ...
def test_facilitator_endpoints_require_token(): 403
```

- [ ] **Step 2:** Run → FAIL. **Step 3:** Implement. **Step 4:** Run → PASS.
- [ ] **Step 5:** Commit `feat(server): websocket protocol, per-run locking, facilitator gates`.

---

### Task 8: Facilitator aggregates, quiz scoring and export

**Files:**
- Create: `src/riparia/server/aggregate.py`; modify `server/app.py`
- Test: `tests/server/test_aggregate.py`

**Interfaces:**
- Produces:
  - `def room_aggregate(registry, code) -> dict` with keys: `kpis {participants, pairs, solo, open_period}`, `roster [{run_id, nicknames, mode, period, status, trust, efficiency_loss_pct}]`, `frontier_by_period {p: [[a,b],...]}`, `points_by_period {p: [{run_id, a, b, mode, impasse:bool}]}`, `trust_series [{run_id, values[0..30]}]`, `dominant_counts {p: {R1,R2,B1,B2}}`, `quiz {concept: {pre_pct, post_pct}}`.
  - `GET /api/rooms/{code}/aggregate` (token).
  - `GET /api/rooms/{code}/export?format=csv|json&include_opted_out=false` (token). One row per participant × period: room, nickname, consent, side, mode, period, settled, package selections, scores A/B, batnas, efficiency loss, dominant loop, end-of-period stocks, quiz pre/post score. Default excludes `consent=False` rows; response header `X-Opted-Out-Count`.
  - Quiz scoring: `score = correct answers / 5`.

- [ ] **Step 1: Failing tests**

```python
def test_export_excludes_opted_out_by_default_and_reports_count(): ...
def test_export_include_opted_out_flag(): ...
def test_export_has_no_fields_beyond_nickname_identity(): column set == documented set
def test_aggregate_dominant_counts_sum_to_finished_runs_per_period(): ...
def test_quiz_pre_post_percentages(): ...
```

- [ ] **Step 2:** Run → FAIL. **Step 3:** Implement. **Step 4:** Run → PASS.
- [ ] **Step 5:** Commit `feat(server): facilitator aggregates, quiz scoring, consent-aware export`.

---

### Task 9: Frontend scaffold, API client, Join (consent + pre-quiz)

**Files:**
- Create: `web/package.json`, `web/vite.config.ts` (dev proxy `/api` and `/ws` → `localhost:8000`), `web/tsconfig.json`, `web/index.html`, `web/src/main.tsx`, `App.tsx`, `types.ts`, `api.ts`, `useRoom.ts`, `theme.css` (palette + layout from mockup), `screens/Join.tsx`, `components/Consent.tsx`, `components/Quiz.tsx`, `src/useRoom.test.ts`
- Modify: `server/app.py` (mount `static_dir` at `/`, SPA fallback to `index.html`)

**Interfaces:**
- Produces:
  - `types.ts`: TS types mirroring snapshot, aggregate, ws messages (names as in Tasks 5, 7, 8).
  - `api.ts`: `createRoom`, `join`, `getMe`, `postQuiz`, `getAggregate`, facilitator actions.
  - `useRoom(code, participantId)`: React hook managing the WS, reconnect with backoff (1, 2, 4, 8 s, max 8), returns `{snapshot, send, error, connected}`; participant id persisted in `localStorage` key `riparia:<code>`.
  - Routes: `/` Join, `/r/:code/play`, `/r/:code/facilitator?token=`. Screen choice inside play by snapshot: pre-quiz → period → (FINISHED and debrief unlocked) post-quiz → debrief.
- Join flow: room code + nickname + mode cards (Pair·A, Pair·B, Solo + side select) → Consent screen (room's text, Yes / No, both continue) → pre-quiz (5 items) → waiting for Period 1 gate.

- [ ] **Step 1: Failing test** `useRoom.test.ts`: reducer applies `snapshot` messages, keeps last snapshot on `error`, schedules reconnect delays `[1000,2000,4000,8000,8000]`.
- [ ] **Step 2:** `cd web && npm install && npx vitest run` → FAIL.
- [ ] **Step 3:** Implement scaffold, hook, Join, Consent, Quiz.
- [ ] **Step 4:** `npx vitest run` → PASS; `npm run build` → `web/dist/` produced; `uvicorn` with `static_dir=web/dist` serves Join at `http://localhost:8000/`. Verify in browser: join solo, consent No, quiz, waiting screen.
- [ ] **Step 5:** Commit `feat(web): scaffold, room hook, join with consent and pre-quiz`.

---

### Task 10: Period screen — stocks, live CLD, offer panel

**Files:**
- Create: `web/src/screens/Period.tsx`, `components/StockPanel.tsx`, `components/Cld.tsx`, `components/cldLayout.ts`, `components/OfferPanel.tsx`, `components/cldLayout.test.ts`

**Interfaces:**
- Consumes: snapshot fields from Task 5.
- Produces:
  - `cldLayout.ts`: `NODES` and `EDGES` exactly as in the mockup (node ids, labels, positions, polarities, loop tags, bends), `edgePath(edge) -> {d, labelX, labelY}`, `LOOP_META` (name, colour, explanation text from mockup).
  - `<Cld dominant?: Loop, active: Record<Loop, number>, selected, onSelect />` — edge opacity/width scale with that loop's `loop_totals` share in the last finished period; dominant loop pre-selected.
  - `<StockPanel>`: four stocks with value, delta since previous period, bar, hint text from mockup, tiny sparkline of per-year series.
  - `<OfferPanel>`: one `<select>` per issue (new issues tagged NEW: data_exchange, dispute_mechanism, allocation_mechanism), own live score vs BATNA meter (score computed server-side: add `{"type":"preview","package"}` → `{"type":"preview","score":float}` message to Task 7's protocol here), ZOPA change line ("ZOPA is N% narrower/wider than P{n-1}"), Send / Accept buttons enabled by turn, exchange list.
  - Header timeline P1–P3 with each finished period's dominant-loop chip.

- [ ] **Step 1: Failing tests** `cldLayout.test.ts`: every edge references existing nodes; every loop R1/R2/B1/B2 forms a closed directed cycle over its tagged edges; polarity product per loop is `+` for R1/R2 and `−` for B1/B2.
- [ ] **Step 2:** `npx vitest run` → FAIL. **Step 3:** Implement (plus server `preview` message with a test in `tests/server/test_ws.py::test_preview_returns_own_score`). **Step 4:** vitest + pytest PASS; manual: solo game, play period 1 to settlement, CLD highlights the dominant loop and stock deltas show.
- [ ] **Step 5:** Commit `feat(web): period screen with live CLD, stocks and offers`.

---

### Task 11: Debrief and post-quiz

**Files:**
- Create: `web/src/screens/Debrief.tsx`, `components/TrajectoryChart.tsx`, `components/ParetoChart.tsx`

**Interfaces:**
- Consumes: FINISHED snapshot (Task 5).
- Produces: debrief per mockup — 30-year trajectories (trust, storage, grievance) with treaty markers, dry-spell shading (years where trace annual flow < 0.8× mean; add `dry_years: list[int]` to snapshot in Task 5's `snapshot`, test `test_snapshot_lists_dry_years`), dispute markers; per-period explanation card (dominant loop + one-sentence cause generated server-side from loop totals and the agreed levers — add `period_story: str` per period in snapshot with test `test_period_story_mentions_dominant_loop_name`); Pareto chart with own agreements P1–P3, PSS missed, Nash; "no agreement" card for impasse periods; counterpart-logic card (solo only). Post-quiz shown before debrief opens.

- [ ] **Step 1:** Write the two pytest tests above → FAIL. **Step 2:** Implement snapshot fields → PASS. **Step 3:** Implement components. **Step 4:** `npm run build` passes; manual: finish an all-impasse solo game and a settled one; both debriefs render without errors (browser console clean).
- [ ] **Step 5:** Commit `feat(web): debrief with trajectories, loop stories, frontier`.

---

### Task 12: Facilitator screen

**Files:**
- Create: `web/src/screens/Facilitator.tsx`, `components/Spaghetti.tsx`, `components/DominanceBars.tsx`, `components/QuizBars.tsx`; add "Create room" form to Join screen (scenario select, optional consent text) that redirects to `/r/:code/facilitator?token=`.

**Interfaces:**
- Consumes: aggregate (Task 8) via facilitator WS; facilitator REST actions (Task 7).
- Produces: room code (large) + QR (`qrcode` npm package) of `/?room=CODE`; KPIs; buttons Open next period / Force advance / Unlock debrief / Export CSV; period selector for the Pareto chart; roster with reassign + to-solo actions; spaghetti, dominance bars, quiz bars — styled as mockup.

- [ ] **Step 1:** Manual verification script: `docs/superpowers/plans/facilitator-checklist.md` listing: create room, 2 browsers pair + 1 solo, open P1, settle, force advance, unlock debrief, export CSV opens with opted-out count shown.
- [ ] **Step 2:** Implement. **Step 3:** Run the checklist; every item passes.
- [ ] **Step 4:** Commit `feat(web): facilitator dashboard`.

---

### Task 13: End-to-end session test

**Files:**
- Test: `tests/server/test_e2e.py`

- [ ] **Step 1:** Write `test_full_room_session`: create room; 2 pair participants + 1 solo (consent False) + 1 solo; facilitator opens P1..P3, players play scripted moves via WS (pair settles P1, impasses P2 via force_advance, settles P3; solos accept counterpart's 3rd offer each period); post-quiz; unlock debrief; assert all runs FINISHED, aggregate `dominant_counts` per period sums to 3 runs, export CSV default has rows for 3 participants × 3 periods and `X-Opted-Out-Count: 1`.
- [ ] **Step 2:** Run `.venv/bin/pytest tests/server/test_e2e.py -v` → PASS (fix defects in owning task's code if not).
- [ ] **Step 3:** Commit `test: end-to-end room session`.

---

### Task 14: Docs, Docker, deploy

**Files:**
- Create: `Dockerfile` (multi-stage: node:20 builds `web/dist`; python:3.11-slim installs package, copies dist; `CMD uvicorn riparia.server.app:app --host 0.0.0.0 --port 8080`; `RIPARIA_DB=/data/riparia.db`, `RIPARIA_STATIC=/app/web/dist`), `.dockerignore`, `fly.toml` (app `riparia`, volume `riparia_data` at `/data`, 1 machine, `auto_stop_machines = "off"` during sessions).
- Modify: `server/app.py` (module-level `app = create_app(os.environ["RIPARIA_DB"], os.environ.get("RIPARIA_STATIC"))`), `README.md` (run locally: backend + `npm run dev`; Docker; Fly deploy; Hostinger hPanel CNAME `riparia` → `<app>.fly.dev` + `fly certs add riparia.muhammadawais.name`), `docs/METHODOLOGY.md` (new section: systems view — stocks, loops, equations from Task 3, levers, counterpart rule, citations: Sterman 2000 *Business Dynamics*; Meadows 2008 *Thinking in Systems*; Raiffa 1982), `LIMITATIONS.md` (new "Treaty dynamics" section: all SD equations are illustrative, uncalibrated; storage stock vs. hydrology package approximation — hydrology in a period uses the treaty's permitted storage, not built storage; trust as single scalar; counterpart is not a model of any real government).

- [ ] **Step 1:** `docker build -t riparia .` succeeds; `docker run -p 8080:8080 -v $PWD/.data:/data riparia`; `curl localhost:8080/api/scenarios` returns both scenarios; Join page loads at `localhost:8080`.
- [ ] **Step 2:** Docs edited; `.venv/bin/pytest` full suite green; `cd web && npx vitest run && npm run build` green.
- [ ] **Step 3:** Commit `chore: docker, fly config, docs for treaty dynamics`.
- [ ] **Step 4 (needs user):** `fly launch`/`fly deploy` and the hPanel CNAME are run by the user or with explicit approval — these publish the app.
