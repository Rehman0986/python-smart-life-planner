"""Builds complete trip plans (cost + feasibility + itinerary) from a destination and a request."""

from __future__ import annotations

from models.destination import Destination
from models.trip import TripPlan, TripRequest
from services.feasibility_checker import TripFeasibilityChecker
from services.trip_calculator import TripCostCalculator


class ItineraryBuilder:
    """Creates a day-wise itinerary that matches the real number of days and nights."""

    def build(self, destination: Destination, request: TripRequest, transport_mode: str,
              accommodation_type: str, rooms: int) -> tuple:
        days, nights = request.days, request.nights
        spots = destination.highlights or (destination.name,)
        activities = destination.activities or ("Local exploration",)
        lines = []
        for day in range(1, days + 1):
            parts = []
            spot_a = spots[(2 * (day - 1)) % len(spots)]
            spot_b = spots[(2 * (day - 1) + 1) % len(spots)]
            activity = activities[(day - 1) % len(activities)]
            if days == 1:
                parts.append(f"Depart from {request.departure_city} by {transport_mode} and arrive in "
                             f"{destination.name} ({destination.region}).")
                parts.append(f"Sightseeing: {spot_a} and {spot_b}. Activity: {activity}.")
                parts.append(f"Return journey to {request.departure_city} the same day by {transport_mode}.")
            elif day == 1:
                parts.append(f"Depart from {request.departure_city} by {transport_mode} and travel to "
                             f"{destination.name} ({destination.region}).")
                parts.append(f"Arrive, then visit {spot_a}.")
            elif day == days:
                parts.append(f"Morning at {spot_a}. Activity: {activity}.")
                parts.append(f"Return journey to {request.departure_city} by {transport_mode}.")
            else:
                parts.append(f"Sightseeing: {spot_a} and {spot_b}. Activity: {activity}.")
            if day <= nights:
                parts.append(f"Night {day}: stay at a {accommodation_type} ({rooms} room{'s' if rooms != 1 else ''}).")
            elif nights == 0 and day == 1:
                parts.append("No overnight stay: no accommodation is booked.")
            elif day == days and nights < days and nights > 0:
                parts.append("No further overnight stay is needed.")
            lines.append(f"Day {day}: " + " ".join(parts))
        if nights == days and days >= 1:
            lines.append(f"Next morning: check out and return to {request.departure_city} by {transport_mode}.")
        return tuple(lines)


class TripPlanFactory:
    """Combines the calculator, the feasibility checker and the itinerary builder."""

    def __init__(self, calculator: TripCostCalculator, checker: TripFeasibilityChecker,
                 itinerary_builder: ItineraryBuilder = None):
        self._calculator = calculator
        self._checker = checker
        self._itinerary_builder = itinerary_builder or ItineraryBuilder()

    @property
    def calculator(self) -> TripCostCalculator:
        return self._calculator

    @property
    def checker(self) -> TripFeasibilityChecker:
        return self._checker

    def create_plan(self, destination: Destination, request: TripRequest,
                    transport_mode=None, accommodation_type=None) -> TripPlan:
        """Price the trip and wrap everything in a TripPlan. Invalid combinations raise ValidationError."""
        mode = self._calculator.resolve_transport_mode(destination, request, transport_mode)
        accommodation = self._calculator.resolve_accommodation(destination, request, accommodation_type)
        breakdown = self._calculator.calculate(destination, request, mode, accommodation)
        feasibility = self._checker.evaluate(breakdown, request.budget)
        itinerary = self._itinerary_builder.build(destination, request, mode, accommodation, breakdown.rooms)
        return TripPlan(request=request, destination=destination.name, region=destination.region,
                        category=destination.category, transport_mode=mode, accommodation_type=accommodation,
                        breakdown=breakdown, feasibility=feasibility, itinerary=itinerary)
