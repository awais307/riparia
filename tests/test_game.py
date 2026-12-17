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


def _play_same_deal(package):
    from riparia.config_schema import load_config

    g = TreatyGame.new(load_config("src/riparia/config/generic_basin_v1.yaml"), Mode.PAIR, ("A", "B"))
    for period in (1, 2, 3):
        g.submit_offer("A", Package(selections=package))
        g.accept("B", 0)
        if period < 3:
            g.next_period()
    return g


def test_three_treaties_table_in_the_docs_page():
    """web/src/docs/content.tsx quotes these numbers; update both together."""
    adaptive = dict(
        upstream_storage_capacity="small", filling_window="wet_season", allocation_mechanism="adaptive_rule_curve",
        data_exchange="daily_verified", flood_early_warning="real_time", financing_transfer="joint_fund",
        dispute_mechanism="neutral_expert",
    )
    rigid = {**adaptive, "upstream_storage_capacity": "medium", "allocation_mechanism": "fixed_high",
             "data_exchange": "weekly", "dispute_mechanism": "arbitration"}
    upstream = dict(
        upstream_storage_capacity="large", filling_window="unrestricted", allocation_mechanism="fixed_low",
        data_exchange="none", flood_early_warning="none", financing_transfer="b_pays_a", dispute_mechanism="none",
    )
    got = {}
    for name, pkg in (("upstream", upstream), ("rigid", rigid), ("adaptive", adaptive)):
        g = _play_same_deal(pkg)
        got[name] = (round(g.state.trust, 2), round(g.state.grievance, 1), [r.dominant_loop for r in g.history])
    assert got == {
        "upstream": (0.14, 4.7, ["B2", "B2", "B2"]),
        "rigid": (0.15, 0.7, ["B1", "B2", "B1"]),
        "adaptive": (0.44, 0.9, ["R1", "R1", "B1"]),
    }


def test_snapshot_shows_only_the_viewers_previous_batna():
    g = _play_same_deal(dict(
        upstream_storage_capacity="large", filling_window="unrestricted", allocation_mechanism="fixed_low",
        data_exchange="none", flood_early_warning="none", financing_transfer="none", dispute_mechanism="none",
    ))
    h = TreatyGame.new(g.cfg, Mode.PAIR, ("A", "B"))
    assert h.snapshot("A")["batnas_prev"] is None
    h.submit_offer("A", g.history[0].package)
    h.accept("B", 0)
    h.next_period()
    prev = h.snapshot("A")["batnas_prev"]
    assert set(prev) == {"A"} and h.snapshot("A")["batnas"]["A"] > prev["A"]


def test_worked_example_in_the_how_to_play_page():
    """web/src/docs/content.tsx walks through exactly this game."""
    from riparia.config_schema import load_config

    balanced = Package(selections=dict(
        upstream_storage_capacity="medium", filling_window="shoulder", allocation_mechanism="zonal_formula",
        data_exchange="weekly", flood_early_warning="seasonal", financing_transfer="none", dispute_mechanism="neutral_expert",
    ))
    for name in ("generic", "indus"):
        g = TreatyGame.new(load_config(f"src/riparia/config/{name}_basin_v1.yaml"), Mode.SOLO, ("B",))
        assert round(g.period_offers()[0].scores["B"]) == 56 and round(g.batnas()["B"]) == 44
        assert round(g.preview("B", balanced)) == 84
        sent = 0
        while g.status == GameStatus.NEGOTIATING:
            g.submit_offer("B", balanced)
            sent += 1
        assert sent == 4 and g.history[0].settled
        assert g.history[0].dominant_loop == "R1" and round(g.state.trust, 2) == 0.68


def test_batna_numbers_in_the_docs_pages():
    """Quoted in web/src/docs/content.tsx (System, Limits) and LIMITATIONS.md."""
    for name in ("generic", "indus"):
        g = TreatyGame.new(load_config(f"src/riparia/config/{name}_basin_v1.yaml"), Mode.PAIR, ("A", "B"))
        assert {s: round(v, 1) for s, v in g.batnas().items()} == {"A": 47.0, "B": 44.0}
        no_deal = Package(selections=dict(g.cfg.dynamics.impasse_package))
        assert [round(g.preview(s, no_deal), 1) for s in "AB"] == [93.5, 59.2]
        g.declare_impasse()
        assert {s: round(v, 1) for s, v in g.batnas().items()} == {"A": 54.1, "B": 43.4}
        assert (round(g.state.storage_built, 2), round(g.state.grievance, 2)) == (0.91, 1.9)


def test_downstream_batna_never_binds_and_score_breakdown_in_the_docs():
    """Quoted in the docs pages and LIMITATIONS.md. This is a known
    weakness, not a requirement: update those pages when the BATNA is reworked."""
    from riparia.game import period_space

    for name in ("generic", "indus"):
        cfg = load_config(f"src/riparia/config/{name}_basin_v1.yaml")
        worst = [min(sp.scores["B"] for sp in period_space(cfg, p).space) for p in (1, 2, 3)]
        highest_batna = cfg.parties["B"].batna + cfg.dynamics.batna_shift.b_per_grievance * 3.0
        assert highest_batna == 54.0 and min(worst) > highest_batna
        assert (round(worst[0], 1), round(worst[2], 1)) == (56.4, 55.5)

        space = period_space(cfg, 1)
        no_deal = space.by_key[Package(selections=dict(cfg.dynamics.impasse_package)).as_tuple()].scores
        assert sum(all(sp.scores[s] > no_deal[s] for s in "AB") for sp in space.space) == 61
        assert round(max(sp.scores["A"] for sp in space.space), 1) == 97.1

        balanced = Package(selections=dict(
            upstream_storage_capacity="medium", filling_window="shoulder", allocation_mechanism="zonal_formula",
            data_exchange="weekly", flood_early_warning="seasonal", financing_transfer="none", dispute_mechanism="neutral_expert",
        ))
        b = cfg.parties["B"]
        terms = sum(b.weights[i] * scores[balanced[i]] for i, scores in b.issue_scores.items())
        total = space.by_key[balanced.as_tuple()].scores["B"]
        assert (round(terms, 1), round(total - terms, 1), round(total, 1)) == (31.3, 53.0, 84.3)
