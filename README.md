# riparia

A two-party transboundary water negotiation exercise: an upstream riparian
("Country A") and a downstream riparian ("Country B") negotiate a package of
terms governing a shared river across several rounds. A monthly water-balance
model computes the physical consequences of any agreed package; a
negotiation-analytic layer (BATNA, ZOPA, Pareto frontier, post-settlement
settlement, Nash/Kalai-Smorodinsky reference solutions) scores those
consequences against each party's value function.

This is a research/teaching instrument for negotiation methodology, not a
commercial game and not a calibrated model of any real basin — see
[LIMITATIONS.md](LIMITATIONS.md). The negotiation-analytic framework and its
citations are explained in [docs/METHODOLOGY.md](docs/METHODOLOGY.md).

## Install

Requires Python 3.11+.

```bash
python3 -m venv .venv
.venv/bin/pip install -e ".[dev]"
```

## Classroom game (multi-participant, systems view)

The main way to use riparia in a course. Participants join a room from their
own devices and play three treaty periods (ten simulated years each), in
live pairs or solo against a scripted counterpart. After each period, four
stocks carry over: trust, built upstream storage, downstream grievance and
climate drift. They shift each side's BATNA, so the next negotiation starts
somewhere new. A causal loop diagram shows which feedback loop drove each
period. The facilitator dashboard compares every run in the room. See
`docs/METHODOLOGY.md` ("Systems view") and `LIMITATIONS.md` ("Treaty
dynamics").

On a Mac, after the install step above, double-click `start-local.command` in
Finder. It starts the server, fills a demo room and opens the browser.

Or run it by hand:

```bash
.venv/bin/pip install -e ".[dev]"
(cd web && npm install && npm run build)
RIPARIA_DB=.data/riparia.db RIPARIA_STATIC=web/dist .venv/bin/uvicorn riparia.server.app:app --port 8000
```

Open `http://localhost:8000`. Create a room under "Facilitator", then share
the room code or QR code. For frontend development, run the server as above
and `cd web && npm run dev` (Vite proxies `/api` and `/ws` to port 8000).

**Practise alone:** the home page starts a solo game with all periods and the
debrief open, so no facilitator is needed.

**Docs in the app:** `/docs` covers the objective, design, how to play, the
feedback loops, running a session, and limits. They ship with the frontend.
`/reference-map.html` is a draft map of the wider basin, not yet reviewed.

**Show the dashboard without a class:** with the server running,
`.venv/bin/python examples/seed_demo_room.py http://localhost:8000 indus`
plays six simulated pairs and prints the dashboard link.

Session flow: join → consent → pre-quiz → periods 1–3 (the facilitator opens
each) → post-quiz → debrief. Facilitator export (CSV/JSON) leaves out
participants who declined consent unless asked otherwise.

### Deploy (Docker / Fly.io)

```bash
docker build -t riparia . && docker run -p 8080:8080 -v $PWD/.data:/data riparia
```

Fly.io: `fly launch --no-deploy`, `fly volumes create riparia_data --size 1`,
`fly deploy`. To serve it at `riparia.<your-domain>`, add a CNAME record
`riparia → <app>.fly.dev` at your DNS host (e.g. Hostinger hPanel → DNS
Zone), then `fly certs add riparia.<your-domain>`. Live games are held in
memory and persisted to SQLite on the volume, so keep one machine running
during sessions.

**Static hosts (GitHub Pages, shared web hosting)** cannot run the Python
server, so they can serve the docs but not the game on their own. To host the
frontend there and the game server elsewhere, build with
`RIPARIA_BASE=/riparia/ VITE_API_BASE=https://<game server> npm run build`,
set `RIPARIA_ORIGINS=https://<static host>` on the server, and make the host
return `index.html` for unknown paths.

## Run the legacy facilitator app (Streamlit, single session)

```bash
.venv/bin/streamlit run app/facilitator.py
```

Opens at `http://localhost:8501`. Four tabs: **Brief** (scenario overview),
**Simulate** (joint fact-finding — both parties see the same physical
simulation, with live sliders for climate stress and each party's own
crop-mix), **Negotiate** (offers, single negotiating text, settlement), and
**Debrief** (locked until settlement, then reveals both value functions, the
Pareto frontier with the agreement plotted on it, post-settlement settlement
packages the parties missed, and a dry-year stress test).

## Run the scripted example

```bash
.venv/bin/python examples/run_full_exercise.py
```

Runs a scripted four-round exercise end to end and prints the agreed
package, both parties' scores, position relative to the frontier,
efficiency loss, the top post-settlement-settlement packages missed, and the
fixed-vs-contingent stress comparison.

## Run the tests

```bash
.venv/bin/pytest
```

## Package layout

```
src/riparia/
    hydrology.py      flow generation, PCHIP+AR(1) disaggregation, ensembles
    reservoir.py       reservoir mass balance under a fill/release-season rule
    climate.py          structural climate trends + multi-year drought sequences
    economics.py        each party's own crop-mix response (income/labor)
    system.py            couples hydrology + both reservoirs + routing + demand
    issues.py             issue/package definitions, feasible-space enumeration
    payoffs.py            value functions, BATNA, ZOPA
    frontier.py            Pareto frontier, PSS, Nash/Kalai-Smorodinsky
    contingent.py            state-contingent allocation rules vs. fixed packages
    engine.py                 round state machine, single negotiating text
    logging_.py                append-only event log
    config_schema.py            pydantic schema for scenario YAML files
    config/generic_basin_v1.yaml   default (fully generic) scenario
    config/indus_basin_v1.yaml       Indus Basin scenario, with a factsheet
    scoring.py            cached scoring of the whole package space
    dynamics.py           treaty-system stocks, loops, period runner
    counterpart.py        deterministic scripted counterpart (solo play)
    game.py               multi-period TreatyGame (pair/solo), snapshots, replay persistence
    server/               FastAPI app, SQLite store, rooms, WebSocket protocol, facilitator aggregates
web/                  React + TypeScript frontend (join, period, debrief, facilitator)
app/facilitator.py    legacy Streamlit facilitator application
examples/run_full_exercise.py   scripted end-to-end example
tests/                  pytest suite
```

## Scenarios

The facilitator app's sidebar lists every validated scenario YAML in
`src/riparia/config/`, so the basin isn't fixed in code:

- `generic_basin_v1.yaml` (default): a fully generic, unnamed two-party
  basin. 6 negotiated issues (upstream storage capacity, filling window,
  allocation mechanism, data exchange, flood early warning, financing
  transfer) giving ~2,900 feasible packages, a non-empty ZOPA, and a Pareto
  frontier with dozens of distinct non-dominated points — see
  `docs/METHODOLOGY.md` for what each issue represents.
- `indus_basin_v1.yaml`: the same model framed around the real Indus
  basin, with a factsheet (treaty history, structure, and challenges) shown
  in the app's Brief tab. Its hydrology/economics numbers are still the
  same illustrative model as the generic scenario, not yet calibrated to
  real Indus data — see LIMITATIONS.md.

Adding another basin (Nile, Central Asian rivers, etc.) means authoring a
new scenario file and dropping it in `src/riparia/config/`; it appears in
the app automatically.
