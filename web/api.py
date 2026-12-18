"""JSON API for trips, budgets, reports and the dashboard. Every route needs a signed-in user."""

from __future__ import annotations

from datetime import date
from pathlib import Path

from flask import Blueprint, current_app, g, jsonify, request, send_file

from models.budget import BudgetError
from models.trip import FeasibilityStatus, TripRequest
from services.report_generator import ReportError
from services.trip_planner import PlanStateError
from utils.validators import (ACCOMMODATION_PREFERENCES, DESTINATION_TYPES, MAX_DAYS, MAX_TRAVELLERS,
                              TRANSPORT_PREFERENCES, TRAVEL_CATEGORIES, ValidationError)
from web.app import ApiError
from web.auth import json_body, login_required
from web.serializers import budget_to_dict, destination_to_dict, optimization_to_dict, plan_summary, plan_to_dict

api_bp = Blueprint("api", __name__)

BUDGET_TYPES = [{"key": "home_kitchen", "label": "Home & Kitchen"}, {"key": "personal_finance", "label": "Personal Finance"}]


def _workspace(write: bool = False):
    """Build the signed-in user's services. Writers hold the user's lock so two requests cannot overwrite each other."""
    store = current_app.extensions["store"]
    lock = store.lock_for(g.user["id"])
    return store, lock


def read_workspace():
    store, _ = _workspace()
    return store.workspace(g.user["id"])


class locked_workspace:
    """``with locked_workspace() as ws:`` loads fresh data, blocks other writers for this user, then releases."""

    def __enter__(self):
        store, self._lock = _workspace(write=True)
        self._lock.acquire()
        return store.workspace(g.user["id"])

    def __exit__(self, *exc):
        self._lock.release()
        return False


def trip_request_from(data: dict) -> TripRequest:
    destination = data.get("destination")
    destination = destination.strip() if isinstance(destination, str) and destination.strip() else None
    return TripRequest(budget=data.get("budget"), travellers=data.get("travellers"), days=data.get("days"),
                       nights=data.get("nights"), departure_city=data.get("departure_city"),
                       destination=destination, destination_type=data.get("destination_type") or "Any",
                       travel_category=data.get("travel_category") or "Standard",
                       transport_preference=data.get("transport_preference") or "Auto",
                       accommodation_preference=data.get("accommodation_preference") or "Auto")


def budget_or_404(ws, month: str, type_key: str):
    budget = ws.budgets.find_budget(month, type_key)
    if budget is None:
        raise ApiError("That budget does not exist.", 404)
    return budget


# ====================================================================== meta + dashboard
@api_bp.get("/meta")
@login_required
def meta():
    ws = read_workspace()
    return jsonify(
        destinations=[destination_to_dict(ws.planner.get_destination(n)) for n in ws.planner.destination_names],
        departure_cities=list(ws.planner.departure_cities),
        travel_categories=list(TRAVEL_CATEGORIES), destination_types=list(DESTINATION_TYPES),
        transport_preferences=list(TRANSPORT_PREFERENCES), accommodation_preferences=list(ACCOMMODATION_PREFERENCES),
        budget_types=BUDGET_TYPES, limits={"travellers": MAX_TRAVELLERS, "days": MAX_DAYS},
        warnings=ws.warnings)


def _trip_row(plan) -> dict:
    row = plan_summary(plan)
    row.update(plan_id=plan.plan_id, confirmed_at=plan.confirmed_at)
    return row


@api_bp.get("/dashboard")
@login_required
def dashboard():
    ws = read_workspace()
    trips = [_trip_row(p) for p in reversed(ws.planner.history)]
    budgets = ws.budgets.budgets
    this_month = date.today().strftime("%Y-%m")
    reports = list(reversed(ws.data.load_reports()))
    return jsonify(
        counts={"trips": len(trips), "budgets": len(budgets), "reports": len(reports)},
        recent_trips=trips[:3], recent_reports=reports[:3],
        current_budgets=[budget_to_dict(b, False) for b in budgets if b.month == this_month],
        recent_budgets=[budget_to_dict(b, False) for b in budgets[:3]], month=this_month,
        warnings=ws.warnings)


