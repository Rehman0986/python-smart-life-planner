"""Monthly budget model: categories, planned amounts, actual expenses and the totals derived from them."""

from __future__ import annotations

from collections import Counter, defaultdict, namedtuple
from datetime import datetime
from decimal import Decimal
from typing import Optional

from models.expense import Expense
from utils.calculations import format_pkr, percentage, to_money
from utils.validators import ValidationError, parse_date, parse_money, parse_month, validate_category_name

# One row of the category table: planned, actual and planned - actual (negative means overspent).
CategoryStatus = namedtuple("CategoryStatus", ["category", "planned", "actual", "difference"])

ZERO = Decimal("0.00")


class BudgetError(ValueError):
    """Base class for budget problems."""


class DuplicateCategoryError(BudgetError):
    """A category with this name already exists."""


class CategoryNotFoundError(BudgetError):
    """The category does not exist in this budget."""


class ExpenseNotFoundError(BudgetError):
    """No expense has this ID."""


class DuplicateExpenseError(BudgetError):
    """An expense with this ID already exists."""


class Budget:
    """A budget for one month. Subclasses supply the budget type and its default categories."""

    TYPE_KEY = "custom"
    TYPE_LABEL = "Custom"
    DEFAULT_CATEGORIES: tuple = ()
    SAVINGS_CATEGORIES = frozenset({"emergency savings", "investments and savings"})

    def __init__(self, month, total_available, categories=None):
        self._month = parse_month(month)
        self._total_available = parse_money(total_available, "Monthly budget")
        self._planned = {}            # category -> planned amount (insertion order is kept)
        self._expenses = {}           # expense id -> Expense
        self._counter = 0
        self._confirmed = False
        self._confirmed_at: Optional[str] = None
        for name in (self.DEFAULT_CATEGORIES if categories is None else categories):
            self._planned[validate_category_name(name)] = ZERO

    # --- basic properties ---
    @property
    def month(self) -> str:
        return self._month

    @property
    def total_available(self) -> Decimal:
        return self._total_available

    @property
    def key(self) -> str:
        """Unique key of a budget: the month plus the budget type."""
        return f"{self._month}|{self.TYPE_KEY}"

    @property
    def categories(self) -> list:
        return list(self._planned)

    @property
    def expenses(self) -> list:
        return list(self._expenses.values())

    @property
    def is_confirmed(self) -> bool:
        return self._confirmed

    @property
    def confirmed_at(self) -> Optional[str]:
        return self._confirmed_at

    # --- confirmation (a report can only be created for a confirmed budget) ---
    def confirm(self, when: Optional[datetime] = None) -> None:
        self._confirmed = True
        self._confirmed_at = (when or datetime.now()).isoformat(timespec="seconds")

    def _touch(self) -> None:
        """Any change after confirmation cancels the confirmation, so reports always match the data."""
        self._confirmed = False
        self._confirmed_at = None

    # --- categories ---
    def find_category(self, name) -> Optional[str]:
        """Return the stored spelling of a category (ignoring capitals), or None."""
        if not isinstance(name, str):
            return None
        wanted = " ".join(name.split()).casefold()
        for existing in self._planned:
            if existing.casefold() == wanted:
                return existing
        return None

    def _require_category(self, name) -> str:
        existing = self.find_category(name)
        if existing is None:
            raise CategoryNotFoundError(f"Category '{name}' does not exist in this budget.")
        return existing

    def _check_planned_total(self, new_total: Decimal) -> None:
        if new_total > self._total_available:
            excess = new_total - self._total_available
            raise BudgetError(f"Planned total would be {format_pkr(new_total)}, which is {format_pkr(excess)} "
                              f"more than the available {format_pkr(self._total_available)}.")

    def add_category(self, name, planned=0) -> str:
        cleaned = validate_category_name(name)
        if self.find_category(cleaned):
            raise DuplicateCategoryError(f"Category '{cleaned}' already exists.")
        amount = parse_money(planned, "Planned amount", allow_zero=True)
        self._check_planned_total(self.total_planned() + amount)
        self._planned[cleaned] = amount
        self._touch()
        return cleaned

    def rename_category(self, old_name, new_name) -> str:
        old = self._require_category(old_name)
        cleaned = validate_category_name(new_name)
        clash = self.find_category(cleaned)
        if clash and clash != old:
            raise DuplicateCategoryError(f"Category '{cleaned}' already exists.")
        self._planned = {(cleaned if name == old else name): amount for name, amount in self._planned.items()}
        for expense in self._expenses.values():
            if expense.category == old:
                expense.update(category=cleaned)
        self._touch()
        return cleaned

    def remove_category(self, name) -> None:
        existing = self._require_category(name)
        count = sum(1 for e in self._expenses.values() if e.category == existing)
        if count:
            raise BudgetError(f"Category '{existing}' has {count} expense(s). Delete or move them first.")
        del self._planned[existing]
        self._touch()

    def set_planned(self, category, amount) -> None:
        existing = self._require_category(category)
        new_amount = parse_money(amount, "Planned amount", allow_zero=True)
        self._check_planned_total(self.total_planned() - self._planned[existing] + new_amount)
        self._planned[existing] = new_amount
        self._touch()

    def planned_for(self, category) -> Decimal:
        return self._planned[self._require_category(category)]

    # --- expenses ---
    def _next_expense_id(self) -> str:
        while True:
            self._counter += 1
            candidate = f"E{self._counter:03d}"
            if candidate not in self._expenses:
                return candidate

    def _check_date_in_month(self, expense_date) -> None:
        if expense_date.strftime("%Y-%m") != self._month:
            raise BudgetError(f"Expense date {expense_date.isoformat()} is not in the budget month {self._month}.")

    def add_expense(self, category, description, amount, expense_date, expense_id=None) -> Expense:
        existing = self._require_category(category)
        parsed_date = parse_date(expense_date, "Expense date")
        self._check_date_in_month(parsed_date)
        if expense_id is None:
            expense_id = self._next_expense_id()
        else:
            if not isinstance(expense_id, str) or not expense_id.strip():
                raise ValidationError("Expense ID cannot be empty.")
            if expense_id.strip().upper() in self._expenses:
                raise DuplicateExpenseError(f"Expense ID '{expense_id.strip().upper()}' already exists.")
        expense = Expense(expense_id, existing, description, amount, parsed_date)
        self._expenses[expense.expense_id] = expense
        self._touch()
        return expense

    def get_expense(self, expense_id) -> Expense:
        if not isinstance(expense_id, str) or not expense_id.strip():
            raise ValidationError("Expense ID cannot be empty.")
        key = expense_id.strip().upper()
        if key not in self._expenses:
            raise ExpenseNotFoundError(f"No expense with ID '{key}' exists.")
        return self._expenses[key]

    def update_expense(self, expense_id, **fields) -> Expense:
        expense = self.get_expense(expense_id)
        changes = dict(fields)
        if "category" in changes:
            changes["category"] = self._require_category(changes["category"])
        if "expense_date" in changes:
            parsed = parse_date(changes["expense_date"], "Expense date")
            self._check_date_in_month(parsed)
            changes["expense_date"] = parsed
        expense.update(**changes)
        self._touch()
        return expense

    def delete_expense(self, expense_id) -> Expense:
        expense = self.get_expense(expense_id)
        del self._expenses[expense.expense_id]
        self._touch()
        return expense

    def expenses_for(self, category) -> list:
        existing = self._require_category(category)
        return [e for e in self._expenses.values() if e.category == existing]

    def group_expenses_by_category(self) -> dict:
        """Group the expenses by category using a defaultdict (every category appears, even if empty)."""
        grouped = defaultdict(list)
        for category in self._planned:
            grouped[category]            # make sure empty categories are listed too
        for expense in self._expenses.values():
            grouped[expense.category].append(expense)
        return dict(grouped)

    # --- calculations ---
    def actual_by_category(self) -> Counter:
        """Total actual spending per category, using a Counter."""
        totals = Counter()
        for expense in self._expenses.values():
            totals[expense.category] += expense.amount
        return totals

    def total_planned(self) -> Decimal:
        return sum(self._planned.values(), ZERO)

    def total_actual(self) -> Decimal:
        return sum((e.amount for e in self._expenses.values()), ZERO)

    def remaining_balance(self) -> Decimal:
        """Available amount minus actual spending (negative when overspent)."""
        return self._total_available - self.total_actual()

    def unallocated(self) -> Decimal:
        """Available amount that has not been planned for any category."""
        return self._total_available - self.total_planned()

    def savings(self) -> Decimal:
        """Money left unspent; never negative."""
        return max(self.remaining_balance(), ZERO)

    def savings_percentage(self) -> Decimal:
        return percentage(self.savings(), self._total_available)

    def savings_contributions(self) -> Decimal:
        """Money recorded in savings categories (for example Emergency savings)."""
        totals = self.actual_by_category()
        return sum((amount for category, amount in totals.items()
                    if category.casefold() in self.SAVINGS_CATEGORIES), ZERO)

    def category_statuses(self) -> list:
        totals = self.actual_by_category()
        return [CategoryStatus(category, planned, to_money(totals.get(category, ZERO)),
                               planned - to_money(totals.get(category, ZERO)))
                for category, planned in self._planned.items()]

    def overspent_categories(self) -> list:
        """Categories where actual spending is more than the planned amount."""
        return [status for status in self.category_statuses() if status.actual > status.planned]

    def is_overspent(self) -> bool:
        """True when total actual spending is more than the available amount."""
        return self.total_actual() > self._total_available

    def planned_exceeds_available(self) -> bool:
        return self.total_planned() > self._total_available

    # --- conversion ---
    def to_dict(self) -> dict:
        return {"type": self.TYPE_KEY, "month": self._month, "total_available": str(self._total_available),
                "planned": {name: str(amount) for name, amount in self._planned.items()},
                "expenses": [e.to_dict() for e in self._expenses.values()],
                "confirmed": self._confirmed, "confirmed_at": self._confirmed_at}

    @classmethod
    def from_dict(cls, data) -> "Budget":
        """Rebuild a budget (of the right subclass) from saved data; invalid data raises an error."""
        if not isinstance(data, dict):
            raise BudgetError("Saved budget must be an object.")
        budget_class = BUDGET_CLASSES.get(data.get("type"))
        if budget_class is None:
            raise BudgetError(f"Unknown budget type '{data.get('type')}'.")
        try:
            budget = budget_class(data["month"], data["total_available"], categories=[])
            planned = data["planned"]
            if not isinstance(planned, dict):
                raise BudgetError("Saved planned amounts must be an object.")
            for name, amount in planned.items():
                cleaned = validate_category_name(name)
                if budget.find_category(cleaned):
                    raise DuplicateCategoryError(f"Saved budget has the category '{cleaned}' twice.")
                budget._planned[cleaned] = parse_money(amount, "Planned amount", allow_zero=True)
            for item in data["expenses"]:
                expense = Expense.from_dict(item)
                if expense.expense_id in budget._expenses:
                    raise DuplicateExpenseError(f"Saved budget has the expense ID '{expense.expense_id}' twice.")
                if budget.find_category(expense.category) is None:
                    raise CategoryNotFoundError(f"Saved expense {expense.expense_id} uses an unknown category.")
                budget._check_date_in_month(expense.date)
                budget._expenses[expense.expense_id] = expense
        except KeyError as error:
            raise BudgetError(f"Saved budget is missing {error}.") from None
        except ValidationError as error:
            raise BudgetError(str(error)) from None
        budget._counter = len(budget._expenses)
        budget._confirmed = bool(data.get("confirmed", False))
        budget._confirmed_at = data.get("confirmed_at") if budget._confirmed else None
        return budget


