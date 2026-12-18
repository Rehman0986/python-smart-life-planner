"""The main application: loads saved data, builds the services and runs the main menu."""

from __future__ import annotations

from cli.budget_menu import BudgetMenu
from cli.prompts import ask_menu, heading, show_warnings
from cli.trip_menu import TripMenu
from pdf.pdf_generator import PDFReportGenerator
from services.budget_manager import MonthlyBudgetManager
from services.feasibility_checker import TripFeasibilityChecker
from services.plan_factory import TripPlanFactory
from services.report_generator import ReportGenerator
from services.trip_calculator import TripCostCalculator
from services.trip_optimizer import TripOptimizer
from services.trip_planner import TripPlanner
from utils.data_manager import DataManager, DeveloperConfigError, StorageError, is_placeholder

MAIN_MENU = ["Pakistan Trip Planner", "Monthly Budget Manager", "View Previous Reports", "Developer Information", "Exit"]


class SmartLifePlanner:
    """Connects the data layer, the services and the two console modules."""

    def __init__(self, data_manager: DataManager = None):
        self._data = data_manager or DataManager()
        destinations, assumptions = self._data.load_destinations()
        factory = TripPlanFactory(TripCostCalculator(assumptions), TripFeasibilityChecker())
        optimizer = TripOptimizer(destinations, factory)
        history = self._data.load_trips()
        self.planner = TripPlanner(destinations, factory, optimizer, history, self._data.save_trips)
        self.budgets = MonthlyBudgetManager(self._data.load_budgets())
        self._report_generator = ReportGenerator()
        self.startup_warnings = self._data.pop_warnings()
        self._trip_menu = TripMenu(self.planner, self._report_generator, self._data, self.make_pdf_generator)
        self._budget_menu = BudgetMenu(self.budgets, self._report_generator, self._data, self.make_pdf_generator)

    def make_pdf_generator(self) -> PDFReportGenerator:
        """Create the PDF generator; raises DeveloperConfigError if config/developer.json is missing or invalid."""
        developer = self._data.load_developer_info()
        if is_placeholder(developer):
            print("  [!] config/developer.json still contains template values. Replace them with your own details.")
        return PDFReportGenerator(developer, self._data.reports_dir)

    def view_previous_reports(self) -> None:
        reports = self._data.load_reports()
        show_warnings(self._data.pop_warnings())
        heading("PREVIOUS REPORTS")
        if not reports:
            print("  No reports have been generated yet.")
            return
        for number, record in enumerate(reversed(reports), start=1):
            exists = (self._data.reports_dir / record["filename"]).exists()
            print(f"  {number}. {record['report_id']}  {record['title']}")
            print(f"     File: reports/{record['filename']}  ({'found' if exists else 'file missing'})  "
                  f"created {record['created_at']}")

    def show_developer_info(self) -> None:
        heading("DEVELOPER INFORMATION")
        try:
            info = self._data.load_developer_info()
        except DeveloperConfigError as error:
            print(f"  Error: {error}")
            return
        print(f"  Name   : {info.developer_name}")
        print(f"  GitHub : @{info.github_username}")
        print(f"  Email  : {info.email}")
        if is_placeholder(info):
            print("  [!] Some values are still template values. Edit config/developer.json.")

    def run(self) -> None:
        heading("SMART LIFE PLANNER")
        print("Plan trips within Pakistan and manage your monthly budget.".center(72))
        show_warnings(self.startup_warnings)
        while True:
            choice = ask_menu("MAIN MENU", MAIN_MENU)
            if choice == 1:
                self._trip_menu.run()
            elif choice == 2:
                self._budget_menu.run()
            elif choice == 3:
                self.view_previous_reports()
            elif choice == 4:
                self.show_developer_info()
            else:
                print("\nThank you for using Smart Life Planner. Goodbye!")
                return
