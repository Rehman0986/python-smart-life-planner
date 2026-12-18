"""End-to-end tests of the console application. Typed input is scripted; all files live in tmp_path."""

import json

import pytest

from cli.app import SmartLifePlanner
from utils.data_manager import DataManager


def run_app(monkeypatch, capsys, data_manager, typed):
    """Run the whole application with the given typed lines and return everything it printed."""
    lines = iter(typed)

    def fake_input(prompt=""):
        try:
            return next(lines)
        except StopIteration:
            raise EOFError from None
    monkeypatch.setattr("builtins.input", fake_input)
    app = SmartLifePlanner(data_manager)
    try:
        app.run()
    except EOFError:
        print("[input ended]")
    return capsys.readouterr().out, app


PLAN_TRIP = ["1", "1", "150000", "4", "Lahore", "4", "3", "Standard", "Auto", "Auto", "Any", "Murree"]


class TestMainMenu:
    def test_exit_works(self, monkeypatch, capsys, data_manager):
        out, _ = run_app(monkeypatch, capsys, data_manager, ["5"])
        assert "MAIN MENU" in out and "Goodbye" in out

    @pytest.mark.parametrize("bad", ["0", "6", "abc", "", "1.5", "-1"])
    def test_invalid_menu_options_are_rejected_and_the_menu_continues(self, monkeypatch, capsys, data_manager, bad):
        out, _ = run_app(monkeypatch, capsys, data_manager, [bad, "5"])
        assert "Invalid menu option. Enter a number from 1 to 5." in out and "Goodbye" in out

    def test_developer_information(self, monkeypatch, capsys, data_manager):
        out, _ = run_app(monkeypatch, capsys, data_manager, ["4", "5"])
        assert "Test Developer" in out and "@test-dev" in out and "dev@example.com" in out

    def test_developer_information_missing(self, monkeypatch, capsys, data_manager):
        (data_manager.config_dir / "developer.json").unlink()
        out, _ = run_app(monkeypatch, capsys, data_manager, ["4", "5"])
        assert "Error: developer.json was not found" in out

    def test_previous_reports_when_there_are_none(self, monkeypatch, capsys, data_manager):
        out, _ = run_app(monkeypatch, capsys, data_manager, ["3", "5"])
        assert "No reports have been generated yet." in out

    def test_ctrl_z_ends_the_program_politely(self, monkeypatch, capsys, data_manager):
        out, _ = run_app(monkeypatch, capsys, data_manager, [])
        assert "[input ended]" in out


