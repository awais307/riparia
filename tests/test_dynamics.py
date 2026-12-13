from dataclasses import replace
from types import SimpleNamespace

import pytest

from riparia.config_schema import load_config
from riparia.dynamics import (
    LOOPS,
    SystemState,
    initial_state,
    period_batnas,
    period_flow_traces,
    run_period,
    step_year,
)
from riparia.issues import Package, load_issues
from riparia.system import BasinConfig

CONFIG_PATH = "src/riparia/config/generic_basin_v1.yaml"

COOPERATIVE = {
    "upstream_storage_capacity": "medium",
    "filling_window": "wet_season",
    "allocation_mechanism": "adaptive_rule_curve",
    "data_exchange": "daily_verified",
    "flood_early_warning": "real_time",
    "financing_transfer": "joint_fund",
    "dispute_mechanism": "neutral_expert",
}


@pytest.fixture(scope="module")
def cfg():
    return load_config(CONFIG_PATH)


@pytest.fixture(scope="module")
def basin(cfg):
    return BasinConfig.from_scenario(cfg, load_issues(cfg.issues))


def pkg(**overrides):
    return Package(selections={**COOPERATIVE, **overrides})


def out(shortfall):
    return SimpleNamespace(shortfall_fraction=shortfall)


def test_initial_state_from_config(cfg):
    s = initial_state(cfg)
    assert s.year == 0
    assert s.trust == pytest.approx(0.6)
    assert s.storage_built == pytest.approx(0.2)
    assert s.grievance == pytest.approx(0.2)


def test_trust_rises_with_full_compliance_and_falls_with_shortfall(cfg):
    s = replace(initial_state(cfg), perceived_compliance=1.0)
    up = step_year(s, pkg(), out(0.0), cfg, flow_ratio=1.0)
    s2 = replace(initial_state(cfg), perceived_compliance=0.5)
    down = step_year(s2, pkg(), out(0.5), cfg, flow_ratio=1.0)
    assert up.state.trust > s.trust
    assert down.state.trust < s2.trust


def test_daily_verified_data_moves_perceived_compliance_faster_than_none(cfg):
    s = replace(initial_state(cfg), perceived_compliance=1.0)
    fast = step_year(s, pkg(data_exchange="daily_verified"), out(0.4), cfg, flow_ratio=1.0)
    slow = step_year(s, pkg(data_exchange="none"), out(0.4), cfg, flow_ratio=1.0)
    assert abs(fast.state.perceived_compliance - 1.0) > abs(slow.state.perceived_compliance - 1.0)


def test_storage_completes_only_after_construction_delay(cfg):
    s = replace(initial_state(cfg), storage_built=0.0)
    built = []
    for _ in range(5):
        rec = step_year(s, pkg(upstream_storage_capacity="large"), out(0.0), cfg, flow_ratio=1.0)
        s = rec.state
        built.append(s.storage_built)
    assert built[:4] == [0.0, 0.0, 0.0, 0.0]
    assert built[4] > 0.0


def test_storage_never_exceeds_treaty_cap(cfg):
    s = replace(initial_state(cfg), storage_built=0.0)
    for _ in range(30):
        s = step_year(s, pkg(upstream_storage_capacity="small"), out(0.0), cfg, flow_ratio=1.0).state
    assert s.storage_built <= 0.2 + 1e-9


def test_dispute_with_arbitration_cuts_grievance_and_costs_trust(cfg):
    s = replace(initial_state(cfg), grievance=5.0)
    rec = step_year(s, pkg(dispute_mechanism="arbitration"), out(0.0), cfg, flow_ratio=1.0)
    assert rec.dispute_fired
    assert rec.state.grievance < 2.0
    assert rec.state.trust < s.trust + 0.05


def test_no_dispute_mechanism_lets_grievance_persist_and_erodes_trust_more(cfg):
    s = replace(initial_state(cfg), grievance=5.0, perceived_compliance=0.9)
    none = step_year(s, pkg(dispute_mechanism="none"), out(0.0), cfg, flow_ratio=1.0)
    arb = step_year(s, pkg(dispute_mechanism="arbitration"), out(0.0), cfg, flow_ratio=1.0)
    assert none.state.grievance > arb.state.grievance
    for _ in range(3):
        none = step_year(none.state, pkg(dispute_mechanism="none"), out(0.0), cfg, flow_ratio=1.0)
        arb = step_year(arb.state, pkg(dispute_mechanism="arbitration"), out(0.0), cfg, flow_ratio=1.0)
    assert none.state.trust < arb.state.trust


