"""Tests for the optimizer: every alternative must be recalculated and must fit the budget."""

import pytest

from models.trip import FeasibilityStatus
from services.trip_optimizer import RANKING_WEIGHTS


def plan_for(factory, destinations, request, budget, name="Testville"):
    return factory.create_plan(destinations[name], request.with_changes(budget=budget, destination=name))


class TestBudgetIncrease:
    def test_minimum_budget_and_additional_amount(self, factory, destinations, optimizer, request_4):
        plan = plan_for(factory, destinations, request_4, 40_000)
        increase = optimizer.budget_increase(plan)
        assert increase.minimum_required == 53_240
        assert increase.additional_needed == 13_240

    def test_the_calculated_minimum_budget_really_works(self, factory, destinations, optimizer, request_4):
        over = plan_for(factory, destinations, request_4, 40_000)
        minimum = optimizer.budget_increase(over).minimum_required
        assert plan_for(factory, destinations, request_4, minimum).feasibility.status is FeasibilityStatus.EXACTLY_WITHIN_BUDGET
        assert plan_for(factory, destinations, request_4, minimum - 1).feasibility.status is FeasibilityStatus.OVER_BUDGET


class TestReduceTravellers:
    @pytest.mark.parametrize("budget, expected", [
        (40_000, 3), (35_000, 3), (34_430, 3),      # 3 travellers cost exactly 34,430
        (34_429, 2), (30_000, 2), (26_620, 2),      # 2 travellers cost exactly 26,620
        (26_619, 1), (18_810, 1),                   # 1 traveller costs exactly 18,810
    ])
    def test_maximum_affordable_travellers(self, factory, destinations, optimizer, request_4, budget, expected):
        plan = plan_for(factory, destinations, request_4, budget)
        count, new_plan = optimizer.max_affordable_travellers(plan, request_4.travellers - 1)
        assert count == expected
        assert new_plan.feasibility.status is not FeasibilityStatus.OVER_BUDGET
        # one more traveller would not fit (checked with a full recalculation)
        bigger = factory.create_plan(destinations["Testville"], plan.request.with_changes(travellers=count + 1))
        assert bigger.feasibility.status is FeasibilityStatus.OVER_BUDGET

    def test_budget_insufficient_for_even_one_traveller(self, factory, destinations, optimizer, request_4):
        plan = plan_for(factory, destinations, request_4, 18_809)
        assert optimizer.max_affordable_travellers(plan, 3) is None
        report = optimizer.analyse(plan)
        assert report.max_travellers is None
        assert any("not enough for even one traveller" in note for note in report.notes)


class TestReduceDuration:
    def test_longest_affordable_duration_is_found_first(self, factory, destinations, optimizer, request_4):
        plan = plan_for(factory, destinations, request_4, 40_000)
        options = optimizer.feasible_durations(plan)
        assert (options[0].days, options[0].nights) == (3, 0)        # 3 days, 1 night costs 42,240 (too much)
        assert options[0].plan.breakdown.total == 31_240

    def test_every_duration_option_fits_the_budget_and_is_shorter(self, factory, destinations, optimizer, request_4):
        plan = plan_for(factory, destinations, request_4, 40_000)
        for option in optimizer.feasible_durations(plan):
            assert option.plan.breakdown.total <= 40_000
            assert (option.days, option.nights) != (3, 2)
            assert option.days <= 3 and option.nights <= 2 and option.nights <= option.days

    def test_minimum_practical_trip_still_unaffordable(self, factory, destinations, optimizer, request_4):
        plan = plan_for(factory, destinations, request_4, 1_000)
        assert optimizer.feasible_durations(plan) == []
        assert any("shortest practical trip" in note for note in optimizer.analyse(plan).notes)


