import time

import pytest

import riparia.scoring as scoring
from riparia.config_schema import load_config
from riparia.engine import default_flow_trace
from riparia.issues import enumerate_packages, load_issues
from riparia.payoffs import load_value_functions, score
from riparia.system import run_basin as _run_basin
from riparia.scoring import hydro_key, score_one, score_space
from riparia.system import BasinConfig

CONFIG_PATH = "src/riparia/config/generic_basin_v1.yaml"


class _Ref:
    def __init__(self, package, scores):
        self.package, self.scores = package, scores


def _reference(pkg, basin, trace, vfs):
    out = _run_basin(basin, pkg, trace)
    return _Ref(pkg, {p: score(vf, pkg, out) for p, vf in vfs.items()})


@pytest.fixture(scope="module")
def setup():
    cfg = load_config(CONFIG_PATH)
    issues = load_issues(cfg.issues)
    basin = BasinConfig.from_scenario(cfg, issues)
    vfs = load_value_functions(cfg)
    trace = default_flow_trace(cfg, 3)
    packages = enumerate_packages(issues, cfg.issues.forbidden_combinations)
    return cfg, basin, vfs, trace, packages


def test_score_space_matches_uncached_scores_on_sample(setup):
    _, basin, vfs, trace, packages = setup
    sample = packages[:: max(1, len(packages) // 25)][:25]
    cached = score_space(sample, basin, trace, vfs)
    reference = [_reference(p, basin, trace, vfs) for p in sample]
    for a, b in zip(cached, reference):
        assert a.package == b.package
        assert a.scores == pytest.approx(b.scores)


def test_score_one_matches_reference(setup):
    _, basin, vfs, trace, packages = setup
    ref = _reference(packages[7], basin, trace, vfs)
    assert score_one(packages[7], basin, trace, vfs).scores == pytest.approx(ref.scores)


def test_score_space_calls_run_basin_once_per_hydro_key(setup, monkeypatch):
    _, basin, vfs, trace, packages = setup
    calls = {"n": 0}
    real = scoring.run_basin

    def counting(*args, **kwargs):
        calls["n"] += 1
        return real(*args, **kwargs)

    monkeypatch.setattr(scoring, "run_basin", counting)
    t0 = time.perf_counter()
    score_space(packages, basin, trace, vfs)
    print(f"\nscore_space over {len(packages)} packages: {time.perf_counter() - t0:.2f}s")
    assert calls["n"] == len({hydro_key(p) for p in packages})
