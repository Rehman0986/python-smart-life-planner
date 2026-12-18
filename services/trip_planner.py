"""The trip planner: creates plans, recommends destinations and manages review / confirm / cancel of changes."""

from __future__ import annotations

from datetime import datetime
from typing import Callable, Optional

from models.destination import Destination
from models.trip import TripPlan, TripRequest
from services.plan_factory import TripPlanFactory
from services.trip_optimizer import OptimizationReport, TripOptimizer
from utils.validators import ValidationError


class UnknownDestinationError(ValidationError):
    """The destination name is not in the destination database."""


class PlanStateError(RuntimeError):
    """An action was requested that does not make sense in the current state (e.g. confirm with no draft)."""


class TripPlanner:
    """Holds the confirmed plan and an optional draft, and never lets an unconfirmed change overwrite the confirmed plan."""

    def __init__(self, destinations: dict, factory: TripPlanFactory, optimizer: TripOptimizer,
                 confirmed_history: Optional[list] = None,
                 save_callback: Optional[Callable[[list], None]] = None,
                 clock: Callable[[], datetime] = datetime.now):
        self._destinations = destinations
        self._factory = factory
        self._optimizer = optimizer
        self._history = list(confirmed_history or [])        # every confirmed plan, oldest first
        self._save_callback = save_callback
        self._clock = clock
        self._draft: Optional[TripPlan] = None

    # ---------------------------------------------------------------- state
    @property
    def destination_names(self) -> list:
        return sorted(self._destinations)

    @property
    def confirmed_plan(self) -> Optional[TripPlan]:
        return self._history[-1] if self._history else None

    @property
    def draft_plan(self) -> Optional[TripPlan]:
        return self._draft

    @property
    def current_plan(self) -> Optional[TripPlan]:
        """The draft if there is one, otherwise the latest confirmed plan."""
        return self._draft or self.confirmed_plan

    @property
    def has_pending_changes(self) -> bool:
        return self._draft is not None

    @property
    def history(self) -> list:
        return list(self._history)

    # ---------------------------------------------------------------- lookup
    def get_destination(self, name) -> Destination:
        if not isinstance(name, str) or not name.strip():
            raise UnknownDestinationError("Destination cannot be empty. "
                                          f"Choose from: {', '.join(self.destination_names)}.")
        wanted = name.strip().casefold()
        for known, destination in self._destinations.items():
            if known.casefold() == wanted:
                return destination
        raise UnknownDestinationError(f"Unknown destination '{name.strip()}'. "
                                      f"Choose from: {', '.join(self.destination_names)}.")

    # ---------------------------------------------------------------- planning
    def create_plan(self, request: TripRequest) -> TripPlan:
        """Price a trip and keep it as the draft. It is NOT confirmed yet."""
        destination = self.get_destination(request.destination)
        plan = self._factory.create_plan(destination, request)
        self._draft = plan
        return plan

    def explain(self, plan: TripPlan) -> str:
        """A plain-English sentence about how the plan compares with its budget."""
        return self._factory.checker.explain(plan.feasibility)

    def analyse(self, plan: Optional[TripPlan] = None) -> OptimizationReport:
        plan = plan or self.current_plan
        if plan is None:
            raise PlanStateError("There is no trip plan to analyse.")
        return self._optimizer.analyse(plan)

    @property
    def departure_cities(self) -> tuple:
        return self._factory.calculator.assumptions.departure_cities

    def price_all_destinations(self, request: TripRequest) -> list:
        """Price the request at every matching destination (affordable or not), cheapest first."""
        plans = []
        for name in self.destination_names:
            destination = self._destinations[name]
            if request.destination_type != "Any" and destination.category != request.destination_type:
                continue
            try:
                plans.append(self._factory.create_plan(destination, request.with_changes(destination=name)))
            except ValidationError:
                continue                       # e.g. the travel category is not offered there
        return sorted(plans, key=lambda plan: plan.breakdown.total)

    def recommend_destinations(self, request: TripRequest) -> list:
        """Affordable destinations for the request's budget, travellers, days, nights and type (may be empty)."""
        return self._optimizer.affordable_destinations(request)

    # ---------------------------------------------------------------- dynamic modification
    def propose_changes(self, **changes) -> TripPlan:
        """Recalculate the plan with changed parameters. The result is a draft; the confirmed plan is untouched."""
        base = self.current_plan
        if base is None:
            raise PlanStateError("There is no trip plan to modify. Create a plan first.")
        if "destination" in changes:
            self.get_destination(changes["destination"])         # validate before changing anything
            changes["destination"] = self.get_destination(changes["destination"]).name
        new_request = base.request.with_changes(**changes)
        destination = self.get_destination(new_request.destination)
        plan = self._factory.create_plan(destination, new_request)   # may raise; the draft is only replaced on success
        self._draft = plan
        return plan

    def cancel_changes(self) -> Optional[TripPlan]:
        """Throw the draft away. The previous confirmed plan stays exactly as it was."""
        self._draft = None
        return self.confirmed_plan

    def confirm_plan(self) -> TripPlan:
        """Confirm the draft, save it, and make it the current confirmed plan."""
        if self._draft is None:
            raise PlanStateError("There is no unconfirmed plan to confirm.")
        plan_id = f"TRIP-{len(self._history) + 1:04d}"
        confirmed = self._draft.confirmed(plan_id, self._clock().isoformat(timespec="seconds"))
        if self._save_callback is not None:
            self._save_callback(self._history + [confirmed])      # if saving fails, nothing below runs
        self._history.append(confirmed)
        self._draft = None
        return confirmed
