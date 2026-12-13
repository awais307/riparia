"""Pydantic schema for riparia scenario configuration files.

All volumes are in million cubic metres (MCM). All flow rates expressed as
monthly totals are in MCM/month unless a field name says otherwise. Monetary
values are in millions of US dollars (MUSD) per year. Months are 1-12
(calendar month numbers), independent of `water_year_start`.
"""

# Import necessary libraries
from __future__ import annotations

from typing import Any, Literal

import yaml
from pydantic import BaseModel, Field, model_validator

# Custom Functions


class TimeConfig(BaseModel):
    water_year_start: int = Field(..., ge=1, le=12)
    seasons: dict[str, list[int]]
    low_flow_season: str

    @model_validator(mode="after")
    def _low_flow_season_defined(self) -> "TimeConfig":
        if self.low_flow_season not in self.seasons:
            raise ValueError(f"low_flow_season {self.low_flow_season!r} not in seasons")
        return self


class DailyDisaggConfig(BaseModel):
    cv_low: float = Field(..., gt=0)
    cv_high: float = Field(..., gt=0)
    phi: float = Field(..., ge=0, lt=1)


class EnsembleConfig(BaseModel):
    n_years: int = Field(..., gt=0)
    drought_prob: float = Field(..., ge=0, le=1)
    wet_prob: float = Field(..., ge=0, le=1)
    seed: int
    dry_scale: float = Field(..., gt=0, lt=1)
    wet_scale: float = Field(..., gt=1)

    @model_validator(mode="after")
    def _probs_sum_to_at_most_one(self) -> "EnsembleConfig":
        if self.drought_prob + self.wet_prob > 1.0 + 1e-9:
            raise ValueError("drought_prob + wet_prob must not exceed 1")
        return self


class HydrologyConfig(BaseModel):
    mean_annual_flow_mcm: float = Field(..., gt=0)
    seasonal_shape: dict[int, float]
    tributary_inflow_fraction: float = Field(..., ge=0)
    travel_time_days: float = Field(..., ge=0)
    muskingum_x: float = Field(..., ge=0, le=0.5)
    daily_disagg: DailyDisaggConfig
    ensemble: EnsembleConfig

    @model_validator(mode="after")
    def _shape_has_twelve_months(self) -> "HydrologyConfig":
        if set(self.seasonal_shape.keys()) != set(range(1, 13)):
            raise ValueError("seasonal_shape must have exactly months 1..12")
        return self


class ReservoirConfig(BaseModel):
    name: str
    fill_months: list[int]
    release_months: list[int]
    fill_fraction: float = Field(..., gt=0, le=1)
    min_release_mcm_per_month: float = Field(..., ge=0)
    spin_up_years: int = Field(..., ge=0)
    initial_storage_fraction: float = Field(default=0.5, ge=0, le=1)
    live_storage_mcm: float | None = Field(
        default=None,
        description="Fixed live storage; None if set dynamically from an issue level (upstream reservoir).",
    )
    enabled: bool = True


class ReservoirsConfig(BaseModel):
    upstream: ReservoirConfig
    downstream: ReservoirConfig


class IssueLevelConfig(BaseModel):
    label: str
    params: dict[str, Any] = Field(default_factory=dict)


class IssueConfig(BaseModel):
    name: str
    description: str = ""
    levels: list[IssueLevelConfig]

    @model_validator(mode="after")
    def _levels_nonempty(self) -> "IssueConfig":
        if not self.levels:
            raise ValueError(f"issue {self.name} has no levels")
        labels = [lv.label for lv in self.levels]
        if len(labels) != len(set(labels)):
            raise ValueError(f"issue {self.name} has duplicate level labels")
        return self


class IssuesConfig(BaseModel):
    definitions: list[IssueConfig]
    forbidden_combinations: list[dict[str, str]] = Field(default_factory=list)


class OutcomeTermConfig(BaseModel):
    source: str
    norm_min: float
    norm_max: float
    invert: bool = False

    @model_validator(mode="after")
    def _range_valid(self) -> "OutcomeTermConfig":
        if self.norm_max <= self.norm_min:
            raise ValueError("norm_max must exceed norm_min")
        return self


