import pytest
import yaml

from riparia.config_schema import ScenarioConfig, load_config

GENERIC = "src/riparia/config/generic_basin_v1.yaml"
INDUS = "src/riparia/config/indus_basin_v1.yaml"


@pytest.mark.parametrize("path", [GENERIC, INDUS])
def test_scenarios_have_dynamics_quiz_and_dispute_issue(path):
    cfg = load_config(path)
    assert cfg.dynamics.n_periods == 3 and cfg.dynamics.years_per_period == 10
    assert len(cfg.dynamics.period_flow_multiplier) == 3
    names = [i.name for i in cfg.issues.definitions]
    assert "dispute_mechanism" in names
    levels = [l.label for i in cfg.issues.definitions if i.name == "dispute_mechanism" for l in i.levels]
    assert levels == ["none", "neutral_expert", "arbitration"]
    assert [q.concept for q in cfg.quiz.items] == ["BATNA", "ZOPA", "Pareto", "Feedback loop", "Delay"]
    for p in cfg.parties.values():
        assert abs(sum(p.weights.values()) - 1.0) < 1e-9
        assert "dispute_mechanism" in p.issue_scores


def _raw(path=GENERIC):
    with open(path) as f:
        return yaml.safe_load(f)


def test_rigidity_keys_must_match_allocation_levels():
    raw = _raw()
    raw["dynamics"]["rigidity"].pop("fixed_low")
    with pytest.raises(ValueError):
        ScenarioConfig.model_validate(raw)


def test_perception_delay_keys_must_match_data_exchange_levels():
    raw = _raw()
    raw["dynamics"]["perception_delay_years"]["hourly"] = 0.5
    with pytest.raises(ValueError):
        ScenarioConfig.model_validate(raw)


def test_impasse_package_must_be_feasible():
    raw = _raw()
    raw["dynamics"]["impasse_package"]["upstream_storage_capacity"] = "huge"
    with pytest.raises(ValueError):
        ScenarioConfig.model_validate(raw)


def test_period_lists_must_match_n_periods():
    raw = _raw()
    raw["dynamics"]["period_flow_multiplier"] = [1.0, 0.9]
    with pytest.raises(ValueError):
        ScenarioConfig.model_validate(raw)


def test_quiz_correct_index_in_range():
    raw = _raw()
    raw["quiz"]["items"][0]["correct"] = 9
    with pytest.raises(ValueError):
        ScenarioConfig.model_validate(raw)
