"""Tests for saving and loading JSON data. Every test works inside tmp_path; real data files are never touched."""

import json
from decimal import Decimal

import pytest

from models.budget import create_budget
from models.trip import TripRequest
from utils.data_manager import (DataManager, DeveloperConfigError, DeveloperInfo, StorageError, is_placeholder,
                                unique_path)


@pytest.fixture
def dm(tmp_path):
    return DataManager(tmp_path)


def write(path, text):
    path.parent.mkdir(parents=True, exist_ok=True)
    path.write_text(text, encoding="utf-8")


def confirmed_plan(planner):
    planner.create_plan(TripRequest(100_000, 4, 3, 2, "Islamabad", "Testville", travel_category="Standard"))
    return planner.confirm_plan()


class TestMissingEmptyAndCorruptedFiles:
    def test_missing_files_give_empty_records_without_warnings(self, dm):
        assert dm.load_trips() == [] and dm.load_budgets() == [] and dm.load_reports() == []
        assert dm.pop_warnings() == []

    @pytest.mark.parametrize("content", ["", "   \n  "])
    def test_empty_file_gives_empty_records_and_a_warning(self, dm, content):
        write(dm.data_dir / "trips.json", content)
        assert dm.load_trips() == []
        assert "empty" in dm.pop_warnings()[0]

    @pytest.mark.parametrize("content", ["{not json", "[1, 2, 3]", '{"trips": "nope"}', '{"other": []}', "null", "42"])
    def test_corrupted_file_is_kept_aside_and_the_app_starts_empty(self, dm, content):
        write(dm.data_dir / "trips.json", content)
        assert dm.load_trips() == []
        assert "damaged" in dm.pop_warnings()[0]
        assert not (dm.data_dir / "trips.json").exists()
        assert (dm.data_dir / "trips.json.corrupt").read_text(encoding="utf-8") == content   # nothing is lost

    def test_a_second_corrupted_file_does_not_overwrite_the_first_backup(self, dm):
        for text in ("{bad one", "{bad two"):
            write(dm.data_dir / "budgets.json", text)
            dm.load_budgets()
        backups = sorted(p.name for p in dm.data_dir.glob("budgets*.corrupt"))
        assert len(backups) == 2

    def test_unreadable_binary_file_is_handled(self, dm):
        (dm.data_dir).mkdir(parents=True)
        (dm.data_dir / "budgets.json").write_bytes(b"\xff\xfe\x00bad")
        assert dm.load_budgets() == []
        assert dm.pop_warnings()

    def test_empty_or_corrupted_reports_file(self, dm):
        write(dm.data_dir / "reports.json", "oops")
        assert dm.load_reports() == []
        assert dm.pop_warnings()


class TestTrips:
    def test_confirmed_trip_is_saved_and_loaded_unchanged(self, dm, planner):
        plan = confirmed_plan(planner)
        dm.save_trips([plan])
        loaded = dm.load_trips()
        assert loaded == [plan]
        assert loaded[0].plan_id == "TRIP-0001" and loaded[0].breakdown.total == 53_240

    def test_one_corrupted_trip_is_skipped_and_the_others_load(self, dm, planner):
        plan = confirmed_plan(planner)
        data = {"trips": [plan.to_dict(), {"broken": True}, plan.to_dict()]}
        write(dm.data_dir / "trips.json", json.dumps(data))
        assert len(dm.load_trips()) == 2
        assert "Skipped damaged saved trip #2" in dm.pop_warnings()[0]

    @pytest.mark.parametrize("damage", [
        lambda d: d["breakdown"].update(emergency_allowance=1), lambda d: d["breakdown"].update(accommodation=999),
        lambda d: d["breakdown"].update(travellers=9), lambda d: d["breakdown"].pop("food"),
        lambda d: d["breakdown"].update(food=-5), lambda d: d["request"].update(budget=-1),
        lambda d: d["request"].update(nights=99), lambda d: d.pop("request"), lambda d: d.update(destination=""),
        lambda d: d.update(breakdown="text")])
    def test_tampered_trip_data_is_detected(self, dm, planner, damage):
        data = confirmed_plan(planner).to_dict()
        damage(data)
        write(dm.data_dir / "trips.json", json.dumps({"trips": [data]}))
        assert dm.load_trips() == []
        assert "damaged" in dm.pop_warnings()[0]

    def test_feasibility_is_recalculated_not_trusted_from_the_file(self, dm, planner):
        data = confirmed_plan(planner).to_dict()
        data["request"]["budget"] = 10_000                    # the file now describes an over-budget trip
        write(dm.data_dir / "trips.json", json.dumps({"trips": [data]}))
        loaded = dm.load_trips()[0]
        assert loaded.feasibility.status.value == "Over Budget" and loaded.feasibility.shortage == 43_240

    def test_saving_creates_missing_folders(self, tmp_path, planner):
        manager = DataManager(tmp_path / "does" / "not" / "exist")
        manager.save_trips([confirmed_plan(planner)])
        assert (tmp_path / "does" / "not" / "exist" / "data" / "trips.json").exists()

    def test_save_failure_raises_a_clear_error(self, tmp_path, planner):
        (tmp_path / "data").write_text("a file where the folder should be", encoding="utf-8")
        with pytest.raises(StorageError):
            DataManager(tmp_path).save_trips([confirmed_plan(planner)])


