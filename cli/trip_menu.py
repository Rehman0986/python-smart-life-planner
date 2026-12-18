"""Console menu of the Pakistan Trip Planner module."""

from __future__ import annotations

from cli.prompts import (ask, ask_choice, ask_menu, ask_yes_no, heading, pause_message, show_warnings, subheading)
from models.trip import FeasibilityStatus, TripPlan, TripRequest
from services.report_generator import ReportError
from services.trip_planner import PlanStateError, TripPlanner
from utils.calculations import format_pkr
from utils.data_manager import DeveloperConfigError, StorageError
from utils.validators import (ACCOMMODATION_PREFERENCES, DESTINATION_TYPES, TRANSPORT_PREFERENCES, TRAVEL_CATEGORIES,
                              ValidationError, validate_budget, validate_days, validate_nights, validate_travellers)

TRIP_MENU = ["Plan a new trip", "View current plan and cost breakdown", "Show alternatives for an over-budget plan",
             "Modify the trip (review, confirm or cancel)", "View the day-wise itinerary",
             "Confirm the current plan and save it", "Generate the PDF report (confirmed plan only)",
             "Back to the main menu"]

MODIFIABLE = {"budget": "Budget", "travellers": "Number of travellers", "destination": "Destination",
              "days": "Number of days", "nights": "Number of nights", "category": "Travel category",
              "transport": "Transportation preference", "accommodation": "Accommodation preference"}


