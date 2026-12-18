"""Tests for the planner: plan creation, recommendations, dynamic changes, cancel and confirm."""

import pytest

from models.trip import FeasibilityStatus, TripRequest
from services.trip_planner import PlanStateError, UnknownDestinationError
from utils.validators import ValidationError


def make_request(**changes):
    values = dict(budget=100_000, travellers=4, days=3, nights=2, departure_city="Islamabad",
                  destination="Testville", travel_category="Standard")
    values.update(changes)
    return TripRequest(**values)


class TestRequestValidation:
    @pytest.mark.parametrize("field, value", [
        ("budget", ""), ("budget", "abc"), ("budget", 0), ("budget", -1), ("budget", "-500"),
        ("travellers", 0), ("travellers", -2), ("travellers", "two"), ("travellers", 51),
        ("days", 0), ("days", -1), ("days", "x"), ("days", 31),
        ("nights", -1), ("nights", "x"), ("nights", 4),                  # 4 nights > 3 days
        ("travel_category", "Gold"), ("transport_preference", "Rocket"), ("accommodation_preference", "Tent"),
        ("destination_type", "Beaches"), ("departure_city", "   ")])
    def test_invalid_values_are_rejected(self, field, value):
        with pytest.raises(ValidationError):
            make_request(**{field: value})

    @pytest.mark.parametrize("days, nights", [(1, 0), (3, 0), (3, 3), (30, 29), (30, 30)])
    def test_valid_day_night_combinations(self, days, nights):
        request = make_request(days=days, nights=nights)
        assert (request.days, request.nights) == (days, nights)

    def test_nights_greater_than_days_is_invalid(self):
        with pytest.raises(ValidationError, match="cannot be greater than days"):
            make_request(days=2, nights=3)

    def test_maximum_supported_values_are_accepted(self):
        request = make_request(travellers=50, days=30, nights=29)
        assert (request.travellers, request.days) == (50, 30)

    def test_with_changes_returns_a_new_request_and_keeps_the_original(self):
        original = make_request()
        changed = original.with_changes(travellers=2)
        assert (original.travellers, changed.travellers) == (4, 2)

    def test_with_changes_rejects_unknown_fields_and_invalid_values(self):
        with pytest.raises(ValidationError):
            make_request().with_changes(colour="red")
        assert make_request().with_changes(days=2).days == 2          # 2 days with 2 nights is allowed
        with pytest.raises(ValidationError):
            make_request().with_changes(days=1)                       # 1 day with 2 nights is not


class TestCreatingPlans:
    def test_plan_is_created_with_costs_status_and_itinerary(self, planner):
        plan = planner.create_plan(make_request())
        assert plan.breakdown.total == 53_240
        assert plan.feasibility.status is FeasibilityStatus.WITHIN_BUDGET
        assert len(plan.itinerary) == 3
        assert not plan.is_confirmed

    def test_destination_lookup_ignores_capitals(self, planner):
        assert planner.create_plan(make_request(destination="testVILLE")).destination == "Testville"

    @pytest.mark.parametrize("name", ["Atlantis", "Mars", "123"])
    def test_unknown_destination(self, planner, name):
        with pytest.raises(UnknownDestinationError, match="Unknown destination"):
            planner.create_plan(make_request(destination=name))

    def test_missing_destination(self, planner):
        with pytest.raises(UnknownDestinationError):
            planner.create_plan(make_request(destination=None))

    def test_unknown_departure_city(self, planner):
        with pytest.raises(ValidationError, match="Unknown departure city"):
            planner.create_plan(make_request(departure_city="Atlantis"))

    def test_creating_a_plan_does_not_confirm_it(self, planner, saved):
        planner.create_plan(make_request())
        assert planner.confirmed_plan is None and saved == []


