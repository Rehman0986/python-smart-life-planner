"""Tests for report summaries and PDF generation. PDFs are written to tmp_path and read back with pypdf."""

import re
from datetime import datetime
from decimal import Decimal

import pypdf
import pytest

from models.budget import create_budget
from models.trip import TripRequest
from pdf import pdf_generator
from pdf.pdf_generator import PDFGenerationError, PDFReportGenerator
from services.report_generator import (BudgetNotConfirmedError, PlanNotConfirmedError, ReportError, ReportGenerator)
from utils.calculations import format_pkr
from utils.data_manager import DeveloperInfo

FIXED_TIME = datetime(2026, 11, 23, 15, 30, 12)


@pytest.fixture
def generator(tmp_path, developer):
    """A PDF generator with a fixed clock and a counter instead of random IDs (so results are predictable)."""
    counter = iter(range(1, 1000))
    return PDFReportGenerator(developer, tmp_path / "reports", clock=lambda: FIXED_TIME,
                              id_factory=lambda: f"{next(counter):04X}")


@pytest.fixture
def confirmed_plan(planner):
    planner.create_plan(TripRequest(100_000, 4, 3, 2, "Islamabad", "Testville", travel_category="Standard"))
    return planner.confirm_plan()


@pytest.fixture
def unconfirmed_plan(planner):
    return planner.create_plan(TripRequest(100_000, 4, 3, 2, "Islamabad", "Testville"))


@pytest.fixture
def confirmed_budget():
    budget = create_budget("home_kitchen", "2026-11", "100000")
    budget.set_planned("Grocery", "30000"); budget.set_planned("Rent", "40000"); budget.set_planned("Gas", "5000")
    budget.add_expense("Grocery", "Weekly shopping", "32000.50", "2026-11-05")
    budget.add_expense("Rent", "November rent", "40000", "2026-11-01")
    budget.add_expense("Gas", "Gas bill", "2500", "2026-11-10")
    budget.confirm()
    return budget


def pages_text(path):
    return [page.extract_text() for page in pypdf.PdfReader(str(path)).pages]


def all_text(path):
    return "\n".join(pages_text(path))


class TestReportSummaries:
    def test_trip_report_matches_the_plan(self, confirmed_plan):
        report = ReportGenerator(clock=lambda: FIXED_TIME).trip_report(confirmed_plan)
        b = confirmed_plan.breakdown
        assert (report.total_cost, report.cost_per_person, report.budget) == (53_240, 13_310, 100_000)
        assert report.difference_label == "Remaining balance" and report.difference == 46_760
        assert report.status == "Within Budget" and report.rooms == 2
        assert [amount for _, amount in report.breakdown_rows] == [
            b.transportation, b.accommodation, b.food, b.activities, b.miscellaneous, b.emergency_allowance]
        assert sum(amount for _, amount in report.breakdown_rows) == report.total_cost

    def test_over_budget_trip_report_shows_the_shortage(self, planner):
        plan = planner.create_plan(TripRequest(40_000, 4, 3, 2, "Islamabad", "Testville"))
        report = ReportGenerator().trip_report(plan)
        assert (report.difference_label, report.difference, report.status) == ("Shortage", 13_240, "Over Budget")

    def test_budget_report_matches_the_budget(self, confirmed_budget):
        report = ReportGenerator().budget_report(confirmed_budget)
        assert report.total_planned == Decimal("75000.00") and report.total_actual == Decimal("74500.50")
        assert report.remaining_balance == Decimal("25499.50") and report.savings_percentage == Decimal("25.50")
        assert report.unallocated == Decimal("25000.00") and not report.overall_overspent
        assert [s.category for s in report.overspent] == ["Grocery"]
        rows = {row.category: row for row in report.rows}
        assert rows["Grocery"].actual == Decimal("32000.50") and rows["Rent"].difference == Decimal("0.00")
        assert len(report.expenses) == 3

    def test_category_totals_add_up_to_the_actual_total(self, confirmed_budget):
        report = ReportGenerator().budget_report(confirmed_budget)
        assert sum(row.actual for row in report.rows) == report.total_actual
        assert report.remaining_balance == report.total_available - report.total_actual

    def test_text_versions_contain_the_key_numbers(self, confirmed_plan, confirmed_budget):
        generator = ReportGenerator()
        trip_text = generator.format_trip_report(generator.trip_report(confirmed_plan))
        budget_text = generator.format_budget_report(generator.budget_report(confirmed_budget))
        assert "PKR 53,240" in trip_text and "PKR 13,310" in trip_text and "Within Budget" in trip_text
        assert "PKR 25,499.50" in budget_text and "25.50%" in budget_text and "Grocery (by PKR 2,000.50)" in budget_text

    @pytest.mark.parametrize("bad", [None, "plan", 42, {}, []])
    def test_invalid_report_data_is_rejected(self, bad):
        generator = ReportGenerator()
        with pytest.raises(ReportError):
            generator.trip_report(bad)
        with pytest.raises(ReportError):
            generator.budget_report(bad)

    def test_report_ids_have_a_fixed_format_and_are_unique(self):
        generator = ReportGenerator()
        ids = [generator.new_report_id("trip") for _ in range(200)]
        assert all(re.fullmatch(r"TRP-\d{8}-\d{6}-[0-9A-F]{4}", report_id) for report_id in ids)
        assert len(set(ids)) == 200
        assert generator.new_report_id("budget").startswith("BUD-")

    def test_unknown_report_kind(self):
        with pytest.raises(ReportError):
            ReportGenerator().new_report_id("invoice")


