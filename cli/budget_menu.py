"""Console menu of the Monthly Budget Manager module."""

from __future__ import annotations

from cli.prompts import ask, ask_choice, ask_menu, ask_yes_no, pause_message, subheading
from models.budget import Budget, BudgetError, BUDGET_CLASSES
from services.budget_manager import MonthlyBudgetManager
from services.report_generator import ReportError
from utils.calculations import format_pkr
from utils.data_manager import DeveloperConfigError, StorageError
from utils.validators import (ValidationError, parse_date, parse_money, parse_month, validate_category_name,
                              validate_menu_choice, validate_text)

BUDGET_MENU = ["Create a new monthly budget", "Open an existing budget", "Back to the main menu"]
WORKSPACE_MENU = ["Manage categories (add / rename / remove / planned amount)", "Record an expense",
                  "Update an expense", "Delete an expense", "View all expenses", "View expenses by category",
                  "Summary (planned vs actual, balance, savings, overspending)",
                  "Confirm the budget and generate the PDF report", "Back"]
ERRORS = (ValidationError, BudgetError, ReportError, StorageError, DeveloperConfigError)


class BudgetMenu:
    """Talks to the user; all rules live in Budget and MonthlyBudgetManager."""

    def __init__(self, manager: MonthlyBudgetManager, report_generator, data_manager, pdf_generator_factory):
        self._manager = manager
        self._reports = report_generator
        self._data = data_manager
        self._make_pdf_generator = pdf_generator_factory

    def _save(self) -> None:
        try:
            self._data.save_budgets(self._manager.budgets)
        except StorageError as error:
            print(f"  Error: {error} Your changes are kept for this session only.")

    # ---------------------------------------------------------------- top menu
    def run(self) -> None:
        while True:
            choice = ask_menu("MONTHLY BUDGET MANAGER", BUDGET_MENU)
            try:
                if choice == 1:
                    self.create_budget()
                elif choice == 2:
                    self.open_budget()
                else:
                    return
            except ERRORS as error:
                print(f"  Error: {error}")

    def create_budget(self) -> None:
        subheading("Create a monthly budget")
        month = ask("Budget month (YYYY-MM): ", parse_month)
        labels = {cls.TYPE_LABEL: key for key, cls in BUDGET_CLASSES.items()}
        label = ask_choice("Budget type", list(labels))
        total = ask("Total monthly available amount (PKR): ", lambda text: parse_money(text, "Monthly budget"))
        budget = self._manager.create_budget(labels[label], month, total)
        self._save()
        pause_message(f"Created the {budget.TYPE_LABEL} budget for {budget.month} with "
                      f"{len(budget.categories)} default categories.")

    def open_budget(self) -> None:
        budgets = self._manager.budgets
        if not budgets:
            raise BudgetError("There are no budgets yet. Create one first.")
        subheading("Saved budgets")
        for number, budget in enumerate(budgets, start=1):
            print(f"  {number}. {budget.month}  {budget.TYPE_LABEL:<18} {format_pkr(budget.total_available)}"
                  f"{'  (confirmed)' if budget.is_confirmed else ''}")
        number = ask("Open which budget? (number): ", lambda t: _pick(t, len(budgets)))
        self._workspace(budgets[number - 1])

    # ---------------------------------------------------------------- workspace
    def _workspace(self, budget: Budget) -> None:
        actions = {1: self.manage_categories, 2: self.record_expense, 3: self.update_expense, 4: self.delete_expense,
                   5: self.view_expenses, 6: self.view_by_category, 7: self.summary, 8: self.confirm_and_pdf}
        while True:
            choice = ask_menu(f"BUDGET {budget.month} - {budget.TYPE_LABEL}", WORKSPACE_MENU)
            if choice == len(WORKSPACE_MENU):
                return
            try:
                actions[choice](budget)
            except ERRORS as error:
                print(f"  Error: {error}")

    def _show_categories(self, budget: Budget) -> None:
        print(f"  {'Category':<30}{'Planned':>18}")
        for status in budget.category_statuses():
            print(f"  {status.category:<30}{format_pkr(status.planned):>18}")
        print(f"  {'Unallocated':<30}{format_pkr(budget.unallocated()):>18}")

    def manage_categories(self, budget: Budget) -> None:
        subheading("Categories")
        self._show_categories(budget)
        action = ask_choice("Action", ["Add", "Rename", "Remove", "Planned", "Back"], "Back")
        if action == "Back":
            return
        if action == "Add":
            name = ask("New category name: ", validate_category_name)
            planned = ask("Planned amount (PKR, 0 for none): ", lambda t: parse_money(t, "Planned amount", True), "0")
            self._manager.add_category(budget, name, planned)
        else:
            existing = ask("Category name: ", lambda t: _existing(budget, t))
            if action == "Rename":
                budget.rename_category(existing, ask("New name: ", validate_category_name))
            elif action == "Remove":
                self._manager.remove_category(budget, existing)
            else:
                self._manager.set_planned(budget, existing, ask("Planned amount (PKR): ", lambda t: parse_money(t, "Planned amount", True)))
        self._save()
        pause_message("Categories updated.")
        self._show_categories(budget)

    def record_expense(self, budget: Budget) -> None:
        subheading("Record an expense")
        print("  Categories: " + ", ".join(budget.categories))
        category = ask("Category: ", lambda t: _existing(budget, t))
        description = ask("Description: ", lambda t: validate_text(t, "Description", 100))
        amount = ask("Amount (PKR): ", lambda t: parse_money(t, "Expense amount"))
        expense_date = ask(f"Date (YYYY-MM-DD, in {budget.month}): ", lambda t: parse_date(t))
        expense = self._manager.record_expense(budget, category, description, amount, expense_date)
        self._save()
        pause_message(f"Recorded {expense.expense_id}: {expense.description} ({format_pkr(expense.amount)}).")

    def update_expense(self, budget: Budget) -> None:
        subheading("Update an expense")
        self._print_expenses(budget.expenses)
        expense = budget.get_expense(input("Expense ID to update: "))
        print("  Press Enter to keep the current value.")
        changes = {}
        new_description = input(f"Description [{expense.description}]: ").strip()
        if new_description:
            changes["description"] = new_description
        new_amount = input(f"Amount [{expense.amount}]: ").strip()
        if new_amount:
            changes["amount"] = new_amount
        new_category = input(f"Category [{expense.category}]: ").strip()
        if new_category:
            changes["category"] = new_category
        new_date = input(f"Date [{expense.date.isoformat()}]: ").strip()
        if new_date:
            changes["expense_date"] = new_date
        if not changes:
            pause_message("Nothing was changed.")
            return
        self._manager.update_expense(budget, expense.expense_id, **changes)
        self._save()
        pause_message(f"Updated {expense.expense_id}.")

    def delete_expense(self, budget: Budget) -> None:
        subheading("Delete an expense")
        self._print_expenses(budget.expenses)
        expense = budget.get_expense(input("Expense ID to delete: "))
        if ask_yes_no(f"Delete {expense.expense_id} ({expense.description}, {format_pkr(expense.amount)})? (y/n): "):
            self._manager.delete_expense(budget, expense.expense_id)
            self._save()
            pause_message("Expense deleted.")
        else:
            pause_message("Nothing was deleted.")

    # ---------------------------------------------------------------- views
    @staticmethod
    def _print_expenses(expenses) -> None:
        if not expenses:
            print("  No expenses recorded yet.")
            return
        print(f"  {'ID':<6}{'Date':<12}{'Category':<28}{'Description':<26}{'Amount':>16}")
        for e in sorted(expenses, key=lambda x: (x.date, x.expense_id)):
            print(f"  {e.expense_id:<6}{e.date.isoformat():<12}{e.category[:26]:<28}{e.description[:24]:<26}{format_pkr(e.amount):>16}")

    def view_expenses(self, budget: Budget) -> None:
        subheading("All expenses")
        self._print_expenses(budget.expenses)
        print(f"  Total: {format_pkr(budget.total_actual())}")

    def view_by_category(self, budget: Budget) -> None:
        subheading("Expenses by category")
        groups = self._manager.group_expenses(budget)
        totals = self._manager.category_totals(budget)
        for category, expenses in groups.items():
            print(f"\n  {category}: {len(expenses)} expense(s), total {format_pkr(totals.get(category, 0))}")
            if expenses:
                self._print_expenses(expenses)
        top = totals.most_common(1)
        if top:
            print(f"\n  Highest spending category: {top[0][0]} ({format_pkr(top[0][1])})")

    def summary(self, budget: Budget) -> None:
        subheading("Summary")
        print(self._reports.format_budget_report(self._reports.budget_report(budget)))
        if budget.planned_exceeds_available():
            print("  WARNING: planned amounts are more than the available amount.")

    def confirm_and_pdf(self, budget: Budget) -> None:
        self.summary(budget)
        if not ask_yes_no("Confirm this budget and create the PDF report? (y/n): "):
            pause_message("Not confirmed. No PDF was created.")
            return
        generator = self._make_pdf_generator()                 # raises if developer details are missing
        self._manager.confirm_budget(budget)
        record = generator.generate_budget_pdf(budget)
        self._data.add_report(record._asdict())
        self._save()
        pause_message(f"Budget confirmed. PDF report created: reports/{record.filename}")


def _pick(text: str, count: int) -> int:
    return validate_menu_choice(text, count)


def _existing(budget: Budget, text: str) -> str:
    found = budget.find_category(text)
    if found is None:
        raise ValidationError(f"'{text.strip()}' is not a category of this budget.")
    return found
