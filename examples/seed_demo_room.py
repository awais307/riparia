"""Fill a room with simulated runs, so the facilitator dashboard can be shown
without a class. Needs a running server:

    .venv/bin/python examples/seed_demo_room.py [http://localhost:8000] [generic|indus]

Every nickname starts with "demo" and nobody is marked as having consented,
so these runs are left out of the research export.
"""

# Import necessary libraries
from __future__ import annotations

import json
import sys
import urllib.request

from websockets.sync.client import connect

# Custom Functions

ADAPTIVE = {
    "upstream_storage_capacity": "small", "filling_window": "wet_season", "allocation_mechanism": "adaptive_rule_curve",
    "data_exchange": "daily_verified", "flood_early_warning": "real_time", "financing_transfer": "joint_fund",
    "dispute_mechanism": "neutral_expert",
}
RIGID = {**ADAPTIVE, "upstream_storage_capacity": "medium", "allocation_mechanism": "fixed_high",
         "data_exchange": "weekly", "dispute_mechanism": "arbitration"}
UPSTREAM = {
    "upstream_storage_capacity": "large", "filling_window": "unrestricted", "allocation_mechanism": "fixed_low",
    "data_exchange": "none", "flood_early_warning": "none", "financing_transfer": "b_pays_a", "dispute_mechanism": "none",
}
MIDDLE = {**ADAPTIVE, "upstream_storage_capacity": "medium", "filling_window": "shoulder",
          "allocation_mechanism": "zonal_formula", "data_exchange": "weekly", "financing_transfer": "none"}

# One entry per pair: the treaty signed in each period.
PAIRS = {
    "adaptive": [ADAPTIVE] * 3,
    "rigid": [RIGID] * 3,
    "upstream": [UPSTREAM] * 3,
    "middle": [MIDDLE] * 3,
    "learners": [UPSTREAM, MIDDLE, ADAPTIVE],
    "backslide": [ADAPTIVE, MIDDLE, UPSTREAM],
}


def post(url: str, body: dict, token: str | None = None) -> dict:
    headers = {"Content-Type": "application/json", **({"X-Facilitator-Token": token} if token else {})}
    with urllib.request.urlopen(urllib.request.Request(url, json.dumps(body).encode(), headers)) as r:
        return json.load(r)


def snapshot(ws) -> dict:
    while True:
        msg = json.loads(ws.recv(timeout=60))
        if msg["type"] == "error":
            raise RuntimeError(msg["message"])
        if msg["type"] == "snapshot":
            return msg["data"]


def wait(ws, ready) -> dict:
    snap = snapshot(ws)
    while not ready(snap):
        snap = snapshot(ws)
    return snap


def play(ws_base: str, a: str, b: str, deals: list[dict]) -> None:
    with connect(f"{ws_base}/{a}") as wa, connect(f"{ws_base}/{b}") as wb:
        for period, deal in enumerate(deals, start=1):
            wait(wa, lambda s: s["period"] == period and s["status"] == "negotiating")
            wa.send(json.dumps({"type": "offer", "package": deal}))
            snap = wait(wb, lambda s: s["period"] == period and s["offers"])
            wb.send(json.dumps({"type": "accept", "offer_index": snap["offers"][-1]["index"]}))
            wait(wa, lambda s: s["status"] != "negotiating")
            if period < len(deals):
                wa.send(json.dumps({"type": "ready_next"}))


def main() -> None:
    base = (sys.argv[1] if len(sys.argv) > 1 else "http://localhost:8000").rstrip("/")
    scenario = sys.argv[2] if len(sys.argv) > 2 else "indus"
    room = post(f"{base}/api/rooms", {"scenario": scenario})
    code, token = room["code"], room["facilitator_token"]
    api, ws_base = f"{base}/api/rooms/{code}", f"{base.replace('http', 'ws', 1)}/ws/{code}"
    post(f"{api}/open_period", {"period": 3}, token)
    for name, deals in PAIRS.items():
        ids = [
            post(f"{api}/join", {"nickname": f"demo {name} {s}", "role": "pair", "side": s, "consent": False})["participant_id"]
            for s in ("A", "B")
        ]
        play(ws_base, *ids, deals)
        print(f"played: {name}")
    post(f"{api}/unlock_debrief", {}, token)
    print(f"\nFacilitator dashboard:\n{base}/r/{code}/facilitator?token={token}")


if __name__ == "__main__":
    main()
