"""WebSocket play protocol and facilitator routes.

Client -> server: {"type": "offer", "package": {...}} | {"type": "accept", "offer_index": n}
                  | {"type": "ready_next"} | {"type": "ping"}
Server -> client: {"type": "snapshot", "data": {...}} after every change to the run,
                  {"type": "error", "code": ..., "message": ...} to the sender only,
                  {"type": "pong"}.
Facilitator socket /ws/{code}/facilitator?token=... receives {"type": "room", "data": aggregate}.
"""

# Import necessary libraries
from __future__ import annotations

from typing import Literal

from fastapi import FastAPI, Header, WebSocket, WebSocketDisconnect
from fastapi.responses import JSONResponse, Response
from pydantic import BaseModel

from riparia.game import GameError
from riparia.issues import Package
from riparia.server.aggregate import export_rows, room_aggregate, rows_to_csv
from riparia.server.rooms import Forbidden, NotFound, RoomRegistry

# Custom Functions


class Connections:
    def __init__(self, registry: RoomRegistry):
        self.registry = registry
        self.players: dict[str, list[tuple[WebSocket, str]]] = {}  # run_id -> [(ws, pid)]
        self.facilitators: dict[str, list[WebSocket]] = {}  # room code -> [ws]

    def connected_pids(self, run_id: str) -> set[str]:
        return {pid for _, pid in self.players.get(run_id, [])}

    def snapshot(self, pid: str) -> dict:
        snap = self.registry.snapshot_for(pid)
        run = self.registry.run_of(pid)
        others = [p for p in run.seats.values() if p and p != pid]
        snap["partner_connected"] = all(p in self.connected_pids(run.id) for p in others)
        return snap

    async def _send(self, ws: WebSocket, msg: dict) -> None:
        try:
            await ws.send_json(msg)
        except Exception:
            pass

    async def push_run(self, run_id: str) -> None:
        for ws, pid in list(self.players.get(run_id, [])):
            try:
                await self._send(ws, {"type": "snapshot", "data": self.snapshot(pid)})
            except NotFound:
                pass  # participant moved out of this run

    async def push_facilitators(self, code: str) -> None:
        conns = self.facilitators.get(code, [])
        if conns:
            data = room_aggregate(self.registry, code)
            for ws in list(conns):
                await self._send(ws, {"type": "room", "data": data})

    async def push_room(self, code: str) -> None:
        for run in self.registry.room_runs(code):
            await self.push_run(run.id)
        # participants whose run changed (reassign / to_solo) may sit in another list
        for run_id in list(self.players):
            if run_id not in self.registry.runs or self.registry.runs[run_id].room_code == code:
                await self.push_run(run_id)
        await self.push_facilitators(code)


class OpenPeriod(BaseModel):
    period: int


class Reassign(BaseModel):
    participant_id: str
    run_id: str
    side: Literal["A", "B"]


class ToSolo(BaseModel):
    keep_side: Literal["A", "B"] | None = None


