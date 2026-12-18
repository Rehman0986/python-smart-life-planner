"""Tests for monthly budgets: categories, expenses, totals, savings, overspending and the manager."""

from collections import Counter, deque
from decimal import Decimal

import pytest

from models.budget import (Budget, BudgetError, CategoryNotFoundError, DuplicateCategoryError,
                           DuplicateExpenseError, ExpenseNotFoundError, HomeKitchenBudget, PersonalFinanceBudget,
                           create_budget)
from services.budget_manager import MonthlyBudgetManager
from utils.validators import ValidationError

D = Decimal


@pytest.fixture
def budget():
    """Home & Kitchen budget for 2026-11 with PKR 100,000 available."""
    return create_budget("home_kitchen", "2026-11", "100000")


@pytest.fixture
def manager():
    return MonthlyBudgetManager()


class TestCreatingBudgets:
    def test_home_kitchen_defaults(self, budget):
        assert isinstance(budget, HomeKitchenBudget) and budget.TYPE_LABEL == "Home & Kitchen"
        assert budget.categories == ["Grocery", "Electricity", "Gas", "Water", "Internet", "Rent", "Kitchen supplies",
                                     "Medical expenses", "Transportation", "Emergency savings", "Other expenses"]

    def test_personal_finance_defaults(self):
        personal = create_budget("personal_finance", "2026-11", "50000")
        assert isinstance(personal, PersonalFinanceBudget)
        assert "Cosmetics and personal care" in personal.categories and "Investments and savings" in personal.categories
        assert len(personal.categories) == 11

    @pytest.mark.parametrize("amount", ["", "abc", "0", "-100", "1.234", None, "NaN"])
    def test_invalid_monthly_amounts_are_rejected(self, amount):
        with pytest.raises(ValidationError):
            create_budget("home_kitchen", "2026-11", amount)

    @pytest.mark.parametrize("month", ["", "2026", "2026-13", "November", "2026-00"])
    def test_invalid_months_are_rejected(self, month):
        with pytest.raises(ValidationError):
            create_budget("home_kitchen", month, "1000")

    def test_unknown_budget_type(self):
        with pytest.raises(BudgetError, match="Unknown budget type"):
            create_budget("holiday", "2026-11", "1000")

    def test_amounts_are_exact_decimals(self):
        assert create_budget("home_kitchen", "2026-11", "1,234.50").total_available == D("1234.50")


class TestCategories:
    def test_add_custom_category(self, budget):
        assert budget.add_category("pets", "5000") == "Pets"
        assert budget.planned_for("Pets") == D("5000.00")

    @pytest.mark.parametrize("name", ["Grocery", "grocery", "  GROCERY  "])
    def test_duplicate_categories_are_rejected_ignoring_capitals(self, budget, name):
        with pytest.raises(DuplicateCategoryError):
            budget.add_category(name)

    @pytest.mark.parametrize("name", ["", "a", "123", "!!", "x" * 50])
    def test_invalid_custom_categories_are_rejected(self, budget, name):
        with pytest.raises(ValidationError):
            budget.add_category(name)

    def test_rename_category_moves_its_expenses(self, budget):
        budget.add_expense("Grocery", "Milk", "500", "2026-11-02")
        budget.rename_category("grocery", "Food at home")
        assert "Food at home" in budget.categories and "Grocery" not in budget.categories
        assert budget.expenses[0].category == "Food at home"

    def test_rename_to_an_existing_name_is_rejected(self, budget):
        with pytest.raises(DuplicateCategoryError):
            budget.rename_category("Gas", "Water")

    def test_remove_category(self, budget):
        budget.remove_category("gas")
        assert "Gas" not in budget.categories

    def test_cannot_remove_a_category_that_has_expenses(self, budget):
        budget.add_expense("Gas", "Bill", "1500", "2026-11-03")
        with pytest.raises(BudgetError, match="has 1 expense"):
            budget.remove_category("Gas")

    def test_unknown_category(self, budget):
        with pytest.raises(CategoryNotFoundError):
            budget.remove_category("Holidays")
        with pytest.raises(CategoryNotFoundError):
            budget.add_expense("Holidays", "x", "10", "2026-11-01")


