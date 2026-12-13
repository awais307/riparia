"""Room-wide views for the facilitator dashboard and data export."""

# Import necessary libraries
from __future__ import annotations

from riparia.game import Mode
from riparia.server.rooms import RoomRegistry

# Custom Functions


def room_aggregate(registry: RoomRegistry, code: str) -> dict:
    room = registry.room(code)
    participants = registry.store.list_participants(code)
    runs = registry.room_runs(code)
    nick = {p["id"]: p["nickname"] for p in participants}
    roster = []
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
                }
            )
    return {
        "code": code,
        "kpis": {
            "participants": len(participants),
            "pairs": sum(1 for r in runs if r.mode == Mode.PAIR),
            "solo": sum(1 for r in runs if r.mode == Mode.SOLO),
            "open_period": room["open_period"],
            "debrief_unlocked": room["debrief_unlocked"],
        },
        "roster": roster,
    }