class TestRecommendations:
    def test_affordable_destinations_are_recommended(self, planner):
        names = [p.destination for p in planner.recommend_destinations(make_request(budget=60_000, destination=None))]
        assert names == ["Cheapville", "Testville"]          # Hillton is too expensive

    def test_no_match_gives_an_empty_list(self, planner):
        assert planner.recommend_destinations(make_request(budget=10_000, destination=None)) == []

    def test_pricing_all_destinations_shows_what_is_needed(self, planner):
        plans = planner.price_all_destinations(make_request(budget=10_000, destination=None))
        assert plans[0].destination == "Cheapville"
        assert plans[0].feasibility.shortage == plans[0].breakdown.total - 10_000

    def test_recommendations_for_one_person(self, planner):
        request = make_request(budget=19_000, travellers=1, destination=None)
        assert [p.destination for p in planner.recommend_destinations(request)] == ["Cheapville", "Testville"]


class TestDynamicChanges:
    def test_changing_travellers_recalculates_everything(self, planner):
        planner.create_plan(make_request()); planner.confirm_plan()
        plan = planner.propose_changes(travellers=7)
        assert plan.breakdown.rooms == 3
        assert plan.breakdown.transportation == 14_000 and plan.breakdown.accommodation == 30_000
        assert plan.breakdown.food == 21_000

    def test_changing_days_and_nights(self, planner):
        planner.create_plan(make_request()); planner.confirm_plan()
        plan = planner.propose_changes(days=5, nights=4)
        assert plan.breakdown.food == 20_000 and plan.breakdown.accommodation == 40_000
        assert len(plan.itinerary) == 5

    def test_changing_nights_to_zero(self, planner):
        planner.create_plan(make_request())
        plan = planner.propose_changes(nights=0)
        assert plan.breakdown.accommodation == 0 and plan.breakdown.total == 31_240

    def test_changing_the_budget_changes_the_status_but_not_the_cost(self, planner):
        plan = planner.create_plan(make_request())
        smaller = planner.propose_changes(budget=40_000)
        assert smaller.breakdown.total == plan.breakdown.total
        assert smaller.feasibility.status is FeasibilityStatus.OVER_BUDGET

    def test_changing_the_destination(self, planner):
        planner.create_plan(make_request())
        plan = planner.propose_changes(destination="cheapville")
        assert plan.destination == "Cheapville" and plan.breakdown.total == 27_280

    def test_changing_accommodation_and_transport(self, planner):
        planner.create_plan(make_request())
        plan = planner.propose_changes(transport_preference="Bus", accommodation_preference="Guest House")
        assert (plan.transport_mode, plan.accommodation_type) == ("Bus", "Guest House")
        assert plan.breakdown.transportation == 4_000 and plan.breakdown.accommodation == 12_000

    def test_changing_the_travel_category(self, planner):
        planner.create_plan(make_request())
        assert planner.propose_changes(travel_category="Budget").breakdown.total == 34_892

    def test_changing_several_parameters_together(self, planner, factory, destinations):
        planner.create_plan(make_request())
        plan = planner.propose_changes(budget=60_000, travellers=2, destination="Cheapville", days=2, nights=1,
                                       travel_category="Budget")
        expected = factory.create_plan(destinations["Cheapville"], make_request(
            budget=60_000, travellers=2, days=2, nights=1, destination="Cheapville", travel_category="Budget"))
        assert plan.breakdown == expected.breakdown and plan.feasibility == expected.feasibility

    def test_repeated_budget_changes(self, planner):
        planner.create_plan(make_request())
        statuses = [planner.propose_changes(budget=b).feasibility.status for b in (10_000, 53_240, 53_241, 53_239)]
        assert statuses == [FeasibilityStatus.OVER_BUDGET, FeasibilityStatus.EXACTLY_WITHIN_BUDGET,
                            FeasibilityStatus.WITHIN_BUDGET, FeasibilityStatus.OVER_BUDGET]

    def test_destination_change_after_recommendations(self, planner):
        request = make_request(budget=60_000, destination=None)
        best = planner.recommend_destinations(request)[0]
        planner.create_plan(request.with_changes(destination="Testville"))
        plan = planner.propose_changes(destination=best.destination)
        assert plan.destination == best.destination and plan.feasibility.is_affordable

    def test_invalid_changes_do_not_replace_the_draft(self, planner):
        original = planner.create_plan(make_request())
        for bad in ({"destination": "Atlantis"}, {"days": 1}, {"travellers": 0}, {"budget": -5},
                    {"transport_preference": "Flight", "destination": "Cheapville"}):
            with pytest.raises(ValidationError):
                planner.propose_changes(**bad)
            assert planner.draft_plan == original

    def test_changes_need_an_existing_plan(self, planner):
        with pytest.raises(PlanStateError):
            planner.propose_changes(budget=5_000)


