"""Treaty-system dynamics across negotiation periods.

Four stocks carry over from one treaty period to the next and reshape the
next negotiation: trust, built upstream storage, downstream grievance, and
exogenous climate drift. Four feedback loops connect them:

- R1 trust spiral: compliance -> trust -> easier deals -> compliance.
- R2 storage leverage: storage -> A's BATNA -> leverage -> more storage.
- B1 grievance-dispute: shortfall -> grievance -> dispute -> forced fix (costs trust).
- B2 rigidity vs climate: a fixed allocation drifts from the real flow -> grievance.

Annual time step. Every equation below is meant to fit on one debrief card;
all numbers come from the scenario's `dynamics` block and are illustrative,
not calibrated (see LIMITATIONS.md "Treaty dynamics").
"""

# Import necessary libraries
from __future__ import annotations

from dataclasses import asdict, dataclass, replace

import pandas as pd

from riparia.climate import ClimateTrend, generate_climate_ensemble
from riparia.config_schema import ScenarioConfig
from riparia.hydrology import generate_climatology
from riparia.issues import Package
from riparia.scoring import hydro_key
from riparia.system import BasinConfig, run_basin

# Custom Functions

LOOPS = ("R1", "R2", "B1", "B2")

# Basin outputs per (scenario, period, hydro terms): every run in a room
# meets the same weather, so the yearly basin runs are shared.
_BASIN_CACHE: dict[tuple, list] = {}


def clear_basin_cache() -> None:
    _BASIN_CACHE.clear()


@dataclass(frozen=True)
class SystemState:
    year: int
    trust: float
    perceived_compliance: float
    storage_built: float  # fraction of the largest storage level in the scenario
    storage_pipeline: tuple[tuple[int, float], ...]  # (completion_year, fraction)
    grievance: float
    climate_flow_multiplier: float

    def to_dict(self) -> dict:
        d = asdict(self)
        d["storage_pipeline"] = [list(x) for x in self.storage_pipeline]
        return d

    @classmethod
    def from_dict(cls, d: dict) -> "SystemState":
        return cls(**{**d, "storage_pipeline": tuple((int(y), float(f)) for y, f in d["storage_pipeline"])})


@dataclass(frozen=True)
class YearRecord:
    year: int
    state: SystemState
    shortfall_fraction: float
    compliance: float
    flow_ratio: float
    dispute_fired: bool
    contributions: dict[str, float]

    def to_dict(self) -> dict:
        return {**asdict(self), "state": self.state.to_dict()}


@dataclass(frozen=True)
class PeriodResult:
    period: int
    package: Package
    settled: bool
    years: list[YearRecord]
    end_state: SystemState
    dominant_loop: str
    loop_totals: dict[str, float]

    def to_dict(self) -> dict:
        return {
            "period": self.period,
            "package": dict(self.package.selections),
            "settled": self.settled,
            "years": [y.to_dict() for y in self.years],
            "end_state": self.end_state.to_dict(),
            "dominant_loop": self.dominant_loop,
            "loop_totals": dict(self.loop_totals),
        }


def initial_state(cfg: ScenarioConfig) -> SystemState:
    dyn = cfg.dynamics
    return SystemState(
        year=0,
        trust=dyn.initial.trust,
        perceived_compliance=dyn.trust.compliance_threshold,
        storage_built=dyn.initial.storage_fraction,
        storage_pipeline=(),
        grievance=dyn.initial.grievance,
        climate_flow_multiplier=dyn.period_flow_multiplier[0],
    )


def _base_climatology(cfg: ScenarioConfig) -> pd.Series:
    return generate_climatology(cfg.hydrology.seasonal_shape, cfg.hydrology.mean_annual_flow_mcm)


def period_flow_traces(cfg: ScenarioConfig, period: int) -> list[pd.Series]:
    """One 12-month trace per simulated year of `period` (1-based), drawn
    from a climate ensemble seeded by (dynamics.seed, period) so every run
    in a room meets the same weather."""
    dyn = cfg.dynamics
    ens_cfg = cfg.hydrology.ensemble
    trend = ClimateTrend(
        name=f"period_{period}",
        mean_flow_multiplier=dyn.period_flow_multiplier[period - 1],
        timing_shift_months=0.0,
        variance_multiplier=dyn.period_variance_multiplier[period - 1],
    )
    ensemble = generate_climate_ensemble(
        _base_climatology(cfg),
        trend,
        n_years=dyn.years_per_period,
        drought_prob=ens_cfg.drought_prob,
        wet_prob=ens_cfg.wet_prob,
        seed=dyn.seed * 10 + period,
        dry_scale=ens_cfg.dry_scale,
        wet_scale=ens_cfg.wet_scale,
    )
    index = pd.period_range("2000-01", periods=12, freq="M")
    traces = []
    for year in sorted(ensemble.index.get_level_values("year").unique()):
        group = ensemble.xs(year, level="year").sort_index()
        traces.append(pd.Series(group["flow_mcm"].values, index=index))
    return traces


def period_representative_trace(cfg: ScenarioConfig, period: int, n_years: int = 3) -> pd.Series:
    """Climatology scaled by the period's flow multiplier, repeated; the
    basis for scoring the package space in that period."""
    monthly = _base_climatology(cfg) * cfg.dynamics.period_flow_multiplier[period - 1]
    index = pd.period_range("2000-01", periods=12 * n_years, freq="M")
    return pd.Series(list(monthly.values) * n_years, index=index)


def storage_cap_fraction(cfg: ScenarioConfig, level: str) -> float:
    """A storage level's live storage as a fraction of the scenario's largest level."""
    levels = next(i for i in cfg.issues.definitions if i.name == "upstream_storage_capacity").levels
    caps = {l.label: float(l.params.get("live_storage_mcm", 0.0)) for l in levels}
    top = max(caps.values()) or 1.0
    return caps[level] / top