class PartyConfig(BaseModel):
    name: str
    batna: float = Field(..., ge=0, le=100)
    weights: dict[str, float]
    issue_scores: dict[str, dict[str, float]]
    outcome_terms: dict[str, OutcomeTermConfig] = Field(default_factory=dict)

    @model_validator(mode="after")
    def _weights_sum_to_one(self) -> "PartyConfig":
        total = sum(self.weights.values())
        if abs(total - 1.0) > 1e-6:
            raise ValueError(f"party {self.name} weights sum to {total}, must sum to 1.0")
        expected_keys = set(self.issue_scores.keys()) | set(self.outcome_terms.keys())
        if set(self.weights.keys()) != expected_keys:
            raise ValueError(
                f"party {self.name} weight keys {set(self.weights.keys())} do not match "
                f"issue_scores/outcome_terms keys {expected_keys}"
            )
        return self


class DemandConfig(BaseModel):
    """Monthly shape only -- annual totals are derived from `agriculture`
    (command area x crop-mix-blended water use), not configured separately,
    so a party's irrigation/consumptive demand target always matches the
    same crop economics used to score its agricultural outcome terms."""

    b_irrigation_shape: dict[int, float]
    a_consumptive_shape: dict[int, float]

    @model_validator(mode="after")
    def _shapes_have_twelve_months(self) -> "DemandConfig":
        for name in ("b_irrigation_shape", "a_consumptive_shape"):
            if set(getattr(self, name).keys()) != set(range(1, 13)):
                raise ValueError(f"{name} must have exactly months 1..12")
        return self


class CropProfileConfig(BaseModel):
    label: str
    water_use_mcm_per_1000ha: float = Field(..., gt=0)
    income_musd_per_1000ha: float = Field(..., ge=0)
    labor_persondays_per_1000ha: float = Field(..., ge=0)


class PartyAgricultureConfig(BaseModel):
    crop_areas_1000ha: dict[str, float]

    @model_validator(mode="after")
    def _areas_non_negative(self) -> "PartyAgricultureConfig":
        for name, area in self.crop_areas_1000ha.items():
            if area < 0:
                raise ValueError(f"crop area for {name!r} must be >= 0, got {area}")
        return self


class AgricultureConfig(BaseModel):
    crops: dict[str, CropProfileConfig]
    parties: dict[Literal["A", "B"], PartyAgricultureConfig]

    @model_validator(mode="after")
    def _party_crop_areas_reference_known_crops(self) -> "AgricultureConfig":
        for party, party_cfg in self.parties.items():
            unknown = set(party_cfg.crop_areas_1000ha.keys()) - set(self.crops.keys())
            if unknown:
                raise ValueError(f"party {party} references undefined crops {unknown}")
        return self


class BasinConfig(BaseModel):
    reservoirs: ReservoirsConfig
    demand: DemandConfig
    agriculture: AgricultureConfig


class CaseStudyConfig(BaseModel):
    """A well-cited historical dispute, loadable as opening positions in the
    Negotiate tab: "could these real positions have been resolved by
    bilateral negotiation, using this tool's ZOPA/frontier apparatus,
    instead of the third-party adjudication that actually happened?" See
    docs/METHODOLOGY.md for citation discipline; `summary`/`historical_outcome`
    must name their sources inline (organisation + year), not just assert facts."""

    name: str
    summary: str
    party_a_opening: dict[str, str]
    party_b_opening: dict[str, str]
    historical_outcome: str


class TrustDynamicsConfig(BaseModel):
    build_rate: float = Field(..., ge=0)
    erode_rate: float = Field(..., ge=0)
    compliance_threshold: float = Field(..., ge=0, le=1)
    unresolved_grievance_cost: float = Field(..., ge=0)


class GrievanceDynamicsConfig(BaseModel):
    inflow_per_shortfall: float = Field(..., ge=0)
    decay_years: float = Field(..., gt=0)
    dispute_threshold: float = Field(..., gt=0)


class DisputeDynamicsConfig(BaseModel):
    resolve_fraction: dict[str, float]
    trust_cost: dict[str, float]


class StorageDynamicsConfig(BaseModel):
    construction_delay_years: int = Field(default=4, ge=0)
    leverage_build_gain: float = Field(..., ge=0)


class BatnaShiftConfig(BaseModel):
    a_per_storage: float
    b_per_storage: float
    b_per_grievance: float


class CounterpartConfig(BaseModel):
    max_offers: int = Field(default=6, ge=1)
    margin_max: float = Field(default=15.0, ge=0)
    low_trust_threshold: float = Field(default=0.4, ge=0, le=1)


class InitialStateConfig(BaseModel):
    trust: float = Field(default=0.6, ge=0, le=1)
    storage_fraction: float = Field(default=0.2, ge=0, le=1)
    grievance: float = Field(default=0.2, ge=0)


