"""Finds and ranks alternatives for a trip that is over budget.

Every alternative is a COMPLETE plan that was recalculated from the destination data and checked
against the budget. Nothing is hard-coded: if an option does not fit the budget, it is never returned.
"""

from __future__ import annotations

from collections import namedtuple
from dataclasses import dataclass, field
from typing import Optional

from models.destination import Destination
from models.trip import FeasibilityStatus, TripPlan, TripRequest
from services.plan_factory import TripPlanFactory
from utils.validators import ACCOMMODATION_TYPES, TRANSPORT_MODES, ValidationError

# Structured records returned by the optimizer.
BudgetIncrease = namedtuple("BudgetIncrease", ["minimum_required", "additional_needed"])
DurationOption = namedtuple("DurationOption", ["days", "nights", "plan"])
Alternative = namedtuple("Alternative", ["kind", "description", "plan", "score"])

# How much each factor counts when alternatives are ranked (they add up to 100).
RANKING_WEIGHTS = {"travellers": 30, "days": 25, "destination": 20, "preferences": 10, "remaining": 15}


@dataclass
class OptimizationReport:
    """Everything the optimizer found for one plan."""
    plan: TripPlan
    shortage: int
    budget_increase: Optional[BudgetIncrease]
    max_travellers: Optional[int]
    traveller_plan: Optional[TripPlan]
    duration_options: list = field(default_factory=list)
    destination_options: list = field(default_factory=list)
    preference_options: list = field(default_factory=list)
    ranked: list = field(default_factory=list)
    notes: list = field(default_factory=list)


