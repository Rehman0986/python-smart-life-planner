"""Destination data model and the cost assumptions used to price a trip."""

from __future__ import annotations

from utils.validators import (ACCOMMODATION_TYPES, DESTINATION_TYPES, TRANSPORT_MODES, TRAVEL_CATEGORIES,
                              ValidationError, validate_text)


class DestinationError(ValueError):
    """Raised when destination cost information is missing or invalid."""


def _positive_int(value, field_name: str, allow_zero: bool = False) -> int:
    """Return ``value`` as an int, or raise DestinationError if it is not a valid cost."""
    if isinstance(value, bool) or not isinstance(value, int):
        raise DestinationError(f"{field_name} must be a whole number of PKR.")
    if value < 0 or (value == 0 and not allow_zero):
        raise DestinationError(f"{field_name} must be {'zero or more' if allow_zero else 'greater than zero'}.")
    return value


class Destination:
    """One Pakistani destination with its estimated costs (all in PKR).

    The attributes are private and exposed through read-only properties, so a
    destination cannot be changed by accident after it has been validated.
    """

    def __init__(self, name, region, category, transport_costs, accommodation_costs,
                 food_cost_per_person_day, activities_cost_per_person_day,
                 miscellaneous_cost_per_person_day, room_capacity, travel_categories,
                 activities=(), highlights=()):
        try:
            self._name = validate_text(name, "Destination name", 40)
            self._region = validate_text(region, "Region", 40)
        except ValidationError as error:
            raise DestinationError(str(error)) from None
        if category not in DESTINATION_TYPES or category == "Any":
            raise DestinationError(f"{self._name}: category must be one of "
                                   f"{', '.join(t for t in DESTINATION_TYPES if t != 'Any')}.")
        self._category = category

        if not isinstance(transport_costs, dict) or not transport_costs:
            raise DestinationError(f"{self._name}: transportation costs are missing.")
        self._transport_costs = {}
        for mode, cost in transport_costs.items():
            if mode not in TRANSPORT_MODES:
                raise DestinationError(f"{self._name}: unknown transport mode '{mode}'.")
            self._transport_costs[mode] = _positive_int(cost, f"{self._name} {mode} cost")

        if not isinstance(accommodation_costs, dict) or not accommodation_costs:
            raise DestinationError(f"{self._name}: accommodation costs are missing.")
        self._accommodation_costs = {}
        for kind, cost in accommodation_costs.items():
            if kind not in ACCOMMODATION_TYPES:
                raise DestinationError(f"{self._name}: unknown accommodation type '{kind}'.")
            self._accommodation_costs[kind] = _positive_int(cost, f"{self._name} {kind} cost")

        self._food = _positive_int(food_cost_per_person_day, f"{self._name} food cost")
        self._activities_cost = _positive_int(activities_cost_per_person_day, f"{self._name} activities cost", True)
        self._misc = _positive_int(miscellaneous_cost_per_person_day, f"{self._name} miscellaneous cost", True)
        self._room_capacity = _positive_int(room_capacity, f"{self._name} room capacity")

        categories = list(travel_categories) if isinstance(travel_categories, (list, tuple)) else []
        if not categories or any(c not in TRAVEL_CATEGORIES for c in categories):
            raise DestinationError(f"{self._name}: travel categories must be a list of {', '.join(TRAVEL_CATEGORIES)}.")
        self._travel_categories = tuple(categories)
        self._activities = tuple(str(a) for a in activities)
        self._highlights = tuple(str(h) for h in highlights)

    # --- read-only properties ---
    @property
    def name(self) -> str:
        return self._name

    @property
    def region(self) -> str:
        return self._region

    @property
    def category(self) -> str:
        return self._category

    @property
    def food_cost_per_person_day(self) -> int:
        return self._food

    @property
    def activities_cost_per_person_day(self) -> int:
        return self._activities_cost

    @property
    def miscellaneous_cost_per_person_day(self) -> int:
        return self._misc

    @property
    def room_capacity(self) -> int:
        return self._room_capacity

    @property
    def travel_categories(self) -> tuple:
        return self._travel_categories

    @property
    def activities(self) -> tuple:
        return self._activities

    @property
    def highlights(self) -> tuple:
        return self._highlights

    @property
    def transport_modes(self) -> tuple:
        return tuple(self._transport_costs)

    @property
    def accommodation_types(self) -> tuple:
        return tuple(self._accommodation_costs)

    # --- queries ---
    def has_transport(self, mode: str) -> bool:
        return mode in self._transport_costs

    def transport_cost(self, mode: str) -> int:
        """Round-trip transport cost per person for ``mode`` (from the reference city)."""
        if mode not in self._transport_costs:
            raise ValidationError(f"{mode} is not available for {self._name}. "
                                  f"Available: {', '.join(self._transport_costs)}.")
        return self._transport_costs[mode]

    def has_accommodation(self, kind: str) -> bool:
        return kind in self._accommodation_costs

    def room_cost(self, kind: str) -> int:
        """Cost of one room for one night for the accommodation type ``kind``."""
        if kind not in self._accommodation_costs:
            raise ValidationError(f"{kind} is not available in {self._name}. "
                                  f"Available: {', '.join(self._accommodation_costs)}.")
        return self._accommodation_costs[kind]

    def supports_category(self, travel_category: str) -> bool:
        return travel_category in self._travel_categories

    # --- conversion ---
    def to_dict(self) -> dict:
        return {"name": self._name, "region": self._region, "category": self._category,
                "transport_cost_per_person": dict(self._transport_costs),
                "accommodation_cost_per_room_night": dict(self._accommodation_costs),
                "food_cost_per_person_day": self._food,
                "activities_cost_per_person_day": self._activities_cost,
                "miscellaneous_cost_per_person_day": self._misc,
                "room_capacity": self._room_capacity,
                "travel_categories": list(self._travel_categories),
                "activities": list(self._activities), "highlights": list(self._highlights)}

    @classmethod
    def from_dict(cls, data) -> "Destination":
        """Build a destination from a JSON dictionary; raises DestinationError if anything is missing."""
        if not isinstance(data, dict):
            raise DestinationError("Each destination must be a JSON object.")
        required = ("name", "region", "category", "transport_cost_per_person",
                    "accommodation_cost_per_room_night", "food_cost_per_person_day",
                    "activities_cost_per_person_day", "miscellaneous_cost_per_person_day",
                    "room_capacity", "travel_categories")
        missing = [key for key in required if key not in data]
        if missing:
            label = data.get("name", "unnamed destination")
            raise DestinationError(f"{label}: missing cost information ({', '.join(missing)}).")
        return cls(data["name"], data["region"], data["category"], data["transport_cost_per_person"],
                   data["accommodation_cost_per_room_night"], data["food_cost_per_person_day"],
                   data["activities_cost_per_person_day"], data["miscellaneous_cost_per_person_day"],
                   data["room_capacity"], data["travel_categories"],
                   data.get("activities", ()), data.get("highlights", ()))

    def __repr__(self) -> str:
        return f"Destination({self._name!r}, {self._category!r})"


