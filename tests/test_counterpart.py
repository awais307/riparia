import pytest

from riparia.config_schema import load_config
from riparia.counterpart import CounterpartMove, opening_offer, required_score, respond
from riparia.dynamics import period_representative_trace
from riparia.issues import enumerate_packages, load_issues
from riparia.payoffs import load_value_functions
from riparia.scoring import score_space
from riparia.system import BasinConfig

CONFIG_PATH = "src/riparia/config/generic_basin_v1.yaml"


@pytest.fixture(scope="module")
def world():
    cfg = load_config(CONFIG_PATH)
    issues = load_issues(cfg.issues)
    basin = BasinConfig.from_scenario(cfg, issues)
    space = score_space(
        enumerate_packages(issues, cfg.issues.forbidden_combinations),
        basin,
        period_representative_trace(cfg, 1),
        load_value_functions(cfg),
    )
    batnas = {"A": cfg.parties["A"].batna, "B": cfg.parties["B"].batna}
    return cfg, space, batnas


def _best_for(space, side):
    return max(space, key=lambda sp: sp.scores[side])


def test_accepts_offer_above_target(world):
    cfg, space, batnas = world
    offer = _best_for(space, "B")  # counterpart is B; its own best package
    move = respond("B", offer.package, 0, 0.6, space, batnas, cfg.dynamics.counterpart)
    assert move.kind == "accept"
    assert move.package == offer.package


def test_never_accepts_below_batna(world):
    cfg, space, _ = world
    batnas = {"A": 45.0, "B": 70.0}  # raised so some packages fall below B's BATNA
    below = [sp for sp in space if sp.scores["B"] < batnas["B"]]
    assert below
    probe = max(below, key=lambda sp: sp.scores["B"])
    for i in range(cfg.dynamics.counterpart.max_offers + 2):
        move = respond("B", probe.package, i, 1.0, space, batnas, cfg.dynamics.counterpart)
        assert move.kind == "counter"


def test_concedes_over_time(world):
    cfg, space, batnas = world
    c = cfg.dynamics.counterpart
    assert required_score("B", 5, 0.6, space, batnas, c) < required_score("B", 0, 0.6, space, batnas, c)


def test_high_trust_concedes_faster_than_low_trust(world):
    cfg, space, batnas = world
    c = cfg.dynamics.counterpart
    assert required_score("A", 3, 0.9, space, batnas, c) < required_score("A", 3, 0.2, space, batnas, c)


def test_counter_offer_meets_own_target(world):
    cfg, space, batnas = world
    worst = min(space, key=lambda sp: sp.scores["A"])
    move = respond("A", worst.package, 2, 0.6, space, batnas, cfg.dynamics.counterpart)
    own = next(sp for sp in space if sp.package == move.package).scores["A"]
    assert own >= move.target_score


def test_low_trust_counter_requires_verification(world):
    cfg, space, batnas = world
    worst = min(space, key=lambda sp: sp.scores["B"])
    move = respond("B", worst.package, 1, 0.2, space, batnas, cfg.dynamics.counterpart)
    assert move.kind == "counter"
    assert move.package["data_exchange"] in {"weekly", "daily_verified"}
    assert move.package["dispute_mechanism"] != "none"
    assert "trust" in move.message.lower()


def test_opening_offer_is_counter_meeting_aspiration(world):
    cfg, space, batnas = world
    move = opening_offer("A", 0.6, space, batnas, cfg.dynamics.counterpart)
    assert isinstance(move, CounterpartMove) and move.kind == "counter"


def test_deterministic(world):
    cfg, space, batnas = world
    worst = min(space, key=lambda sp: sp.scores["A"])
    a = respond("A", worst.package, 2, 0.5, space, batnas, cfg.dynamics.counterpart)
    b = respond("A", worst.package, 2, 0.5, space, batnas, cfg.dynamics.counterpart)
    assert a == b
