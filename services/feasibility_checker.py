"""Compares the estimated trip cost with the available budget."""

from __future__ import annotations

from models.trip import FeasibilityResult, FeasibilityStatus, TripCostBreakdown, classify_budget


class TripFeasibilityChecker:
    """Classifies a trip as Within Budget, Exactly Within Budget or Over Budget."""

    @staticmethod
    def classify(total_cost: int, budget: int) -> FeasibilityStatus:
        return classify_budget(total_cost, budget)

    def evaluate(self, breakdown: TripCostBreakdown, budget: int) -> FeasibilityResult:
        """Full result: status, remaining budget or shortage, and whether the emergency allowance caused the overrun."""
        total = breakdown.total
        return FeasibilityResult(
            status=self.classify(total, budget), budget=budget, total_cost=total,
            remaining=max(budget - total, 0), shortage=max(total - budget, 0),
            emergency_caused=breakdown.subtotal <= budget < total)

    @staticmethod
    def explain(result: FeasibilityResult) -> str:
        """A plain-English sentence describing the result."""
        if result.status is FeasibilityStatus.OVER_BUDGET:
            reason = (" The trip would fit without the emergency allowance, but the allowance pushes it over."
                      if result.emergency_caused else "")
            return f"The trip is PKR {result.shortage:,} over the budget.{reason}"
        if result.status is FeasibilityStatus.EXACTLY_WITHIN_BUDGET:
            return "The estimated cost is exactly equal to the budget; nothing is left over."
        return f"The trip fits the budget with PKR {result.remaining:,} to spare."
