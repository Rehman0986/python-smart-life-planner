"""Manages all monthly budgets: creating, selecting, recording activity and grouping data with collections."""

from __future__ import annotations

from collections import Counter, defaultdict, deque
from typing import Iterable, Optional

from models.budget import Budget, BudgetError, create_budget
from utils.validators import ValidationError


class MonthlyBudgetManager:
    """Holds every budget (one per month and type) and a short history of recent actions."""

    def __init__(self, budgets: Optional[Iterable[Budget]] = None, activity_limit: int = 10):
        self._budgets = {}
        for budget in budgets or ():
            self._budgets[budget.key] = budget
        self._activity = deque(maxlen=activity_limit)      # recent actions; old ones fall off the end

    # ---------------------------------------------------------------- budgets
    def create_budget(self, type_key, month, total_available) -> Budget:
        budget = create_budget(type_key, month, total_available)
        if budget.key in self._budgets:
            raise BudgetError(f"A {budget.TYPE_LABEL} budget for {budget.month} already exists.")
        self._budgets[budget.key] = budget
        self._log(f"Created {budget.TYPE_LABEL} budget for {budget.month}")
        return budget

    def get_budget(self, key) -> Budget:
        if key not in self._budgets:
            raise BudgetError("That budget does not exist.")
        return self._budgets[key]

    def find_budget(self, month, type_key) -> Optional[Budget]:
        """Look up a budget by month and type key without raising."""
        for budget in self._budgets.values():
            if budget.month == month and budget.TYPE_KEY == type_key:
                return budget
        return None

    def delete_budget(self, key) -> Budget:
        budget = self.get_budget(key)
        del self._budgets[key]
        self._log(f"Deleted {budget.TYPE_LABEL} budget for {budget.month}")
        return budget

    @property
    def budgets(self) -> list:
        """All budgets, newest month first."""
        return sorted(self._budgets.values(), key=lambda b: (b.month, b.TYPE_KEY), reverse=True)

    # ---------------------------------------------------------------- actions (each one is logged)
    def add_category(self, budget: Budget, name, planned=0) -> str:
        cleaned = budget.add_category(name, planned)
        self._log(f"Added category '{cleaned}' to {budget.month}")
        return cleaned

    def remove_category(self, budget: Budget, name) -> None:
        budget.remove_category(name)
        self._log(f"Removed category '{name}' from {budget.month}")

    def set_planned(self, budget: Budget, category, amount) -> None:
        budget.set_planned(category, amount)
        self._log(f"Planned amount of '{category}' set in {budget.month}")

    def record_expense(self, budget: Budget, category, description, amount, expense_date, expense_id=None):
        expense = budget.add_expense(category, description, amount, expense_date, expense_id)
        self._log(f"Recorded expense {expense.expense_id} ({expense.category}) in {budget.month}")
        return expense

    def update_expense(self, budget: Budget, expense_id, **fields):
        expense = budget.update_expense(expense_id, **fields)
        self._log(f"Updated expense {expense.expense_id} in {budget.month}")
        return expense

    def delete_expense(self, budget: Budget, expense_id):
        expense = budget.delete_expense(expense_id)
        self._log(f"Deleted expense {expense.expense_id} from {budget.month}")
        return expense

    def confirm_budget(self, budget: Budget) -> None:
        budget.confirm()
        self._log(f"Confirmed {budget.TYPE_LABEL} budget for {budget.month}")

    # ---------------------------------------------------------------- collections-based views
    @staticmethod
    def category_totals(budget: Budget) -> Counter:
        """Expense totals by category (a Counter); ``most_common()`` gives the biggest spending first."""
        return budget.actual_by_category()

    @staticmethod
    def group_expenses(budget: Budget) -> dict:
        """Expenses grouped by category (a defaultdict turned into a dict)."""
        return budget.group_expenses_by_category()

    def type_summary(self) -> dict:
        """How many budgets exist for each budget type."""
        counts = defaultdict(int)
        for budget in self._budgets.values():
            counts[budget.TYPE_LABEL] += 1
        return dict(counts)

    def _log(self, message: str) -> None:
        self._activity.append(message)

    def recent_activity(self) -> list:
        """The most recent actions, oldest first (the deque keeps only the last few)."""
        return list(self._activity)
