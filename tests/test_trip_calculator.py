"""Tests for the trip cost calculation. Expected numbers are worked out by hand in the comments."""

import pytest

from models.destination import Destination, DestinationError
from models.trip import TripRequest
from utils.calculations import apply_percent, ceil_div, percent_rounded_up, rooms_required
from utils.validators import ValidationError


def request(**changes):
    values = dict(budget=1_000_000, travellers=4, days=3, nights=2, departure_city="Islamabad",
                  destination="Testville", travel_category="Standard")
    values.update(changes)
    return TripRequest(**values)


class TestBasicCosts:
    def test_standard_trip_matches_hand_calculation(self, calculator, destinations):
        b = calculator.calculate(destinations["Testville"], request())
        assert b.transportation == 8_000           # 2,000 (Private Car) x 4
        assert b.rooms == 2                        # ceiling(4 / 3)
        assert b.accommodation == 20_000           # 5,000 x 2 rooms x 2 nights
        assert b.food == 12_000                    # 1,000 x 4 x 3 days
        assert b.activities == 6_000               # 500 x 4 x 3
        assert b.miscellaneous == 2_400            # 200 x 4 x 3
        assert b.subtotal == 48_400
        assert b.emergency_allowance == 4_840      # 10% of 48,400
        assert b.total == 53_240
        assert b.cost_per_person == 13_310

    def test_single_traveller(self, calculator, destinations):
        b = calculator.calculate(destinations["Testville"], request(travellers=1))
        assert (b.transportation, b.rooms, b.accommodation) == (2_000, 1, 10_000)
        assert (b.food, b.activities, b.miscellaneous) == (3_000, 1_500, 600)
        assert b.total == 18_810 and b.cost_per_person == 18_810

    @pytest.mark.parametrize("travellers, rooms", [(1, 1), (2, 1), (3, 1), (4, 2), (5, 2), (6, 2), (7, 3), (50, 17)])
    def test_rooms_follow_room_capacity(self, calculator, destinations, travellers, rooms):
        assert calculator.calculate(destinations["Testville"], request(travellers=travellers)).rooms == rooms

    def test_more_rooms_cost_more_accommodation(self, calculator, destinations):
        three = calculator.calculate(destinations["Testville"], request(travellers=3))
        four = calculator.calculate(destinations["Testville"], request(travellers=4))
        assert three.accommodation == 10_000 and four.accommodation == 20_000

    def test_cost_per_person_is_rounded_up(self, calculator, destinations):
        # 7 travellers, 1 day, 1 night -> total 44,990 and 44,990 / 7 = 6,427.14...
        b = calculator.calculate(destinations["Testville"], request(travellers=7, days=1, nights=1))
        assert b.total == 44_990
        assert b.cost_per_person == 6_428
        assert b.cost_per_person * 7 >= b.total


class TestDaysAndNights:
    def test_zero_night_trip_has_zero_accommodation(self, calculator, destinations):
        b = calculator.calculate(destinations["Testville"], request(nights=0))
        assert b.accommodation == 0
        assert b.food == 12_000                    # food still counts all 3 days
        assert b.total == 31_240                   # (8,000 + 12,000 + 6,000 + 2,400) = 28,400 + 2,840

    @pytest.mark.parametrize("days, nights", [(1, 0), (3, 0), (5, 4), (5, 5)])
    def test_days_and_nights_are_handled_separately(self, calculator, destinations, days, nights):
        b = calculator.calculate(destinations["Testville"], request(days=days, nights=nights, travellers=3))
        assert b.food == 1_000 * 3 * days
        assert b.accommodation == 5_000 * 1 * nights

    def test_more_days_with_same_nights_only_changes_daily_costs(self, calculator, destinations):
        short = calculator.calculate(destinations["Testville"], request(days=2, nights=1))
        long = calculator.calculate(destinations["Testville"], request(days=4, nights=1))
        assert long.accommodation == short.accommodation
        assert long.food == 2 * short.food


