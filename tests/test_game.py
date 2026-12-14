import json

import pytest

from riparia.config_schema import load_config
from riparia.game import GameOver, GameStatus, Mode, NotYourTurn, StaleOffer, TreatyGame
from riparia.issues import Package

CONFIG_PATH = "src/riparia/config/generic_basin_v1.yaml"

DEAL = {
    "upstream_storage_capacity": "medium",
    "filling_window": "shoulder",
    "allocation_mechanism": "zonal_formula",
    "data_exchange": "weekly",
    "flood_early_warning": "seasonal",
    "financing_transfer": "none",
    "dispute_mechanism": "neutral_expert",
}


@pytest.fixture(scope="module")
def cfg():
    return load_config(CONFIG_PATH)


def pair(cfg):
    return TreatyGame.new(cfg, Mode.PAIR, ("A", "B"))


def settle_period(g, package=DEAL):
    g.submit_offer("A", Package(selections=dict(package)))
    return g.accept("B", len(g.period_offers()) - 1)


def test_pair_game_three_settlements_reaches_finished(cfg):
    g = pair(cfg)
    for p in (1, 2, 3):
        assert g.period == p and g.status == GameStatus.NEGOTIATING
        res = settle_period(g)
        assert res.settled
        g.next_period()
    assert g.status == GameStatus.FINISHED
    assert [r.period for r in g.history] == [1, 2, 3]


def test_stocks_carry_over_between_periods(cfg):
    g = pair(cfg)
    first = settle_period(g)
    g.next_period()
    assert g.state == first.end_state
    second = settle_period(g)
    assert second.years[0].year == 11


def test_solo_as_B_counterpart_opens_and_replies(cfg):
    g = TreatyGame.new(cfg, Mode.SOLO, ("B",))
    offers = g.period_offers()
    assert len(offers) == 1 and offers[0].party == "A" and offers[0].message
    new = g.submit_offer("B", Package(selections=dict(DEAL)))
    assert new[0].party == "B"
    assert g.status == GameStatus.PERIOD_DONE or g.period_offers()[-1].party == "A"


def test_solo_as_A_human_opens(cfg):
    g = TreatyGame.new(cfg, Mode.SOLO, ("A",))
    assert g.period_offers() == []
    assert g.turn() == "A"


def test_solo_human_cannot_act_for_counterpart(cfg):
    g = TreatyGame.new(cfg, Mode.SOLO, ("A",))
    with pytest.raises(NotYourTurn):
        g.submit_offer("B", Package(selections=dict(DEAL)))


def test_offers_must_alternate(cfg):
    g = pair(cfg)
    g.submit_offer("A", Package(selections=dict(DEAL)))
    with pytest.raises(NotYourTurn):
        g.submit_offer("A", Package(selections=dict(DEAL)))


def test_infeasible_package_rejected(cfg):
    g = pair(cfg)
    bad = {**DEAL, "upstream_storage_capacity": "none", "filling_window": "unrestricted"}
    with pytest.raises(ValueError):
        g.submit_offer("A", Package(selections=bad))


def test_accept_stale_offer_raises(cfg):
    g = pair(cfg)
    g.submit_offer("A", Package(selections=dict(DEAL)))
    g.submit_offer("B", Package(selections={**DEAL, "dispute_mechanism": "arbitration"}))
    with pytest.raises(StaleOffer):
        g.accept("B", 0)


def test_cannot_accept_own_offer(cfg):
    g = pair(cfg)
    g.submit_offer("A", Package(selections=dict(DEAL)))
    with pytest.raises(StaleOffer):
        g.accept("A", 0)


def test_auto_impasse_after_max_offers_each(cfg):
    g = pair(cfg)
    k = cfg.dynamics.counterpart.max_offers
    for _ in range(k):
        g.submit_offer("A", Package(selections=dict(DEAL)))
        g.submit_offer("B", Package(selections={**DEAL, "dispute_mechanism": "arbitration"}))
    assert g.status == GameStatus.PERIOD_DONE
    assert g.history[-1].settled is False
    assert g.history[-1].package.selections == cfg.dynamics.impasse_package