class TestPlannedAmounts:
    def test_set_planned_amounts_and_total(self, budget):
        budget.set_planned("Grocery", "30000")
        budget.set_planned("Rent", "40000")
        assert budget.total_planned() == D("70000.00") and budget.unallocated() == D("30000.00")

    def test_changing_a_planned_amount_replaces_the_old_value(self, budget):
        budget.set_planned("Grocery", "30000"); budget.set_planned("Grocery", "10000")
        assert budget.total_planned() == D("10000.00")

    @pytest.mark.parametrize("amount", ["-1", "abc", "", "1.234"])
    def test_negative_or_invalid_planned_amounts_are_rejected(self, budget, amount):
        with pytest.raises(ValidationError):
            budget.set_planned("Grocery", amount)

    def test_planned_amounts_cannot_exceed_the_available_budget(self, budget):
        budget.set_planned("Grocery", "60000")
        with pytest.raises(BudgetError, match="more than the available"):
            budget.set_planned("Rent", "40000.01")
        assert budget.total_planned() == D("60000.00")            # the failed change did not apply

    def test_planning_exactly_the_whole_budget_is_allowed(self, budget):
        budget.set_planned("Grocery", "60000"); budget.set_planned("Rent", "40000")
        assert budget.unallocated() == D("0.00") and not budget.planned_exceeds_available()

    def test_zero_planned_amount_is_allowed(self, budget):
        budget.set_planned("Grocery", "0")
        assert budget.planned_for("Grocery") == D("0.00")


class TestExpenses:
    def test_record_expense_generates_unique_ids(self, budget):
        first = budget.add_expense("Grocery", "Milk", "500", "2026-11-02")
        second = budget.add_expense("Grocery", "Eggs", "300", "2026-11-03")
        assert (first.expense_id, second.expense_id) == ("E001", "E002")

    def test_update_expense(self, budget):
        budget.add_expense("Grocery", "Milk", "500", "2026-11-02")
        updated = budget.update_expense("e001", amount="650.50", description="Milk and curd", category="gas")
        assert (updated.amount, updated.description, updated.category) == (D("650.50"), "Milk and curd", "Gas")

    def test_failed_update_changes_nothing(self, budget):
        budget.add_expense("Grocery", "Milk", "500", "2026-11-02")
        with pytest.raises(ValidationError):
            budget.update_expense("E001", description="New text", amount="-5")
        expense = budget.get_expense("E001")
        assert (expense.description, expense.amount) == ("Milk", D("500.00"))

    def test_delete_expense(self, budget):
        budget.add_expense("Grocery", "Milk", "500", "2026-11-02")
        assert budget.delete_expense("E001").description == "Milk"
        assert budget.expenses == []

    @pytest.mark.parametrize("action", ["update", "delete", "get"])
    def test_nonexistent_expense(self, budget, action):
        with pytest.raises(ExpenseNotFoundError):
            {"update": lambda: budget.update_expense("E999", amount="5"),
             "delete": lambda: budget.delete_expense("E999"),
             "get": lambda: budget.get_expense("E999")}[action]()

    @pytest.mark.parametrize("expense_id", ["", "   ", None])
    def test_missing_expense_id(self, budget, expense_id):
        with pytest.raises(ValidationError):
            budget.get_expense(expense_id)

    def test_duplicate_expense_id_is_rejected(self, budget):
        budget.add_expense("Grocery", "Milk", "500", "2026-11-02", expense_id="BILL1")
        with pytest.raises(DuplicateExpenseError):
            budget.add_expense("Gas", "Other", "100", "2026-11-03", expense_id="bill1")

    @pytest.mark.parametrize("amount", ["", "abc", "0", "-50", "1.999", None])
    def test_invalid_expense_amounts(self, budget, amount):
        with pytest.raises(ValidationError):
            budget.add_expense("Grocery", "Milk", amount, "2026-11-02")

    @pytest.mark.parametrize("expense_date", ["", "2026-13-01", "02-11-2026", "tomorrow"])
    def test_invalid_expense_dates(self, budget, expense_date):
        with pytest.raises(ValidationError):
            budget.add_expense("Grocery", "Milk", "500", expense_date)

    def test_date_outside_the_budget_month_is_rejected(self, budget):
        with pytest.raises(BudgetError, match="not in the budget month"):
            budget.add_expense("Grocery", "Milk", "500", "2026-12-01")

    def test_empty_description_is_rejected(self, budget):
        with pytest.raises(ValidationError):
            budget.add_expense("Grocery", "   ", "500", "2026-11-02")

    def test_view_by_category(self, budget):
        budget.add_expense("Grocery", "Milk", "500", "2026-11-02")
        budget.add_expense("Gas", "Bill", "1500", "2026-11-03")
        budget.add_expense("Grocery", "Eggs", "300", "2026-11-04")
        assert [e.description for e in budget.expenses_for("grocery")] == ["Milk", "Eggs"]


