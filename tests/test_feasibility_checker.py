"""Tests for Within Budget / Exactly Within Budget / Over Budget classification."""

import pytest

from models.trip import FeasibilityStatus, TripCostBreakdown, TripRequest, classify_budget

TOTAL = 53_240      # total cost of the request_4 fixture (see conftest.py)


class TestBoundaries:
    @pytest.mark.parametrize("budget, status, remaining, shortage", [
        (TOTAL, FeasibilityStatus.EXACTLY_WITHIN_BUDGET, 0, 0),        # exactly equal
        (TOTAL + 1, FeasibilityStatus.WITHIN_BUDGET, 1, 0),            # PKR 1 above the cost
        (TOTAL - 1, FeasibilityStatus.OVER_BUDGET, 0, 1),              # PKR 1 below the cost
        (TOTAL + 50_000, FeasibilityStatus.WITHIN_BUDGET, 50_000, 0),
        (1_000, FeasibilityStatus.OVER_BUDGET, 0, TOTAL - 1_000),
    ])
    def test_status_remaining_and_shortage(self, factory, destinations, request_4, budget, status, remaining, shortage):
        plan = factory.create_plan(destinations["Testville"], request_4.with_changes(budget=budget))
        assert plan.breakdown.total == TOTAL
        assert plan.feasibility.status is status
        assert plan.feasibility.remaining == remaining
        assert plan.feasibility.shortage == shortage

    @pytest.mark.parametrize("total, budget, expected", [
        (100, 101, FeasibilityStatus.WITHIN_BUDGET), (100, 100, FeasibilityStatus.EXACTLY_WITHIN_BUDGET),
        (100, 99, FeasibilityStatus.OVER_BUDGET), (1, 10**9, FeasibilityStatus.WITHIN_BUDGET)])
    def test_classify(self, checker, total, budget, expected):
        assert checker.classify(total, budget) is expected
        assert classify_budget(total, budget) is expected

    def test_status_labels_match_the_assignment(self):
        assert FeasibilityStatus.WITHIN_BUDGET.value == "Within Budget"
        assert FeasibilityStatus.EXACTLY_WITHIN_BUDGET.value == "Exactly Within Budget"
        assert FeasibilityStatus.OVER_BUDGET.value == "Over Budget"


class TestEmergencyAllowance:
    def test_allowance_can_make_an_affordable_trip_unaffordable(self, factory, destinations, request_4):
        # The trip itself costs 48,400. A budget of 50,000 covers it, but 48,400 + 4,840 allowance = 53,240 does not.
        plan = factory.create_plan(destinations["Testville"], request_4.with_changes(budget=50_000))
        assert plan.breakdown.subtotal <= 50_000 < plan.breakdown.total
        assert plan.feasibility.status is FeasibilityStatus.OVER_BUDGET
        assert plan.feasibility.emergency_caused is True
        assert plan.feasibility.shortage == 3_240

    def test_allowance_is_not_blamed_when_the_trip_itself_is_too_expensive(self, factory, destinations, request_4):
        plan = factory.create_plan(destinations["Testville"], request_4.with_changes(budget=40_000))
        assert plan.feasibility.status is FeasibilityStatus.OVER_BUDGET
        assert plan.feasibility.emergency_caused is False

    def test_allowance_is_included_in_the_total(self, factory, destinations, request_4):
        plan = factory.create_plan(destinations["Testville"], request_4)
        assert plan.breakdown.total == plan.breakdown.subtotal + plan.breakdown.emergency_allowance


class TestExplanations:
    def test_over_budget_explanation_states_the_shortage(self, checker, factory, destinations, request_4):
        plan = factory.create_plan(destinations["Testville"], request_4.with_changes(budget=40_000))
        assert "PKR 13,240 over the budget" in checker.explain(plan.feasibility)

    def test_exact_budget_explanation(self, checker, factory, destinations, request_4):
        plan = factory.create_plan(destinations["Testville"], request_4.with_changes(budget=TOTAL))
        assert "exactly equal" in checker.explain(plan.feasibility)

    def test_within_budget_explanation_states_the_remaining_amount(self, checker, factory, destinations, request_4):
        plan = factory.create_plan(destinations["Testville"], request_4)
        assert "PKR 46,760 to spare" in checker.explain(plan.feasibility)


class TestBreakdownProperties:
    def test_subtotal_total_and_per_person(self, factory, destinations, request_4):
        b = factory.create_plan(destinations["Testville"], request_4).breakdown
        assert isinstance(b, TripCostBreakdown)
        assert (b.subtotal, b.total, b.cost_per_person) == (48_400, 53_240, 13_310)
