"""Saving and loading of JSON data, kept separate from the application logic.

Rules followed by every loader:
* a missing file means "no records yet" and gives an empty result;
* an empty file gives an empty result and a warning;
* a corrupted file is renamed to ``*.corrupt`` (so nothing is lost), and the app starts empty with a warning;
* one damaged record is skipped with a warning; the other records are still loaded.
"""

from __future__ import annotations

import json
import os
import tempfile
from collections import namedtuple
from datetime import datetime
from pathlib import Path
from typing import Optional

from models.budget import Budget, BudgetError
from models.destination import CostAssumptions, Destination, DestinationError
from models.trip import TripPlan
from utils.validators import ValidationError, validate_developer_info

DeveloperInfo = namedtuple("DeveloperInfo", ["developer_name", "github_username", "email"])

# Values copied from the template in the assignment; they must be replaced by the student's own details.
PLACEHOLDER_VALUES = {"your name", "your-github-username", "your-email@example.com"}


class StorageError(OSError):
    """A file could not be written."""


class DeveloperConfigError(ValueError):
    """config/developer.json is missing or invalid."""


def is_placeholder(info: DeveloperInfo) -> bool:
    """True when any developer detail is still a template value."""
    return any(str(value).strip().casefold() in PLACEHOLDER_VALUES for value in info)


def unique_path(directory, filename: str) -> Path:
    """Return a path in ``directory`` that does not exist yet (adds _2, _3, ... instead of overwriting)."""
    directory = Path(directory)
    candidate = directory / filename
    stem, suffix = Path(filename).stem, Path(filename).suffix
    counter = 2
    while candidate.exists():
        candidate = directory / f"{stem}_{counter}{suffix}"
        counter += 1
    return candidate