class HomeKitchenBudget(Budget):
    """Household budget: groceries, bills, rent and family expenses."""
    TYPE_KEY = "home_kitchen"
    TYPE_LABEL = "Home & Kitchen"
    DEFAULT_CATEGORIES = ("Grocery", "Electricity", "Gas", "Water", "Internet", "Rent", "Kitchen supplies",
                          "Medical expenses", "Transportation", "Emergency savings", "Other expenses")


class PersonalFinanceBudget(Budget):
    """Personal budget: lifestyle, health, education and investments."""
    TYPE_KEY = "personal_finance"
    TYPE_LABEL = "Personal Finance"
    DEFAULT_CATEGORIES = ("Cosmetics and personal care", "Fitness and gym", "Health and medical", "Shopping",
                          "Clothing", "Food and restaurants", "Transportation", "Education", "Entertainment",
                          "Investments and savings", "Other expenses")


BUDGET_CLASSES = {HomeKitchenBudget.TYPE_KEY: HomeKitchenBudget,
                  PersonalFinanceBudget.TYPE_KEY: PersonalFinanceBudget}


def create_budget(type_key, month, total_available) -> Budget:
    """Factory: create the right budget class from a type key such as ``home_kitchen``."""
    budget_class = BUDGET_CLASSES.get(type_key)
    if budget_class is None:
        raise BudgetError(f"Unknown budget type '{type_key}'. Choose: {', '.join(BUDGET_CLASSES)}.")
    return budget_class(month, total_available)
