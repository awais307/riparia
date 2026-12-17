"""Multi-period treaty game: the unit one participant (solo) or one pair plays.

Each period the parties exchange whole-package offers until one is accepted
or both have used `max_offers`; the agreed package (or the scenario's
impasse package) then runs through `dynamics.run_period`, and the stocks
carry into the next period, shifting BATNAs and the counterpart's stance.

Persistence is by replay: `to_dict` stores the human actions only, and
`from_dict` replays them. Everything downstream (counterpart, weather,
dynamics) is deterministic, so the replayed game is identical.
"""

# Import necessary libraries
from __future__ import annotations

from dataclasses import dataclass, field
from enum import Enum

from riparia import counterpart
from riparia.config_schema import ScenarioConfig
from riparia.dynamics import PeriodResult, SystemState, initial_state, period_batnas, period_representative_trace, run_period
from riparia.frontier import efficiency_loss, kalai_smorodinsky, nash_solution, pareto_frontier, post_settlement_search
from riparia.issues import Package, enumerate_packages, load_issues
from riparia.payoffs import ScoredPackage, load_value_functions
from riparia.scoring import score_space
from riparia.system import BasinConfig

# Custom Functions


class Mode(str, Enum):
    PAIR = "pair"
    SOLO = "solo"


class GameStatus(str, Enum):
    NEGOTIATING = "negotiating"
    PERIOD_DONE = "period_done"
    FINISHED = "finished"


class GameError(Exception):
    code = "game_error"


class StaleOffer(GameError):
    code = "stale_offer"


class NotYourTurn(GameError):
    code = "not_your_turn"


class GameOver(GameError):
    code = "game_over"


class BadPackage(GameError, ValueError):
    code = "bad_package"


@dataclass
class OfferRecord:
    period: int
    index: int
    party: str
    package: Package
    scores: dict[str, float]
    message: str = ""


@dataclass
class _PeriodSpace:
    space: list[ScoredPackage]
    by_key: dict[tuple, ScoredPackage]
    frontier: list[ScoredPackage]


_SPACE_CACHE: dict[tuple[str, int], _PeriodSpace] = {}
_WORLD_CACHE: dict[str, tuple] = {}


def _world(cfg: ScenarioConfig):
    if cfg.name not in _WORLD_CACHE:
        issues = load_issues(cfg.issues)
        _WORLD_CACHE[cfg.name] = (issues, BasinConfig.from_scenario(cfg, issues), load_value_functions(cfg))
    return _WORLD_CACHE[cfg.name]


def period_space(cfg: ScenarioConfig, period: int) -> _PeriodSpace:
    """The scored package space for a period (shared by every run in a room)."""
    key = (cfg.name, period)
    if key not in _SPACE_CACHE:
        issues, basin, vfs = _world(cfg)
        space = score_space(
            enumerate_packages(issues, cfg.issues.forbidden_combinations),
            basin,
            period_representative_trace(cfg, period),
            vfs,
        )
        _SPACE_CACHE[key] = _PeriodSpace(space, {sp.package.as_tuple(): sp for sp in space}, pareto_frontier(space))
    return _SPACE_CACHE[key]


def period_story(result: PeriodResult, start: SystemState) -> str:
    """One or two plain sentences explaining why the dominant loop dominated."""
    pkg, end = result.package, result.end_state
    lev = lambda name: pkg[name].replace("_", " ")  # noqa: E731
    deal = "the agreement" if result.settled else "the no-deal outcome"
    disputes = sum(1 for y in result.years if y.dispute_fired)
    dry = sum(1 for y in result.years if y.flow_ratio < 0.8)
    if result.dominant_loop == "R1":
        direction = "rose" if end.trust >= start.trust else "fell"
        return (
            f"Trust {direction} from {start.trust:.2f} to {end.trust:.2f}. Under {deal}, "
            f"{lev('data_exchange')} data exchange set how quickly each side saw the other's compliance."
        )
    if result.dominant_loop == "R2":
        return (
            f"Upstream storage went from {start.storage_built:.0%} to {end.storage_built:.0%} built, with more under way; "
            f"a {lev('upstream_storage_capacity')} storage cap gave A room to build and strengthened its fallback."
        )
    if result.dominant_loop == "B1":
        if pkg["dispute_mechanism"] == "none":
            return f"Shortfalls built grievance; with no dispute mechanism it festered ({disputes} flare-up(s)) and eroded trust."
        return f"Shortfalls built grievance until {disputes} dispute(s) fired; {lev('dispute_mechanism')} resolved them at a cost in trust."
    return (
        f"{dry} dry year(s) hit a {lev('allocation_mechanism')} allocation; the more rigid the allocation, "
        "the more low flow turned into grievance and pressure to renegotiate."
    )


