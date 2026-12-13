import csv
import io

import pytest

from riparia.server.aggregate import BASE_EXPORT_COLUMNS, room_aggregate
from tests.server.conftest import join

DEAL = {
    "upstream_storage_capacity": "medium", "filling_window": "shoulder", "allocation_mechanism": "zonal_formula",
    "data_exchange": "weekly", "flood_early_warning": "seasonal", "financing_transfer": "none", "dispute_mechanism": "neutral_expert",
}
H = lambda room: {"X-Facilitator-Token": room["facilitator_token"]}


@pytest.fixture
def played(client, room, app):
    """Two solo runs (one opted out) + one pair, all three periods done: pair settles every period, solos impasse."""
    reg = app.state.registry
    s1 = join(client, room["code"], "solo-yes", "solo", "A")
    s2 = join(client, room["code"], "solo-no", "solo", "B", consent=False)
    a = join(client, room["code"], "pa", "pair", "A")
    b = join(client, room["code"], "pb", "pair", "B")
    reg.update_room(room["code"], open_period=3)
    for _ in range(3):
        reg.act(a["participant_id"], {"type": "offer", "package": DEAL})
        reg.act(b["participant_id"], {"type": "accept", "offer_index": 0})
        for p in (s1, s2):
            reg.force_impasse(reg.run_of(p["participant_id"]))
        for p in (a, s1, s2):
            reg.act(p["participant_id"], {"type": "ready_next"})
    for p, ans in ((s1, [1, 0, 1, 1, 0]), (a, [0, 0, 0, 0, 0])):
        client.post(f"/api/rooms/{room['code']}/quiz", json={"participant_id": p["participant_id"], "phase": "pre", "answers": [0, 1, 0, 0, 1]})
        client.post(f"/api/rooms/{room['code']}/quiz", json={"participant_id": p["participant_id"], "phase": "post", "answers": ans})
    return {"s1": s1, "s2": s2, "a": a, "b": b}


def test_aggregate_dominant_counts_sum_to_finished_runs_per_period(client, room, app, played):
    agg = room_aggregate(app.state.registry, room["code"])
    for p in ("1", "2", "3"):
        assert sum(agg["dominant_counts"][p].values()) == 3
    assert len(agg["points_by_period"]["1"]) == 3
    assert sum(1 for pt in agg["points_by_period"]["1"] if pt["impasse"]) == 2
    assert agg["frontier_by_period"]["1"]
    assert len(agg["trust_series"]) == 3 and len(agg["trust_series"][0]["values"]) == 31


def test_quiz_pre_post_percentages(client, room, app, played):
    q = room_aggregate(app.state.registry, room["code"])["quiz"]
    assert q["BATNA"]["pre_pct"] == 0.0 and q["BATNA"]["post_pct"] == 50.0
    assert q["ZOPA"]["pre_pct"] == 0.0 and q["ZOPA"]["post_pct"] == 100.0


def test_roster_has_efficiency_and_trust(client, room, app, played):
    roster = room_aggregate(app.state.registry, room["code"])["roster"]
    pair = next(r for r in roster if r["mode"] == "pair")
    assert pair["status"] == "finished" and pair["efficiency_loss"] is not None


def test_export_excludes_opted_out_by_default_and_reports_count(client, room, played):
    r = client.get(f"/api/rooms/{room['code']}/export?format=csv", headers=H(room))
    assert r.status_code == 200 and r.headers["X-Opted-Out-Count"] == "1"
    rows = list(csv.DictReader(io.StringIO(r.text)))
    assert {row["nickname"] for row in rows} == {"solo-yes", "pa", "pb"}
    assert len(rows) == 9


def test_export_include_opted_out_flag(client, room, played):
    r = client.get(f"/api/rooms/{room['code']}/export?format=json&include_opted_out=true", headers=H(room))
    rows = r.json()
    assert len(rows) == 12 and any(row["nickname"] == "solo-no" and row["consent"] is False for row in rows)


def test_export_has_no_fields_beyond_nickname_identity(client, room, played):
    rows = client.get(f"/api/rooms/{room['code']}/export?format=json", headers=H(room)).json()
    issue_cols = {k for k in rows[0] if k.startswith("pkg_")}
    assert set(rows[0]) == set(BASE_EXPORT_COLUMNS) | issue_cols
    assert len(issue_cols) == 7


def test_export_requires_token(client, room):
    assert client.get(f"/api/rooms/{room['code']}/export").status_code == 403
