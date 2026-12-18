"""Tests for input validation: empty, alphabetic, negative, boundary and special-character inputs."""

from decimal import Decimal

import pytest

from utils.validators import (MAX_DAYS, MAX_TRAVELLERS, ValidationError, parse_date, parse_money, parse_month,
                              validate_budget, validate_category_name, validate_choice, validate_days,
                              validate_developer_info, validate_email, validate_github_username,
                              validate_menu_choice, validate_nights, validate_travellers)


class TestBudget:
    @pytest.mark.parametrize("text, expected", [("150000", 150000), ("150,000", 150000), ("1,50,000", 150000),
                                                (" 5000 ", 5000), (1, 1), ("1", 1)])
    def test_valid_budgets(self, text, expected):
        assert validate_budget(text) == expected

    @pytest.mark.parametrize("text", ["", "   ", "abc", "12abc", "1.5", "-100", "0", 0, -5, "²", "1,5,0", True, None, 12.5])
    def test_invalid_budgets_are_rejected(self, text):
        with pytest.raises(ValidationError):
            validate_budget(text)

    def test_negative_and_zero_have_different_messages(self):
        with pytest.raises(ValidationError, match="negative"):
            validate_budget("-1")
        with pytest.raises(ValidationError, match="greater than zero"):
            validate_budget("0")

    def test_budget_above_maximum_is_rejected(self):
        with pytest.raises(ValidationError, match="cannot be more than"):
            validate_budget(10_000_000_001)


class TestTravellers:
    @pytest.mark.parametrize("value", [1, "1", 2, str(MAX_TRAVELLERS), MAX_TRAVELLERS])
    def test_valid_counts(self, value):
        assert validate_travellers(value) >= 1

    @pytest.mark.parametrize("value", ["", "abc", "0", "-3", "2.5", MAX_TRAVELLERS + 1, str(MAX_TRAVELLERS + 1), None])
    def test_invalid_counts(self, value):
        with pytest.raises(ValidationError):
            validate_travellers(value)

    def test_maximum_message_names_the_limit(self):
        with pytest.raises(ValidationError, match=str(MAX_TRAVELLERS)):
            validate_travellers(MAX_TRAVELLERS + 1)


class TestDaysAndNights:
    @pytest.mark.parametrize("value", [1, "5", MAX_DAYS])
    def test_valid_days(self, value):
        assert validate_days(value) >= 1

    @pytest.mark.parametrize("value", ["", "x", "0", "-1", MAX_DAYS + 1, "3.5"])
    def test_invalid_days(self, value):
        with pytest.raises(ValidationError):
            validate_days(value)

    @pytest.mark.parametrize("nights, days", [(0, 1), (0, 5), (2, 3), (3, 3)])
    def test_valid_nights(self, nights, days):
        assert validate_nights(nights, days) == nights

    @pytest.mark.parametrize("nights, days", [(-1, 3), (4, 3), ("abc", 3), ("", 3), ("1.5", 3)])
    def test_invalid_nights(self, nights, days):
        with pytest.raises(ValidationError):
            validate_nights(nights, days)

    def test_nights_greater_than_days_message(self):
        with pytest.raises(ValidationError, match="cannot be greater than days"):
            validate_nights(5, 3)


class TestMoney:
    @pytest.mark.parametrize("value, expected", [("100", "100.00"), ("1,250.50", "1250.50"), (5, "5.00"),
                                                 ("0.5", "0.50"), (Decimal("7.25"), "7.25"), (2.5, "2.50")])
    def test_valid_amounts(self, value, expected):
        assert parse_money(value, "Amount") == Decimal(expected)

    @pytest.mark.parametrize("value", ["", "abc", "-5", "0", "1e3", "NaN", "Infinity", "1.234", "12,34", "--5", True, None])
    def test_invalid_amounts(self, value):
        with pytest.raises(ValidationError):
            parse_money(value, "Amount")

    def test_zero_is_allowed_when_requested(self):
        assert parse_money("0", "Planned", allow_zero=True) == Decimal("0.00")

    def test_huge_amount_is_rejected(self):
        with pytest.raises(ValidationError, match="too large"):
            parse_money("99999999999999", "Amount")


