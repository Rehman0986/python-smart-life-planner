"""Trip data model: the request, the cost breakdown, the feasibility result and the plan."""

from __future__ import annotations

import dataclasses
from dataclasses import dataclass
from enum import Enum
from typing import Optional

from utils.calculations import ceil_div, percent_rounded_up
from utils.validators import (ACCOMMODATION_PREFERENCES, DESTINATION_TYPES, TRANSPORT_PREFERENCES,
                              TRAVEL_CATEGORIES, ValidationError, validate_budget, validate_choice,
                              validate_days, validate_nights, validate_text, validate_travellers)


class FeasibilityStatus(str, Enum):
    """The three possible outcomes of comparing a trip cost with the budget."""
    WITHIN_BUDGET = "Within Budget"
    EXACTLY_WITHIN_BUDGET = "Exactly Within Budget"
    OVER_BUDGET = "Over Budget"


def classify_budget(total_cost: int, budget: int) -> FeasibilityStatus:
    """Below the budget, exactly equal to it, or above it."""
    if total_cost < budget:
        return FeasibilityStatus.WITHIN_BUDGET
    if total_cost == budget:
        return FeasibilityStatus.EXACTLY_WITHIN_BUDGET
    return FeasibilityStatus.OVER_BUDGET


@dataclass(frozen=True)
class TripRequest:
    """What the traveller asks for. Values are validated when the object is created."""
    budget: int
    travellers: int
    days: int
    nights: int
    departure_city: str
    destination: Optional[str] = None
    destination_type: str = "Any"
    travel_category: str = "Standard"
    transport_preference: str = "Auto"
    accommodation_preference: str = "Auto"

    def __post_init__(self):
        store = object.__setattr__          # the dataclass is frozen, so store the clean values this way
        store(self, "budget", validate_budget(self.budget))
        store(self, "travellers", validate_travellers(self.travellers))
        days = validate_days(self.days)
        store(self, "days", days)
        store(self, "nights", validate_nights(self.nights, days))
        store(self, "departure_city", validate_text(self.departure_city, "Departure city", 40).title())
        destination = self.destination
        if destination is not None:
            destination = validate_text(destination, "Destination", 40)
        store(self, "destination", destination)
        store(self, "destination_type", validate_choice(self.destination_type, DESTINATION_TYPES, "Destination type"))
        store(self, "travel_category", validate_choice(self.travel_category, TRAVEL_CATEGORIES, "Travel category"))
        store(self, "transport_preference",
              validate_choice(self.transport_preference, TRANSPORT_PREFERENCES, "Transportation preference"))
        store(self, "accommodation_preference",
              validate_choice(self.accommodation_preference, ACCOMMODATION_PREFERENCES, "Accommodation preference"))

    def with_changes(self, **changes) -> "TripRequest":
        """Return a new, re-validated request with some fields changed (the original is untouched)."""
        valid_fields = {field.name for field in dataclasses.fields(self)}
        unknown = sorted(set(changes) - valid_fields)
        if unknown:
            raise ValidationError(f"Cannot change unknown field(s): {', '.join(unknown)}.")
        return dataclasses.replace(self, **changes)

    def to_dict(self) -> dict:
        return dataclasses.asdict(self)


@dataclass(frozen=True)
class TripCostBreakdown:
    """Every cost line of a trip, plus the unit prices used to calculate it (whole PKR)."""
    travellers: int
    days: int
    nights: int
    rooms: int
    transport_cost_per_person: int
    room_cost_per_night: int
    food_cost_per_person_day: int
    activities_cost_per_person_day: int
    miscellaneous_cost_per_person_day: int
    emergency_percent: int
    transportation: int
    accommodation: int
    food: int
    activities: int
    miscellaneous: int
    emergency_allowance: int

    @property
    def subtotal(self) -> int:
        return (self.transportation + self.accommodation + self.food
                + self.activities + self.miscellaneous)

    @property
    def total(self) -> int:
        return self.subtotal + self.emergency_allowance

    @property
    def cost_per_person(self) -> int:
        """Total cost divided by travellers, rounded up to a whole rupee."""
        return ceil_div(self.total, self.travellers)

    def expected_lines(self) -> dict:
        """Recalculate each line from the unit prices (used to detect corrupted saved data)."""
        subtotal_without_emergency = (
            self.transport_cost_per_person * self.travellers
            + self.room_cost_per_night * self.rooms * self.nights
            + self.food + self.activities + self.miscellaneous)
        return {"transportation": self.transport_cost_per_person * self.travellers,
                "accommodation": self.room_cost_per_night * self.rooms * self.nights,
                "emergency_allowance": percent_rounded_up(subtotal_without_emergency, self.emergency_percent)}

    def to_dict(self) -> dict:
        return dataclasses.asdict(self)

    @classmethod
    def from_dict(cls, data) -> "TripCostBreakdown":
        """Rebuild a breakdown from saved data and make sure its numbers are consistent."""
        if not isinstance(data, dict):
            raise ValidationError("Saved cost breakdown must be an object.")
        names = [field.name for field in dataclasses.fields(cls)]
        values = {}
        for name in names:
            value = data.get(name)
            if isinstance(value, bool) or not isinstance(value, int) or value < 0:
                raise ValidationError(f"Saved cost '{name}' is missing or invalid.")
            values[name] = value
        breakdown = cls(**values)
        if breakdown.travellers < 1 or breakdown.days < 1 or breakdown.nights > breakdown.days:
            raise ValidationError("Saved trip size is invalid.")
        for line, expected in breakdown.expected_lines().items():
            if getattr(breakdown, line) != expected:
                raise ValidationError(f"Saved cost '{line}' does not match its unit prices.")
        return breakdown