class TestTripModule:
    def test_plan_confirm_save_and_generate_pdf(self, monkeypatch, capsys, data_manager):
        typed = PLAN_TRIP + ["6", "y", "7", "8", "3", "5"]
        out, app = run_app(monkeypatch, capsys, data_manager, typed)
        assert "Within Budget" in out and "confirmed and saved" in out and "PDF report created: reports/trip_report_" in out
        assert "PREVIOUS REPORTS" in out and "(found)" in out
        saved = json.loads((data_manager.data_dir / "trips.json").read_text(encoding="utf-8"))
        assert len(saved["trips"]) == 1 and saved["trips"][0]["plan_id"] == "TRIP-0001"
        assert len(list(data_manager.reports_dir.glob("trip_report_*.pdf"))) == 1
        assert len(data_manager.load_reports()) == 1

    def test_pdf_before_confirmation_is_refused(self, monkeypatch, capsys, data_manager):
        out, _ = run_app(monkeypatch, capsys, data_manager, PLAN_TRIP + ["7", "8", "5"])
        assert "Confirm a trip plan before generating the final PDF report." in out
        assert not data_manager.reports_dir.exists() or not list(data_manager.reports_dir.glob("*.pdf"))

    def test_over_budget_plan_shows_dynamic_alternatives(self, monkeypatch, capsys, data_manager):
        typed = ["1", "1", "90000", "4", "Lahore", "4", "3", "Standard", "Auto", "Auto", "Any", "Murree", "8", "5"]
        out, _ = run_app(monkeypatch, capsys, data_manager, typed)
        assert "Over Budget" in out and "Increase the budget: you need at least PKR" in out
        assert "Reduce travellers" in out and "Change destination" in out and "Ranked alternatives" in out

    def test_recommendations_when_no_destination_is_given(self, monkeypatch, capsys, data_manager):
        typed = ["1", "1", "150000", "2", "Lahore", "3", "2", "Standard", "Auto", "Auto", "Lakes & Nature", "", "Naran", "8", "5"]
        out, _ = run_app(monkeypatch, capsys, data_manager, typed)
        assert "Affordable destinations (cheapest first)" in out and "Naran" in out

    def test_no_destination_is_affordable(self, monkeypatch, capsys, data_manager):
        typed = ["1", "1", "3000", "4", "Karachi", "5", "4", "Standard", "Auto", "Auto", "Any", "", "8", "5"]
        out, _ = run_app(monkeypatch, capsys, data_manager, typed)
        assert "No destination is affordable" in out

    def test_invalid_trip_inputs_are_asked_again(self, monkeypatch, capsys, data_manager):
        typed = ["1", "1", "", "abc", "-5", "0", "150000", "0", "4", "Lahore", "0", "3", "5", "2", "Standard", "Auto", "Auto",
                 "Any", "Atlantis", "8", "5"]
        out, _ = run_app(monkeypatch, capsys, data_manager, typed)
        for message in ["Budget cannot be empty.", "Budget must be a whole number", "Budget cannot be negative.",
                        "Budget must be greater than zero.", "At least 1 traveller is required.",
                        "A trip must last at least 1 day.", "Nights (5) cannot be greater than days (3)",
                        "Unknown destination 'Atlantis'"]:
            assert message in out, message

    def test_cancelled_modification_keeps_the_confirmed_plan(self, monkeypatch, capsys, data_manager):
        typed = PLAN_TRIP + ["6", "y", "4", "travellers, budget", "2", "20000", "Cancel", "2", "8", "5"]
        out, app = run_app(monkeypatch, capsys, data_manager, typed)
        assert "Changes cancelled. The previous confirmed plan was not changed." in out
        assert app.planner.confirmed_plan.request.travellers == 4 and not app.planner.has_pending_changes
        assert len(json.loads((data_manager.data_dir / "trips.json").read_text(encoding="utf-8"))["trips"]) == 1

    def test_confirmed_modification_is_saved(self, monkeypatch, capsys, data_manager):
        typed = PLAN_TRIP + ["6", "y", "4", "travellers", "2", "Confirm", "8", "5"]
        out, app = run_app(monkeypatch, capsys, data_manager, typed)
        assert "Review the changes" in out and "TRIP-0002" in out
        assert app.planner.confirmed_plan.request.travellers == 2
        assert len(json.loads((data_manager.data_dir / "trips.json").read_text(encoding="utf-8"))["trips"]) == 2

    def test_leaving_the_menu_discards_an_unconfirmed_plan(self, monkeypatch, capsys, data_manager):
        out, app = run_app(monkeypatch, capsys, data_manager, PLAN_TRIP + ["8", "y", "5"])
        assert "Unconfirmed changes were discarded" in out and app.planner.current_plan is None

    def test_invalid_modification_request(self, monkeypatch, capsys, data_manager):
        out, _ = run_app(monkeypatch, capsys, data_manager, PLAN_TRIP + ["4", "colour", "8", "y", "5"])
        assert "Choose from: budget, travellers" in out

    def test_saved_trip_is_loaded_when_the_app_starts_again(self, monkeypatch, capsys, data_manager):
        run_app(monkeypatch, capsys, data_manager, PLAN_TRIP + ["6", "y", "8", "5"])
        out, app = run_app(monkeypatch, capsys, DataManager(data_manager.base_dir), ["1", "2", "8", "5"])
        assert app.planner.confirmed_plan.plan_id == "TRIP-0001" and "Murree" in out

    def test_corrupted_trip_file_does_not_stop_the_app(self, monkeypatch, capsys, data_manager):
        (data_manager.data_dir / "trips.json").write_text("{broken", encoding="utf-8")
        out, app = run_app(monkeypatch, capsys, data_manager, ["5"])
        assert "was damaged" in out and app.planner.confirmed_plan is None
        assert (data_manager.data_dir / "trips.json.corrupt").exists()

    def test_missing_destination_file_disables_the_trip_planner_only(self, monkeypatch, capsys, data_manager):
        (data_manager.data_dir / "destinations.json").unlink()
        out, _ = run_app(monkeypatch, capsys, data_manager, ["1", "5"])
        assert "trip planner is unavailable" in out and "destinations.json was not found" in out


BUDGET_CREATE = ["2", "1", "2026-11", "Home & Kitchen", "100000"]          # main menu 2 -> create a budget
BUDGET_START = BUDGET_CREATE + ["2", "1"]                                   # ... then open it (budget workspace)


