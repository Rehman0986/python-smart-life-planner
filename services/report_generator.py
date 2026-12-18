"""Builds report data (summaries) for confirmed trips and budgets. PDF drawing lives in pdf/pdf_generator.py."""

from __future__ import annotations

import uuid
from collections import namedtuple
from dataclasses import dataclass
from datetime import datetime
from typing import Callable, Optional

from models.budget import Budget, CategoryStatus
from models.trip import FeasibilityStatus, TripPlan
from utils.calculations import format_pkr

ReportRecord = namedtuple("ReportRecord", ["report_id", "kind", "title", "filename", "created_at"])


class ReportError(ValueError):
    """The report data is missing or invalid."""


class PlanNotConfirmedError(ReportError):
    """A final report was requested before the trip plan was confirmed."""


class BudgetNotConfirmedError(ReportError):
    """A final report was requested before the monthly budget was confirmed."""


@dataclass(frozen=True)
class TripReport:
    """Everything shown in a trip report."""
    report_id: str
    generated_at: str
    plan_id: Optional[str]
    destination: str
    region: str
    departure_city: str
    travellers: int
    days: int
    nights: int
    travel_category: str
    transport_mode: str
    accommodation_type: str
    rooms: int
    breakdown_rows: tuple
    subtotal: int
    total_cost: int
    cost_per_person: int
    budget: int
    difference_label: str
    difference: int
    status: str
    itinerary: tuple


@dataclass(frozen=True)
class BudgetReport:
    """Everything shown in a monthly budget report."""
    report_id: str
    generated_at: str
    month: str
    budget_type: str
    total_available: object
    rows: tuple
    total_planned: object
    total_actual: object
    remaining_balance: object
    savings: object
    savings_percentage: object
    overspent: tuple
    unallocated: object
    overall_overspent: bool
    savings_contributions: object
    expenses: tuple


