"""Shared fixtures. They use small, hand-checkable destinations and never touch the real data files."""

import json
import shutil
from pathlib import Path

import pytest

from models.destination import CostAssumptions, Destination
from models.trip import TripRequest
from services.feasibility_checker import TripFeasibilityChecker
from services.plan_factory import TripPlanFactory
from services.trip_calculator import TripCostCalculator
from services.trip_optimizer import TripOptimizer
from services.trip_planner import TripPlanner
from utils.data_manager import DataManager, DeveloperInfo

PROJECT_ROOT = Path(__file__).resolve().parent.parent
ALL_CATEGORIES = ["Budget", "Standard", "Premium"]


def make_destination(name, category, transport, accommodation, food, activities, misc, capacity, categories=None):
    return Destination(name, "Test Region", category, transport, accommodation, food, activities, misc, capacity,
                       categories or ALL_CATEGORIES, ["Hike", "Boat ride"], ["Spot A", "Spot B", "Spot C"])


@pytest.fixture
def destinations():
    """Three simple destinations: easy to calculate by hand."""
    testville = make_destination("Testville", "Mountains", {"Bus": 1000, "Private Car": 2000, "Flight": 10000},
                                 {"Guest House": 3000, "Standard Hotel": 5000, "Luxury Hotel": 10000}, 1000, 500, 200, 3)
    cheapville = make_destination("Cheapville", "Lakes & Nature", {"Bus": 500, "Private Car": 1000},
                                  {"Guest House": 1500, "Standard Hotel": 2500}, 600, 200, 100, 2, ["Budget", "Standard"])
    hillton = make_destination("Hillton", "Historical Places", {"Bus": 3000, "Private Car": 6000},
                               {"Guest House": 4000, "Standard Hotel": 8000, "Luxury Hotel": 16000}, 1500, 800, 300, 4)
    return {d.name: d for d in (testville, cheapville, hillton)}


@pytest.fixture
def assumptions():
    return CostAssumptions()          # 10% emergency allowance, Islamabad = 100%, Lahore = 115%, ...


@pytest.fixture
def calculator(assumptions):
    return TripCostCalculator(assumptions)


@pytest.fixture
def checker():
    return TripFeasibilityChecker()


@pytest.fixture
def factory(calculator, checker):
    return TripPlanFactory(calculator, checker)


@pytest.fixture
def optimizer(destinations, factory):
    return TripOptimizer(destinations, factory)


@pytest.fixture
def saved():
    """Collects what the planner 'saves' instead of writing to disk."""
    return []


@pytest.fixture
def planner(destinations, factory, optimizer, saved):
    return TripPlanner(destinations, factory, optimizer, save_callback=lambda history: saved.append(list(history)))


@pytest.fixture
def request_4(destinations):
    """4 travellers, 3 days, 2 nights, Standard, from Islamabad to Testville, budget PKR 100,000.
    Hand calculation: transport 8,000 + accommodation 20,000 + food 12,000 + activities 6,000
    + misc 2,400 = 48,400; emergency 4,840; total 53,240; per person 13,310."""
    return TripRequest(budget=100_000, travellers=4, days=3, nights=2, departure_city="Islamabad",
                       destination="Testville", travel_category="Standard")


@pytest.fixture
def developer():
    return DeveloperInfo("Test Developer", "test-dev", "dev@example.com")


@pytest.fixture
def project_copy(tmp_path):
    """A temporary copy of the project's data/config folders, so tests never change the real files."""
    (tmp_path / "data").mkdir()
    (tmp_path / "config").mkdir()
    shutil.copy(PROJECT_ROOT / "data" / "destinations.json", tmp_path / "data" / "destinations.json")
    (tmp_path / "config" / "developer.json").write_text(json.dumps(
        {"developer_name": "Test Developer", "github_username": "test-dev", "email": "dev@example.com"}), encoding="utf-8")
    return tmp_path


@pytest.fixture
def data_manager(project_copy):
    return DataManager(project_copy)
