import threading

import pytest

from riparia.game import GameError
from tests.server.conftest import join

DEAL = {
    "upstream_storage_capacity": "medium", "filling_window": "shoulder", "allocation_mechanism": "zonal_formula",
    "data_exchange": "weekly", "flood_early_warning": "seasonal", "financing_transfer": "none", "dispute_mechanism": "neutral_expert",
}
ALT = {**DEAL, "dispute_mechanism": "arbitration"}


def fac(client, room, path, body=None, token=None):
    return client.post(
        f"/api/rooms/{room['code']}/{path}", json=body or {}, headers={"X-Facilitator-Token": token or room["facilitator_token"]}
    )


def ws(client, room, pid):
    return client.websocket_connect(f"/ws/{room['code']}/{pid}")


def recv_snapshot(conn):
    while True:
        msg = conn.receive_json()
        if msg["type"] == "snapshot":
            return msg["data"]
        if msg["type"] == "error":
            return msg


def test_connect_sends_snapshot(client, room):
    p = join(client, room["code"], "s", "solo", "A")
    with ws(client, room, p["participant_id"]) as c:
        snap = recv_snapshot(c)
        assert snap["period"] == 1 and snap["room"]["open_period"] == 0


def test_offer_beyond_open_period_rejected_period_closed(client, room):
    p = join(client, room["code"], "s", "solo", "A")
    with ws(client, room, p["participant_id"]) as c:
        recv_snapshot(c)
        c.send_json({"type": "offer", "package": DEAL})
        err = recv_snapshot(c)
        assert err["type"] == "error" and err["code"] == "period_closed"


def test_pair_offer_reaches_partner_snapshot(client, room):
    a = join(client, room["code"], "a", "pair", "A")
    b = join(client, room["code"], "b", "pair", "B")
    assert fac(client, room, "open_period", {"period": 1}).status_code == 200
    with ws(client, room, a["participant_id"]) as ca, ws(client, room, b["participant_id"]) as cb:
        recv_snapshot(ca), recv_snapshot(cb)
        ca.send_json({"type": "offer", "package": DEAL})
        while True:
            snap_a = recv_snapshot(ca)
            if snap_a["offers"]:
                break
        while True:
            snap_b = recv_snapshot(cb)
            if snap_b["offers"]:
                break
        assert snap_b["offers"][0]["party"] == "A" and set(snap_b["offers"][0]["scores"]) == {"B"}
        assert snap_a["turn"] == "B"


def test_solo_offer_gets_counterpart_reply_in_same_snapshot(client, room):
    p = join(client, room["code"], "s", "solo", "A")
    fac(client, room, "open_period", {"period": 1})
    with ws(client, room, p["participant_id"]) as c:
        recv_snapshot(c)
        c.send_json({"type": "offer", "package": DEAL})
        snap = recv_snapshot(c)
        assert snap["status"] == "period_done" or snap["offers"][-1]["party"] == "B"


def test_bad_package_error(client, room):
    p = join(client, room["code"], "s", "solo", "A")
    fac(client, room, "open_period", {"period": 1})
    with ws(client, room, p["participant_id"]) as c:
        recv_snapshot(c)
        c.send_json({"type": "offer", "package": {"upstream_storage_capacity": "none"}})
        assert recv_snapshot(c)["code"] == "bad_package"


def test_simultaneous_accept_and_offer_one_wins_other_rejected(client, room, app):
    reg = app.state.registry
    a = join(client, room["code"], "a", "pair", "A")
    b = join(client, room["code"], "b", "pair", "B")
    reg.update_room(room["code"], open_period=1)
    reg.act(a["participant_id"], {"type": "offer", "package": DEAL})
    errors, barrier = [], threading.Barrier(2)

    def go(pid, msg):
        barrier.wait()
        try:
            reg.act(pid, msg)
        except GameError as e:
            errors.append(e.code)

    t1 = threading.Thread(target=go, args=(b["participant_id"], {"type": "accept", "offer_index": 0}))
    t2 = threading.Thread(target=go, args=(a["participant_id"], {"type": "offer", "package": ALT}))
    t1.start(), t2.start(), t1.join(), t2.join()
    game = reg.run_of(a["participant_id"]).game
    assert len(errors) == 1 and errors[0] in {"stale_offer", "not_your_turn"}
    assert game.status.value == "period_done" and game.history[0].settled


