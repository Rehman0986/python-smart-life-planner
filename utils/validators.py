"""Input validation shared by the trip planner, the budget manager and the config loader.

Every validator either returns a clean value or raises ``ValidationError`` with a
message that can be shown to the user as it is.
"""

from __future__ import annotations

import re
from datetime import date, datetime
from decimal import Decimal, InvalidOperation

from utils.calculations import TWO_PLACES

# --- Limits and allowed values -------------------------------------------------
MAX_TRAVELLERS = 50
MAX_DAYS = 30
MAX_BUDGET = 10_000_000_000          # PKR 10 billion
MAX_MONEY = Decimal("1000000000000")  # PKR 1 trillion for budget amounts

TRAVEL_CATEGORIES = ("Budget", "Standard", "Premium")
DESTINATION_TYPES = ("Mountains", "Historical Places", "Lakes & Nature", "Any")
TRANSPORT_MODES = ("Bus", "Private Car", "Flight")
TRANSPORT_PREFERENCES = ("Auto",) + TRANSPORT_MODES
ACCOMMODATION_TYPES = ("Guest House", "Standard Hotel", "Luxury Hotel")
ACCOMMODATION_PREFERENCES = ("Auto",) + ACCOMMODATION_TYPES

_COMMA_NUMBER = re.compile(r"^(\d{1,3}(,\d{3})*|\d{1,2}(,\d{2})*,\d{3})$")   # 150,000 or 1,50,000
_DECIMAL_TEXT = re.compile(r"^\d+(\.\d+)?$")
_CATEGORY_NAME = re.compile(r"^[A-Za-z][A-Za-z0-9 &'/,\-]*$")
_EMAIL = re.compile(r"^[A-Za-z0-9._%+\-]+@[A-Za-z0-9\-]+(\.[A-Za-z0-9\-]+)*\.[A-Za-z]{2,}$")
_GITHUB_USER = re.compile(r"^[A-Za-z0-9](?:[A-Za-z0-9]|-(?=[A-Za-z0-9])){0,38}$")


class ValidationError(ValueError):
    """Raised when user input or stored data is not acceptable."""


# --- Numbers -------------------------------------------------------------------
def parse_whole_number(value, field_name: str) -> int:
    """Convert text or an int to a whole number (may be zero or negative)."""
    if isinstance(value, bool) or not isinstance(value, (int, str)):
        raise ValidationError(f"{field_name} must be a whole number.")
    if isinstance(value, int):
        return value
    text = value.strip()
    if not text:
        raise ValidationError(f"{field_name} cannot be empty.")
    negative = text.startswith("-")
    digits = text[1:] if text[0] in "+-" else text
    # isascii() keeps characters such as the superscript two out of int().
    if digits.isascii() and (digits.isdigit() or _COMMA_NUMBER.match(digits)):
        number = int(digits.replace(",", ""))
        return -number if negative else number
    raise ValidationError(f"{field_name} must be a whole number (digits only).")


def validate_budget(value) -> int:
    """Trip budget in whole PKR: greater than zero and not above the maximum."""
    budget = parse_whole_number(value, "Budget")
    if budget < 0:
        raise ValidationError("Budget cannot be negative.")
    if budget == 0:
        raise ValidationError("Budget must be greater than zero.")
    if budget > MAX_BUDGET:
        raise ValidationError(f"Budget cannot be more than PKR {MAX_BUDGET:,}.")
    return budget


def validate_travellers(value) -> int:
    """Number of travellers: from 1 up to the supported maximum."""
    travellers = parse_whole_number(value, "Number of travellers")
    if travellers < 0:
        raise ValidationError("Number of travellers cannot be negative.")
    if travellers == 0:
        raise ValidationError("At least 1 traveller is required.")
    if travellers > MAX_TRAVELLERS:
        raise ValidationError(f"The maximum supported number of travellers is {MAX_TRAVELLERS}.")
    return travellers


def validate_days(value) -> int:
    """Trip days: from 1 up to the supported maximum."""
    days = parse_whole_number(value, "Number of days")
    if days < 0:
        raise ValidationError("Number of days cannot be negative.")
    if days == 0:
        raise ValidationError("A trip must last at least 1 day.")
    if days > MAX_DAYS:
        raise ValidationError(f"The maximum supported trip length is {MAX_DAYS} days.")
    return days


def validate_nights(value, days: int) -> int:
    """Trip nights: zero is allowed, but nights cannot be negative or more than days."""
    nights = parse_whole_number(value, "Number of nights")
    if nights < 0:
        raise ValidationError("Number of nights cannot be negative.")
    if nights > days:
        raise ValidationError(f"Nights ({nights}) cannot be greater than days ({days}).")
    return nights