class TestChoicesAndMenus:
    @pytest.mark.parametrize("value, expected", [("budget", "Budget"), (" STANDARD ", "Standard"), ("premium", "Premium")])
    def test_choice_ignores_capitals(self, value, expected):
        assert validate_choice(value, ("Budget", "Standard", "Premium"), "Travel category") == expected

    @pytest.mark.parametrize("value", ["", "  ", "luxury", None, 5])
    def test_invalid_choice(self, value):
        with pytest.raises(ValidationError):
            validate_choice(value, ("Budget", "Standard"), "Travel category")

    @pytest.mark.parametrize("value", ["1", " 3 ", "5"])
    def test_valid_menu_choice(self, value):
        assert validate_menu_choice(value, 5) == int(value)

    @pytest.mark.parametrize("value", ["", "0", "6", "-1", "abc", "2.5", "²", None])
    def test_invalid_menu_choice(self, value):
        with pytest.raises(ValidationError, match="Invalid menu option"):
            validate_menu_choice(value, 5)


class TestDatesAndCategories:
    def test_valid_date_and_month(self):
        assert parse_date("2026-11-05").day == 5
        assert parse_month("2026-11") == "2026-11"

    @pytest.mark.parametrize("value", ["", "05-11-2026", "2026-13-01", "2026-02-30", "yesterday", None])
    def test_invalid_date(self, value):
        with pytest.raises(ValidationError):
            parse_date(value)

    @pytest.mark.parametrize("value", ["", "2026", "2026-13", "11-2026", "abc", "1999-05", None])
    def test_invalid_month(self, value):
        with pytest.raises(ValidationError):
            parse_month(value)

    @pytest.mark.parametrize("name, expected", [("pets", "Pets"), ("  coffee   shop ", "Coffee shop"),
                                                ("Health & Medical", "Health & Medical")])
    def test_valid_custom_categories(self, name, expected):
        assert validate_category_name(name) == expected

    @pytest.mark.parametrize("name", ["", "   ", "a", "123", "!!!", "5pets", "x" * 41, "@home", None])
    def test_invalid_custom_categories(self, name):
        with pytest.raises(ValidationError):
            validate_category_name(name)


class TestDeveloperInformation:
    @pytest.mark.parametrize("email", ["a@b.co", "first.last+tag@example.com", "x_y@mail.pk"])
    def test_valid_emails(self, email):
        assert validate_email(email) == email

    @pytest.mark.parametrize("email", ["", "plain", "a@b", "@example.com", "a b@example.com", "a@@b.com", None])
    def test_invalid_emails(self, email):
        with pytest.raises(ValidationError):
            validate_email(email)

    @pytest.mark.parametrize("name", ["octocat", "waleed-dev", "a1", "@octocat"])
    def test_valid_github_usernames(self, name):
        assert validate_github_username(name) == name.lstrip("@")

    @pytest.mark.parametrize("name", ["", "-bad", "bad-", "do--uble", "has space", "x" * 40, None])
    def test_invalid_github_usernames(self, name):
        with pytest.raises(ValidationError):
            validate_github_username(name)

    def test_complete_developer_info_is_valid(self):
        info = validate_developer_info({"developer_name": " Ali  Khan ", "github_username": "ali-khan", "email": "ali@mail.com"})
        assert info == {"developer_name": "Ali Khan", "github_username": "ali-khan", "email": "ali@mail.com"}

    @pytest.mark.parametrize("data", [None, [], {}, {"developer_name": "A"}, {"developer_name": "A", "github_username": "a"},
                                      {"developer_name": "", "github_username": "a", "email": "a@b.co"}])
    def test_incomplete_developer_info_is_rejected(self, data):
        with pytest.raises(ValidationError):
            validate_developer_info(data)