class TripMenu:
    """Talks to the user; all calculations are done by TripPlanner and the services behind it."""

    def __init__(self, planner: TripPlanner, report_generator, data_manager, pdf_generator_factory):
        self._planner = planner
        self._reports = report_generator
        self._data = data_manager
        self._make_pdf_generator = pdf_generator_factory

    # ---------------------------------------------------------------- main loop
    def run(self) -> None:
        if not self._planner.destination_names:
            print("\n  The trip planner is unavailable: no valid destination data was loaded (data/destinations.json).")
            return
        actions = {1: self.plan_new_trip, 2: self.view_plan, 3: self.show_alternatives, 4: self.modify_trip,
                   5: self.view_itinerary, 6: self.confirm_plan, 7: self.generate_pdf}
        while True:
            choice = ask_menu("PAKISTAN TRIP PLANNER", TRIP_MENU)
            if choice == len(TRIP_MENU):
                if self._planner.has_pending_changes:
                    if ask_yes_no("You have an unconfirmed plan. Discard it? (y/n): "):
                        self._planner.cancel_changes()
                        pause_message("Unconfirmed changes were discarded. The confirmed plan was not changed.")
                    else:
                        continue
                return
            try:
                actions[choice]()
            except (ValidationError, PlanStateError, ReportError, StorageError, DeveloperConfigError) as error:
                print(f"  Error: {error}")

    # ---------------------------------------------------------------- display helpers
    def _show_plan(self, plan: TripPlan) -> None:
        report = self._reports.trip_report(plan)
        subheading("Trip plan" + ("" if plan.is_confirmed else " (not confirmed yet)"))
        print(self._reports.format_trip_report(report))
        print("\n  " + self._planner.explain(plan))
        print("  Note: all costs are estimates, not guaranteed market prices.")

    def _show_optimization(self, plan: TripPlan) -> None:
        report = self._planner.analyse(plan)
        subheading("Options to make this plan affordable")
        if report.budget_increase is None:
            for note in report.notes:
                print(f"  {note}")
            return
        print(f"  1. Increase the budget: you need at least {format_pkr(report.budget_increase.minimum_required)} "
              f"(additional {format_pkr(report.budget_increase.additional_needed)}).")
        if report.max_travellers:
            print(f"  2. Reduce travellers: at most {report.max_travellers} traveller(s) can go within the budget.")
        else:
            print("  2. Reduce travellers: not possible; the budget is not enough for even one traveller.")
        if report.duration_options:
            best = report.duration_options[0]
            print(f"  3. Reduce duration: longest affordable trip is {best.days} day(s) / {best.nights} night(s) "
                  f"({format_pkr(best.plan.breakdown.total)}).")
        else:
            print("  3. Reduce duration: even 1 day with 0 nights is not affordable.")
        if report.destination_options:
            names = ", ".join(f"{p.destination} ({format_pkr(p.breakdown.total)})" for p in report.destination_options[:4])
            print(f"  4. Change destination: affordable now: {names}.")
        else:
            print("  4. Change destination: no other destination fits the budget.")
        if report.preference_options:
            cheapest = report.preference_options[0]
            print(f"  5. Adjust preferences: {cheapest.transport_mode} + {cheapest.accommodation_type} costs "
                  f"{format_pkr(cheapest.breakdown.total)}.")
        else:
            print("  5. Adjust preferences: no other transport/accommodation combination fits the budget.")
        for note in report.notes:
            print(f"  Note: {note}")
        if report.ranked:
            print("\n  Ranked alternatives (affordability, destination, travellers, days, remaining budget):")
            for rank, alt in enumerate(report.ranked[:5], start=1):
                print(f"   {rank}. [{alt.kind}] {alt.description}: {format_pkr(alt.plan.breakdown.total)} "
                      f"(remaining {format_pkr(alt.plan.feasibility.remaining)}) score {alt.score}")

    # ---------------------------------------------------------------- 1. plan a new trip
    def plan_new_trip(self) -> None:
        subheading("Plan a new trip (costs are estimates)")
        budget = ask("Available budget (PKR): ", validate_budget)
        travellers = ask("Number of travellers: ", validate_travellers)
        city = ask_choice("Departure city", self._planner.departure_cities)
        days = ask("Number of days: ", validate_days)
        nights = ask(f"Number of nights (0 to {days}): ", lambda text: validate_nights(text, days))
        category = ask_choice("Travel category", TRAVEL_CATEGORIES, "Standard")
        transport = ask_choice("Transportation", TRANSPORT_PREFERENCES, "Auto")
        accommodation = ask_choice("Accommodation", ACCOMMODATION_PREFERENCES, "Auto")
        destination_type = ask_choice("Destination type", DESTINATION_TYPES, "Any")
        print(f"  Destinations: {', '.join(self._planner.destination_names)}")
        name = input("Preferred destination (press Enter to get recommendations): ").strip()

        request = TripRequest(budget, travellers, days, nights, city, name or None, destination_type, category,
                              transport, accommodation)
        if not name:
            request = self._choose_recommended(request)
            if request is None:
                return
        plan = self._planner.create_plan(request)
        self._show_plan(plan)
        if plan.feasibility.status is FeasibilityStatus.OVER_BUDGET:
            self._show_optimization(plan)
        else:
            pause_message("Use option 6 to confirm this plan, or option 4 to change it.")

    def _choose_recommended(self, request: TripRequest):
        options = self._planner.recommend_destinations(request)
        if not options:
            subheading("No destination is affordable")
            print("  No destination fits this budget with these travellers, days, nights and preferences.")
            cheapest = self._planner.price_all_destinations(request)[:3]
            for plan in cheapest:
                print(f"   - {plan.destination}: needs {format_pkr(plan.breakdown.total)} "
                      f"(additional {format_pkr(plan.feasibility.shortage)})")
            return None
        subheading("Affordable destinations (cheapest first)")
        for plan in options:
            print(f"   - {plan.destination} ({plan.category}): {format_pkr(plan.breakdown.total)}, "
                  f"remaining {format_pkr(plan.feasibility.remaining)}")
        names = [plan.destination for plan in options]
        chosen = ask_choice("Choose a destination", names, names[0])
        return request.with_changes(destination=chosen)

    # ---------------------------------------------------------------- 2, 3, 5
    def view_plan(self) -> None:
        plan = self._planner.current_plan
        if plan is None:
            raise PlanStateError("There is no trip plan yet. Choose 'Plan a new trip' first.")
        self._show_plan(plan)

    def show_alternatives(self) -> None:
        plan = self._planner.current_plan
        if plan is None:
            raise PlanStateError("There is no trip plan yet. Choose 'Plan a new trip' first.")
        self._show_optimization(plan)

    def view_itinerary(self) -> None:
        plan = self._planner.current_plan
        if plan is None:
            raise PlanStateError("There is no trip plan yet. Choose 'Plan a new trip' first.")
        subheading(f"Day-wise itinerary: {plan.destination} ({plan.request.days} days, {plan.request.nights} nights)")
        for line in plan.itinerary:
            print(f"  {line}")

    # ---------------------------------------------------------------- 4. modify
    def modify_trip(self) -> None:
        base = self._planner.current_plan
        if base is None:
            raise PlanStateError("There is no trip plan to modify. Choose 'Plan a new trip' first.")
        subheading("Modify the trip")
        print("  You can change: " + ", ".join(MODIFIABLE))
        wanted = input("Which parameters do you want to change? (separate with commas): ")
        names = [part.strip().lower() for part in wanted.split(",") if part.strip()]
        unknown = [name for name in names if name not in MODIFIABLE]
        if not names or unknown:
            raise ValidationError("Choose from: " + ", ".join(MODIFIABLE) +
                                  (f". Unknown: {', '.join(unknown)}." if unknown else "."))
        r = base.request
        changes = {}
        for name in names:
            if name == "budget":
                changes["budget"] = ask(f"New budget [{r.budget:,}]: ", validate_budget, r.budget)
            elif name == "travellers":
                changes["travellers"] = ask(f"New number of travellers [{r.travellers}]: ", validate_travellers, r.travellers)
            elif name == "destination":
                print(f"  Destinations: {', '.join(self._planner.destination_names)}")
                changes["destination"] = ask_choice("New destination", self._planner.destination_names, r.destination)
            elif name == "days":
                changes["days"] = ask(f"New number of days [{r.days}]: ", validate_days, r.days)
            elif name == "nights":
                changes["nights"] = ask(f"New number of nights [{r.nights}]: ", lambda t: validate_nights(t, changes.get("days", r.days)), r.nights)
            elif name == "category":
                changes["travel_category"] = ask_choice("Travel category", TRAVEL_CATEGORIES, r.travel_category)
            elif name == "transport":
                changes["transport_preference"] = ask_choice("Transportation", TRANSPORT_PREFERENCES, r.transport_preference)
            else:
                changes["accommodation_preference"] = ask_choice("Accommodation", ACCOMMODATION_PREFERENCES, r.accommodation_preference)

        new_plan = self._planner.propose_changes(**changes)
        subheading("Review the changes")
        before, after = base.breakdown, new_plan.breakdown
        print(f"  {'':<22}{'Before':>20}{'After':>20}")
        print(f"  {'Destination':<22}{base.destination:>20}{new_plan.destination:>20}")
        print(f"  {'Total estimated cost':<22}{format_pkr(before.total):>20}{format_pkr(after.total):>20}")
        print(f"  {'Cost per person':<22}{format_pkr(before.cost_per_person):>20}{format_pkr(after.cost_per_person):>20}")
        print(f"  {'Status':<22}{base.feasibility.status.value:>20}{new_plan.feasibility.status.value:>20}")
        self._show_plan(new_plan)
        answer = ask_choice("Apply these changes?", ["Confirm", "Keep as draft", "Cancel"], "Cancel")
        if answer == "Confirm":
            self._do_confirm()
        elif answer == "Cancel":
            self._planner.cancel_changes()
            pause_message("Changes cancelled. The previous confirmed plan was not changed.")
        else:
            pause_message("Kept as an unconfirmed draft. Use option 6 to confirm it later.")

    # ---------------------------------------------------------------- 6. confirm and 7. pdf
    def _do_confirm(self) -> None:
        plan = self._planner.confirm_plan()
        pause_message(f"Plan {plan.plan_id} confirmed and saved.")
        if plan.feasibility.status is FeasibilityStatus.OVER_BUDGET:
            pause_message("Note: this confirmed plan is over budget.")

    def confirm_plan(self) -> None:
        if not self._planner.has_pending_changes:
            raise PlanStateError("There is nothing to confirm. The current plan is already confirmed.")
        self._show_plan(self._planner.draft_plan)
        if ask_yes_no("Confirm and save this plan? (y/n): "):
            self._do_confirm()
        else:
            pause_message("Not confirmed. The plan stays a draft.")

    def generate_pdf(self) -> None:
        plan = self._planner.confirmed_plan
        generator = self._make_pdf_generator()
        record = generator.generate_trip_pdf(plan) if plan else None
        if record is None:
            raise PlanStateError("Confirm a trip plan before generating the final PDF report.")
        self._data.add_report(record._asdict())
        pause_message(f"PDF report created: reports/{record.filename}")