class TestBudgetModule:
    def test_create_budget_record_expense_confirm_and_pdf(self, monkeypatch, capsys, data_manager):
        typed = (BUDGET_START + ["2", "1", "Grocery", "Weekly shopping", "12500.50", "2026-11-05",   # record
                                 "7", "8", "y", "9", "3", "3", "5"])
        out, app = run_app(monkeypatch, capsys, data_manager, typed)
        assert "Created the Home & Kitchen budget for 2026-11" in out and "Recorded E001" in out
        assert "PKR 87,499.50" in out and "Budget confirmed. PDF report created: reports/budget_report_" in out
        budgets = json.loads((data_manager.data_dir / "budgets.json").read_text(encoding="utf-8"))["budgets"]
        assert budgets[0]["expenses"][0]["amount"] == "12500.50" and budgets[0]["confirmed"] is True
        assert len(list(data_manager.reports_dir.glob("budget_report_*.pdf"))) == 1

    def test_invalid_budget_inputs_are_asked_again(self, monkeypatch, capsys, data_manager):
        typed = ["2", "1", "", "2026-13", "2026-11", "Home & Kitchen", "0", "-5", "abc", "100000", "3", "5"]
        out, _ = run_app(monkeypatch, capsys, data_manager, typed)
        for message in ["Budget month cannot be empty.", "Budget month must be written as YYYY-MM",
                        "Monthly budget must be greater than zero.", "Monthly budget cannot be negative.",
                        "Monthly budget must be a number"]:
            assert message in out, message

    def test_duplicate_budget_is_refused(self, monkeypatch, capsys, data_manager):
        out, _ = run_app(monkeypatch, capsys, data_manager, BUDGET_CREATE + ["1", "2026-11", "Home & Kitchen", "5000", "3", "5"])
        assert "already exists" in out

    def test_categories_expenses_update_delete_and_summary(self, monkeypatch, capsys, data_manager):
        typed = BUDGET_START + [
            "1", "Add", "pets", "2000",                                   # add a custom category
            "1", "Add", "Grocery", "",                                    # duplicate category
            "1", "Planned", "Grocery", "30000",
            "1", "Planned", "Rent", "80000",                              # more than the budget allows
            "2", "Grocery", "Shopping", "31000", "2026-11-05",            # E001, overspends Grocery
            "2", "Holidays", "Grocery", "Trip", "100", "2026-11-06",      # unknown category is refused, then Grocery
            "7", "9", "3", "5"]
        out, _ = run_app(monkeypatch, capsys, data_manager, typed)
        assert "'Holidays' is not a category of this budget." in out
        assert "Category 'Grocery' already exists." in out
        assert "more than the available" in out
        assert "Overspent: Grocery (by PKR 1,100.00)" in out

    def test_update_and_delete_expense_and_nonexistent_ids(self, monkeypatch, capsys, data_manager):
        typed = BUDGET_START + [
            "2", "Grocery", "Milk", "500", "2026-11-02",
            "3", "E999",                                                  # update a nonexistent expense
            "3", "E001", "", "650", "", "",                               # update the amount only
            "4", "E999",                                                  # delete a nonexistent expense
            "4", "E001", "y",
            "5", "9", "3", "5"]
        out, _ = run_app(monkeypatch, capsys, data_manager, typed)
        assert "No expense with ID 'E999' exists." in out and "Updated E001." in out
        assert "Expense deleted." in out and "No expenses recorded yet." in out

    def test_pdf_is_not_created_when_the_user_does_not_confirm(self, monkeypatch, capsys, data_manager):
        typed = BUDGET_START + ["8", "n", "9", "3", "5"]
        out, _ = run_app(monkeypatch, capsys, data_manager, typed)
        assert "Not confirmed. No PDF was created." in out
        assert not data_manager.reports_dir.exists() or not list(data_manager.reports_dir.glob("*.pdf"))

    def test_pdf_needs_developer_information(self, monkeypatch, capsys, data_manager):
        (data_manager.config_dir / "developer.json").write_text("{}", encoding="utf-8")
        typed = BUDGET_START + ["8", "y", "9", "3", "5"]
        out, app = run_app(monkeypatch, capsys, data_manager, typed)
        assert "config/developer.json is invalid" in out
        assert not app.budgets.budgets[0].is_confirmed                    # the budget was not confirmed either

    def test_saved_budget_is_loaded_when_the_app_starts_again(self, monkeypatch, capsys, data_manager):
        run_app(monkeypatch, capsys, data_manager, BUDGET_START + ["2", "Grocery", "Milk", "500", "2026-11-02", "9", "3", "5"])
        out, app = run_app(monkeypatch, capsys, DataManager(data_manager.base_dir), ["2", "2", "1", "5", "9", "3", "5"])
        assert "2026-11" in out and "Milk" in out and app.budgets.budgets[0].total_actual() == 500

    def test_open_with_no_budgets(self, monkeypatch, capsys, data_manager):
        out, _ = run_app(monkeypatch, capsys, data_manager, ["2", "2", "3", "5"])
        assert "There are no budgets yet." in out

    def test_view_by_category_uses_the_collections(self, monkeypatch, capsys, data_manager):
        typed = BUDGET_START + ["2", "Grocery", "Milk", "500", "2026-11-02", "2", "Gas", "Bill", "900", "2026-11-03",
                                "6", "9", "3", "5"]
        out, _ = run_app(monkeypatch, capsys, data_manager, typed)
        assert "Highest spending category: Gas (PKR 900.00)" in out


class TestRealFilesAreNotTouched:
    def test_tests_use_their_own_copy_of_the_data(self, project_copy):
        from pathlib import Path
        assert project_copy != Path(__file__).resolve().parent.parent
        assert DataManager().reports_dir != project_copy / "reports"