class TestTripPdf:
    def test_pdf_is_created_for_a_confirmed_plan(self, generator, confirmed_plan):
        record = generator.generate_trip_pdf(confirmed_plan)
        path = generator._reports_dir / record.filename
        assert path.exists() and path.stat().st_size > 1_000
        assert record.report_id == "TRP-20261123-153012-0001" and record.kind == "trip"
        assert path.read_bytes().startswith(b"%PDF")

    def test_pdf_contains_the_required_sections(self, generator, confirmed_plan):
        text = all_text(generator._reports_dir / generator.generate_trip_pdf(confirmed_plan).filename)
        for expected in ["Smart Life Planner", "Pakistan Trip Plan", "TRP-20261123-153012-0001", "2026-11-23",
                         "Testville", "Islamabad", "Travellers", "Days", "Nights", "Private Car", "Standard Hotel",
                         "Transportation", "Accommodation", "Food", "Activities", "Miscellaneous", "Emergency allowance",
                         "Total estimated cost", "Cost per person", "Available budget", "Remaining balance",
                         "Final feasibility status: Within Budget", "Day-wise itinerary", "Day 1:", "Day 3:", "estimates"]:
            assert expected in text, expected

    def test_pdf_numbers_match_the_application_calculations(self, generator, confirmed_plan):
        text = all_text(generator._reports_dir / generator.generate_trip_pdf(confirmed_plan).filename)
        b = confirmed_plan.breakdown
        for amount in (b.transportation, b.accommodation, b.food, b.activities, b.miscellaneous,
                       b.emergency_allowance, b.subtotal, b.total, b.cost_per_person, 100_000, 46_760):
            assert format_pkr(amount) in text, amount

    def test_over_budget_pdf_shows_the_shortage(self, generator, planner):
        planner.create_plan(TripRequest(40_000, 4, 3, 2, "Islamabad", "Testville"))
        plan = planner.confirm_plan()
        text = all_text(generator._reports_dir / generator.generate_trip_pdf(plan).filename)
        assert "Shortage" in text and format_pkr(13_240) in text and "Final feasibility status: Over Budget" in text

    def test_zero_night_trip_pdf(self, generator, planner):
        planner.create_plan(TripRequest(100_000, 2, 1, 0, "Islamabad", "Testville"))
        text = all_text(generator._reports_dir / generator.generate_trip_pdf(planner.confirm_plan()).filename)
        assert "Nights" in text and "PKR 0" in text

    def test_unconfirmed_plan_gets_no_pdf(self, generator, unconfirmed_plan):
        with pytest.raises(PlanNotConfirmedError, match="Confirm the trip plan"):
            generator.generate_trip_pdf(unconfirmed_plan)
        assert not generator._reports_dir.exists() or not list(generator._reports_dir.glob("*.pdf"))

    @pytest.mark.parametrize("bad", [None, "plan", 5, {}])
    def test_invalid_plan_data(self, generator, bad):
        with pytest.raises(ReportError):
            generator.generate_trip_pdf(bad)