def test_actions_after_finished_rejected_game_over(client, room, app):
    reg = app.state.registry
    p = join(client, room["code"], "s", "solo", "A")
    reg.update_room(room["code"], open_period=3)
    run = reg.run_of(p["participant_id"])
    for _ in range(3):
        reg.force_impasse(run)
        if run.game.status.value == "period_done":
            reg.act(p["participant_id"], {"type": "ready_next"})
    with pytest.raises(GameError) as e:
        reg.act(p["participant_id"], {"type": "offer", "package": DEAL})
    assert e.value.code == "game_over"


def test_partner_disconnect_and_reconnect_resumes_same_state(client, room):
    a = join(client, room["code"], "a", "pair", "A")
    b = join(client, room["code"], "b", "pair", "B")
    fac(client, room, "open_period", {"period": 1})
    with ws(client, room, b["participant_id"]) as cb:
        recv_snapshot(cb)
        with ws(client, room, a["participant_id"]) as ca:
            recv_snapshot(ca)
            ca.send_json({"type": "offer", "package": DEAL})
            while True:
                before = recv_snapshot(ca)
                if before["offers"]:
                    break
        # A gone: B is told
        while True:
            snap_b = recv_snapshot(cb)
            if snap_b["partner_connected"] is False:
                break
        with ws(client, room, a["participant_id"]) as ca2:
            after = recv_snapshot(ca2)
    assert after["offers"] == before["offers"] and after["period"] == before["period"]
    assert after["partner_connected"] is True


def test_facilitator_to_solo_converts_orphaned_seat(client, room, app):
    a = join(client, room["code"], "a", "pair", "A")
    join(client, room["code"], "b", "pair", "B")
    fac(client, room, "open_period", {"period": 1})
    app.state.registry.act(a["participant_id"], {"type": "offer", "package": DEAL})
    r = fac(client, room, f"runs/{a['run_id']}/to_solo", {"keep_side": "A"})
    assert r.status_code == 200
    snap = client.get(f"/api/rooms/{room['code']}/me/{a['participant_id']}").json()["snapshot"]
    assert snap["mode"] == "solo" and snap["counterpart_side"] == "B"


def test_reassign_pairs_moves_participant_into_free_seat(client, room, app):
    a = join(client, room["code"], "a", "pair", "A")
    c = join(client, room["code"], "c", "pair", "A")  # second run, A seat
    r = fac(client, room, "pairs", {"participant_id": c["participant_id"], "run_id": a["run_id"], "side": "B"})
    assert r.status_code == 200
    run = app.state.registry.runs[a["run_id"]]
    assert run.seats == {"A": a["participant_id"], "B": c["participant_id"]}


def test_force_advance_impasses_open_period_runs(client, room, app):
    p = join(client, room["code"], "s", "solo", "A")
    fac(client, room, "open_period", {"period": 1})
    assert fac(client, room, "force_advance").status_code == 200
    run = app.state.registry.run_of(p["participant_id"])
    assert run.game.history[0].settled is False


def test_unlock_debrief_sets_flag(client, room):
    fac(client, room, "unlock_debrief")
    assert client.get(f"/api/rooms/{room['code']}").json()["debrief_unlocked"] is True


def test_facilitator_endpoints_require_token(client, room):
    for path in ["open_period", "force_advance", "unlock_debrief"]:
        assert fac(client, room, path, {"period": 1}, token="nope").status_code == 403


def test_facilitator_ws_receives_room_aggregate(client, room):
    join(client, room["code"], "s", "solo", "A")
    with client.websocket_connect(f"/ws/{room['code']}/facilitator?token={room['facilitator_token']}") as f:
        msg = f.receive_json()
        assert msg["type"] == "room" and msg["data"]["kpis"]["participants"] == 1


def test_facilitator_ws_rejects_bad_token(client, room):
    from starlette.websockets import WebSocketDisconnect

    with pytest.raises(WebSocketDisconnect):
        with client.websocket_connect(f"/ws/{room['code']}/facilitator?token=bad") as f:
            f.receive_json()


def test_preview_returns_own_score(client, room):
    p = join(client, room["code"], "s", "solo", "B")
    with ws(client, room, p["participant_id"]) as c:
        recv_snapshot(c)
        c.send_json({"type": "preview", "package": DEAL})
        while True:
            msg = c.receive_json()
            if msg["type"] in ("preview", "error"):
                break
        assert set(msg["scores"]) == {"B"} and 0 <= msg["score"] <= 100
        c.send_json({"type": "preview", "package": {"upstream_storage_capacity": "none"}})
        while True:
            msg = c.receive_json()
            if msg["type"] in ("preview", "error"):
                break
        assert msg["type"] == "error" and msg["code"] == "bad_package"