@dataclass(frozen=True)
class FeasibilityResult:
    """The outcome of comparing the total cost with the available budget."""
    status: FeasibilityStatus
    budget: int
    total_cost: int
    remaining: int            # unused budget (0 when over budget)
    shortage: int             # amount missing (0 when within budget)
    emergency_caused: bool    # True when only the emergency allowance pushes the trip over budget

    @property
    def is_affordable(self) -> bool:
        return self.status is not FeasibilityStatus.OVER_BUDGET


@dataclass(frozen=True)
class TripPlan:
    """A complete, priced trip. ``plan_id`` and ``confirmed_at`` are set only when the user confirms it."""
    request: TripRequest
    destination: str
    region: str
    category: str
    transport_mode: str
    accommodation_type: str
    breakdown: TripCostBreakdown
    feasibility: FeasibilityResult
    itinerary: tuple = ()
    plan_id: Optional[str] = None
    confirmed_at: Optional[str] = None

    @property
    def is_confirmed(self) -> bool:
        return self.plan_id is not None

    def confirmed(self, plan_id: str, confirmed_at: str) -> "TripPlan":
        """Return a copy of this plan marked as confirmed."""
        return dataclasses.replace(self, plan_id=plan_id, confirmed_at=confirmed_at)

    def to_dict(self) -> dict:
        return {"plan_id": self.plan_id, "confirmed_at": self.confirmed_at,
                "request": self.request.to_dict(), "destination": self.destination,
                "region": self.region, "category": self.category,
                "transport_mode": self.transport_mode, "accommodation_type": self.accommodation_type,
                "breakdown": self.breakdown.to_dict(), "itinerary": list(self.itinerary)}

    @classmethod
    def from_dict(cls, data) -> "TripPlan":
        """Rebuild a plan from saved data. Feasibility is recalculated, never trusted from the file."""
        if not isinstance(data, dict):
            raise ValidationError("Saved trip must be an object.")
        try:
            request = TripRequest(**data["request"])
            breakdown = TripCostBreakdown.from_dict(data["breakdown"])
            itinerary = tuple(str(line) for line in data.get("itinerary", ()))
            destination = validate_text(data["destination"], "Saved destination", 40)
            region = validate_text(data["region"], "Saved region", 40)
            category = validate_text(data["category"], "Saved category", 40)
            transport = validate_text(data["transport_mode"], "Saved transport", 40)
            accommodation = validate_text(data["accommodation_type"], "Saved accommodation", 40)
        except (KeyError, TypeError) as error:
            raise ValidationError(f"Saved trip is incomplete or damaged ({error!r}).") from None
        if (breakdown.travellers, breakdown.days, breakdown.nights) != (
                request.travellers, request.days, request.nights):
            raise ValidationError("Saved trip size does not match its request.")
        total = breakdown.total
        remaining = max(request.budget - total, 0)
        shortage = max(total - request.budget, 0)
        subtotal = breakdown.subtotal
        feasibility = FeasibilityResult(classify_budget(total, request.budget), request.budget, total,
                                        remaining, shortage, subtotal <= request.budget < total)
        return cls(request, destination, region, category, transport, accommodation, breakdown, feasibility,
                   itinerary, data.get("plan_id"), data.get("confirmed_at"))