def parse_money(value, field_name: str, allow_zero: bool = False) -> Decimal:
    """Convert text or a number to a Decimal amount with at most two decimals."""
    if isinstance(value, bool):
        raise ValidationError(f"{field_name} must be a number.")
    if isinstance(value, (int, Decimal)):
        amount = Decimal(value)
    elif isinstance(value, float):
        amount = Decimal(str(value))
    elif isinstance(value, str):
        text = value.strip()
        if not text:
            raise ValidationError(f"{field_name} cannot be empty.")
        sign = -1 if text.startswith("-") else 1
        body = text[1:] if text[0] in "+-" else text
        whole, dot, fraction = body.partition(".")
        if "," in whole:
            if not _COMMA_NUMBER.match(whole):
                raise ValidationError(f"{field_name} must be a number.")
            whole = whole.replace(",", "")
        body = whole + dot + fraction
        if not body.isascii() or not _DECIMAL_TEXT.match(body):
            raise ValidationError(f"{field_name} must be a number (for example 2500 or 2500.50).")
        try:
            amount = Decimal(body) * sign
        except InvalidOperation:
            raise ValidationError(f"{field_name} must be a number.") from None
    else:
        raise ValidationError(f"{field_name} must be a number.")

    if not amount.is_finite():
        raise ValidationError(f"{field_name} must be a number.")
    if amount < 0:
        raise ValidationError(f"{field_name} cannot be negative.")
    if amount == 0 and not allow_zero:
        raise ValidationError(f"{field_name} must be greater than zero.")
    if amount > MAX_MONEY:
        raise ValidationError(f"{field_name} is too large.")
    if amount != amount.quantize(TWO_PLACES):
        raise ValidationError(f"{field_name} can have at most 2 decimal places.")
    return amount.quantize(TWO_PLACES)


# --- Choices and menus ---------------------------------------------------------
def validate_choice(value, options, field_name: str) -> str:
    """Match text to one of the allowed options (ignoring capitals); return the canonical option."""
    if not isinstance(value, str) or not value.strip():
        raise ValidationError(f"{field_name} cannot be empty. Choose from: {', '.join(options)}.")
    wanted = value.strip().casefold()
    for option in options:
        if option.casefold() == wanted:
            return option
    raise ValidationError(f"Unknown {field_name.lower()} '{value.strip()}'. Choose from: {', '.join(options)}.")


def validate_menu_choice(value, option_count: int) -> int:
    """A menu option from 1 to ``option_count``."""
    text = value.strip() if isinstance(value, str) else ""
    if text.isascii() and text.isdigit() and 1 <= int(text) <= option_count:
        return int(text)
    raise ValidationError(f"Invalid menu option. Enter a number from 1 to {option_count}.")


def validate_text(value, field_name: str, max_length: int = 100) -> str:
    """Non-empty text with extra spaces removed."""
    if not isinstance(value, str) or not value.strip():
        raise ValidationError(f"{field_name} cannot be empty.")
    cleaned = " ".join(value.split())
    if len(cleaned) > max_length:
        raise ValidationError(f"{field_name} cannot be longer than {max_length} characters.")
    return cleaned


# --- Dates and categories ------------------------------------------------------
def parse_date(value, field_name: str = "Date") -> date:
    """A date written as YYYY-MM-DD (a ``date`` object is accepted as it is)."""
    if isinstance(value, datetime):
        return value.date()
    if isinstance(value, date):
        return value
    if not isinstance(value, str) or not value.strip():
        raise ValidationError(f"{field_name} cannot be empty. Use YYYY-MM-DD.")
    try:
        return datetime.strptime(value.strip(), "%Y-%m-%d").date()
    except ValueError:
        raise ValidationError(f"{field_name} must be a real date written as YYYY-MM-DD.") from None


def parse_month(value) -> str:
    """A budget month written as YYYY-MM; returns the same text, normalised."""
    if not isinstance(value, str) or not value.strip():
        raise ValidationError("Budget month cannot be empty. Use YYYY-MM.")
    try:
        parsed = datetime.strptime(value.strip(), "%Y-%m")
    except ValueError:
        raise ValidationError("Budget month must be written as YYYY-MM (for example 2026-11).") from None
    if not 2000 <= parsed.year <= 2100:
        raise ValidationError("Budget year must be between 2000 and 2100.")
    return parsed.strftime("%Y-%m")


def validate_category_name(name) -> str:
    """Check a custom category name and return it cleaned (first letter capitalised)."""
    if not isinstance(name, str):
        raise ValidationError("Category name must be text.")
    cleaned = " ".join(name.split())
    if not cleaned:
        raise ValidationError("Category name cannot be empty.")
    if len(cleaned) < 2 or len(cleaned) > 40:
        raise ValidationError("Category name must be between 2 and 40 characters.")
    if not _CATEGORY_NAME.match(cleaned):
        raise ValidationError("Category name must start with a letter and may contain only letters, "
                              "numbers, spaces and & ' / , -")
    if sum(character.isalpha() for character in cleaned) < 2:
        raise ValidationError("Category name must contain at least 2 letters.")
    return cleaned[0].upper() + cleaned[1:]


# --- Developer information -----------------------------------------------------
def validate_email(email) -> str:
    """A basic e-mail address check."""
    if not isinstance(email, str) or not email.strip():
        raise ValidationError("Developer email is missing.")
    cleaned = email.strip()
    if len(cleaned) > 254 or not _EMAIL.match(cleaned):
        raise ValidationError(f"Developer email '{cleaned}' is not a valid email address.")
    return cleaned


def validate_github_username(username) -> str:
    """GitHub rules: letters, numbers and single hyphens; up to 39 characters."""
    if not isinstance(username, str) or not username.strip():
        raise ValidationError("GitHub username is missing.")
    cleaned = username.strip().lstrip("@")
    if not _GITHUB_USER.match(cleaned):
        raise ValidationError(f"GitHub username '{cleaned}' is not valid.")
    return cleaned


def validate_developer_info(data) -> dict:
    """Validate the contents of config/developer.json and return clean values."""
    if not isinstance(data, dict):
        raise ValidationError("Developer configuration must be a JSON object.")
    name = validate_text(data.get("developer_name"), "Developer name", 80)
    return {"developer_name": name,
            "github_username": validate_github_username(data.get("github_username")),
            "email": validate_email(data.get("email"))}
