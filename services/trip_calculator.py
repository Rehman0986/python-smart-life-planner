"""Trip cost calculation. All amounts are whole PKR and every formula is documented below.

Assumptions (see data/destinations.json):
* Transport cost per person is a round-trip price from Islamabad/Rawalpindi; other departure
  cities use a percentage (a trip that starts and ends in the destination city uses the local percentage).
* Food, activities and miscellaneous costs are per person per DAY and are scaled by the travel category.
* Accommodation is per ROOM per NIGHT. Days and nights are separate; zero nights means zero accommodation.
* Emergency allowance = ceiling(subtotal x emergency percent / 100).
"""

from __future__ import annotations

from models.destination import CostAssumptions, Destination, DestinationError
from models.trip import TripCostBreakdown, TripRequest
from utils.calculations import apply_percent, percent_rounded_up, rooms_required
from utils.validators import ValidationError


class TripCostCalculator:
    """Turns a destination and a trip request into a full cost breakdown."""

    def __init__(self, assumptions: CostAssumptions):
        self._assumptions = assumptions

    @property
    def assumptions(self) -> CostAssumptions:
        return self._assumptions

    def departure_percent(self, departure_city: str, destination_name: str) -> int:
        """Percentage of the reference transport price that applies to this departure city."""
        wanted = departure_city.casefold()
        if wanted == destination_name.casefold():
            return self._assumptions.local_transport_percent
        for city, percent in self._assumptions.departure_city_percent.items():
            if city.casefold() == wanted:
                return percent
        raise ValidationError(f"Unknown departure city '{departure_city}'. "
                              f"Choose from: {', '.join(self._assumptions.departure_cities)}.")

    def resolve_transport_mode(self, destination: Destination, request: TripRequest, requested=None) -> str:
        """The requested transport mode, or the first available mode for the travel category."""
        preference = requested or request.transport_preference
        if preference != "Auto":
            destination.transport_cost(preference)          # raises ValidationError if unavailable
            return preference
        for mode in self._assumptions.transport_priority[request.travel_category]:
            if destination.has_transport(mode):
                return mode
        raise DestinationError(f"{destination.name} has no usable transport option.")

    def resolve_accommodation(self, destination: Destination, request: TripRequest, requested=None) -> str:
        """The requested accommodation type, or the first available type for the travel category."""
        preference = requested or request.accommodation_preference
        if preference != "Auto":
            destination.room_cost(preference)               # raises ValidationError if unavailable
            return preference
        for kind in self._assumptions.accommodation_priority[request.travel_category]:
            if destination.has_accommodation(kind):
                return kind
        raise DestinationError(f"{destination.name} has no usable accommodation option.")

    def calculate(self, destination: Destination, request: TripRequest,
                  transport_mode=None, accommodation_type=None) -> TripCostBreakdown:
        """Calculate every cost line of the trip."""
        if not destination.supports_category(request.travel_category):
            raise ValidationError(f"{destination.name} does not offer the {request.travel_category} travel category.")
        mode = self.resolve_transport_mode(destination, request, transport_mode)
        accommodation = self.resolve_accommodation(destination, request, accommodation_type)
        percents = self._assumptions.category_percent[request.travel_category]

        transport_per_person = apply_percent(destination.transport_cost(mode),
                                             self.departure_percent(request.departure_city, destination.name))
        room_cost = destination.room_cost(accommodation)
        food_per_day = apply_percent(destination.food_cost_per_person_day, percents["food"])
        activities_per_day = apply_percent(destination.activities_cost_per_person_day, percents["activities"])
        misc_per_day = apply_percent(destination.miscellaneous_cost_per_person_day, percents["miscellaneous"])

        travellers, days, nights = request.travellers, request.days, request.nights
        rooms = rooms_required(travellers, destination.room_capacity)

        transportation = transport_per_person * travellers
        accommodation_cost = room_cost * rooms * nights          # zero nights -> zero accommodation
        food = food_per_day * travellers * days
        activities = activities_per_day * travellers * days
        miscellaneous = misc_per_day * travellers * days
        subtotal = transportation + accommodation_cost + food + activities + miscellaneous
        emergency = percent_rounded_up(subtotal, self._assumptions.emergency_percent)

        return TripCostBreakdown(
            travellers=travellers, days=days, nights=nights, rooms=rooms,
            transport_cost_per_person=transport_per_person, room_cost_per_night=room_cost,
            food_cost_per_person_day=food_per_day, activities_cost_per_person_day=activities_per_day,
            miscellaneous_cost_per_person_day=misc_per_day,
            emergency_percent=self._assumptions.emergency_percent,
            transportation=transportation, accommodation=accommodation_cost, food=food,
            activities=activities, miscellaneous=miscellaneous, emergency_allowance=emergency)