def register(app: FastAPI, registry: RoomRegistry) -> None:
    conns = Connections(registry)
    app.state.connections = conns

    @app.post("/api/rooms/{code}/open_period")
    async def open_period(code: str, body: OpenPeriod, x_facilitator_token: str | None = Header(default=None)):
        registry.check_token(code, x_facilitator_token)
        n = registry.config(code).dynamics.n_periods
        registry.update_room(code, open_period=max(0, min(body.period, n)))
        registry.store.append_event(code, None, None, "open_period", {"period": body.period})
        await conns.push_room(code)
        return {"ok": True}

    @app.post("/api/rooms/{code}/force_advance")
    async def force_advance(code: str, x_facilitator_token: str | None = Header(default=None)):
        room = registry.check_token(code, x_facilitator_token)
        count = 0
        for run in registry.room_runs(code):
            if run.game.status.value == "negotiating" and run.game.period <= room["open_period"]:
                registry.force_impasse(run)
                count += 1
        await conns.push_room(code)
        return {"impasses": count}

    @app.post("/api/rooms/{code}/unlock_debrief")
    async def unlock_debrief(code: str, x_facilitator_token: str | None = Header(default=None)):
        registry.check_token(code, x_facilitator_token)
        registry.update_room(code, debrief_unlocked=True)
        registry.store.append_event(code, None, None, "unlock_debrief", {})
        await conns.push_room(code)
        return {"ok": True}

    @app.post("/api/rooms/{code}/pairs")
    async def pairs(code: str, body: Reassign, x_facilitator_token: str | None = Header(default=None)):
        registry.check_token(code, x_facilitator_token)
        registry.reassign(code, body.participant_id, body.run_id, body.side)
        await conns.push_room(code)
        return {"ok": True}

    @app.post("/api/rooms/{code}/runs/{run_id}/to_solo")
    async def to_solo(code: str, run_id: str, body: ToSolo, x_facilitator_token: str | None = Header(default=None)):
        registry.check_token(code, x_facilitator_token)
        run = registry.runs.get(run_id)
        if run is None or run.room_code != code:
            raise NotFound("no such run")
        keep = body.keep_side
        if keep is None:  # keep whoever is connected
            live = conns.connected_pids(run_id)
            keep = next((s for s, p in run.seats.items() if p in live), None) or "A"
        registry.convert_to_solo(code, run_id, keep)
        await conns.push_room(code)
        return {"ok": True, "keep_side": keep}

    @app.get("/api/rooms/{code}/aggregate")
    def aggregate(code: str, x_facilitator_token: str | None = Header(default=None)):
        registry.check_token(code, x_facilitator_token)
        return room_aggregate(registry, code)

    @app.get("/api/rooms/{code}/export")
    def export(
        code: str,
        format: Literal["csv", "json"] = "csv",
        include_opted_out: bool = False,
        x_facilitator_token: str | None = Header(default=None),
        token: str | None = None,
    ):
        registry.check_token(code, x_facilitator_token or token)
        rows, opted_out = export_rows(registry, code, include_opted_out)
        headers = {"X-Opted-Out-Count": str(opted_out)}
        if format == "json":
            return JSONResponse(rows, headers=headers)
        headers["Content-Disposition"] = f'attachment; filename="riparia-{code}.csv"'
        return Response(rows_to_csv(rows), media_type="text/csv", headers=headers)

    @app.websocket("/ws/{code}/facilitator")
    async def facilitator_ws(websocket: WebSocket, code: str, token: str | None = None):
        try:
            registry.check_token(code, token)
        except (Forbidden, NotFound):
            await websocket.close(code=4403)
            return
        await websocket.accept()
        conns.facilitators.setdefault(code, []).append(websocket)
        try:
            await websocket.send_json({"type": "room", "data": room_aggregate(registry, code)})
            while True:
                await websocket.receive_text()  # keepalive pings; facilitator acts via REST
        except WebSocketDisconnect:
            pass
        finally:
            conns.facilitators[code].remove(websocket)

    @app.websocket("/ws/{code}/{pid}")
    async def player_ws(websocket: WebSocket, code: str, pid: str):
        try:
            registry.participant(pid, code)
            run_id = registry.run_of(pid).id
        except NotFound:
            await websocket.close(code=4404)
            return
        await websocket.accept()
        conns.players.setdefault(run_id, []).append((websocket, pid))
        try:
            await conns.push_run(run_id)
            await conns.push_facilitators(code)
            while True:
                msg = await websocket.receive_json()
                if not isinstance(msg, dict):
                    continue
                if msg.get("type") == "ping":
                    await websocket.send_json({"type": "pong"})
                    continue
                if msg.get("type") == "preview":
                    try:
                        side = registry.participant(pid)["side"]
                        run = registry.run_of(pid)
                        with run.lock:
                            score = run.game.preview(side, Package(selections=dict(msg.get("package") or {})))
                        await websocket.send_json({"type": "preview", "score": score, "scores": {side: score}})
                    except GameError as e:
                        await websocket.send_json({"type": "error", "code": e.code, "message": str(e)})
                    continue
                try:
                    registry.act(pid, msg)
                except GameError as e:
                    await websocket.send_json({"type": "error", "code": e.code, "message": str(e)})
                    continue
                except (ValueError, TypeError) as e:
                    await websocket.send_json({"type": "error", "code": "bad_request", "message": str(e)})
                    continue
                await conns.push_run(registry.run_of(pid).id)
                await conns.push_facilitators(code)
        except WebSocketDisconnect:
            pass
        finally:
            for rid, lst in conns.players.items():
                if (websocket, pid) in lst:
                    lst.remove((websocket, pid))
            try:
                await conns.push_run(registry.run_of(pid).id)
            except NotFound:
                pass
            await conns.push_facilitators(code)