class TestBudgets:
    def make(self):
        budget = create_budget("home_kitchen", "2026-11", "100000")
        budget.set_planned("Grocery", "30000.50")
        budget.add_expense("Grocery", "Milk", "500.25", "2026-11-02")
        return budget

    def test_budgets_and_expenses_round_trip(self, dm):
        original = self.make()
        dm.save_budgets([original])
        loaded = dm.load_budgets()
        assert len(loaded) == 1 and loaded[0].to_dict() == original.to_dict()
        assert loaded[0].total_actual() == Decimal("500.25")

    def test_duplicate_expense_ids_in_a_saved_file_skip_that_budget(self, dm):
        data = self.make().to_dict()
        data["expenses"].append(dict(data["expenses"][0]))
        good = create_budget("personal_finance", "2026-11", "5000").to_dict()
        write(dm.data_dir / "budgets.json", json.dumps({"budgets": [data, good]}))
        loaded = dm.load_budgets()
        assert [b.TYPE_KEY for b in loaded] == ["personal_finance"]
        assert "twice" in dm.pop_warnings()[0]

    def test_duplicate_budgets_are_skipped(self, dm):
        data = self.make().to_dict()
        write(dm.data_dir / "budgets.json", json.dumps({"budgets": [data, data]}))
        assert len(dm.load_budgets()) == 1
        assert "duplicate budget" in dm.pop_warnings()[0].lower()

    def test_saving_replaces_the_old_file_completely(self, dm):
        dm.save_budgets([self.make()])
        dm.save_budgets([])
        assert dm.load_budgets() == []
        assert not list(dm.data_dir.glob("*.tmp"))               # no temporary files are left behind


class TestDestinations:
    def test_missing_destination_file_warns(self, dm):
        destinations, assumptions = dm.load_destinations()
        assert destinations == {} and assumptions.emergency_percent == 10
        assert "not found" in dm.pop_warnings()[0]

    def test_real_destination_file_has_the_required_destinations(self, data_manager):
        destinations, assumptions = data_manager.load_destinations()
        for name in ["Murree", "Nathiagali", "Swat", "Kalam", "Hunza", "Skardu", "Naran", "Lahore", "Islamabad"]:
            assert name in destinations
        assert data_manager.pop_warnings() == []

    def test_invalid_destinations_are_skipped_with_a_warning(self, dm):
        good = {"name": "Okayville", "region": "R", "category": "Mountains", "transport_cost_per_person": {"Bus": 100},
                "accommodation_cost_per_room_night": {"Guest House": 100}, "food_cost_per_person_day": 100,
                "activities_cost_per_person_day": 0, "miscellaneous_cost_per_person_day": 0, "room_capacity": 2,
                "travel_categories": ["Standard"]}
        bad_missing = {"name": "Brokenville", "region": "R"}
        bad_value = {**good, "name": "Negativeville", "food_cost_per_person_day": -1}
        write(dm.data_dir / "destinations.json", json.dumps({"destinations": [good, bad_missing, bad_value, good]}))
        destinations, _ = dm.load_destinations()
        assert list(destinations) == ["Okayville"]
        warnings = " ".join(dm.pop_warnings())
        assert "Brokenville" in warnings and "Negativeville" in warnings and "duplicate" in warnings

    def test_invalid_assumptions_fall_back_to_defaults(self, dm):
        write(dm.data_dir / "destinations.json", json.dumps({"assumptions": {"emergency_allowance_percent": -5}, "destinations": []}))
        _, assumptions = dm.load_destinations()
        assert assumptions.emergency_percent == 10
        assert any("assumptions" in w.lower() for w in dm.pop_warnings())


