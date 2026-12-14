"""In-memory room registry backed by the SQLite store.

Holds one TreatyGame per run (a pair or a solo player), applies participant
actions under a per-run lock, enforces facilitator gates, and persists every
change (run action log + event row) before returning.
"""

# Import necessary libraries
from __future__ import annotations

import secrets
import threading
import uuid
from dataclasses import dataclass

from riparia.config_schema import ScenarioConfig
from riparia.game import GameError, GameStatus, Mode, TreatyGame
from riparia.issues import Package
from riparia.server.store import Store

# Custom Functions

DEFAULT_CONSENT_TEXT = (
    "Your choices and quiz answers in this session may be used, without your name, for research on "
    "negotiation teaching and for evaluating this course. You can say no and still play."
)
DEFAULT_CONSENT_VERSION = "v1"


class RoomError(Exception):
    code = "room_error"
    status = 400


class NotFound(RoomError):
    code = "not_found"
    status = 404


class Forbidden(RoomError):
    code = "forbidden"
    status = 403


class PeriodClosed(GameError):
    code = "period_closed"


@dataclass
class Run:
    id: str
    room_code: str
    mode: Mode
    seats: dict[str, str | None]
    game: TreatyGame
    lock: threading.RLock


class RoomRegistry:
    def __init__(self, store: Store, scenarios: dict[str, ScenarioConfig]):
        self.store = store
        self.scenarios = scenarios
        self.runs: dict[str, Run] = {}
        self._lock = threading.RLock()
        self.rehydrate()

    # ---- rooms --------------------------------------------------------
    def rehydrate(self) -> None:
        for r in self.store.load_runs():
            room = self.store.get_room(r["room_code"])
            cfg = self.scenarios[room["scenario"]]
            game = TreatyGame.from_dict(cfg, r["game"], strict=False)
            run = Run(r["id"], r["room_code"], Mode(r["mode"]), r["seats"], game, threading.RLock())
            self.runs[r["id"]] = run
            if game.replay_error:
                # Keep the playable prefix and record what was dropped.
                self.store.append_event(r["room_code"], r["id"], None, "replay_truncated", game.replay_error)
                self._save(run)

    def create_room(self, scenario: str, consent_text: str | None = None) -> tuple[str, str]:
        if scenario not in self.scenarios:
            raise RoomError(f"unknown scenario {scenario!r}")
        with self._lock:
            while True:
                code = f"RIP-{secrets.randbelow(10000):04d}"
                if self.store.get_room(code) is None:
                    break
            token = secrets.token_urlsafe(24)
            self.store.create_room(code, scenario, token, consent_text or DEFAULT_CONSENT_TEXT, DEFAULT_CONSENT_VERSION)
        return code, token

    def room(self, code: str) -> dict:
        room = self.store.get_room(code)
        if room is None:
            raise NotFound(f"no room {code}")
        return room

    def config(self, code: str) -> ScenarioConfig:
        return self.scenarios[self.room(code)["scenario"]]

    def check_token(self, code: str, token: str | None) -> dict:
        room = self.room(code)
        if not token or not secrets.compare_digest(token, room["facilitator_token"]):
            raise Forbidden("facilitator token required")
        return room

    def update_room(self, code: str, **fields) -> None:
        self.room(code)
        self.store.update_room(code, **fields)

    def room_runs(self, code: str) -> list[Run]:
        return [r for r in self.runs.values() if r.room_code == code]

    # ---- runs ---------------------------------------------------------
    def _save(self, run: Run) -> None:
        self.store.save_run(run.id, run.room_code, run.mode.value, run.seats, run.game.to_dict())

    def _new_run(self, code: str, mode: Mode, seats: dict[str, str | None]) -> Run:
        cfg = self.config(code)
        sides = ("A", "B") if mode == Mode.PAIR else tuple(s for s, p in seats.items() if p)
        run = Run(uuid.uuid4().hex, code, mode, seats, TreatyGame.new(cfg, mode, sides), threading.RLock())
        self.runs[run.id] = run
        self._save(run)
        return run

    def join(self, code: str, nickname: str, role: str, side: str | None, consent: bool) -> dict:
        room = self.room(code)
        pid = uuid.uuid4().hex
        with self._lock:
            if role == "solo":
                side = side or "A"
                run = self._new_run(code, Mode.SOLO, {side: pid})
            else:
                open_runs = [r for r in self.room_runs(code) if r.mode == Mode.PAIR and None in r.seats.values()]
                if side:
                    match = next((r for r in open_runs if r.seats.get(side) is None), None)
                else:
                    match = open_runs[0] if open_runs else None
                if match is None:
                    side = side or "A"
                    run = self._new_run(code, Mode.PAIR, {"A": None, "B": None, side: pid})
                else:
                    run = match
                    side = side or next(s for s, p in run.seats.items() if p is None)
                    run.seats[side] = pid
                    self._save(run)
            self.store.add_participant(pid, code, nickname, role, side, run.id, consent, room["consent_version"])
            self.store.append_event(code, run.id, pid, "join", {"role": role, "side": side})
        return {"participant_id": pid, "run_id": run.id, "side": side, "mode": run.mode.value}

    def participant(self, pid: str, code: str | None = None) -> dict:
        p = self.store.get_participant(pid)
        if p is None or (code is not None and p["room_code"] != code):
            raise NotFound("unknown participant")
        return p

    def run_of(self, pid: str) -> Run:
        p = self.participant(pid)
        if p["run_id"] not in self.runs:
            raise NotFound("participant has no run")
        return self.runs[p["run_id"]]

    # ---- actions ------------------------------------------------------
    def act(self, pid: str, message: dict) -> Run:
        """Apply one participant action. Raises GameError subclasses (with
        `.code`) for rejected actions; state is unchanged on rejection."""
        p = self.participant(pid)
        run = self.run_of(pid)
        room = self.room(run.room_code)
        side = p["side"]
        kind = message.get("type")
        with run.lock:
            game = run.game
            if kind in ("offer", "accept"):
                if game.status == GameStatus.NEGOTIATING and room["open_period"] < game.period:
                    raise PeriodClosed(f"period {game.period} is not open yet")
                if run.mode == Mode.PAIR and None in run.seats.values():
                    raise PeriodClosed("waiting for your partner to join")
            if kind == "offer":
                game.submit_offer(side, Package(selections=dict(message.get("package") or {})))
            elif kind == "accept":
                game.accept(side, int(message.get("offer_index", -1)))
            elif kind == "ready_next":
                game.next_period()
            else:
                raise GameError(f"unknown action {kind!r}")
            self._save(run)
            self.store.append_event(run.room_code, run.id, pid, kind, {k: v for k, v in message.items() if k != "type"})
        return run

    def force_impasse(self, run: Run) -> None:
        with run.lock:
            if run.game.status == GameStatus.NEGOTIATING:
                run.game.declare_impasse()
                self._save(run)
                self.store.append_event(run.room_code, run.id, None, "force_impasse", {"period": run.game.period})

    def reassign(self, code: str, pid: str, run_id: str, side: str) -> None:
        """Facilitator override: move a participant into a free seat of a pair run."""
        p = self.participant(pid, code)
        target = self.runs.get(run_id)
        if target is None or target.room_code != code or target.mode != Mode.PAIR:
            raise NotFound("no such pair run in this room")
        if side not in ("A", "B") or target.seats.get(side) is not None:
            raise RoomError(f"seat {side} is not free")
        with self._lock:
            old = self.runs.get(p["run_id"])
            if old is not None:
                for s, occupant in list(old.seats.items()):
                    if occupant == pid:
                        old.seats[s] = None
                if old.id != target.id:
                    self._save(old)
            target.seats[side] = pid
            self._save(target)
            self.store.update_participant(pid, side, target.id, role="pair")
            self.store.append_event(code, target.id, pid, "reassign", {"side": side})

    def convert_to_solo(self, code: str, run_id: str, keep_side: str) -> None:
        """Facilitator: a pair partner left; the remaining player continues
        against the scripted counterpart."""
        run = self.runs.get(run_id)
        if run is None or run.room_code != code:
            raise NotFound("no such run in this room")
        if run.mode != Mode.PAIR or run.seats.get(keep_side) is None:
            raise RoomError("run is not a pair with that side occupied")
        with run.lock:
            run.game.convert_to_solo(keep_side)
            leaver = run.seats.get("B" if keep_side == "A" else "A")
            run.mode = Mode.SOLO
            run.seats = {keep_side: run.seats[keep_side]}
            self._save(run)
            if leaver:
                self.store.update_participant(leaver, None, None)
            self.store.append_event(code, run.id, None, "to_solo", {"keep_side": keep_side})

    def snapshot_for(self, pid: str) -> dict:
        p = self.participant(pid)
        run = self.run_of(pid)
        room = self.room(run.room_code)
        with run.lock:
            snap = run.game.snapshot(p["side"])
        snap["room"] = {"open_period": room["open_period"], "debrief_unlocked": room["debrief_unlocked"]}
        snap["run_id"] = run.id
        snap["side"] = p["side"]
        snap["partner_joined"] = run.mode == Mode.SOLO or None not in run.seats.values()
        return snap