class TestBudgetPdf:
    def test_pdf_contains_the_required_sections_and_numbers(self, generator, confirmed_budget):
        text = all_text(generator._reports_dir / generator.generate_budget_pdf(confirmed_budget).filename)
        for expected in ["Smart Life Planner", "Monthly Financial Report", "2026-11", "Home & Kitchen",
                         "BUD-20261123-153012-0001", "Report date", format_pkr(Decimal("100000")),
                         "Category", "Planned", "Actual", "Difference", "Grocery", "Rent",
                         format_pkr(Decimal("75000")), format_pkr(Decimal("74500.50")), format_pkr(Decimal("25499.50")),
                         "25.50%", "Unallocated", format_pkr(Decimal("25000")), "Overspending",
                         "Grocery: overspent by PKR 2,000.50", "Weekly shopping"]:
            assert expected in text, expected

    def test_budget_without_overspending(self, generator):
        budget = create_budget("personal_finance", "2026-11", "50000")
        budget.set_planned("Shopping", "5000")
        budget.add_expense("Shopping", "Shirt", "2000", "2026-11-03"); budget.confirm()
        text = all_text(generator._reports_dir / generator.generate_budget_pdf(budget).filename)
        assert "No category is overspent" in text and "Personal Finance" in text

    def test_budget_without_expenses(self, generator):
        budget = create_budget("home_kitchen", "2026-11", "1000"); budget.confirm()
        text = all_text(generator._reports_dir / generator.generate_budget_pdf(budget).filename)
        assert "No expenses were recorded" in text and "100.00%" in text

    def test_unconfirmed_budget_gets_no_pdf(self, generator):
        budget = create_budget("home_kitchen", "2026-11", "1000")
        with pytest.raises(BudgetNotConfirmedError, match="Confirm the monthly budget"):
            generator.generate_budget_pdf(budget)

    def test_a_change_after_confirmation_blocks_the_pdf_until_it_is_confirmed_again(self, generator, confirmed_budget):
        confirmed_budget.add_expense("Water", "Water bill", "500", "2026-11-12")
        with pytest.raises(BudgetNotConfirmedError):
            generator.generate_budget_pdf(confirmed_budget)
        confirmed_budget.confirm()
        assert generator.generate_budget_pdf(confirmed_budget).filename.endswith(".pdf")

    @pytest.mark.parametrize("bad", [None, "budget", 7, {}])
    def test_invalid_budget_data(self, generator, bad):
        with pytest.raises(ReportError):
            generator.generate_budget_pdf(bad)

    def test_overall_overspending_is_reported(self, generator):
        budget = create_budget("home_kitchen", "2026-11", "1000")
        budget.add_expense("Rent", "Rent", "1500", "2026-11-01"); budget.confirm()
        text = all_text(generator._reports_dir / generator.generate_budget_pdf(budget).filename)
        assert "Overall overspending" in text and format_pkr(Decimal("-500")) in text