def _other(side: str) -> str:
    return "B" if side == "A" else "A"


def _pt(sp: ScoredPackage) -> dict:
    return {"package": dict(sp.package.selections), "scores": dict(sp.scores)}


@dataclass
class TreatyGame:
    cfg: ScenarioConfig
    mode: Mode
    human_sides: tuple[str, ...]
    period: int = 1
    status: GameStatus = GameStatus.NEGOTIATING
    state: SystemState | None = None
    history: list[PeriodResult] = field(default_factory=list)
    offers: list[OfferRecord] = field(default_factory=list)
    analytics: dict[int, dict] = field(default_factory=dict)
    zopa_by_period: dict[int, int] = field(default_factory=dict)
    actions: list[list] = field(default_factory=list)
    initial_mode: Mode | None = None
    initial_sides: tuple[str, ...] = ()
    replay_error: dict | None = None

    # ---- construction -------------------------------------------------
    @classmethod
    def new(cls, cfg: ScenarioConfig, mode: Mode, human_sides: tuple[str, ...]) -> "TreatyGame":
        mode = Mode(mode)
        sides = tuple(human_sides)
        if mode == Mode.PAIR and set(sides) != {"A", "B"}:
            raise ValueError("pair mode needs human_sides ('A', 'B')")
        if mode == Mode.SOLO and (len(sides) != 1 or sides[0] not in ("A", "B")):
            raise ValueError("solo mode needs exactly one human side")
        game = cls(cfg=cfg, mode=mode, human_sides=sides, state=initial_state(cfg), initial_mode=mode, initial_sides=sides)
        game._begin_period()
        return game

    @property
    def counterpart_side(self) -> str | None:
        return _other(self.human_sides[0]) if self.mode == Mode.SOLO else None

    def _begin_period(self) -> None:
        self.zopa_by_period[self.period] = self.zopa_size()
        if self.counterpart_side == "A":
            move = counterpart.opening_offer("A", self.state.trust, self.space(), self.batnas(), self.cfg.dynamics.counterpart)
            self._record("A", move.package, move.message)

    # ---- queries ------------------------------------------------------
    def space(self) -> list[ScoredPackage]:
        return period_space(self.cfg, self.period).space

    def batnas(self) -> dict[str, float]:
        return period_batnas(self.state, self.cfg)

    def zopa_size(self) -> int:
        b = self.batnas()
        return sum(1 for sp in self.space() if sp.scores["A"] >= b["A"] and sp.scores["B"] >= b["B"])

    def period_offers(self) -> list[OfferRecord]:
        return [o for o in self.offers if o.period == self.period]

    def turn(self) -> str:
        offers = self.period_offers()
        return "A" if not offers else _other(offers[-1].party)

    def _scored(self, package: Package) -> ScoredPackage:
        sp = period_space(self.cfg, self.period).by_key.get(package.as_tuple())
        if sp is None:
            raise BadPackage("package is incomplete or infeasible")
        return sp

    def preview(self, side: str, package: Package) -> float:
        """`side`'s own score for a package in the current period (no state change)."""
        return self._scored(package).scores[side]

    # ---- actions ------------------------------------------------------
    def _check_negotiating(self) -> None:
        if self.status == GameStatus.FINISHED:
            raise GameOver("the game is finished")
        if self.status != GameStatus.NEGOTIATING:
            raise StaleOffer("this period is over")

    def _record(self, party: str, package: Package, message: str = "") -> OfferRecord:
        sp = self._scored(package)
        rec = OfferRecord(self.period, len(self.period_offers()), party, package, dict(sp.scores), message)
        self.offers.append(rec)
        return rec

    def submit_offer(self, party: str, package: Package) -> list[OfferRecord]:
        self._check_negotiating()
        if party not in self.human_sides or party != self.turn():
            raise NotYourTurn(f"it is {self.turn()}'s turn")
        self._scored(package)
        self.actions.append(["offer", party, dict(package.selections)])
        new = [self._record(party, package)]
        if self.counterpart_side:
            k = sum(1 for o in self.period_offers() if o.party == party) - 1
            move = counterpart.respond(
                self.counterpart_side, package, k, self.state.trust, self.space(), self.batnas(), self.cfg.dynamics.counterpart
            )
            if move.kind == "accept":
                self._finish_period(package, settled=True, accepted_message=move.message)
                return new
            new.append(self._record(self.counterpart_side, move.package, move.message))
        self._maybe_impasse()
        return new

    def accept(self, party: str, offer_index: int) -> PeriodResult:
        self._check_negotiating()
        offers = self.period_offers()
        if party not in self.human_sides:
            raise NotYourTurn("not your side")
        if not offers or offer_index != offers[-1].index or offers[-1].party == party:
            raise StaleOffer("you can only accept the other side's latest offer")
        self.actions.append(["accept", party, offer_index])
        return self._finish_period(offers[-1].package, settled=True)

    def declare_impasse(self) -> PeriodResult:
        self._check_negotiating()
        self.actions.append(["impasse"])
        return self._impasse()

    def _impasse(self) -> PeriodResult:
        return self._finish_period(Package(selections=dict(self.cfg.dynamics.impasse_package)), settled=False)

    def _maybe_impasse(self) -> None:
        k = self.cfg.dynamics.counterpart.max_offers
        offers = self.period_offers()
        if all(sum(1 for o in offers if o.party == s) >= k for s in ("A", "B")):
            self._impasse()

    def _finish_period(self, package: Package, settled: bool, accepted_message: str = "") -> PeriodResult:
        _, basin, _ = _world(self.cfg)
        batnas = self.batnas()
        trust_at_start = self.state.trust
        result = run_period(self.state, package, settled, self.period, self.cfg, basin)
        ps = period_space(self.cfg, self.period)
        a = {
            "batnas": batnas,
            "trust_at_start": trust_at_start,
            "frontier": [[sp.scores["A"], sp.scores["B"]] for sp in ps.frontier],
            "nash": _pt(nash_solution(ps.frontier, batnas)),
            "kalai_smorodinsky": _pt(kalai_smorodinsky(ps.frontier, batnas)),
            "agreement": None,
            "efficiency_loss": None,
            "pss": [],
            "accepted_message": accepted_message,
        }
        if settled:
            agreed = self._scored(package)
            loss = efficiency_loss(agreed, ps.frontier)
            a["agreement"] = _pt(agreed)
            a["efficiency_loss"] = {"joint_score_shortfall": loss.joint_score_shortfall, "foregone_gain": loss.foregone_gain}
            a["pss"] = [_pt(sp) for sp in post_settlement_search(agreed, ps.space)[:3]]
        self.analytics[self.period] = a
        self.history.append(result)
        self.state = result.end_state
        self.status = GameStatus.FINISHED if self.period >= self.cfg.dynamics.n_periods else GameStatus.PERIOD_DONE
        return result

    def next_period(self) -> None:
        if self.status == GameStatus.FINISHED:
            return
        if self.status != GameStatus.PERIOD_DONE:
            raise StaleOffer("the current period is still being negotiated")
        self.actions.append(["next"])
        self.period += 1
        self.status = GameStatus.NEGOTIATING
        self._begin_period()

    def convert_to_solo(self, keep_side: str) -> None:
        """A pair partner left: the scripted counterpart takes the other side
        from here on, answering a pending offer at once."""
        if self.mode != Mode.PAIR or keep_side not in ("A", "B"):
            raise GameError("only a pair game can be converted, keeping side A or B")
        self.actions.append(["to_solo", keep_side])
        self.mode = Mode.SOLO
        self.human_sides = (keep_side,)
        if self.status == GameStatus.NEGOTIATING and self.turn() == self.counterpart_side:
            offers = self.period_offers()
            trust, space, batnas, ccfg = self.state.trust, self.space(), self.batnas(), self.cfg.dynamics.counterpart
            if not offers:
                move = counterpart.opening_offer(self.counterpart_side, trust, space, batnas, ccfg)
                self._record(self.counterpart_side, move.package, move.message)
                return
            k = sum(1 for o in offers if o.party == keep_side) - 1
            move = counterpart.respond(self.counterpart_side, offers[-1].package, k, trust, space, batnas, ccfg)
            if move.kind == "accept":
                self._finish_period(offers[-1].package, settled=True, accepted_message=move.message)
            else:
                self._record(self.counterpart_side, move.package, move.message)
                self._maybe_impasse()

    # ---- views --------------------------------------------------------
    def _visible(self, viewer: str | None) -> set[str]:
        if viewer is None or self.status == GameStatus.FINISHED:
            return {"A", "B"}
        return {viewer}

    def snapshot(self, viewer: str | None) -> dict:
        vis = self._visible(viewer)
        finished = self.status == GameStatus.FINISHED

        def filt(scores: dict[str, float]) -> dict[str, float]:
            return {k: v for k, v in scores.items() if k in vis}

        series = []
        for res in self.history:
            for y in res.years:
                series.append(
                    {
                        "year": y.year,
                        "trust": y.state.trust,
                        "storage": y.state.storage_built,
                        "grievance": y.state.grievance,
                        "flow_ratio": y.flow_ratio,
                        "dispute": y.dispute_fired,
                    }
                )
        periods = []
        starts = [initial_state(self.cfg)] + [r.end_state for r in self.history]
        for res in self.history:
            a = self.analytics[res.period]
            entry = {
                "period": res.period,
                "settled": res.settled,
                "package": dict(res.package.selections),
                "agreement": None
                if a["agreement"] is None
                else {"package": a["agreement"]["package"], "scores": filt(a["agreement"]["scores"])},
                "dominant_loop": res.dominant_loop,
                "loop_totals": dict(res.loop_totals),
                "end_state": res.end_state.to_dict(),
                "story": period_story(res, starts[res.period - 1]),
            }
            if finished or viewer is None:
                entry.update(
                    {
                        "batnas": a["batnas"],
                        "trust_at_start": a["trust_at_start"],
                        "frontier": a["frontier"],
                        "nash": a["nash"],
                        "kalai_smorodinsky": a["kalai_smorodinsky"],
                        "efficiency_loss": a["efficiency_loss"],
                        "pss": a["pss"],
                    }
                )
            periods.append(entry)
        issues = [
            {"name": d.name, "description": d.description, "levels": [l.label for l in d.levels]}
            for d in self.cfg.issues.definitions
        ]
        return {
            "mode": self.mode.value,
            "human_sides": list(self.human_sides),
            "counterpart_side": self.counterpart_side,
            "viewer": viewer,
            "period": self.period,
            "n_periods": self.cfg.dynamics.n_periods,
            "years_per_period": self.cfg.dynamics.years_per_period,
            "status": self.status.value,
            "turn": self.turn() if self.status == GameStatus.NEGOTIATING else None,
            "max_offers": self.cfg.dynamics.counterpart.max_offers,
            "issues": issues,
            "stocks": self.state.to_dict(),
            "series": series,
            "dry_years": [p["year"] for p in series if p["flow_ratio"] < 0.8],
            "batnas": filt(self.batnas()),
            "batnas_prev": filt(self.analytics[self.period - 1]["batnas"]) if self.period > 1 else None,
            "zopa_size": self.zopa_by_period.get(self.period, self.zopa_size()),
            "zopa_size_prev": self.zopa_by_period.get(self.period - 1),
            "offers": [
                {"index": o.index, "party": o.party, "package": dict(o.package.selections), "scores": filt(o.scores), "message": o.message}
                for o in self.period_offers()
            ],
            "periods": periods,
        }

    # ---- persistence --------------------------------------------------
    def to_dict(self) -> dict:
        return {
            "mode": (self.initial_mode or self.mode).value,
            "human_sides": list(self.initial_sides or self.human_sides),
            "actions": [list(a) for a in self.actions],
        }

    @classmethod
    def from_dict(cls, cfg: ScenarioConfig, d: dict, strict: bool = True) -> "TreatyGame":
        """Rebuild a game by replaying its human actions. With strict=False,
        replay stops at the first action that no longer applies (e.g. the
        scenario was edited between deploys) and `replay_error` records it."""
        game = cls.new(cfg, Mode(d["mode"]), tuple(d["human_sides"]))
        for i, action in enumerate(d["actions"]):
            try:
                game._apply(action)
            except (GameError, ValueError, IndexError) as e:
                if strict:
                    raise
                game.replay_error = {"index": i, "action": action, "error": str(e)}
                break
        return game

    def _apply(self, action: list) -> None:
        kind = action[0]
        if kind == "offer":
            self.submit_offer(action[1], Package(selections=dict(action[2])))
        elif kind == "accept":
            self.accept(action[1], int(action[2]))
        elif kind == "impasse":
            self.declare_impasse()
        elif kind == "next":
            self.next_period()
        elif kind == "to_solo":
            self.convert_to_solo(action[1])
        else:
            raise ValueError(f"unknown action {kind!r}")
