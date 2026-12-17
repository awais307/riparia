"""FastAPI application: REST for rooms/join/quiz/facilitator, WebSocket for play,
and (optionally) the built web frontend as static files."""

# Import necessary libraries
from __future__ import annotations

import os
from importlib import resources
from pathlib import Path
from typing import Literal

from fastapi import FastAPI, Request
from fastapi.middleware.cors import CORSMiddleware
from fastapi.responses import FileResponse, JSONResponse
from pydantic import BaseModel, Field, field_validator

from riparia.config_schema import ScenarioConfig, load_config
from riparia.game import GameError
from riparia.server.rooms import RoomError, RoomRegistry
from riparia.server.store import Store

# Custom Functions

SCENARIO_FILES = {"generic": "generic_basin_v1.yaml", "indus": "indus_basin_v1.yaml"}


def load_scenarios() -> dict[str, ScenarioConfig]:
    base = resources.files("riparia") / "config"
    return {key: load_config(str(base / fname)) for key, fname in SCENARIO_FILES.items()}


class CreateRoom(BaseModel):
    scenario: str = "generic"
    consent_text: str | None = Field(default=None, max_length=2000)


class JoinRoom(BaseModel):
    nickname: str
    role: Literal["pair", "solo"]
    side: Literal["A", "B"] | None = None
    consent: bool

    @field_validator("nickname")
    @classmethod
    def _nick(cls, v: str) -> str:
        v = v.strip()
        if not 1 <= len(v) <= 24:
            raise ValueError("nickname must be 1-24 characters")
        return v


class Practice(BaseModel):
    scenario: str = "generic"
    side: Literal["A", "B"] = "B"


class QuizAnswers(BaseModel):
    participant_id: str
    phase: Literal["pre", "post"]
    answers: list[int]


def score_quiz(cfg: ScenarioConfig, answers: list[int]) -> float:
    items = cfg.quiz.items
    correct = sum(1 for item, a in zip(items, answers) if a == item.correct)
    return correct / len(items)


def create_app(db_path: str, static_dir: str | None = None) -> FastAPI:
    app = FastAPI(title="riparia")
    registry = RoomRegistry(Store(db_path), load_scenarios())
    app.state.registry = registry

    # Only needed when the frontend is hosted elsewhere (e.g. GitHub Pages):
    # RIPARIA_ORIGINS=https://user.github.io,https://example.org
    origins = [o.strip() for o in os.environ.get("RIPARIA_ORIGINS", "").split(",") if o.strip()]
    if origins:
        app.add_middleware(CORSMiddleware, allow_origins=origins, allow_methods=["GET", "POST"], allow_headers=["*"])

    @app.exception_handler(RoomError)
    async def _room_error(_: Request, exc: RoomError):
        return JSONResponse({"code": exc.code, "message": str(exc)}, status_code=exc.status)

    @app.exception_handler(GameError)
    async def _game_error(_: Request, exc: GameError):
        return JSONResponse({"code": exc.code, "message": str(exc)}, status_code=409)

    @app.get("/api/scenarios")
    def scenarios():
        return [{"key": k, "name": cfg.name} for k, cfg in registry.scenarios.items()]

    @app.post("/api/rooms")
    def create_room(body: CreateRoom):
        code, token = registry.create_room(body.scenario, body.consent_text)
        return {"code": code, "facilitator_token": token}

    @app.post("/api/practice")
    def practice(body: Practice):
        """A solo game with every period and the debrief already open, so one
        person can play without a facilitator."""
        code, _ = registry.create_room(body.scenario)
        registry.update_room(code, open_period=registry.config(code).dynamics.n_periods, debrief_unlocked=True)
        return {"code": code, **registry.join(code, "You", "solo", body.side, consent=False)}

    @app.get("/api/rooms/{code}")
    def room_info(code: str):
        room = registry.room(code)
        cfg = registry.config(code)
        return {
            "code": code,
            "scenario": room["scenario"],
            "scenario_name": cfg.name,
            "description": cfg.description,
            "factsheet": cfg.factsheet,
            "party_names": cfg.default_party_names or {"A": "Country A", "B": "Country B"},
            "consent_text": room["consent_text"],
            "consent_version": room["consent_version"],
            "case_studies": [
                {
                    "name": c.name,
                    "summary": c.summary,
                    "openings": {"A": c.party_a_opening, "B": c.party_b_opening},
                    "historical_outcome": c.historical_outcome,
                }
                for c in cfg.case_studies
            ],
            "open_period": room["open_period"],
            "debrief_unlocked": room["debrief_unlocked"],
            "quiz": [{"id": q.id, "concept": q.concept, "prompt": q.prompt, "options": q.options} for q in cfg.quiz.items],
        }

    @app.post("/api/rooms/{code}/join")
    def join(code: str, body: JoinRoom):
        return registry.join(code, body.nickname, body.role, body.side, body.consent)

    @app.get("/api/rooms/{code}/me/{pid}")
    def me(code: str, pid: str):
        p = registry.participant(pid, code)
        return {"participant": {k: p[k] for k in ("id", "nickname", "role", "side", "run_id", "consent")}, "snapshot": registry.snapshot_for(pid)}

    @app.post("/api/rooms/{code}/quiz")
    def quiz(code: str, body: QuizAnswers):
        registry.participant(body.participant_id, code)
        cfg = registry.config(code)
        if len(body.answers) != len(cfg.quiz.items):
            raise RoomError(f"expected {len(cfg.quiz.items)} answers")
        score = score_quiz(cfg, body.answers)
        registry.store.save_quiz(body.participant_id, body.phase, body.answers, score)
        return {"score": score}

    # Facilitator routes and WebSockets are registered by later modules.
    from riparia.server import ws  # noqa: E402  (registers routes on import call below)

    ws.register(app, registry)

    if static_dir and Path(static_dir).is_dir():
        static_root = Path(static_dir).resolve()

        @app.get("/{path:path}")
        def spa(path: str):
            target = (static_root / path).resolve()
            if path and target.is_file() and static_root in target.parents:
                return FileResponse(target)
            return FileResponse(static_root / "index.html")

    return app


def _default_app() -> FastAPI | None:
    db = os.environ.get("RIPARIA_DB")
    return create_app(db, os.environ.get("RIPARIA_STATIC")) if db else None


app = _default_app()