def test_all_impasse_game_finishes_with_empty_settlements_and_valid_snapshot(cfg):
    g = pair(cfg)
    for _ in range(3):
        g.declare_impasse()
        g.next_period()
    snap = g.snapshot(None)
    assert snap["status"] == "finished"
    assert all(p["agreement"] is None for p in snap["periods"])
    json.dumps(snap)


def test_actions_after_finish_raise_game_over(cfg):
    g = pair(cfg)
    for _ in range(3):
        g.declare_impasse()
        g.next_period()
    with pytest.raises(GameOver):
        g.submit_offer("A", Package(selections=dict(DEAL)))


def test_snapshot_hides_other_side_scores_until_finished(cfg):
    g = pair(cfg)
    g.submit_offer("A", Package(selections=dict(DEAL)))
    snap_b = g.snapshot("B")
    assert set(snap_b["offers"][0]["scores"]) == {"B"}
    assert set(snap_b["batnas"]) == {"B"}
    assert "frontier" not in snap_b["periods"][0] if snap_b["periods"] else True
    for _ in range(3):
        if g.status == GameStatus.NEGOTIATING:
            g.declare_impasse()
        g.next_period()
    snap_b = g.snapshot("B")
    assert set(snap_b["batnas"]) == {"A", "B"}
    assert "frontier" in snap_b["periods"][0]


def test_settled_period_snapshot_has_analytics_after_finish(cfg):
    g = pair(cfg)
    for _ in range(3):
        settle_period(g)
        g.next_period()
    p1 = g.snapshot("A")["periods"][0]
    assert p1["agreement"]["package"] == DEAL
    assert {"A", "B"} == set(p1["agreement"]["scores"])
    assert p1["frontier"] and p1["nash"] and "efficiency_loss" in p1
    assert isinstance(p1["pss"], list) and len(p1["pss"]) <= 3
    assert p1["dominant_loop"] in {"R1", "R2", "B1", "B2"}


def test_to_dict_from_dict_roundtrip_mid_period(cfg):
    g = TreatyGame.new(cfg, Mode.SOLO, ("B",))
    g.submit_offer("B", Package(selections=dict(DEAL)))
    if g.status == GameStatus.PERIOD_DONE:
        g.next_period()
    restored = TreatyGame.from_dict(cfg, json.loads(json.dumps(g.to_dict())))
    assert restored.snapshot("B") == g.snapshot("B")


def test_snapshot_is_json_serialisable_and_has_series(cfg):
    g = pair(cfg)
    settle_period(g)
    snap = g.snapshot("A")
    json.dumps(snap)
    assert len(snap["series"]) == 10
    assert {"year", "trust", "storage", "grievance", "flow_ratio", "dispute"} <= set(snap["series"][0])
    assert snap["zopa_size"] >= 0


def test_convert_pair_to_solo_counterpart_takes_over_and_roundtrips(cfg):
    g = pair(cfg)
    g.submit_offer("A", Package(selections=dict(DEAL)))
    g.convert_to_solo("A")  # B left; counterpart now plays B and answers A's pending offer
    assert g.mode == Mode.SOLO and g.counterpart_side == "B"
    assert g.status != GameStatus.NEGOTIATING or g.period_offers()[-1].party == "B"
    restored = TreatyGame.from_dict(cfg, json.loads(json.dumps(g.to_dict())))
    assert restored.snapshot("A") == g.snapshot("A")


def test_snapshot_lists_dry_years(cfg):
    g = pair(cfg)
    for _ in range(3):
        g.declare_impasse()
        g.next_period()
    snap = g.snapshot("A")
    expected = [p["year"] for p in snap["series"] if p["flow_ratio"] < 0.8]
    assert snap["dry_years"] == expected and expected


def test_period_story_mentions_dominant_loop_name(cfg):
    g = pair(cfg)
    settle_period(g)
    p = g.snapshot("A")["periods"][0]
    names = {"R1": "trust", "R2": "storage", "B1": "grievance", "B2": "allocation"}
    assert names[p["dominant_loop"]] in p["story"].lower()
    assert len(p["story"]) < 400