# ====================================================================== trips
@api_bp.post("/trips/plan")
@login_required
def plan_trip():
    ws = read_workspace()
    request_ = trip_request_from(json_body())
    if request_.destination is None:
        options = ws.planner.recommend_destinations(request_)
        if options:
            return jsonify(mode="recommendations", recommendations=[plan_summary(p) for p in options])
        cheapest = ws.planner.price_all_destinations(request_)[:3]
        return jsonify(mode="none_affordable", cheapest=[plan_summary(p) for p in cheapest])
    plan = ws.planner.create_plan(request_)
    over = plan.feasibility.status is FeasibilityStatus.OVER_BUDGET
    return jsonify(mode="plan", plan=plan_to_dict(plan, ws.planner.explain(plan)),
                   optimization=optimization_to_dict(ws.planner.analyse(plan)) if over else None)


@api_bp.post("/trips/confirm")
@login_required
def confirm_trip():
    """Recalculate on the server (never trust numbers from the browser), then confirm and save."""
    with locked_workspace() as ws:
        request_ = trip_request_from(json_body())
        if request_.destination is None:
            raise ValidationError("Choose a destination before confirming.")
        plan = ws.planner.create_plan(request_)
        latest = ws.planner.confirmed_plan
        if latest and (latest.request, latest.destination, latest.transport_mode, latest.accommodation_type,
                       latest.breakdown) == (plan.request, plan.destination, plan.transport_mode,
                                             plan.accommodation_type, plan.breakdown):
            return jsonify(plan=plan_to_dict(latest, ws.planner.explain(latest)), already_saved=True)
        confirmed = ws.planner.confirm_plan()
        return jsonify(plan=plan_to_dict(confirmed, ws.planner.explain(confirmed)), already_saved=False), 201


@api_bp.get("/trips")
@login_required
def list_trips():
    ws = read_workspace()
    return jsonify(trips=[_trip_row(p) for p in reversed(ws.planner.history)], warnings=ws.warnings)


def _find_trip(ws, plan_id):
    plan = next((p for p in ws.planner.history if p.plan_id == plan_id), None)
    if plan is None:
        raise ApiError("That trip was not found.", 404)
    return plan


@api_bp.get("/trips/<plan_id>")
@login_required
def get_trip(plan_id):
    ws = read_workspace()
    plan = _find_trip(ws, plan_id)
    over = plan.feasibility.status is FeasibilityStatus.OVER_BUDGET
    return jsonify(plan=plan_to_dict(plan, ws.planner.explain(plan)),
                   optimization=optimization_to_dict(ws.planner.analyse(plan)) if over else None)


@api_bp.post("/trips/<plan_id>/pdf")
@login_required
def trip_pdf(plan_id):
    with locked_workspace() as ws:
        plan = _find_trip(ws, plan_id)
        record = ws.pdf_generator().generate_trip_pdf(plan)
        ws.data.add_report(record._asdict())
        return jsonify(report=record._asdict()), 201


# ====================================================================== budgets
@api_bp.get("/budgets")
@login_required
def list_budgets():
    ws = read_workspace()
    return jsonify(budgets=[budget_to_dict(b, False) for b in ws.budgets.budgets], warnings=ws.warnings)


@api_bp.post("/budgets")
@login_required
def create_budget():
    data = json_body()
    with locked_workspace() as ws:
        budget = ws.budgets.create_budget(data.get("type"), data.get("month"), data.get("total_available"))
        ws.save_budgets()
        return jsonify(budget=budget_to_dict(budget)), 201


@api_bp.get("/budgets/<month>/<type_key>")
@login_required
def get_budget(month, type_key):
    ws = read_workspace()
    return jsonify(budget=budget_to_dict(budget_or_404(ws, month, type_key)))


@api_bp.delete("/budgets/<month>/<type_key>")
@login_required
def delete_budget(month, type_key):
    with locked_workspace() as ws:
        budget = budget_or_404(ws, month, type_key)
        ws.budgets.delete_budget(budget.key)
        ws.save_budgets()
        return jsonify(ok=True)


def _category_name() -> str:
    name = request.args.get("name", "")
    if not name:
        raise ValidationError("Category name is required.")
    return name


