"""A single recorded expense (an actual amount spent)."""

from __future__ import annotations

from datetime import date
from decimal import Decimal

from utils.validators import parse_date, parse_money, validate_category_name, validate_text, ValidationError


class Expense:
    """One expense with an ID, category, description, amount and date.

    Attributes are private; changes go through ``update()`` so every value is
    validated again and an invalid update never leaves the object half-changed.
    """

    def __init__(self, expense_id, category, description, amount, expense_date):
        self._expense_id = validate_text(expense_id, "Expense ID", 20).upper()
        self._category = validate_category_name(category)
        self._description = validate_text(description, "Description", 100)
        self._amount = parse_money(amount, "Expense amount")
        self._date = parse_date(expense_date, "Expense date")

    @property
    def expense_id(self) -> str:
        return self._expense_id

    @property
    def category(self) -> str:
        return self._category

    @property
    def description(self) -> str:
        return self._description

    @property
    def amount(self) -> Decimal:
        return self._amount

    @property
    def date(self) -> date:
        return self._date

    def update(self, **fields) -> None:
        """Change category, description, amount and/or date; nothing changes if any value is invalid."""
        allowed = {"category", "description", "amount", "expense_date"}
        unknown = set(fields) - allowed
        if unknown:
            raise ValidationError(f"Cannot update unknown field(s): {', '.join(sorted(unknown))}.")
        category = validate_category_name(fields["category"]) if "category" in fields else self._category
        description = validate_text(fields["description"], "Description", 100) if "description" in fields else self._description
        amount = parse_money(fields["amount"], "Expense amount") if "amount" in fields else self._amount
        new_date = parse_date(fields["expense_date"], "Expense date") if "expense_date" in fields else self._date
        self._category, self._description, self._amount, self._date = category, description, amount, new_date

    def to_dict(self) -> dict:
        return {"expense_id": self._expense_id, "category": self._category,
                "description": self._description, "amount": str(self._amount),
                "date": self._date.isoformat()}

    @classmethod
    def from_dict(cls, data) -> "Expense":
        if not isinstance(data, dict):
            raise ValidationError("Saved expense must be an object.")
        try:
            return cls(data["expense_id"], data["category"], data["description"], data["amount"], data["date"])
        except KeyError as error:
            raise ValidationError(f"Saved expense is missing {error}.") from None

    def __repr__(self) -> str:
        return f"Expense({self._expense_id}, {self._category}, {self._amount})"
