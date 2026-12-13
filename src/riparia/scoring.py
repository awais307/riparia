"""Scoring of the whole package space with the basin model run once per
distinct hydrological configuration.

Only three issues change what `run_basin` computes (storage capacity,
filling window, allocation mechanism); every other issue enters a party's
score through `issue_scores` alone. So the full space (thousands of
packages) needs only as many basin runs as there are distinct
combinations of those three issues.
"""

# Import necessary libraries
from __future__ import annotations

import pandas as pd

from riparia.issues import Package
from riparia.payoffs import ScoredPackage, ValueFunction, score
from riparia.system import BasinConfig, BasinOutputs, run_basin

# Custom Functions

HYDRO_ISSUES = ("upstream_storage_capacity", "filling_window", "allocation_mechanism")


def hydro_key(package: Package) -> tuple[str, str, str]:
    """The part of a package that the basin model reads."""
    return tuple(package[name] for name in HYDRO_ISSUES)  # type: ignore[return-value]


def _scored(package: Package, outcomes: BasinOutputs, value_functions: dict[str, ValueFunction]) -> ScoredPackage:
    scores = {party: score(vf, package, outcomes) for party, vf in value_functions.items()}
    return ScoredPackage(package=package, scores=scores, outcomes=outcomes)


def score_one(
    package: Package,
    basin_config: BasinConfig,
    flow_trace: pd.Series,
    value_functions: dict[str, ValueFunction],
) -> ScoredPackage:
    return _scored(package, run_basin(basin_config, package, flow_trace), value_functions)


def score_space(
    packages: list[Package],
    basin_config: BasinConfig,
    flow_trace: pd.Series,
    value_functions: dict[str, ValueFunction],
) -> list[ScoredPackage]:
    """Score every package for every party, reusing basin outputs across
    packages that share a `hydro_key`."""
    cache: dict[tuple[str, str, str], BasinOutputs] = {}
    results = []
    for pkg in packages:
        key = hydro_key(pkg)
        if key not in cache:
            cache[key] = run_basin(basin_config, pkg, flow_trace)
        results.append(_scored(pkg, cache[key], value_functions))
    return results