class TestDeveloperConfiguration:
    VALID = {"developer_name": "Ali Khan", "github_username": "ali-khan", "email": "ali@example.com"}

    def test_valid_configuration(self, dm):
        write(dm.config_dir / "developer.json", json.dumps(self.VALID))
        assert dm.load_developer_info() == DeveloperInfo("Ali Khan", "ali-khan", "ali@example.com")

    def test_missing_configuration_file(self, dm):
        with pytest.raises(DeveloperConfigError, match="not found"):
            dm.load_developer_info()

    @pytest.mark.parametrize("content", ["", "{bad json", "[]"])
    def test_empty_or_corrupted_configuration(self, dm, content):
        write(dm.config_dir / "developer.json", content)
        with pytest.raises(DeveloperConfigError):
            dm.load_developer_info()

    @pytest.mark.parametrize("field, value", [("email", ""), ("email", "not-an-email"), ("github_username", ""),
                                              ("github_username", "bad name"), ("developer_name", "   ")])
    def test_invalid_fields(self, dm, field, value):
        write(dm.config_dir / "developer.json", json.dumps({**self.VALID, field: value}))
        with pytest.raises(DeveloperConfigError):
            dm.load_developer_info()

    def test_missing_email_key(self, dm):
        data = dict(self.VALID); data.pop("email")
        write(dm.config_dir / "developer.json", json.dumps(data))
        with pytest.raises(DeveloperConfigError, match="email"):
            dm.load_developer_info()

    def test_template_values_are_recognised(self):
        assert is_placeholder(DeveloperInfo("Your Name", "your-github-username", "your-email@example.com"))
        assert is_placeholder(DeveloperInfo("Ali", "ali", "your-email@example.com"))
        assert not is_placeholder(DeveloperInfo("Ali", "ali", "ali@example.com"))

    def test_the_shipped_configuration_is_valid(self):
        info = DataManager().load_developer_info()
        assert info.github_username and info.email and info.developer_name


class TestReportsFolderAndReferences:
    def test_missing_reports_directory_is_created(self, dm):
        assert not dm.reports_dir.exists()
        assert dm.ensure_reports_dir().is_dir()

    def test_report_references_are_saved_and_loaded(self, dm):
        record = {"report_id": "TRP-1", "kind": "trip", "title": "T", "filename": "a.pdf", "created_at": "2026-11-01T10:00:00"}
        dm.add_report(record)
        dm.add_report({**record, "report_id": "TRP-2", "filename": "b.pdf"})
        assert [r["report_id"] for r in dm.load_reports()] == ["TRP-1", "TRP-2"]

    def test_duplicate_report_ids_are_rejected(self, dm):
        record = {"report_id": "TRP-1", "kind": "trip", "title": "T", "filename": "a.pdf", "created_at": "x"}
        dm.add_report(record)
        with pytest.raises(StorageError, match="already exists"):
            dm.add_report(record)

    def test_damaged_report_reference_is_skipped(self, dm):
        write(dm.data_dir / "reports.json", json.dumps({"reports": [{"report_id": "only id"}]}))
        assert dm.load_reports() == []
        assert dm.pop_warnings()

    def test_unique_path_never_overwrites(self, tmp_path):
        (tmp_path / "report.pdf").write_bytes(b"1")
        (tmp_path / "report_2.pdf").write_bytes(b"2")
        assert unique_path(tmp_path, "report.pdf").name == "report_3.pdf"
        assert unique_path(tmp_path, "new.pdf").name == "new.pdf"


class TestRealDataIsPlaceholderOnly:
    def test_shipped_trip_and_budget_files_are_empty_placeholders(self):
        base = DataManager().data_dir
        assert json.loads((base / "trips.json").read_text(encoding="utf-8")) == {"trips": []}
        assert json.loads((base / "budgets.json").read_text(encoding="utf-8")) == {"budgets": []}
        assert json.loads((base / "reports.json").read_text(encoding="utf-8")) == {"reports": []}