class DynamicsConfig(BaseModel):
    """Treaty-system dynamics across negotiation periods: stocks (trust,
    built upstream storage, downstream grievance) and exogenous climate
    drift. All values are illustrative and uncalibrated -- see
    LIMITATIONS.md "Treaty dynamics"."""

    n_periods: int = Field(default=3, ge=1)
    years_per_period: int = Field(default=10, ge=1)
    seed: int
    initial: InitialStateConfig = Field(default_factory=InitialStateConfig)
    period_flow_multiplier: list[float]
    period_variance_multiplier: list[float]
    perception_delay_years: dict[str, float]
    trust: TrustDynamicsConfig
    grievance: GrievanceDynamicsConfig
    dispute: DisputeDynamicsConfig
    storage: StorageDynamicsConfig
    rigidity: dict[str, float]
    batna_shift: BatnaShiftConfig
    counterpart: CounterpartConfig = Field(default_factory=CounterpartConfig)
    loop_scale: dict[str, float] = Field(default_factory=lambda: {"R1": 1.0, "R2": 1.0, "B1": 1.0, "B2": 1.0})
    impasse_package: dict[str, str]

    @model_validator(mode="after")
    def _period_lists_match(self) -> "DynamicsConfig":
        for name in ("period_flow_multiplier", "period_variance_multiplier"):
            if len(getattr(self, name)) != self.n_periods:
                raise ValueError(f"{name} must have n_periods={self.n_periods} entries")
        if set(self.loop_scale) != {"R1", "R2", "B1", "B2"}:
            raise ValueError("loop_scale must have keys R1, R2, B1, B2")
        return self


class QuizItemConfig(BaseModel):
    id: str
    concept: str
    prompt: str
    options: list[str] = Field(..., min_length=2)
    correct: int

    @model_validator(mode="after")
    def _correct_in_range(self) -> "QuizItemConfig":
        if not 0 <= self.correct < len(self.options):
            raise ValueError(f"quiz item {self.id}: correct index {self.correct} out of range")
        return self


class QuizConfig(BaseModel):
    items: list[QuizItemConfig] = Field(..., min_length=1)


class ScenarioConfig(BaseModel):
    name: str
    description: str = ""
    factsheet: str = ""
    """Optional background reading shown in the app's Brief tab: real-world
    context (treaty history, structure, challenges) for a scenario framed
    around a specific basin. Empty for fully generic scenarios."""
    default_party_names: dict[Literal["A", "B"], str] | None = None
    """Optional suggested display names (e.g. real country names) seeded
    into the facilitator app's party-name inputs. None keeps the generic
    "Country A" / "Country B" defaults."""
    case_studies: list[CaseStudyConfig] = Field(default_factory=list)
    """Optional well-cited historical disputes, loadable as opening
    negotiating positions -- see CaseStudyConfig."""
    time: TimeConfig
    hydrology: HydrologyConfig
    basin: BasinConfig
    issues: IssuesConfig
    parties: dict[Literal["A", "B"], PartyConfig]
    dynamics: DynamicsConfig
    quiz: QuizConfig

    @model_validator(mode="after")
    def _dynamics_match_issues(self) -> "ScenarioConfig":
        levels = {d.name: [l.label for l in d.levels] for d in self.issues.definitions}
        dyn = self.dynamics

        def check(name: str, keys, issue: str) -> None:
            if issue not in levels:
                raise ValueError(f"dynamics.{name} needs issue {issue!r}")
            if set(keys) != set(levels[issue]):
                raise ValueError(f"dynamics.{name} keys {set(keys)} must equal {issue} levels {set(levels[issue])}")

        check("perception_delay_years", dyn.perception_delay_years, "data_exchange")
        check("rigidity", dyn.rigidity, "allocation_mechanism")
        check("dispute.resolve_fraction", dyn.dispute.resolve_fraction, "dispute_mechanism")
        check("dispute.trust_cost", dyn.dispute.trust_cost, "dispute_mechanism")

        imp = dyn.impasse_package
        if set(imp) != set(levels):
            raise ValueError("dynamics.impasse_package must select every issue")
        for issue, label in imp.items():
            if label not in levels[issue]:
                raise ValueError(f"dynamics.impasse_package: {label!r} is not a level of {issue}")
        for combo in self.issues.forbidden_combinations:
            if all(imp.get(k) == v for k, v in combo.items()):
                raise ValueError("dynamics.impasse_package is a forbidden combination")
        return self


def load_config(path: str) -> ScenarioConfig:
    """Load and validate a scenario YAML file."""
    with open(path, "r") as f:
        raw = yaml.safe_load(f)
    return ScenarioConfig.model_validate(raw)
