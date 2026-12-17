import re

from fastapi.testclient import TestClient

from riparia.server.app import create_app
from tests.server.conftest import join


def test_create_room_returns_code_and_token(client):
    r = client.post("/api/rooms", json={"scenario": "generic"}).json()
    assert re.fullmatch(r"RIP-\d{4}", r["code"])
    assert len(r["facilitator_token"]) >= 16


def test_room_info_hides_quiz_answers(client, room):
    info = client.get(f"/api/rooms/{room['code']}").json()
    assert info["consent_version"] == "v1"
    assert "without your name" in info["consent_text"]
    assert len(info["quiz"]) == 5 and "correct" not in info["quiz"][0]


def test_custom_consent_text(client):
    r = client.post("/api/rooms", json={"scenario": "generic", "consent_text": "Custom ethics wording."}).json()
    assert client.get(f"/api/rooms/{r['code']}").json()["consent_text"] == "Custom ethics wording."


def test_join_records_consent_version_and_time(client, room, app):
    p = join(client, room["code"], "heron", "solo", "A")
    stored = app.state.registry.store.get_participant(p["participant_id"])
    assert stored["consent"] is True and stored["consent_version"] == "v1" and stored["consent_at"]


def test_join_without_consent_still_plays(client, room, app):
    p = join(client, room["code"], "otter", "solo", "B", consent=False)
    assert app.state.registry.store.get_participant(p["participant_id"])["consent"] is False
    me = client.get(f"/api/rooms/{room['code']}/me/{p['participant_id']}").json()
    assert me["snapshot"]["offers"][0]["party"] == "A"  # counterpart opened


def test_two_pair_joins_share_one_run_with_opposite_sides(client, room):
    a = join(client, room["code"], "a1", "pair")
    b = join(client, room["code"], "b1", "pair")
    c = join(client, room["code"], "c1", "pair")
    assert a["run_id"] == b["run_id"] != c["run_id"]
    assert {a["side"], b["side"]} == {"A", "B"}
    assert a["mode"] == "pair"


def test_pair_join_respects_requested_side(client, room):
    a = join(client, room["code"], "a1", "pair", "B")
    b = join(client, room["code"], "b1", "pair", "B")
    assert a["side"] == "B" and b["side"] == "B" and a["run_id"] != b["run_id"]
    c = join(client, room["code"], "c1", "pair", "A")
    assert c["run_id"] == a["run_id"]


def test_solo_join_creates_solo_run(client, room):
    p = join(client, room["code"], "solo1", "solo", "A")
    assert p["mode"] == "solo" and p["side"] == "A"


def test_unknown_room_404(client):
    assert client.post("/api/rooms/RIP-0000/join", json={"nickname": "x", "role": "solo", "consent": True}).status_code == 404
    assert client.get("/api/rooms/RIP-0000").status_code == 404


def test_unknown_scenario_400(client):
    assert client.post("/api/rooms", json={"scenario": "nile"}).status_code == 400


def test_nickname_required_and_max_24_chars(client, room):
    for bad in ["", "   ", "x" * 25]:
        r = client.post(f"/api/rooms/{room['code']}/join", json={"nickname": bad, "role": "solo", "consent": True})
        assert r.status_code == 422


def test_scenarios_listed(client):
    keys = [s["key"] for s in client.get("/api/scenarios").json()]
    assert keys == ["generic", "indus"]


def test_quiz_scored_and_stored(client, room, app):
    p = join(client, room["code"], "q", "solo", "A")
    r = client.post(f"/api/rooms/{room['code']}/quiz", json={"participant_id": p["participant_id"], "phase": "pre", "answers": [1, 0, 1, 1, 0]})
    assert r.json()["score"] == 1.0
    r = client.post(f"/api/rooms/{room['code']}/quiz", json={"participant_id": p["participant_id"], "phase": "post", "answers": [0, 0, 0, 0, 0]})
    assert r.json()["score"] == 0.4