class TestCalculations:
    @pytest.fixture
    def filled(self, budget):
        budget.set_planned("Grocery", "30000"); budget.set_planned("Rent", "40000"); budget.set_planned("Gas", "5000")
        budget.add_expense("Grocery", "Weekly shopping", "32000.50", "2026-11-05")    # 2,000.50 over
        budget.add_expense("Rent", "November rent", "40000", "2026-11-01")            # exactly planned
        budget.add_expense("Gas", "Gas bill", "2500", "2026-11-10")
        return budget

    def test_totals(self, filled):
        assert filled.total_planned() == D("75000.00")
        assert filled.total_actual() == D("74500.50")
        assert filled.remaining_balance() == D("25499.50")
        assert filled.unallocated() == D("25000.00")

    def test_savings_and_percentage(self, filled):
        assert filled.savings() == D("25499.50")
        assert filled.savings_percentage() == D("25.50")           # 25,499.50 / 100,000 = 25.4995% -> 25.50

    def test_category_overspending_is_detected(self, filled):
        over = filled.overspent_categories()
        assert [(s.category, s.difference) for s in over] == [("Grocery", D("-2000.50"))]

    def test_category_statuses_show_planned_actual_and_difference(self, filled):
        rows = {s.category: s for s in filled.category_statuses()}
        assert (rows["Rent"].planned, rows["Rent"].actual, rows["Rent"].difference) == (D("40000.00"), D("40000.00"), D("0.00"))
        assert rows["Gas"].difference == D("2500.00")
        assert rows["Water"].actual == D("0.00")

    def test_spending_in_an_unplanned_category_counts_as_overspending(self, filled):
        filled.add_expense("Water", "Water bill", "700", "2026-11-12")
        assert "Water" in [s.category for s in filled.overspent_categories()]

    def test_overall_overspending(self, budget):
        budget.add_expense("Rent", "Rent", "100000", "2026-11-01")
        assert not budget.is_overspent()                            # exactly equal is not overspending
        budget.add_expense("Gas", "Gas", "0.01", "2026-11-02")
        assert budget.is_overspent()
        assert budget.remaining_balance() == D("-0.01")
        assert budget.savings() == D("0.00") and budget.savings_percentage() == D("0.00")

    def test_no_expenses(self, budget):
        assert budget.total_actual() == D("0.00") and budget.remaining_balance() == D("100000.00")
        assert budget.savings_percentage() == D("100.00")
        assert budget.overspent_categories() == [] and not budget.is_overspent()

    def test_zero_savings_when_everything_is_spent(self, budget):
        budget.add_expense("Rent", "Rent", "100000", "2026-11-01")
        assert budget.savings() == D("0.00") and budget.savings_percentage() == D("0.00")

    def test_planned_expenses_exceeding_the_budget_in_loaded_data_are_flagged(self, budget):
        data = budget.to_dict()
        data["planned"]["Grocery"] = "90000.00"; data["planned"]["Rent"] = "20000.00"
        loaded = Budget.from_dict(data)
        assert loaded.planned_exceeds_available() and loaded.unallocated() == D("-10000.00")

    def test_savings_category_contributions(self, budget):
        budget.add_expense("Emergency savings", "Deposit", "10000", "2026-11-05")
        budget.add_expense("Grocery", "Milk", "500", "2026-11-05")
        assert budget.savings_contributions() == D("10000.00")

    @pytest.mark.parametrize("spent, expected_savings, expected_pct", [
        ("0", "100000.00", "100.00"), ("25000", "75000.00", "75.00"), ("99999.99", "0.01", "0.00"),
        ("100000", "0.00", "0.00"), ("33333.33", "66666.67", "66.67")])
    def test_savings_table(self, budget, spent, expected_savings, expected_pct):
        if spent != "0":
            budget.add_expense("Grocery", "Spend", spent, "2026-11-05")
        assert budget.savings() == D(expected_savings) and budget.savings_percentage() == D(expected_pct)


class TestConfirmation:
    def test_budget_starts_unconfirmed_and_can_be_confirmed(self, budget):
        assert not budget.is_confirmed
        budget.confirm()
        assert budget.is_confirmed and budget.confirmed_at

    @pytest.mark.parametrize("change", [lambda b: b.set_planned("Grocery", "10"),
                                        lambda b: b.add_expense("Grocery", "x", "5", "2026-11-01"),
                                        lambda b: b.add_category("Pets")])
    def test_any_change_cancels_the_confirmation(self, budget, change):
        budget.confirm()
        change(budget)
        assert not budget.is_confirmed


