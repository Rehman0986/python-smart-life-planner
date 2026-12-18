"""Turns models into plain JSON-friendly dictionaries for the API."""

from __future__ import annotations

from decimal import Decimal

from models.trip import FeasibilityStatus


def money(value) -> float:
    return float(value) if isinstance(value, Decimal) else value


def plan_summary(plan) -> dict:
    """Compact version of a plan, used in lists and alternatives. Includes the request so the UI can apply it."""
    b, f = plan.breakdown, plan.feasibility
    return {"destination": plan.destination, "region": plan.region, "category": plan.category,
            "transport_mode": plan.transport_mode, "accommodation_type": plan.accommodation_type,
            "travellers": b.travellers, "days": b.days, "nights": b.nights,
            "total": b.total, "cost_per_person": b.cost_per_person, "remaining": f.remaining,
            "shortage": f.shortage, "status": f.status.value, "request": plan.request.to_dict()}


def plan_to_dict(plan, explanation: str = "") -> dict:
    b, f, r = plan.breakdown, plan.feasibility, plan.request
    lines = [
        {"key": "transportation", "label": "Transportation", "amount": b.transportation,
         "detail": f"{plan.transport_mode}: PKR {b.transport_cost_per_person:,} x {b.travellers}"},
        {"key": "accommodation", "label": "Accommodation", "amount": b.accommodation,
         "detail": f"{plan.accommodation_type}: {b.rooms} room(s) x {b.nights} night(s)"},
        {"key": "food", "label": "Food", "amount": b.food,
         "detail": f"{b.travellers} traveller(s) x {b.days} day(s)"},
        {"key": "activities", "label": "Activities", "amount": b.activities, "detail": "Entry fees and experiences"},
        {"key": "miscellaneous", "label": "Miscellaneous", "amount": b.miscellaneous, "detail": "Local transport, tips, extras"},
        {"key": "emergency", "label": "Emergency allowance", "amount": b.emergency_allowance,
         "detail": f"{b.emergency_percent}% safety cushion"},
    ]
    return {"plan_id": plan.plan_id, "confirmed_at": plan.confirmed_at, "is_confirmed": plan.is_confirmed,
            "request": r.to_dict(), "destination": plan.destination, "region": plan.region,
            "category": plan.category, "transport_mode": plan.transport_mode,
            "accommodation_type": plan.accommodation_type, "rooms": b.rooms, "lines": lines,
            "subtotal": b.subtotal, "total": b.total, "cost_per_person": b.cost_per_person,
            "feasibility": {"status": f.status.value, "budget": f.budget, "total_cost": f.total_cost,
                            "remaining": f.remaining, "shortage": f.shortage,
                            "emergency_caused": f.emergency_caused,
                            "over": f.status is FeasibilityStatus.OVER_BUDGET},
            "explanation": explanation, "itinerary": list(plan.itinerary)}


def optimization_to_dict(report) -> dict:
    out = {"shortage": report.shortage, "notes": list(report.notes), "budget_increase": None,
           "max_travellers": report.max_travellers, "traveller_plan": None, "duration_options": [],
           "destination_options": [plan_summary(p) for p in report.destination_options],
           "preference_options": [plan_summary(p) for p in report.preference_options],
           "ranked": [{"kind": a.kind, "description": a.description, "score": a.score,
                       "plan": plan_summary(a.plan)} for a in report.ranked[:6]]}
    if report.budget_increase:
        out["budget_increase"] = {"minimum_required": report.budget_increase.minimum_required,
                                  "additional_needed": report.budget_increase.additional_needed}
    if report.traveller_plan:
        out["traveller_plan"] = plan_summary(report.traveller_plan)
    out["duration_options"] = [{"days": o.days, "nights": o.nights, "plan": plan_summary(o.plan)}
                               for o in report.duration_options[:5]]
    return out


def destination_to_dict(destination) -> dict:
    return {"name": destination.name, "region": destination.region, "category": destination.category,
            "highlights": list(destination.highlights), "activities": list(destination.activities),
            "transport_modes": list(destination.transport_modes),
            "accommodation_types": list(destination.accommodation_types),
            "travel_categories": list(destination.travel_categories),
            "food_per_person_day": destination.food_cost_per_person_day}


def budget_to_dict(budget, with_details: bool = True) -> dict:
    statuses = budget.category_statuses()
    out = {"key": budget.key, "month": budget.month, "type": budget.TYPE_KEY, "type_label": budget.TYPE_LABEL,
           "total_available": money(budget.total_available), "total_planned": money(budget.total_planned()),
           "total_actual": money(budget.total_actual()), "remaining": money(budget.remaining_balance()),
           "savings": money(budget.savings()), "savings_percentage": money(budget.savings_percentage()),
           "unallocated": money(budget.unallocated()), "overspent": budget.is_overspent(),
           "overspent_categories": len(budget.overspent_categories()),
           "confirmed": budget.is_confirmed, "confirmed_at": budget.confirmed_at,
           "expense_count": len(budget.expenses)}
    if with_details:
        savings_names = budget.SAVINGS_CATEGORIES
        counts = {}
        for e in budget.expenses:
            counts[e.category] = counts.get(e.category, 0) + 1
        out["categories"] = [{"name": s.category, "planned": money(s.planned), "actual": money(s.actual),
                              "difference": money(s.difference), "overspent": s.actual > s.planned,
                              "is_savings": s.category.casefold() in savings_names,
                              "expense_count": counts.get(s.category, 0)} for s in statuses]
        out["expenses"] = [{"id": e.expense_id, "date": e.date.isoformat(), "category": e.category,
                            "description": e.description, "amount": money(e.amount)}
                           for e in sorted(budget.expenses, key=lambda e: (e.date, e.expense_id), reverse=True)]
    return out