class DataManager:
    """Reads and writes every JSON file of the application inside one base folder."""

    def __init__(self, base_dir=None):
        self.base_dir = Path(base_dir) if base_dir else Path(__file__).resolve().parent.parent
        self.data_dir = self.base_dir / "data"
        self.config_dir = self.base_dir / "config"
        self.reports_dir = self.base_dir / "reports"
        self.warnings: list = []

    def pop_warnings(self) -> list:
        """Return the warnings collected so far and clear them."""
        warnings, self.warnings = self.warnings, []
        return warnings

    # ------------------------------------------------------------------ low level
    def write_json(self, path, data) -> None:
        """Write JSON safely: write a temporary file first, then replace the real one."""
        path = Path(path)
        try:
            path.parent.mkdir(parents=True, exist_ok=True)
            handle, temp_name = tempfile.mkstemp(dir=path.parent, suffix=".tmp")
            try:
                with os.fdopen(handle, "w", encoding="utf-8") as temp_file:
                    json.dump(data, temp_file, indent=2, ensure_ascii=False)
                os.replace(temp_name, path)
            finally:
                if os.path.exists(temp_name):
                    os.remove(temp_name)
        except OSError as error:
            raise StorageError(f"Could not save {path.name}: {error}") from error

    def _quarantine(self, path: Path) -> None:
        """Rename an unusable file to ``name.json.corrupt`` so the user's data is not overwritten."""
        target = unique_path(path.parent, path.name + ".corrupt")
        try:
            path.replace(target)
            self.warnings.append(f"{path.name} was damaged. It was kept as {target.name} and the app started empty.")
        except OSError:
            self.warnings.append(f"{path.name} is damaged and could not be moved; the app started empty.")

    def _read_container(self, path, key: str, required: bool = False) -> list:
        """Return the list stored under ``key`` in a JSON file, or [] with a warning if it is unusable."""
        path = Path(path)
        if not path.exists():
            if required:
                self.warnings.append(f"{path.name} was not found.")
            return []
        try:
            text = path.read_text(encoding="utf-8")
        except (OSError, UnicodeDecodeError) as error:
            self.warnings.append(f"{path.name} could not be read ({error}); starting empty.")
            return []
        if not text.strip():
            self.warnings.append(f"{path.name} is empty; starting with no records.")
            return []
        try:
            data = json.loads(text)
        except json.JSONDecodeError:
            self._quarantine(path)
            return []
        if not isinstance(data, dict) or not isinstance(data.get(key), list):
            self._quarantine(path)
            return []
        return data[key]

    # ------------------------------------------------------------------ destinations
    def load_destinations(self):
        """Return ``(destinations_by_name, CostAssumptions)``; invalid destinations are skipped with a warning."""
        path = self.data_dir / "destinations.json"
        items = self._read_container(path, "destinations", required=True)
        assumptions = CostAssumptions()
        if path.exists():
            try:
                raw = json.loads(path.read_text(encoding="utf-8"))
                if isinstance(raw, dict) and "assumptions" in raw:
                    assumptions = CostAssumptions(raw["assumptions"])
                elif isinstance(raw, dict):
                    self.warnings.append("destinations.json has no cost assumptions; defaults were used.")
            except (json.JSONDecodeError, OSError, UnicodeDecodeError):
                pass                       # already reported by _read_container
            except DestinationError as error:
                self.warnings.append(f"Cost assumptions are invalid ({error}); defaults were used.")
        destinations = {}
        for index, item in enumerate(items, start=1):
            try:
                destination = Destination.from_dict(item)
            except (DestinationError, ValidationError) as error:
                self.warnings.append(f"Skipped destination #{index}: {error}")
                continue
            if destination.name.casefold() in {name.casefold() for name in destinations}:
                self.warnings.append(f"Skipped duplicate destination '{destination.name}'.")
                continue
            destinations[destination.name] = destination
        return destinations, assumptions

    # ------------------------------------------------------------------ trips
    def load_trips(self) -> list:
        plans = []
        for index, item in enumerate(self._read_container(self.data_dir / "trips.json", "trips"), start=1):
            try:
                plans.append(TripPlan.from_dict(item))
            except ValidationError as error:
                self.warnings.append(f"Skipped damaged saved trip #{index}: {error}")
        return plans

    def save_trips(self, plans) -> None:
        self.write_json(self.data_dir / "trips.json", {"trips": [plan.to_dict() for plan in plans]})

    # ------------------------------------------------------------------ budgets
    def load_budgets(self) -> list:
        budgets, seen = [], set()
        for index, item in enumerate(self._read_container(self.data_dir / "budgets.json", "budgets"), start=1):
            try:
                budget = Budget.from_dict(item)
            except (BudgetError, ValidationError) as error:
                self.warnings.append(f"Skipped damaged saved budget #{index}: {error}")
                continue
            if budget.key in seen:
                self.warnings.append(f"Skipped duplicate budget {budget.key}.")
                continue
            seen.add(budget.key)
            budgets.append(budget)
        return budgets

    def save_budgets(self, budgets) -> None:
        self.write_json(self.data_dir / "budgets.json", {"budgets": [budget.to_dict() for budget in budgets]})

    # ------------------------------------------------------------------ report references
    def load_reports(self) -> list:
        records = []
        for item in self._read_container(self.data_dir / "reports.json", "reports"):
            if isinstance(item, dict) and all(k in item for k in ("report_id", "kind", "title", "filename", "created_at")):
                records.append(item)
            else:
                self.warnings.append("Skipped a damaged report reference.")
        return records

    def add_report(self, record: dict) -> None:
        records = self.load_reports()
        if any(existing["report_id"] == record["report_id"] for existing in records):
            raise StorageError(f"Report ID {record['report_id']} already exists.")
        records.append(record)
        self.write_json(self.data_dir / "reports.json", {"reports": records})

    # ------------------------------------------------------------------ developer information
    def load_developer_info(self) -> DeveloperInfo:
        path = self.config_dir / "developer.json"
        if not path.exists():
            raise DeveloperConfigError(f"{path.name} was not found. Create config/developer.json with your "
                                       "developer_name, github_username and email.")
        try:
            data = json.loads(path.read_text(encoding="utf-8"))
        except (json.JSONDecodeError, OSError, UnicodeDecodeError):
            raise DeveloperConfigError("config/developer.json is empty or not valid JSON.") from None
        try:
            clean = validate_developer_info(data)
        except ValidationError as error:
            raise DeveloperConfigError(f"config/developer.json is invalid: {error}") from None
        return DeveloperInfo(**clean)

    # ------------------------------------------------------------------ reports folder
    def ensure_reports_dir(self) -> Path:
        """Create the reports folder if it is missing and return it."""
        try:
            self.reports_dir.mkdir(parents=True, exist_ok=True)
        except OSError as error:
            raise StorageError(f"Could not create the reports folder: {error}") from error
        return self.reports_dir