def test_adaptive_allocation_gives_smaller_b2_than_fixed_under_drift(cfg, basin):
    s = initial_state(cfg)
    adaptive = run_period(s, pkg(allocation_mechanism="adaptive_rule_curve"), True, 3, cfg, basin)
    fixed = run_period(s, pkg(allocation_mechanism="fixed_low"), True, 3, cfg, basin)
    assert adaptive.loop_totals["B2"] < fixed.loop_totals["B2"]


def test_run_period_is_deterministic(cfg, basin):
    s = initial_state(cfg)
    a = run_period(s, pkg(), True, 1, cfg, basin)
    b = run_period(s, pkg(), True, 1, cfg, basin)
    assert a.to_dict() == b.to_dict()


def test_period_traces_identical_for_same_period_and_differ_across_periods(cfg):
    a = period_flow_traces(cfg, 2)
    b = period_flow_traces(cfg, 2)
    c = period_flow_traces(cfg, 3)
    assert len(a) == cfg.dynamics.years_per_period
    assert all((x.values == y.values).all() for x, y in zip(a, b))
    assert sum(t.sum() for t in c) < sum(t.sum() for t in a)


def test_dominant_loop_is_one_of_loops_and_state_bounded(cfg, basin):
    s = initial_state(cfg)
    for period in (1, 2, 3):
        res = run_period(s, Package(selections=dict(cfg.dynamics.impasse_package)), False, period, cfg, basin)
        assert res.dominant_loop in LOOPS
        assert len(res.years) == cfg.dynamics.years_per_period
        for y in res.years:
            assert 0.0 <= y.state.trust <= 1.0
            assert y.state.grievance >= 0.0
            assert 0.0 <= y.state.storage_built <= 1.0
        s = res.end_state
    assert s.year == 30


def test_each_loop_can_dominate(cfg, basin):
    base = initial_state(cfg)
    # R2: no storage yet, loose cap, otherwise cooperative and quiet.
    r2 = run_period(replace(base, storage_built=0.0, grievance=0.0), pkg(upstream_storage_capacity="large"), True, 1, cfg, basin)
    # R1: storage already built, low trust meets steady compliance under a cooperative deal (virtuous spiral).
    r1 = run_period(replace(base, storage_built=1.0, trust=0.2, perceived_compliance=1.0, grievance=0.0), pkg(), True, 1, cfg, basin)
    # B1: grievance already high, arbitration available.
    b1 = run_period(
        replace(base, storage_built=1.0, grievance=4.0), pkg(upstream_storage_capacity="large", dispute_mechanism="arbitration"),
        True, 1, cfg, basin,
    )
    # B2: rigid fixed allocation under the strongest climate drift.
    b2 = run_period(
        replace(base, storage_built=1.0, grievance=0.0),
        pkg(upstream_storage_capacity="large", allocation_mechanism="fixed_high", dispute_mechanism="none"),
        True, 3, cfg, basin,
    )
    assert [r2.dominant_loop, r1.dominant_loop, b1.dominant_loop, b2.dominant_loop] == ["R2", "R1", "B1", "B2"]


def test_period_batnas_move_with_storage_and_grievance(cfg):
    s = initial_state(cfg)
    base = period_batnas(s, cfg)
    more_storage = period_batnas(replace(s, storage_built=1.0), cfg)
    more_grievance = period_batnas(replace(s, grievance=3.0), cfg)
    assert more_storage["A"] > base["A"]
    assert more_storage["B"] < base["B"]
    assert more_grievance["B"] > base["B"]
    assert set(base) == {"A", "B"}


def test_state_roundtrip(cfg):
    s = replace(initial_state(cfg), storage_pipeline=((5, 0.3),))
    assert SystemState.from_dict(s.to_dict()) == s


def test_run_period_reuses_basin_runs_for_same_period_and_hydro_terms(cfg, basin, monkeypatch):
    import riparia.dynamics as dynamics

    dynamics.clear_basin_cache()
    calls = {"n": 0}
    real = dynamics.run_basin

    def counting(*a, **k):
        calls["n"] += 1
        return real(*a, **k)

    monkeypatch.setattr(dynamics, "run_basin", counting)
    s = initial_state(cfg)
    run_period(s, pkg(), True, 2, cfg, basin)
    run_period(s, pkg(dispute_mechanism="arbitration", data_exchange="none"), True, 2, cfg, basin)
    assert calls["n"] == cfg.dynamics.years_per_period