class TestConfirmAndCancel:
    def test_confirm_saves_the_plan(self, planner, saved):
        planner.create_plan(make_request())
        confirmed = planner.confirm_plan()
        assert confirmed.is_confirmed and confirmed.plan_id == "TRIP-0001"
        assert planner.confirmed_plan == confirmed and planner.draft_plan is None
        assert len(saved) == 1 and saved[0][-1] == confirmed

    def test_cancelled_changes_keep_the_previous_confirmed_plan(self, planner, saved):
        planner.create_plan(make_request()); confirmed = planner.confirm_plan()
        planner.propose_changes(travellers=2, budget=10_000)
        assert planner.has_pending_changes
        assert planner.cancel_changes() == confirmed
        assert planner.confirmed_plan == confirmed and planner.current_plan == confirmed
        assert len(saved) == 1                                # nothing new was saved

    def test_unconfirmed_changes_never_overwrite_the_confirmed_plan(self, planner, saved):
        planner.create_plan(make_request()); confirmed = planner.confirm_plan()
        planner.propose_changes(destination="Cheapville")
        planner.propose_changes(travellers=1)                 # repeated proposals, still a draft
        assert planner.confirmed_plan == confirmed and len(saved) == 1

    def test_exiting_without_confirming_leaves_the_saved_plan_alone(self, planner, saved):
        planner.create_plan(make_request()); confirmed = planner.confirm_plan()
        planner.propose_changes(days=1, nights=0)
        planner.cancel_changes()                              # what the menu does when the user leaves
        assert planner.confirmed_plan == confirmed and len(saved) == 1

    def test_confirming_an_adjustment_replaces_the_current_plan_and_is_saved(self, planner, saved):
        planner.create_plan(make_request()); planner.confirm_plan()
        planner.propose_changes(travellers=2)
        second = planner.confirm_plan()
        assert second.plan_id == "TRIP-0002" and second.request.travellers == 2
        assert planner.confirmed_plan == second and len(saved) == 2 and len(saved[1]) == 2

    def test_confirm_without_a_draft_is_an_error(self, planner):
        with pytest.raises(PlanStateError):
            planner.confirm_plan()

    def test_failed_save_does_not_confirm_the_plan(self, destinations, factory, optimizer):
        from services.trip_planner import TripPlanner

        def failing_save(history):
            raise OSError("disk full")
        planner = TripPlanner(destinations, factory, optimizer, save_callback=failing_save)
        planner.create_plan(make_request())
        with pytest.raises(OSError):
            planner.confirm_plan()
        assert planner.confirmed_plan is None and planner.has_pending_changes

    def test_cancel_with_nothing_pending_is_harmless(self, planner):
        assert planner.cancel_changes() is None


class TestAffordabilityExamples:
    def test_one_person_can_afford_a_trip_that_a_group_cannot(self, planner):
        group = planner.create_plan(make_request(budget=20_000))
        single = planner.create_plan(make_request(budget=20_000, travellers=1))
        assert group.feasibility.status is FeasibilityStatus.OVER_BUDGET
        assert single.feasibility.status is FeasibilityStatus.WITHIN_BUDGET

    def test_budget_not_enough_for_one_traveller(self, planner):
        plan = planner.create_plan(make_request(budget=18_809, travellers=1))
        assert plan.feasibility.status is FeasibilityStatus.OVER_BUDGET and plan.feasibility.shortage == 1
        assert planner.analyse(plan).max_travellers is None

    def test_maximum_travellers_are_priced_correctly(self, planner):
        plan = planner.create_plan(make_request(travellers=50, budget=10_000_000))
        assert plan.breakdown.rooms == 17
        assert plan.breakdown.accommodation == 5_000 * 17 * 2

    def test_zero_night_trip_end_to_end(self, planner):
        plan = planner.create_plan(make_request(nights=0, days=1))
        assert plan.breakdown.accommodation == 0
        assert len(plan.itinerary) == 1 and "No overnight stay" in plan.itinerary[0] or "same day" in plan.itinerary[0]