class TestDeveloperFooter:
    def test_developer_details_appear_in_the_trip_pdf(self, generator, confirmed_plan):
        text = all_text(generator._reports_dir / generator.generate_trip_pdf(confirmed_plan).filename)
        assert "Test Developer" in text and "@test-dev" in text and "dev@example.com" in text

    def test_footer_and_page_numbers_are_on_every_page_of_a_multi_page_report(self, generator):
        budget = create_budget("home_kitchen", "2026-11", "1000000")
        for number in range(90):
            budget.add_expense("Grocery", f"Shopping trip number {number}", "100", "2026-11-05")
        budget.confirm()
        pages = pages_text(generator._reports_dir / generator.generate_budget_pdf(budget).filename)
        assert len(pages) >= 3
        for number, page in enumerate(pages, start=1):
            assert "@test-dev" in page and "dev@example.com" in page and "Test Developer" in page
            assert f"Page {number} of {len(pages)}" in page
            assert "BUD-20261123-153012-0001" in page

    def test_footer_is_on_every_page_of_a_long_trip_report(self, generator, planner):
        planner.create_plan(TripRequest(10_000_000, 4, 30, 29, "Islamabad", "Testville"))
        plan = planner.confirm_plan()
        pages = pages_text(generator._reports_dir / generator.generate_trip_pdf(plan).filename)
        assert len(pages) >= 2
        assert all("@test-dev" in page and "dev@example.com" in page for page in pages)
        assert "Day 30:" in "\n".join(pages)

    @pytest.mark.parametrize("developer_info", [
        DeveloperInfo("", "test-dev", "dev@example.com"), DeveloperInfo("Name", "", "dev@example.com"),
        DeveloperInfo("Name", "test-dev", ""), DeveloperInfo("Name", "test-dev", "not-an-email"),
        DeveloperInfo("Name", "bad name", "dev@example.com"), None, {}])
    def test_missing_or_invalid_developer_information_is_rejected(self, tmp_path, developer_info):
        with pytest.raises(ReportError, match="Developer information"):
            PDFReportGenerator(developer_info, tmp_path)


class TestFilesAndFailures:
    def test_missing_reports_folder_is_created(self, tmp_path, developer, confirmed_plan):
        folder = tmp_path / "a" / "b" / "reports"
        generator = PDFReportGenerator(developer, folder)
        assert not folder.exists()
        generator.generate_trip_pdf(confirmed_plan)
        assert len(list(folder.glob("*.pdf"))) == 1

    def test_existing_reports_are_never_overwritten(self, tmp_path, developer, confirmed_plan, confirmed_budget):
        same_id = lambda: "SAME"           # forces two reports to want the same file name
        generator = PDFReportGenerator(developer, tmp_path, clock=lambda: FIXED_TIME, id_factory=same_id)
        first = generator.generate_trip_pdf(confirmed_plan)
        first_bytes = (tmp_path / first.filename).read_bytes()
        second = generator.generate_trip_pdf(confirmed_plan)
        third = generator.generate_trip_pdf(confirmed_plan)
        assert len({first.filename, second.filename, third.filename}) == 3
        assert second.filename.endswith("_2.pdf") and third.filename.endswith("_3.pdf")
        assert (tmp_path / first.filename).read_bytes() == first_bytes
        assert len(list(tmp_path.glob("*.pdf"))) == 3

    def test_trip_and_budget_reports_have_different_names(self, generator, confirmed_plan, confirmed_budget):
        names = {generator.generate_trip_pdf(confirmed_plan).filename, generator.generate_budget_pdf(confirmed_budget).filename}
        assert len(names) == 2

    def test_pdf_failure_is_reported_and_leaves_no_partial_file(self, generator, confirmed_plan, monkeypatch):
        def explode(self, *args, **kwargs):
            raise RuntimeError("drawing failed")
        monkeypatch.setattr(pdf_generator.SimpleDocTemplate, "build", explode)
        with pytest.raises(PDFGenerationError, match="could not be created"):
            generator.generate_trip_pdf(confirmed_plan)
        assert list(generator._reports_dir.glob("*.pdf")) == []

    def test_special_characters_in_text_do_not_break_the_pdf(self, generator):
        budget = create_budget("home_kitchen", "2026-11", "10000")
        budget.add_category("Tea & snacks")
        budget.add_expense("Tea & snacks", "Biscuits <b>& tea</b> 100%", "150", "2026-11-04"); budget.confirm()
        text = all_text(generator._reports_dir / generator.generate_budget_pdf(budget).filename)
        assert "Tea & snacks" in text and "<b>& tea</b>" in text