class TripOptimizer:
    """Calculates ways to make an over-budget trip affordable and compares them."""

    def __init__(self, destinations: dict, factory: TripPlanFactory):
        self._destinations = destinations
        self._factory = factory

    # ---------------------------------------------------------------- helpers
    def _try_plan(self, destination: Destination, request: TripRequest, **kwargs) -> Optional[TripPlan]:
        """Build a plan; return it only if it is valid AND fits the budget."""
        try:
            plan = self._factory.create_plan(destination, request, **kwargs)
        except ValidationError:
            return None
        return plan if plan.feasibility.status is not FeasibilityStatus.OVER_BUDGET else None

    def _destination_of(self, plan: TripPlan) -> Destination:
        return self._destinations[plan.destination]

    # ---------------------------------------------------------------- 1. increase budget
    def budget_increase(self, plan: TripPlan) -> BudgetIncrease:
        """The minimum budget that makes this exact plan affordable, and how much more that is."""
        return BudgetIncrease(plan.breakdown.total, plan.feasibility.shortage)

    # ---------------------------------------------------------------- 2. reduce travellers
    def max_affordable_travellers(self, plan: TripPlan, upper_limit: Optional[int] = None):
        """Largest number of travellers (up to ``upper_limit``) whose recalculated cost fits the budget."""
        destination = self._destination_of(plan)
        limit = plan.request.travellers if upper_limit is None else upper_limit
        for count in range(limit, 0, -1):
            candidate = self._try_plan(destination, plan.request.with_changes(travellers=count),
                                       transport_mode=plan.transport_mode,
                                       accommodation_type=plan.accommodation_type)
            if candidate is not None:
                return count, candidate
        return None

    # ---------------------------------------------------------------- 3. reduce duration
    def feasible_durations(self, plan: TripPlan) -> list:
        """All shorter (days, nights) combinations that fit the budget, longest first."""
        destination = self._destination_of(plan)
        request = plan.request
        options = []
        for days in range(request.days, 0, -1):
            for nights in range(min(request.nights, days), -1, -1):
                if (days, nights) == (request.days, request.nights):
                    continue
                candidate = self._try_plan(destination, request.with_changes(days=days, nights=nights),
                                           transport_mode=plan.transport_mode,
                                           accommodation_type=plan.accommodation_type)
                if candidate is not None:
                    options.append(DurationOption(days, nights, candidate))
        return options

    # ---------------------------------------------------------------- 4. change destination
    def destination_alternatives(self, plan: TripPlan) -> list:
        """Other destinations that fit the budget with the same travellers, days, nights and category."""
        results = []
        for name in sorted(self._destinations):
            if name == plan.destination:
                continue
            request = plan.request.with_changes(destination=name)
            candidate = self._try_plan(self._destinations[name], request)
            if candidate is not None:
                results.append(candidate)
        return sorted(results, key=lambda p: p.breakdown.total)

    def affordable_destinations(self, request: TripRequest) -> list:
        """Every destination (of the wanted type) whose complete cost fits the budget, cheapest first."""
        results = []
        for name in sorted(self._destinations):
            destination = self._destinations[name]
            if request.destination_type != "Any" and destination.category != request.destination_type:
                continue
            candidate = self._try_plan(destination, request.with_changes(destination=name))
            if candidate is not None:
                results.append(candidate)
        return sorted(results, key=lambda p: p.breakdown.total)

    # ---------------------------------------------------------------- 5. adjust preferences
    def preference_alternatives(self, plan: TripPlan) -> list:
        """Other transport/accommodation combinations at the same destination that fit the budget."""
        destination = self._destination_of(plan)
        results = []
        for mode in TRANSPORT_MODES:
            for accommodation in ACCOMMODATION_TYPES:
                if (mode, accommodation) == (plan.transport_mode, plan.accommodation_type):
                    continue
                if not (destination.has_transport(mode) and destination.has_accommodation(accommodation)):
                    continue
                request = plan.request.with_changes(transport_preference=mode, accommodation_preference=accommodation)
                candidate = self._try_plan(destination, request)
                if candidate is not None:
                    results.append(candidate)
        return sorted(results, key=lambda p: p.breakdown.total)

    # ---------------------------------------------------------------- 6. compare alternatives
    def _destination_match(self, original: TripPlan, alternative: TripPlan) -> float:
        if alternative.destination == original.destination:
            return 1.0
        wanted_type = original.request.destination_type
        if wanted_type != "Any" and alternative.category == wanted_type:
            return 0.7
        if alternative.category == original.category:
            return 0.5
        return 0.2

    def score(self, original: TripPlan, alternative: TripPlan) -> float:
        """Weighted score from 0 to 100: higher means closer to what the traveller asked for."""
        o, a = original.request, alternative.request
        preference_match = (0.5 * (alternative.transport_mode == original.transport_mode)
                            + 0.5 * (alternative.accommodation_type == original.accommodation_type))
        components = {
            "travellers": min(a.travellers / o.travellers, 1.0),
            # Days count most; nights are included so "4 days, 0 nights" does not beat "4 days, 2 nights".
            "days": 0.7 * min(a.days / o.days, 1.0)
                    + 0.3 * (min(a.nights / o.nights, 1.0) if o.nights else 1.0),
            "destination": self._destination_match(original, alternative),
            "preferences": preference_match,
            "remaining": alternative.feasibility.remaining / alternative.request.budget,
        }
        return round(sum(RANKING_WEIGHTS[name] * value for name, value in components.items()), 2)

    def rank_alternatives(self, original: TripPlan, candidates: list) -> list:
        """Sort (kind, description, plan) candidates by score, then by lower cost."""
        scored = [Alternative(kind, description, plan, self.score(original, plan))
                  for kind, description, plan in candidates]
        return sorted(scored, key=lambda alt: (-alt.score, alt.plan.breakdown.total, alt.description))

    # ---------------------------------------------------------------- full analysis
    def analyse(self, plan: TripPlan) -> OptimizationReport:
        """Run every optimization for a plan and return one report."""
        shortage = plan.feasibility.shortage
        report = OptimizationReport(plan, shortage, None, None, None)
        if plan.feasibility.status is not FeasibilityStatus.OVER_BUDGET:
            report.notes.append("The plan already fits the budget, so no alternatives are needed.")
            return report

        report.budget_increase = self.budget_increase(plan)
        if plan.feasibility.emergency_caused:
            report.notes.append("Without the emergency allowance this trip would fit the budget; "
                                "the allowance is what pushes it over.")

        smaller = self.max_affordable_travellers(plan, plan.request.travellers - 1)
        if smaller:
            report.max_travellers, report.traveller_plan = smaller
        else:
            report.notes.append("The budget is not enough for even one traveller on this plan.")

        report.duration_options = self.feasible_durations(plan)
        if not report.duration_options:
            report.notes.append("Even the shortest practical trip (1 day, 0 nights) is not affordable.")

        report.destination_options = self.destination_alternatives(plan)
        if not report.destination_options:
            report.notes.append("No other destination fits the budget with the same travellers and duration.")
        report.preference_options = self.preference_alternatives(plan)

        candidates = []
        if report.traveller_plan:
            candidates.append(("Reduce travellers", f"{report.max_travellers} traveller(s) instead of "
                               f"{plan.request.travellers}", report.traveller_plan))
        for option in report.duration_options[:3]:
            candidates.append(("Reduce duration", f"{option.days} day(s) / {option.nights} night(s)", option.plan))
        for alternative in report.destination_options[:5]:
            candidates.append(("Change destination", f"Go to {alternative.destination}", alternative))
        for alternative in report.preference_options[:3]:
            candidates.append(("Adjust preferences", f"{alternative.transport_mode} + {alternative.accommodation_type}",
                               alternative))
        report.ranked = self.rank_alternatives(plan, candidates)[:8]
        return report
