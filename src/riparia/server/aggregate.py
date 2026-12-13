"""Room-wide views for the facilitator dashboard and consent-aware data export."""

# Import necessary libraries
from __future__ import annotations

import csv
import io

from riparia.dynamics import LOOPS
from riparia.game import Mode, period_space
from riparia.server.rooms import RoomRegistry

# Custom Functions

BASE_EXPORT_COLUMNS = (
    "room", "nickname", "consent", "side", "mode", "period", "settled",
    "score_A", "score_B", "batna_A", "batna_B", "joint_score_shortfall", "dominant_loop",
    "trust_end", "storage_end", "grievance_end", "quiz_pre", "quiz_post",
)  # fmt: skip


def _efficiency(game) -> float | None:
    losses = [a["efficiency_loss"]["joint_score_shortfall"] for a in game.analytics.values() if a["efficiency_loss"]]
    return sum(losses) / len(losses) if losses else None


def room_aggregate(registry: RoomRegistry, code: str) -> dict:
    room = registry.room(code)
    cfg = registry.config(code)
    participants = registry.store.list_participants(code)
    runs = registry.room_runs(code)
    nick = {p["id"]: p["nickname"] for p in participants}
    n_periods = cfg.dynamics.n_periods

    roster, trust_series = [], []
    points = {str(p): [] for p in range(1, n_periods + 1)}
    dominant = {str(p): {k: 0 for k in LOOPS} for p in range(1, n_periods + 1)}
    for run in runs:
        with run.lock:
            g = run.game
            roster.append(
                {
                    "run_id": run.id,
                    "nicknames": [nick.get(pid, "?") for pid in run.seats.values() if pid],
                    "seats": dict(run.seats),
                    "mode": run.mode.value,
                    "period": g.period,
                    "status": g.status.value,
                    "trust": g.state.trust,
                    "efficiency_loss": _efficiency(g),
                }
            )
            values = [cfg.dynamics.initial.trust] + [y.state.trust for res in g.history for y in res.years]
            trust_series.append({"run_id": run.id, "values": values})
            for res in g.history:
                a = g.analytics[res.period]
                if a["agreement"]:
                    sa, sb, imp = a["agreement"]["scores"]["A"], a["agreement"]["scores"]["B"], False
                else:
                    sa, sb, imp = a["batnas"]["A"], a["batnas"]["B"], True
                points[str(res.period)].append({"run_id": run.id, "a": sa, "b": sb, "mode": run.mode.value, "impasse": imp})
                dominant[str(res.period)][res.dominant_loop] += 1

    frontier = {
        str(p): [[sp.scores["A"], sp.scores["B"]] for sp in period_space(cfg, p).frontier] for p in range(1, n_periods + 1)
    }

    quiz_rows = registry.store.list_quiz(code)
    quiz = {}
    for i, item in enumerate(cfg.quiz.items):
        entry = {}
        for phase in ("pre", "post"):
            rows = [q for q in quiz_rows if q["phase"] == phase and len(q["answers"]) > i]
            right = sum(1 for q in rows if q["answers"][i] == item.correct)
            entry[f"{phase}_pct"] = 100.0 * right / len(rows) if rows else None
            entry[f"n_{phase}"] = len(rows)
        quiz[item.concept] = entry

    return {
        "code": code,
        "scenario": room["scenario"],
        "kpis": {
            "participants": len(participants),
            "pairs": sum(1 for r in runs if r.mode == Mode.PAIR),
            "solo": sum(1 for r in runs if r.mode == Mode.SOLO),
            "open_period": room["open_period"],
            "debrief_unlocked": room["debrief_unlocked"],
            "n_periods": n_periods,
            "finished": sum(1 for r in roster if r["status"] == "finished"),
        },
        "roster": roster,
        "frontier_by_period": frontier,
        "points_by_period": points,
        "trust_series": trust_series,
        "dominant_counts": dominant,
        "quiz": quiz,
    }


def export_rows(registry: RoomRegistry, code: str, include_opted_out: bool = False) -> tuple[list[dict], int]:
    """One row per participant x finished period. Returns (rows, opted_out_count)."""
    cfg = registry.config(code)
    issue_names = [d.name for d in cfg.issues.definitions]
    quiz = {(q["participant_id"], q["phase"]): q["score"] for q in registry.store.list_quiz(code)}
    participants = registry.store.list_participants(code)
    opted_out = sum(1 for p in participants if not p["consent"])
    rows = []
    for p in participants:
        if not p["consent"] and not include_opted_out:
            continue
        run = registry.runs.get(p["run_id"]) if p["run_id"] else None
        if run is None:
            continue
        with run.lock:
            g = run.game
            for res in g.history:
                a = g.analytics[res.period]
                scores = a["agreement"]["scores"] if a["agreement"] else {"A": None, "B": None}
                row = {
                    "room": code,
                    "nickname": p["nickname"],
                    "consent": p["consent"],
                    "side": p["side"],
                    "mode": run.mode.value,
                    "period": res.period,
                    "settled": res.settled,
                    "score_A": scores["A"],
                    "score_B": scores["B"],
                    "batna_A": a["batnas"]["A"],
                    "batna_B": a["batnas"]["B"],
                    "joint_score_shortfall": a["efficiency_loss"]["joint_score_shortfall"] if a["efficiency_loss"] else None,
                    "dominant_loop": res.dominant_loop,
                    "trust_end": res.end_state.trust,
                    "storage_end": res.end_state.storage_built,
                    "grievance_end": res.end_state.grievance,
                    "quiz_pre": quiz.get((p["id"], "pre")),
                    "quiz_post": quiz.get((p["id"], "post")),
                }
                for name in issue_names:
                    row[f"pkg_{name}"] = res.package.selections[name]
                rows.append(row)
    return rows, opted_out


def rows_to_csv(rows: list[dict]) -> str:
    buf = io.StringIO()
    if rows:
        writer = csv.DictWriter(buf, fieldnames=list(rows[0]))
        writer.writeheader()
        writer.writerows(rows)
    return buf.getvalue()