class TestChangeDestination:
    def test_only_affordable_destinations_are_returned(self, factory, destinations, optimizer, request_4):
        plan = plan_for(factory, destinations, request_4, 40_000)
        names = [p.destination for p in optimizer.destination_alternatives(plan)]
        assert names == ["Cheapville"]                       # Cheapville costs 27,280; Hillton costs much more
        for alternative in optimizer.destination_alternatives(plan):
            assert alternative.breakdown.total <= 40_000

    def test_other_constraints_are_kept(self, factory, destinations, optimizer, request_4):
        plan = plan_for(factory, destinations, request_4, 40_000)
        alternative = optimizer.destination_alternatives(plan)[0]
        r = alternative.request
        assert (r.travellers, r.days, r.nights, r.travel_category) == (4, 3, 2, "Standard")

    def test_destination_that_does_not_offer_the_category_is_skipped(self, factory, destinations, optimizer, request_4):
        premium = request_4.with_changes(travel_category="Premium")
        plan = plan_for(factory, destinations, premium, 500_000)
        names = [p.destination for p in optimizer.destination_alternatives(plan)]
        assert "Cheapville" not in names                     # Cheapville has no Premium category

    def test_boundary_budget_equal_to_alternative_cost_is_included(self, factory, destinations, optimizer, request_4):
        plan = plan_for(factory, destinations, request_4, 27_280)
        assert [p.destination for p in optimizer.destination_alternatives(plan)] == ["Cheapville"]
        plan = plan_for(factory, destinations, request_4, 27_279)
        assert optimizer.destination_alternatives(plan) == []

    def test_no_destination_is_affordable_for_a_tiny_budget(self, optimizer, request_4):
        assert optimizer.affordable_destinations(request_4.with_changes(budget=5_000)) == []

    def test_affordable_destinations_are_sorted_cheapest_first(self, optimizer, request_4):
        plans = optimizer.affordable_destinations(request_4.with_changes(budget=200_000))
        totals = [p.breakdown.total for p in plans]
        assert totals == sorted(totals) and len(plans) == 3

    def test_destination_type_filter(self, optimizer, request_4):
        request = request_4.with_changes(budget=200_000, destination_type="Lakes & Nature")
        assert [p.destination for p in optimizer.affordable_destinations(request)] == ["Cheapville"]


class TestAdjustPreferences:
    def test_cheaper_combinations_are_calculated(self, factory, destinations, optimizer, request_4):
        plan = plan_for(factory, destinations, request_4, 45_000)
        options = optimizer.preference_alternatives(plan)
        combos = {(p.transport_mode, p.accommodation_type): p.breakdown.total for p in options}
        assert combos == {("Bus", "Guest House"): 40_040, ("Private Car", "Guest House"): 44_440}
        assert all(p.breakdown.total <= 45_000 for p in options)

    def test_current_combination_is_not_offered_again(self, factory, destinations, optimizer, request_4):
        plan = plan_for(factory, destinations, request_4, 45_000)
        assert (plan.transport_mode, plan.accommodation_type) not in {
            (p.transport_mode, p.accommodation_type) for p in optimizer.preference_alternatives(plan)}


class TestRankingAndAnalysis:
    def test_ranking_weights_add_up_to_100(self):
        assert sum(RANKING_WEIGHTS.values()) == 100

    def test_every_ranked_alternative_fits_the_budget(self, factory, destinations, optimizer, request_4):
        plan = plan_for(factory, destinations, request_4, 45_000)
        report = optimizer.analyse(plan)
        assert report.ranked
        for alternative in report.ranked:
            assert alternative.plan.feasibility.status is not FeasibilityStatus.OVER_BUDGET
            assert alternative.plan.breakdown.total <= 45_000

    def test_alternatives_are_sorted_by_score(self, factory, destinations, optimizer, request_4):
        report = optimizer.analyse(plan_for(factory, destinations, request_4, 45_000))
        scores = [a.score for a in report.ranked]
        assert scores == sorted(scores, reverse=True)

    def test_keeping_the_destination_and_travellers_scores_higher_than_changing_destination(
            self, factory, destinations, optimizer, request_4):
        report = optimizer.analyse(plan_for(factory, destinations, request_4, 45_000))
        best = report.ranked[0]
        assert best.kind in ("Adjust preferences", "Reduce duration")
        assert best.plan.destination == "Testville"

    def test_results_change_when_the_budget_changes_not_hard_coded(self, factory, destinations, optimizer, request_4):
        low = optimizer.analyse(plan_for(factory, destinations, request_4, 30_000))
        high = optimizer.analyse(plan_for(factory, destinations, request_4, 50_000))
        assert low.max_travellers != high.max_travellers
        assert low.budget_increase.additional_needed > high.budget_increase.additional_needed

    def test_plan_that_already_fits_needs_no_alternatives(self, factory, destinations, optimizer, request_4):
        report = optimizer.analyse(plan_for(factory, destinations, request_4, 100_000))
        assert report.budget_increase is None and report.ranked == []
        assert "already fits" in report.notes[0]

    def test_emergency_allowance_note(self, factory, destinations, optimizer, request_4):
        report = optimizer.analyse(plan_for(factory, destinations, request_4, 50_000))
        assert any("emergency allowance" in note for note in report.notes)

    def test_no_alternative_when_nothing_fits(self, factory, destinations, optimizer, request_4):
        report = optimizer.analyse(plan_for(factory, destinations, request_4, 1_000))
        assert report.ranked == [] and report.destination_options == []
        assert any("No other destination" in note for note in report.notes)