DEFAULT_ASSUMPTIONS = {
    "emergency_allowance_percent": 10,
    "local_transport_percent": 20,
    "departure_city_percent": {"Islamabad": 100, "Rawalpindi": 100, "Peshawar": 90, "Lahore": 115,
                               "Sialkot": 120, "Faisalabad": 125, "Multan": 145, "Quetta": 185, "Karachi": 190},
    "category_percent": {"Budget": {"food": 80, "activities": 70, "miscellaneous": 80},
                         "Standard": {"food": 100, "activities": 100, "miscellaneous": 100},
                         "Premium": {"food": 160, "activities": 150, "miscellaneous": 150}},
    "transport_priority": {"Budget": ["Bus", "Private Car", "Flight"],
                           "Standard": ["Private Car", "Bus", "Flight"],
                           "Premium": ["Flight", "Private Car", "Bus"]},
    "accommodation_priority": {"Budget": ["Guest House", "Standard Hotel", "Luxury Hotel"],
                               "Standard": ["Standard Hotel", "Guest House", "Luxury Hotel"],
                               "Premium": ["Luxury Hotel", "Standard Hotel", "Guest House"]},
}


class CostAssumptions:
    """The percentages and rules shared by every destination (see destinations.json)."""

    def __init__(self, data=None):
        data = DEFAULT_ASSUMPTIONS if data is None else data
        if not isinstance(data, dict):
            raise DestinationError("Cost assumptions must be a JSON object.")
        try:
            self.emergency_percent = _positive_int(data["emergency_allowance_percent"], "Emergency allowance percent", True)
            self.local_transport_percent = _positive_int(data["local_transport_percent"], "Local transport percent")
            self.departure_city_percent = {
                str(city): _positive_int(pct, f"Departure percent for {city}")
                for city, pct in dict(data["departure_city_percent"]).items()}
            self.category_percent = {}
            for category in TRAVEL_CATEGORIES:
                row = data["category_percent"][category]
                self.category_percent[category] = {
                    key: _positive_int(row[key], f"{category} {key} percent")
                    for key in ("food", "activities", "miscellaneous")}
            self.transport_priority = self._priority(data["transport_priority"], TRANSPORT_MODES)
            self.accommodation_priority = self._priority(data["accommodation_priority"], ACCOMMODATION_TYPES)
        except (KeyError, TypeError, ValueError, AttributeError) as error:
            if isinstance(error, DestinationError):
                raise
            raise DestinationError(f"Cost assumptions are incomplete or invalid ({error!r}).") from None
        if not self.departure_city_percent:
            raise DestinationError("At least one departure city is required.")
        if self.emergency_percent > 100:
            raise DestinationError("Emergency allowance percent cannot be more than 100.")

    @staticmethod
    def _priority(table, allowed) -> dict:
        result = {}
        for category in TRAVEL_CATEGORIES:
            order = list(table[category])
            if not order or any(item not in allowed for item in order):
                raise DestinationError(f"Invalid preference order for {category}.")
            result[category] = order
        return result

    @property
    def departure_cities(self) -> tuple:
        return tuple(self.departure_city_percent)

    def to_dict(self) -> dict:
        return {"emergency_allowance_percent": self.emergency_percent,
                "local_transport_percent": self.local_transport_percent,
                "departure_city_percent": dict(self.departure_city_percent),
                "category_percent": {k: dict(v) for k, v in self.category_percent.items()},
                "transport_priority": {k: list(v) for k, v in self.transport_priority.items()},
                "accommodation_priority": {k: list(v) for k, v in self.accommodation_priority.items()}}