class TestSavingAndLoading:
    def test_round_trip_keeps_everything(self, budget):
        budget.set_planned("Grocery", "30000"); budget.add_category("Pets", "500")
        budget.add_expense("Grocery", "Milk", "500.25", "2026-11-02"); budget.confirm()
        loaded = Budget.from_dict(budget.to_dict())
        assert isinstance(loaded, HomeKitchenBudget)
        assert loaded.to_dict() == budget.to_dict()
        assert loaded.total_actual() == D("500.25") and loaded.is_confirmed

    def test_new_expenses_continue_the_id_sequence_after_loading(self, budget):
        budget.add_expense("Grocery", "Milk", "5", "2026-11-02")
        loaded = Budget.from_dict(budget.to_dict())
        assert loaded.add_expense("Grocery", "Eggs", "5", "2026-11-03").expense_id == "E002"

    @pytest.mark.parametrize("damage", [
        lambda d: d.update(type="nonsense"), lambda d: d.update(month="bad"), lambda d: d.pop("expenses"),
        lambda d: d.update(total_available="-5"), lambda d: d.update(planned=[]),
        lambda d: d["expenses"].append(dict(d["expenses"][0])),                         # duplicate expense ID
        lambda d: d["expenses"][0].update(category="Unknown category"),
        lambda d: d["expenses"][0].update(date="2027-01-01")])
    def test_damaged_saved_budgets_are_rejected(self, budget, damage):
        budget.add_expense("Grocery", "Milk", "5", "2026-11-02")
        data = budget.to_dict()
        damage(data)
        with pytest.raises(BudgetError):
            Budget.from_dict(data)

    def test_duplicate_categories_in_saved_data_are_rejected(self, budget):
        data = budget.to_dict()
        data["planned"]["grocery"] = "0.00"
        with pytest.raises(BudgetError, match="twice"):
            Budget.from_dict(data)


class TestManagerAndCollections:
    def test_create_and_find_budgets(self, manager):
        created = manager.create_budget("home_kitchen", "2026-11", "100000")
        assert manager.get_budget(created.key) is created
        assert manager.find_budget("2026-11", "home_kitchen") is created
        assert manager.find_budget("2026-12", "home_kitchen") is None

    def test_same_month_and_type_cannot_be_created_twice(self, manager):
        manager.create_budget("home_kitchen", "2026-11", "100000")
        with pytest.raises(BudgetError, match="already exists"):
            manager.create_budget("home_kitchen", "2026-11", "5")
        manager.create_budget("personal_finance", "2026-11", "5000")       # a different type is fine

    def test_budgets_are_listed_newest_first(self, manager):
        manager.create_budget("home_kitchen", "2026-09", "1"); manager.create_budget("home_kitchen", "2026-11", "1")
        assert [b.month for b in manager.budgets] == ["2026-11", "2026-09"]

    def test_unknown_budget(self, manager):
        with pytest.raises(BudgetError):
            manager.get_budget("2030-01|home_kitchen")

    def test_delete_budget(self, manager):
        budget = manager.create_budget("home_kitchen", "2026-11", "1000")
        manager.delete_budget(budget.key)
        assert manager.budgets == []

    def test_counter_gives_expense_totals_by_category(self, manager):
        budget = manager.create_budget("home_kitchen", "2026-11", "100000")
        manager.record_expense(budget, "Grocery", "a", "500", "2026-11-01")
        manager.record_expense(budget, "Grocery", "b", "700", "2026-11-02")
        manager.record_expense(budget, "Gas", "c", "300", "2026-11-03")
        totals = manager.category_totals(budget)
        assert isinstance(totals, Counter)
        assert totals.most_common() == [("Grocery", D("1200.00")), ("Gas", D("300.00"))]

    def test_defaultdict_groups_expenses_and_lists_empty_categories(self, manager):
        budget = manager.create_budget("home_kitchen", "2026-11", "100000")
        manager.record_expense(budget, "Grocery", "a", "500", "2026-11-01")
        groups = manager.group_expenses(budget)
        assert [e.description for e in groups["Grocery"]] == ["a"]
        assert groups["Water"] == [] and set(groups) == set(budget.categories)

    def test_deque_keeps_only_recent_activity(self):
        manager = MonthlyBudgetManager(activity_limit=3)
        budget = manager.create_budget("home_kitchen", "2026-11", "100000")
        for number in range(5):
            manager.record_expense(budget, "Grocery", f"item {number}", "10", "2026-11-01")
        activity = manager.recent_activity()
        assert len(activity) == 3 and isinstance(manager._activity, deque)
        assert activity[-1].startswith("Recorded expense E005")

    def test_type_summary_counts_budgets_per_type(self, manager):
        manager.create_budget("home_kitchen", "2026-10", "1"); manager.create_budget("home_kitchen", "2026-11", "1")
        manager.create_budget("personal_finance", "2026-11", "1")
        assert manager.type_summary() == {"Home & Kitchen": 2, "Personal Finance": 1}

    def test_manager_actions_are_logged(self, manager):
        budget = manager.create_budget("home_kitchen", "2026-11", "100000")
        manager.add_category(budget, "Pets", "100"); manager.set_planned(budget, "Grocery", "500")
        expense = manager.record_expense(budget, "Grocery", "a", "5", "2026-11-01")
        manager.update_expense(budget, expense.expense_id, amount="6"); manager.delete_expense(budget, expense.expense_id)
        manager.remove_category(budget, "Pets"); manager.confirm_budget(budget)
        assert len(manager.recent_activity()) == 8      # create, category, planned, record, update, delete, remove, confirm