def test_rehydrate_after_restart(db):
    from riparia.issues import Package

    with TestClient(create_app(db)) as c1:
        room = c1.post("/api/rooms", json={"scenario": "generic"}).json()
        p = join(c1, room["code"], "heron", "solo", "B")
        reg = c1.app.state.registry
        offer = {
            "upstream_storage_capacity": "medium", "filling_window": "shoulder", "allocation_mechanism": "zonal_formula",
            "data_exchange": "weekly", "flood_early_warning": "seasonal", "financing_transfer": "none", "dispute_mechanism": "neutral_expert",
        }
        reg.update_room(room["code"], open_period=1)
        reg.act(p["participant_id"], {"type": "offer", "package": offer})
        before = c1.get(f"/api/rooms/{room['code']}/me/{p['participant_id']}").json()["snapshot"]
    with TestClient(create_app(db)) as c2:
        after = c2.get(f"/api/rooms/{room['code']}/me/{p['participant_id']}").json()["snapshot"]
    assert after == before
    assert len(before["offers"]) >= 2


def test_server_starts_when_a_saved_game_no_longer_replays(db):
    with TestClient(create_app(db)) as c1:
        room = c1.post("/api/rooms", json={"scenario": "generic"}).json()
        p = join(c1, room["code"], "heron", "solo", "A")
        store = c1.app.state.registry.store
        run = store.load_runs(room["code"])[0]
        # simulate a scenario change that makes a stored action invalid
        game = {**run["game"], "actions": [["impasse"], ["accept", "A", 99], ["next"]]}
        store.save_run(run["id"], run["room_code"], run["mode"], run["seats"], game)
    with TestClient(create_app(db)) as c2:
        snap = c2.get(f"/api/rooms/{room['code']}/me/{p['participant_id']}").json()["snapshot"]
        assert snap["status"] == "period_done" and len(snap["periods"]) == 1
        events = c2.app.state.registry.store.list_events(room["code"])
        assert any(e["type"] == "replay_truncated" for e in events)


def test_practice_is_playable_without_a_facilitator(client):
    r = client.post("/api/practice", json={"scenario": "indus", "side": "B"}).json()
    info = client.get(f"/api/rooms/{r['code']}").json()
    assert info["open_period"] == 3 and info["debrief_unlocked"]
    snap = client.get(f"/api/rooms/{r['code']}/me/{r['participant_id']}").json()["snapshot"]
    assert snap["mode"] == "solo" and snap["side"] == "B"
    with client.websocket_connect(f"/ws/{r['code']}/{r['participant_id']}") as ws:
        snap = ws.receive_json()["data"]
        for period in (1, 2, 3):
            ws.send_json({"type": "accept", "offer_index": snap["offers"][-1]["index"]})
            snap = ws.receive_json()["data"]
            assert snap["status"] == ("finished" if period == 3 else "period_done")
            if period < 3:
                ws.send_json({"type": "ready_next"})
                snap = ws.receive_json()["data"]


def test_practice_data_is_never_marked_as_consented(client, app):
    r = client.post("/api/practice", json={}).json()
    assert app.state.registry.store.get_participant(r["participant_id"])["consent"] is False


def test_practice_rejects_unknown_scenario(client):
    assert client.post("/api/practice", json={"scenario": "nile"}).status_code == 400


def test_room_info_carries_case_studies(client, room):
    assert client.get(f"/api/rooms/{room['code']}").json()["case_studies"] == []
    r = client.post("/api/rooms", json={"scenario": "indus"}).json()
    cases = client.get(f"/api/rooms/{r['code']}").json()["case_studies"]
    assert [c["name"].split()[0] for c in cases] == ["Baglihar", "Kishenganga"]
    assert set(cases[0]["openings"]) == {"A", "B"}


def test_cross_origin_access_is_opt_in(db, monkeypatch):
    origin = {"Origin": "https://example.github.io"}
    with TestClient(create_app(db)) as c:
        assert "access-control-allow-origin" not in c.get("/api/scenarios", headers=origin).headers
    monkeypatch.setenv("RIPARIA_ORIGINS", "https://example.github.io")
    with TestClient(create_app(db)) as c:
        assert c.get("/api/scenarios", headers=origin).headers["access-control-allow-origin"] == "https://example.github.io"
        assert "access-control-allow-origin" not in c.get("/api/scenarios", headers={"Origin": "https://evil.test"}).headers