def period_batnas(state: SystemState, cfg: ScenarioConfig) -> dict[str, float]:
    """Each party's BATNA given the system state: built storage improves A's
    fallback and worsens B's; accumulated grievance hardens B's."""
    shift = cfg.dynamics.batna_shift
    a = cfg.parties["A"].batna + shift.a_per_storage * state.storage_built
    b = (
        cfg.parties["B"].batna
        - shift.b_per_storage * state.storage_built
        + shift.b_per_grievance * min(state.grievance, 3.0)
    )
    return {"A": min(max(a, 0.0), 100.0), "B": min(max(b, 0.0), 100.0)}


def step_year(state: SystemState, package: Package, outputs, cfg: ScenarioConfig, flow_ratio: float) -> YearRecord:
    """Advance the stocks one year given that year's basin outcome.

    `flow_ratio` is the year's total flow divided by the baseline mean
    annual flow; it drives B2 (a rigid allocation suffers when the river
    departs from the flow it was written for).
    """
    dyn = cfg.dynamics
    year = state.year + 1
    shortfall = float(outputs.shortfall_fraction)

    # R1: compliance seen through a perception delay set by data exchange.
    compliance = 1.0 - shortfall
    tau = dyn.perception_delay_years[package["data_exchange"]]
    perceived = state.perceived_compliance + (compliance - state.perceived_compliance) / tau
    gap = perceived - dyn.trust.compliance_threshold
    if gap >= 0:
        d_trust_r1 = dyn.trust.build_rate * gap * (1.0 - state.trust)
    else:
        d_trust_r1 = dyn.trust.erode_rate * gap * state.trust
    trust = state.trust + d_trust_r1

    # B2: a rigid allocation written for the average river fails in dry years.
    mismatch = max(0.0, 1.0 - flow_ratio)
    b2_inflow = dyn.rigidity[package["allocation_mechanism"]] * mismatch * dyn.grievance.inflow_per_shortfall

    # B1: grievance accumulates, decays, and triggers disputes.
    grievance = state.grievance + dyn.grievance.inflow_per_shortfall * shortfall + b2_inflow
    grievance -= state.grievance / dyn.grievance.decay_years
    grievance = max(grievance, 0.0)
    dispute_fired = grievance > dyn.grievance.dispute_threshold
    b1 = 0.0
    if dispute_fired:
        level = package["dispute_mechanism"]
        resolved = grievance * dyn.dispute.resolve_fraction[level]
        cost = dyn.dispute.trust_cost[level]
        if level == "none":
            cost += dyn.trust.unresolved_grievance_cost
        grievance -= resolved
        trust -= cost
        b1 = resolved + cost
    trust = min(max(trust, 0.0), 1.0)

    # R2: completed construction, then new starts driven by leverage.
    built = state.storage_built + sum(f for y, f in state.storage_pipeline if y <= year)
    pipeline = tuple((y, f) for y, f in state.storage_pipeline if y > year)
    batnas = period_batnas(state, cfg)
    leverage = max(0.0, batnas["A"] - batnas["B"]) / 100.0
    cap = storage_cap_fraction(cfg, package["upstream_storage_capacity"])
    in_progress = sum(f for _, f in pipeline)
    start = max(0.0, cap - built - in_progress) * (0.25 + dyn.storage.leverage_build_gain * leverage)
    if start > 1e-9:
        pipeline = pipeline + ((year + dyn.storage.construction_delay_years, start),)
    built = min(max(built, 0.0), 1.0)

    new_state = SystemState(
        year=year,
        trust=trust,
        perceived_compliance=perceived,
        storage_built=built,
        storage_pipeline=pipeline,
        grievance=grievance,
        climate_flow_multiplier=state.climate_flow_multiplier,
    )
    contributions = {"R1": abs(d_trust_r1), "R2": start, "B1": b1, "B2": b2_inflow}
    return YearRecord(
        year=year,
        state=new_state,
        shortfall_fraction=shortfall,
        compliance=compliance,
        flow_ratio=flow_ratio,
        dispute_fired=dispute_fired,
        contributions=contributions,
    )


def run_period(
    state: SystemState,
    package: Package,
    settled: bool,
    period: int,
    cfg: ScenarioConfig,
    basin_config: BasinConfig,
) -> PeriodResult:
    """Simulate one treaty period year by year under `package` (the
    agreement, or the scenario's impasse package when talks failed)."""
    dyn = cfg.dynamics
    base_annual = cfg.hydrology.mean_annual_flow_mcm
    state = replace(state, climate_flow_multiplier=dyn.period_flow_multiplier[period - 1])
    key = (cfg.name, period, hydro_key(package))
    if key not in _BASIN_CACHE:
        traces = period_flow_traces(cfg, period)
        _BASIN_CACHE[key] = [(run_basin(basin_config, package, t), float(t.sum()) / base_annual) for t in traces]
    years: list[YearRecord] = []
    for outputs, flow_ratio in _BASIN_CACHE[key]:
        rec = step_year(state, package, outputs, cfg, flow_ratio=flow_ratio)
        years.append(rec)
        state = rec.state
    totals = {k: sum(y.contributions[k] for y in years) / dyn.loop_scale[k] for k in LOOPS}
    dominant = max(LOOPS, key=lambda k: (totals[k], -LOOPS.index(k)))
    return PeriodResult(
        period=period,
        package=package,
        settled=settled,
        years=years,
        end_state=state,
        dominant_loop=dominant,
        loop_totals=totals,
    )
