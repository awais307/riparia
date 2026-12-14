import csv
import io

from tests.server.conftest import join

DEAL = {
    "upstream_storage_capacity": "medium", "filling_window": "shoulder", "allocation_mechanism": "zonal_formula",
    "data_exchange": "weekly", "flood_early_warning": "seasonal", "financing_transfer": "none", "dispute_mechanism": "neutral_expert",
}


def until(conn, pred):
    while True:
        msg = conn.receive_json()
        if msg["type"] == "error":
            raise AssertionError(msg)
        if msg["type"] == "snapshot" and pred(msg["data"]):
            return msg["data"]


def test_full_room_session(client, room):
    code, tok = room["code"], room["facilitator_token"]
    H = {"X-Facilitator-Token": tok}
    a = join(client, code, "otter", "pair", "A")
    b = join(client, code, "kingfisher", "pair", "B")
    s1 = join(client, code, "heron", "solo", "A", consent=False)
    s2 = join(client, code, "egret", "solo", "B")
    quiz = lambda p, phase: client.post(f"/api/rooms/{code}/quiz", json={"participant_id": p["participant_id"], "phase": phase, "answers": [1, 0, 1, 1, 0]})
    for p in (a, b, s1, s2):
        quiz(p, "pre")

    ws = lambda p: client.websocket_connect(f"/ws/{code}/{p['participant_id']}")
    with ws(a) as ca, ws(b) as cb, ws(s1) as c1, ws(s2) as c2:
        for c in (ca, cb, c1, c2):
            until(c, lambda s: True)
        for period in (1, 2, 3):
            assert client.post(f"/api/rooms/{code}/open_period", json={"period": period}, headers=H).status_code == 200
            for c in (ca, cb, c1, c2):
                until(c, lambda s: s["room"]["open_period"] == period and s["period"] == period)
            # pair: settle in P1 and P3, let P2 be forced to impasse
            if period != 2:
                ca.send_json({"type": "offer", "package": DEAL})
                snap = until(cb, lambda s: bool(s["offers"]))
                cb.send_json({"type": "accept", "offer_index": snap["offers"][-1]["index"]})
                until(ca, lambda s: s["status"] != "negotiating")
            # solos: offer, then accept whatever the counterpart counters with
            for c in (c1, c2):
                snap = until(c, lambda s: True)
                if snap["turn"] == snap["side"] and snap["status"] == "negotiating":
                    c.send_json({"type": "offer", "package": DEAL})
                    snap = until(c, lambda s: s["status"] != "negotiating" or s["offers"][-1]["party"] != s["side"])
                if snap["status"] == "negotiating":
                    c.send_json({"type": "accept", "offer_index": snap["offers"][-1]["index"]})
                    until(c, lambda s: s["status"] != "negotiating")
            if period == 2:
                r = client.post(f"/api/rooms/{code}/force_advance", headers=H).json()
                assert r["impasses"] == 1
            if period < 3:
                for c in (ca, c1, c2):
                    c.send_json({"type": "ready_next"})
                for c in (ca, cb, c1, c2):
                    until(c, lambda s: s["period"] == period + 1)
        for p in (a, b, s1, s2):
            quiz(p, "post")
        assert client.post(f"/api/rooms/{code}/unlock_debrief", headers=H).status_code == 200
        final = until(ca, lambda s: s["room"]["debrief_unlocked"])
    assert final["status"] == "finished"
    assert [p["settled"] for p in final["periods"]] == [True, False, True]
    assert "frontier" in final["periods"][0] and final["periods"][0]["story"]

    agg = client.get(f"/api/rooms/{code}/aggregate", headers=H).json()
    assert agg["kpis"]["finished"] == 3
    for p in ("1", "2", "3"):
        assert sum(agg["dominant_counts"][p].values()) == 3
    r = client.get(f"/api/rooms/{code}/export?format=csv", headers=H)
    rows = list(csv.DictReader(io.StringIO(r.text)))
    assert r.headers["X-Opted-Out-Count"] == "1"
    assert len(rows) == 9 and "heron" not in {row["nickname"] for row in rows}