@api_bp.post("/budgets/<month>/<type_key>/categories")
@login_required
def add_category(month, type_key):
    data = json_body()
    with locked_workspace() as ws:
        budget = budget_or_404(ws, month, type_key)
        ws.budgets.add_category(budget, data.get("name"), data.get("planned") or 0)
        ws.save_budgets()
        return jsonify(budget=budget_to_dict(budget)), 201


@api_bp.patch("/budgets/<month>/<type_key>/categories")
@login_required
def update_category(month, type_key):
    data, name = json_body(), _category_name()
    with locked_workspace() as ws:
        budget = budget_or_404(ws, month, type_key)
        if "planned" in data:
            ws.budgets.set_planned(budget, name, data["planned"])
        if data.get("new_name"):
            budget.rename_category(name, data["new_name"])
        ws.save_budgets()
        return jsonify(budget=budget_to_dict(budget))


@api_bp.delete("/budgets/<month>/<type_key>/categories")
@login_required
def remove_category(month, type_key):
    name = _category_name()
    with locked_workspace() as ws:
        budget = budget_or_404(ws, month, type_key)
        ws.budgets.remove_category(budget, name)
        ws.save_budgets()
        return jsonify(budget=budget_to_dict(budget))


@api_bp.post("/budgets/<month>/<type_key>/expenses")
@login_required
def add_expense(month, type_key):
    data = json_body()
    with locked_workspace() as ws:
        budget = budget_or_404(ws, month, type_key)
        ws.budgets.record_expense(budget, data.get("category"), data.get("description"), data.get("amount"),
                                  data.get("date"))
        ws.save_budgets()
        return jsonify(budget=budget_to_dict(budget)), 201


@api_bp.patch("/budgets/<month>/<type_key>/expenses/<expense_id>")
@login_required
def update_expense(month, type_key, expense_id):
    data = json_body()
    changes = {k: data[k] for k in ("category", "description", "amount") if k in data}
    if "date" in data:
        changes["expense_date"] = data["date"]
    with locked_workspace() as ws:
        budget = budget_or_404(ws, month, type_key)
        ws.budgets.update_expense(budget, expense_id, **changes)
        ws.save_budgets()
        return jsonify(budget=budget_to_dict(budget))


@api_bp.delete("/budgets/<month>/<type_key>/expenses/<expense_id>")
@login_required
def delete_expense(month, type_key, expense_id):
    with locked_workspace() as ws:
        budget = budget_or_404(ws, month, type_key)
        ws.budgets.delete_expense(budget, expense_id)
        ws.save_budgets()
        return jsonify(budget=budget_to_dict(budget))


@api_bp.post("/budgets/<month>/<type_key>/confirm")
@login_required
def confirm_budget(month, type_key):
    """Confirm the budget and create its PDF in one step (same order as the console app)."""
    with locked_workspace() as ws:
        budget = budget_or_404(ws, month, type_key)
        generator = ws.pdf_generator()            # fails first if developer details are missing
        ws.budgets.confirm_budget(budget)
        record = generator.generate_budget_pdf(budget)
        ws.data.add_report(record._asdict())
        ws.save_budgets()
        return jsonify(budget=budget_to_dict(budget), report=record._asdict()), 201


# ====================================================================== reports
@api_bp.get("/reports")
@login_required
def list_reports():
    ws = read_workspace()
    rows = []
    for record in reversed(ws.data.load_reports()):
        rows.append({**record, "exists": (ws.data.reports_dir / Path(record["filename"]).name).is_file()})
    return jsonify(reports=rows, warnings=ws.data.pop_warnings())


@api_bp.get("/reports/<report_id>/download")
@login_required
def download_report(report_id):
    ws = read_workspace()
    record = next((r for r in ws.data.load_reports() if r["report_id"] == report_id), None)
    if record is None:
        raise ApiError("That report was not found.", 404)
    path = ws.data.reports_dir / Path(record["filename"]).name      # .name blocks any path tricks
    if not path.is_file():
        raise ApiError("The PDF file is missing from the reports folder.", 404)
    return send_file(path, mimetype="application/pdf", as_attachment=request.args.get("inline") != "1",
                     download_name=path.name)


@api_bp.get("/developer")
@login_required
def developer():
    ws = read_workspace()
    info = ws.data.load_developer_info()
    return jsonify(developer=info._asdict())
