"""SQLite persistence: rooms, participants, runs (game action logs), events, quiz answers."""

# Import necessary libraries
from __future__ import annotations

import json
import sqlite3
import threading
from datetime import datetime, timezone

# Custom Functions

SCHEMA = """
CREATE TABLE IF NOT EXISTS rooms (
    code TEXT PRIMARY KEY, scenario TEXT NOT NULL, facilitator_token TEXT NOT NULL,
    consent_text TEXT NOT NULL, consent_version TEXT NOT NULL,
    open_period INTEGER NOT NULL DEFAULT 0, debrief_unlocked INTEGER NOT NULL DEFAULT 0, created_at TEXT NOT NULL);
CREATE TABLE IF NOT EXISTS participants (
    id TEXT PRIMARY KEY, room_code TEXT NOT NULL, nickname TEXT NOT NULL, role TEXT NOT NULL, side TEXT,
    run_id TEXT, consent INTEGER NOT NULL, consent_version TEXT NOT NULL, consent_at TEXT NOT NULL, joined_at TEXT NOT NULL);
CREATE TABLE IF NOT EXISTS runs (
    id TEXT PRIMARY KEY, room_code TEXT NOT NULL, mode TEXT NOT NULL, seats_json TEXT NOT NULL,
    game_json TEXT NOT NULL, created_at TEXT NOT NULL, updated_at TEXT NOT NULL);
CREATE TABLE IF NOT EXISTS events (
    id INTEGER PRIMARY KEY AUTOINCREMENT, room_code TEXT NOT NULL, run_id TEXT, participant_id TEXT,
    type TEXT NOT NULL, payload_json TEXT NOT NULL, at TEXT NOT NULL);
CREATE TABLE IF NOT EXISTS quiz (
    participant_id TEXT NOT NULL, phase TEXT NOT NULL, answers_json TEXT NOT NULL, score REAL NOT NULL, at TEXT NOT NULL,
    PRIMARY KEY (participant_id, phase));
"""


def _now() -> str:
    return datetime.now(timezone.utc).isoformat()


class Store:
    def __init__(self, path: str):
        self._conn = sqlite3.connect(path, check_same_thread=False)
        self._conn.row_factory = sqlite3.Row
        self._lock = threading.Lock()
        with self._lock:
            self._conn.executescript(SCHEMA)
            self._conn.commit()

    def _exec(self, sql: str, args: tuple = ()) -> None:
        with self._lock:
            self._conn.execute(sql, args)
            self._conn.commit()

    def _all(self, sql: str, args: tuple = ()) -> list[sqlite3.Row]:
        with self._lock:
            return self._conn.execute(sql, args).fetchall()

    # rooms
    def create_room(self, code: str, scenario: str, token: str, consent_text: str, consent_version: str) -> None:
        self._exec(
            "INSERT INTO rooms (code, scenario, facilitator_token, consent_text, consent_version, created_at) VALUES (?,?,?,?,?,?)",
            (code, scenario, token, consent_text, consent_version, _now()),
        )

    @staticmethod
    def _room(row: sqlite3.Row) -> dict:
        d = dict(row)
        d["debrief_unlocked"] = bool(d["debrief_unlocked"])
        return d

    def get_room(self, code: str) -> dict | None:
        rows = self._all("SELECT * FROM rooms WHERE code = ?", (code,))
        return self._room(rows[0]) if rows else None

    def list_rooms(self) -> list[dict]:
        return [self._room(r) for r in self._all("SELECT * FROM rooms")]

    def update_room(self, code: str, **fields) -> None:
        allowed = {"open_period", "debrief_unlocked"}
        if not set(fields) <= allowed:
            raise ValueError(f"cannot update {set(fields) - allowed}")
        for k, v in fields.items():
            self._exec(f"UPDATE rooms SET {k} = ? WHERE code = ?", (int(v), code))

    # participants
    def add_participant(self, pid, room_code, nickname, role, side, run_id, consent: bool, consent_version) -> None:
        now = _now()
        self._exec(
            "INSERT INTO participants VALUES (?,?,?,?,?,?,?,?,?,?)",
            (pid, room_code, nickname, role, side, run_id, int(consent), consent_version, now, now),
        )

    @staticmethod
    def _participant(row: sqlite3.Row) -> dict:
        d = dict(row)
        d["consent"] = bool(d["consent"])
        return d

    def get_participant(self, pid: str) -> dict | None:
        rows = self._all("SELECT * FROM participants WHERE id = ?", (pid,))
        return self._participant(rows[0]) if rows else None

    def list_participants(self, room_code: str) -> list[dict]:
        return [self._participant(r) for r in self._all("SELECT * FROM participants WHERE room_code = ? ORDER BY joined_at", (room_code,))]

    def update_participant(self, pid: str, side: str | None, run_id: str | None, role: str | None = None) -> None:
        if role is None:
            self._exec("UPDATE participants SET side = ?, run_id = ? WHERE id = ?", (side, run_id, pid))
        else:
            self._exec("UPDATE participants SET side = ?, run_id = ?, role = ? WHERE id = ?", (side, run_id, role, pid))

    # runs
    def save_run(self, run_id: str, room_code: str, mode: str, seats: dict, game: dict) -> None:
        now = _now()
        self._exec(
            "INSERT INTO runs (id, room_code, mode, seats_json, game_json, created_at, updated_at) VALUES (?,?,?,?,?,?,?) "
            "ON CONFLICT(id) DO UPDATE SET mode=excluded.mode, seats_json=excluded.seats_json, "
            "game_json=excluded.game_json, updated_at=excluded.updated_at",
            (run_id, room_code, mode, json.dumps(seats), json.dumps(game), now, now),
        )

    def load_runs(self, room_code: str | None = None) -> list[dict]:
        if room_code is None:
            rows = self._all("SELECT * FROM runs ORDER BY created_at, rowid")
        else:
            rows = self._all("SELECT * FROM runs WHERE room_code = ? ORDER BY created_at, rowid", (room_code,))
        return [
            {"id": r["id"], "room_code": r["room_code"], "mode": r["mode"], "seats": json.loads(r["seats_json"]), "game": json.loads(r["game_json"])}
            for r in rows
        ]

    # events
    def append_event(self, room_code: str, run_id: str | None, participant_id: str | None, type_: str, payload: dict) -> None:
        self._exec(
            "INSERT INTO events (room_code, run_id, participant_id, type, payload_json, at) VALUES (?,?,?,?,?,?)",
            (room_code, run_id, participant_id, type_, json.dumps(payload), _now()),
        )

    def list_events(self, room_code: str) -> list[dict]:
        rows = self._all("SELECT * FROM events WHERE room_code = ? ORDER BY id", (room_code,))
        return [{**dict(r), "payload": json.loads(r["payload_json"])} for r in rows]

    # quiz
    def save_quiz(self, participant_id: str, phase: str, answers: list[int], score: float) -> None:
        self._exec(
            "INSERT INTO quiz VALUES (?,?,?,?,?) ON CONFLICT(participant_id, phase) DO UPDATE SET "
            "answers_json=excluded.answers_json, score=excluded.score, at=excluded.at",
            (participant_id, phase, json.dumps(answers), score, _now()),
        )

    def list_quiz(self, room_code: str) -> list[dict]:
        rows = self._all(
            "SELECT q.* FROM quiz q JOIN participants p ON p.id = q.participant_id WHERE p.room_code = ?", (room_code,)
        )
        return [{**dict(r), "answers": json.loads(r["answers_json"])} for r in rows]
