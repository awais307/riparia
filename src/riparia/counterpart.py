"""Deterministic scripted counterpart for solo play.

The same history always produces the same response, so every solo player in
a room faces the same opponent and their runs can be compared. The rule is
short enough to show on a debrief card:

    reservation = own BATNA + margin_max * (1 - trust)
    aspiration  = best own score anywhere in the package space
    target      = reservation + (aspiration - reservation) * (1 - k/K) ** beta,
                  beta = 0.5 + 1.5 * trust, k = offers received so far, K = max offers
    accept if the offer scores >= target for me
    otherwise counter with the package that is best for the other side among
    those scoring >= target for me; when trust is low, insist on weekly or
    better data exchange and some dispute mechanism.
"""

# Import necessary libraries
from __future__ import annotations

from dataclasses import dataclass
from typing import Literal

from riparia.config_schema import CounterpartConfig
from riparia.issues import Package
from riparia.payoffs import ScoredPackage

# Custom Functions

VERIFIED_DATA = {"weekly", "daily_verified"}


@dataclass(frozen=True)
class CounterpartMove:
    kind: Literal["accept", "counter"]
    package: Package
    message: str
    target_score: float


def _other(side: str) -> str:
    return "B" if side == "A" else "A"


def required_score(
    side: str, offer_index: int, trust: float, space: list[ScoredPackage], batnas: dict[str, float], cfg: CounterpartConfig
) -> float:
    """The score the counterpart needs from the `offer_index`-th offer it receives."""
    reservation = batnas[side] + cfg.margin_max * (1.0 - trust)
    aspiration = max(sp.scores[side] for sp in space)
    reservation = min(reservation, aspiration)
    beta = 0.5 + 1.5 * trust
    progress = min(max(offer_index / cfg.max_offers, 0.0), 1.0)
    return reservation + (aspiration - reservation) * (1.0 - progress) ** beta


def _own_score(side: str, package: Package, space: list[ScoredPackage]) -> float:
    for sp in space:
        if sp.package == package:
            return sp.scores[side]
    raise ValueError("offer is not a feasible package in the scored space")


def _counter(side: str, target: float, trust: float, space: list[ScoredPackage], cfg: CounterpartConfig) -> tuple[Package, bool]:
    other = _other(side)
    candidates = [sp for sp in space if sp.scores[side] >= target]
    low_trust = trust < cfg.low_trust_threshold
    insisted = False
    if low_trust:
        verified = [
            sp
            for sp in candidates
            if sp.package["data_exchange"] in VERIFIED_DATA and sp.package["dispute_mechanism"] != "none"
        ]
        if verified:
            candidates, insisted = verified, True
    best = max(candidates, key=lambda sp: (sp.scores[other], tuple(-ord(c) for c in str(sp.package.as_tuple()))))
    return best.package, insisted


def _message(kind: str, insisted: bool, trust: float) -> str:
    if kind == "accept":
        return "We can accept this package."
    if insisted:
        return (
            f"Trust is low ({trust:.2f}). We need weekly or better data sharing and a dispute "
            "mechanism before we can agree. Here is our counter-offer."
        )
    return "This does not meet our needs yet. Here is our counter-offer."


def respond(
    side: str,
    offer: Package,
    offer_index: int,
    trust: float,
    space: list[ScoredPackage],
    batnas: dict[str, float],
    cfg: CounterpartConfig,
) -> CounterpartMove:
    """Respond, as `side`, to the `offer_index`-th (0-based) offer received this period."""
    target = required_score(side, offer_index, trust, space, batnas, cfg)
    if _own_score(side, offer, space) >= target:
        return CounterpartMove("accept", offer, _message("accept", False, trust), target)
    package, insisted = _counter(side, target, trust, space, cfg)
    return CounterpartMove("counter", package, _message("counter", insisted, trust), target)


def opening_offer(
    side: str, trust: float, space: list[ScoredPackage], batnas: dict[str, float], cfg: CounterpartConfig
) -> CounterpartMove:
    target = required_score(side, 0, trust, space, batnas, cfg)
    package, insisted = _counter(side, target, trust, space, cfg)
    msg = "Our opening offer." if not insisted else _message("counter", True, trust)
    return CounterpartMove("counter", package, msg, target)