class ReportGenerator:
    """Creates report IDs and report summaries. ``clock`` and ``id_factory`` can be replaced in tests."""

    PREFIXES = {"trip": "TRP", "budget": "BUD"}

    def __init__(self, clock: Callable[[], datetime] = datetime.now, id_factory: Optional[Callable[[], str]] = None):
        self._clock = clock
        self._id_factory = id_factory or (lambda: uuid.uuid4().hex[:4].upper())

    def new_report_id(self, kind: str) -> str:
        """A unique ID such as TRP-20261123-153012-A1B2."""
        if kind not in self.PREFIXES:
            raise ReportError(f"Unknown report kind '{kind}'.")
        stamp = self._clock().strftime("%Y%m%d-%H%M%S")
        return f"{self.PREFIXES[kind]}-{stamp}-{self._id_factory()}"

    def trip_report(self, plan, report_id: Optional[str] = None) -> TripReport:
        """Summarise a trip plan. The numbers come straight from the plan's own breakdown."""
        if not isinstance(plan, TripPlan):
            raise ReportError("A trip plan is required to create a trip report.")
        b = plan.breakdown
        r = plan.request
        rows = (
            (f"Transportation ({plan.transport_mode}, {format_pkr(b.transport_cost_per_person)} x {b.travellers})", b.transportation),
            (f"Accommodation ({plan.accommodation_type}, {b.rooms} room(s) x {b.nights} night(s))", b.accommodation),
            (f"Food ({b.travellers} traveller(s) x {b.days} day(s))", b.food),
            ("Activities", b.activities),
            ("Miscellaneous expenses", b.miscellaneous),
            (f"Emergency allowance ({b.emergency_percent}%)", b.emergency_allowance),
        )
        over = plan.feasibility.status is FeasibilityStatus.OVER_BUDGET
        return TripReport(
            report_id=report_id or self.new_report_id("trip"), generated_at=self._clock().strftime("%Y-%m-%d %H:%M"),
            plan_id=plan.plan_id, destination=plan.destination, region=plan.region, departure_city=r.departure_city,
            travellers=r.travellers, days=r.days, nights=r.nights, travel_category=r.travel_category,
            transport_mode=plan.transport_mode, accommodation_type=plan.accommodation_type, rooms=b.rooms,
            breakdown_rows=rows, subtotal=b.subtotal, total_cost=b.total, cost_per_person=b.cost_per_person,
            budget=r.budget, difference_label="Shortage" if over else "Remaining balance",
            difference=plan.feasibility.shortage if over else plan.feasibility.remaining,
            status=plan.feasibility.status.value, itinerary=tuple(plan.itinerary))

    def budget_report(self, budget, report_id: Optional[str] = None) -> BudgetReport:
        """Summarise a monthly budget using the budget's own calculations."""
        if not isinstance(budget, Budget):
            raise ReportError("A budget is required to create a monthly report.")
        expenses = tuple((e.expense_id, e.date.isoformat(), e.category, e.description, e.amount)
                         for e in sorted(budget.expenses, key=lambda e: (e.date, e.expense_id)))
        return BudgetReport(
            report_id=report_id or self.new_report_id("budget"), generated_at=self._clock().strftime("%Y-%m-%d %H:%M"),
            month=budget.month, budget_type=budget.TYPE_LABEL, total_available=budget.total_available,
            rows=tuple(budget.category_statuses()), total_planned=budget.total_planned(),
            total_actual=budget.total_actual(), remaining_balance=budget.remaining_balance(),
            savings=budget.savings(), savings_percentage=budget.savings_percentage(),
            overspent=tuple(budget.overspent_categories()), unallocated=budget.unallocated(),
            overall_overspent=budget.is_overspent(), savings_contributions=budget.savings_contributions(),
            expenses=expenses)

    # ---------------------------------------------------------------- plain-text versions for the terminal
    @staticmethod
    def format_trip_report(report: TripReport) -> str:
        lines = [f"Destination : {report.destination} ({report.region})",
                 f"From        : {report.departure_city}",
                 f"Travellers  : {report.travellers}    Days: {report.days}    Nights: {report.nights}",
                 f"Category    : {report.travel_category} | {report.transport_mode} | {report.accommodation_type}", ""]
        lines += [f"  {label:<62}{format_pkr(amount):>16}" for label, amount in report.breakdown_rows]
        lines += [f"  {'Total estimated cost':<62}{format_pkr(report.total_cost):>16}",
                  f"  {'Cost per person':<62}{format_pkr(report.cost_per_person):>16}",
                  f"  {'Available budget':<62}{format_pkr(report.budget):>16}",
                  f"  {report.difference_label:<62}{format_pkr(report.difference):>16}",
                  f"  Status: {report.status}"]
        return "\n".join(lines)

    @staticmethod
    def format_budget_report(report: BudgetReport) -> str:
        lines = [f"{report.budget_type} budget for {report.month}",
                 f"Available amount: {format_pkr(report.total_available)}", "",
                 f"  {'Category':<30}{'Planned':>17}{'Actual':>17}{'Difference':>17}"]
        for row in report.rows:
            lines.append(f"  {row.category:<30}{format_pkr(row.planned):>17}{format_pkr(row.actual):>17}"
                         f"{format_pkr(row.difference):>17}")
        lines += ["", f"  Total planned     : {format_pkr(report.total_planned)}",
                  f"  Total actual      : {format_pkr(report.total_actual)}",
                  f"  Remaining balance : {format_pkr(report.remaining_balance)}",
                  f"  Savings           : {format_pkr(report.savings)} ({report.savings_percentage}%)",
                  f"  Unallocated       : {format_pkr(report.unallocated)}"]
        if report.overspent:
            lines.append("  Overspent: " + ", ".join(f"{s.category} (by {format_pkr(-s.difference)})" for s in report.overspent))
        else:
            lines.append("  No category is overspent.")
        if report.overall_overspent:
            lines.append("  WARNING: total spending is more than the available amount.")
        return "\n".join(lines)