class TestCategoriesAndAssumptions:
    def test_budget_category_uses_bus_guest_house_and_lower_percentages(self, calculator, destinations):
        b = calculator.calculate(destinations["Testville"], request(travel_category="Budget"))
        assert (b.transportation, b.accommodation) == (4_000, 12_000)      # Bus + Guest House
        assert (b.food, b.activities, b.miscellaneous) == (9_600, 4_200, 1_920)   # 80% / 70% / 80%
        assert b.total == 34_892                                           # 31,720 + 3,172

    def test_premium_category_uses_flight_luxury_hotel_and_higher_percentages(self, calculator, destinations):
        b = calculator.calculate(destinations["Testville"], request(travel_category="Premium"))
        assert (b.transportation, b.accommodation) == (40_000, 40_000)
        assert (b.food, b.activities, b.miscellaneous) == (19_200, 9_000, 3_600)   # 160% / 150% / 150%
        assert b.total == 122_980

    def test_departure_city_changes_transport_cost(self, calculator, destinations):
        lahore = calculator.calculate(destinations["Testville"], request(departure_city="Lahore"))
        assert lahore.transport_cost_per_person == 2_300 and lahore.transportation == 9_200   # 115%
        assert lahore.total == 54_560

    def test_trip_inside_the_destination_city_uses_local_transport_percentage(self, calculator, destinations):
        b = calculator.calculate(destinations["Testville"], request(departure_city="Testville"))
        assert b.transport_cost_per_person == 400        # 20% of 2,000
        assert b.total == 46_200

    def test_explicit_preferences_override_the_category_defaults(self, calculator, destinations):
        b = calculator.calculate(destinations["Testville"],
                                 request(transport_preference="Flight", accommodation_preference="Guest House"))
        assert b.transportation == 40_000 and b.accommodation == 12_000

    @pytest.mark.parametrize("percent, expected", [(0, 0), (10, 4_840), (15, 7_260), (100, 48_400)])
    def test_emergency_allowance_percentage(self, destinations, assumptions, percent, expected):
        from models.destination import CostAssumptions
        from services.trip_calculator import TripCostCalculator
        data = assumptions.to_dict()
        data["emergency_allowance_percent"] = percent
        calc = TripCostCalculator(CostAssumptions(data))
        assert calc.calculate(destinations["Testville"], request()).emergency_allowance == expected

    def test_emergency_allowance_is_rounded_up(self):
        assert percent_rounded_up(1_001, 10) == 101          # 100.1 -> 101


class TestInvalidCombinations:
    def test_unknown_departure_city(self, calculator, destinations):
        with pytest.raises(ValidationError, match="Unknown departure city"):
            calculator.calculate(destinations["Testville"], request(departure_city="Atlantis"))

    def test_unavailable_transport_mode(self, calculator, destinations):
        with pytest.raises(ValidationError, match="not available"):
            calculator.calculate(destinations["Cheapville"], request(transport_preference="Flight", destination="Cheapville"))

    def test_unavailable_accommodation_type(self, calculator, destinations):
        with pytest.raises(ValidationError, match="not available"):
            calculator.calculate(destinations["Cheapville"], request(accommodation_preference="Luxury Hotel", destination="Cheapville"))

    def test_unsupported_travel_category(self, calculator, destinations):
        with pytest.raises(ValidationError, match="does not offer"):
            calculator.calculate(destinations["Cheapville"], request(travel_category="Premium", destination="Cheapville"))


class TestInvalidDestinationData:
    GOOD = dict(name="X", region="R", category="Mountains", transport_cost_per_person={"Bus": 100},
                accommodation_cost_per_room_night={"Guest House": 100}, food_cost_per_person_day=100,
                activities_cost_per_person_day=0, miscellaneous_cost_per_person_day=0, room_capacity=2,
                travel_categories=["Standard"])

    def test_complete_data_is_accepted(self):
        assert Destination.from_dict(self.GOOD).name == "X"

    @pytest.mark.parametrize("missing", ["transport_cost_per_person", "accommodation_cost_per_room_night",
                                         "food_cost_per_person_day", "room_capacity", "travel_categories"])
    def test_missing_cost_information_is_rejected(self, missing):
        data = {k: v for k, v in self.GOOD.items() if k != missing}
        with pytest.raises(DestinationError, match="missing cost information"):
            Destination.from_dict(data)

    @pytest.mark.parametrize("field, value", [("food_cost_per_person_day", -5), ("food_cost_per_person_day", "100"),
                                              ("room_capacity", 0), ("transport_cost_per_person", {"Bus": 0}),
                                              ("transport_cost_per_person", {"Rocket": 100}), ("category", "Beaches"),
                                              ("travel_categories", ["Luxury"]), ("accommodation_cost_per_room_night", {})])
    def test_invalid_cost_values_are_rejected(self, field, value):
        with pytest.raises(DestinationError):
            Destination.from_dict({**self.GOOD, field: value})


class TestHelperFunctions:
    @pytest.mark.parametrize("n, d, expected", [(7, 3, 3), (6, 3, 2), (1, 5, 1), (0, 5, 0)])
    def test_ceil_div(self, n, d, expected):
        assert ceil_div(n, d) == expected

    def test_ceil_div_rejects_zero_denominator(self):
        with pytest.raises(ValueError):
            ceil_div(5, 0)

    @pytest.mark.parametrize("amount, percent, expected", [(2_000, 115, 2_300), (1_000, 80, 800), (999, 50, 500), (1, 49, 0)])
    def test_apply_percent_rounds_half_up(self, amount, percent, expected):
        assert apply_percent(amount, percent) == expected

    @pytest.mark.parametrize("travellers, capacity", [(0, 3), (3, 0), (-1, 3)])
    def test_rooms_required_rejects_bad_values(self, travellers, capacity):
        with pytest.raises(ValueError):
            rooms_required(travellers, capacity)
