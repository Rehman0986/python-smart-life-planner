"""Per-user storage: accounts, isolated data folders and the services wired to them."""

from __future__ import annotations

import json
import re
import threading
import uuid
from datetime import datetime
from pathlib import Path

from werkzeug.security import check_password_hash, generate_password_hash

from models.budget import Budget
from services.budget_manager import MonthlyBudgetManager
from services.feasibility_checker import TripFeasibilityChecker
from services.plan_factory import TripPlanFactory
from services.report_generator import ReportGenerator
from services.trip_calculator import TripCostCalculator
from services.trip_optimizer import TripOptimizer
from services.trip_planner import TripPlanner
from pdf.pdf_generator import PDFReportGenerator
from utils.data_manager import DataManager, DeveloperInfo, DeveloperConfigError
from utils.validators import ValidationError, validate_developer_info, validate_email, validate_text

PROJECT_ROOT = Path(__file__).resolve().parent.parent
MIN_PASSWORD = 8
_EMAIL_KEY = re.compile(r"\s+")


class AuthError(ValueError):
    """Registration or login failed (message is safe to show to the user)."""


class UserDataManager(DataManager):
    """A DataManager whose trips, budgets and reports live in one user's folder.

    The destination database and the developer details are shared by every user, so they are
    still read from the project folder.
    """

    def __init__(self, user_dir, shared_dir=PROJECT_ROOT):
        super().__init__(user_dir)
        self._shared = Path(shared_dir)

    def load_destinations(self):
        own = self.data_dir
        self.data_dir = self._shared / "data"
        try:
            return super().load_destinations()
        finally:
            self.data_dir = own

    def load_developer_info(self) -> DeveloperInfo:
        own = self.config_dir
        self.config_dir = self._shared / "config"
        try:
            return super().load_developer_info()
        finally:
            self.config_dir = own


class Workspace:
    """Everything one signed-in user works with, built fresh for each request from their JSON files."""

    def __init__(self, user_dir):
        self.data = UserDataManager(user_dir)
        destinations, assumptions = self.data.load_destinations()
        factory = TripPlanFactory(TripCostCalculator(assumptions), TripFeasibilityChecker())
        optimizer = TripOptimizer(destinations, factory)
        self.planner = TripPlanner(destinations, factory, optimizer, self.data.load_trips(), self.data.save_trips)
        self.budgets = MonthlyBudgetManager(self.data.load_budgets())
        self.reports = ReportGenerator()
        self.warnings = self.data.pop_warnings()

    def save_budgets(self) -> None:
        self.data.save_budgets(self.budgets.budgets)

    def pdf_generator(self) -> PDFReportGenerator:
        return PDFReportGenerator(self.data.load_developer_info(), self.data.reports_dir)


class UserStore:
    """Accounts in ``users.json`` with hashed passwords, plus one lock per user for safe read-modify-write."""

    def __init__(self, instance_dir):
        self.root = Path(instance_dir)
        self.users_file = self.root / "users.json"
        self.root.mkdir(parents=True, exist_ok=True)
        self._lock = threading.Lock()
        self._user_locks: dict = {}

    # ------------------------------------------------------------------ accounts file
    def _read(self) -> list:
        if not self.users_file.exists():
            return []
        try:
            data = json.loads(self.users_file.read_text(encoding="utf-8"))
        except (OSError, json.JSONDecodeError):
            raise AuthError("The accounts file is damaged. Restore instance/users.json from a backup.") from None
        return data.get("users", []) if isinstance(data, dict) else []

    def _write(self, users: list) -> None:
        temp = self.users_file.with_suffix(".tmp")
        temp.write_text(json.dumps({"users": users}, indent=2, ensure_ascii=False), encoding="utf-8")
        temp.replace(self.users_file)

    @staticmethod
    def normalise_email(email) -> str:
        return _EMAIL_KEY.sub("", str(email or "")).lower()

    @staticmethod
    def check_password_rules(password) -> str:
        if not isinstance(password, str) or len(password) < MIN_PASSWORD:
            raise AuthError(f"Password must be at least {MIN_PASSWORD} characters.")
        if len(password) > 128:
            raise AuthError("Password must be 128 characters or fewer.")
        if password.isalpha() or password.isdigit():
            raise AuthError("Password must mix letters with numbers or symbols.")
        return password

    # ------------------------------------------------------------------ public API
    def register(self, name, email, password) -> dict:
        try:
            clean_name = validate_text(name, "Name", 60)
            clean_email = validate_email(email).lower()
        except ValidationError as error:
            raise AuthError(str(error).replace("Developer email", "Email")) from None
        self.check_password_rules(password)
        with self._lock:
            users = self._read()
            if any(u["email"] == clean_email for u in users):
                raise AuthError("An account with this email already exists. Sign in instead.")
            user = {"id": uuid.uuid4().hex[:12], "name": clean_name, "email": clean_email,
                    "password_hash": generate_password_hash(password),
                    "created_at": datetime.now().isoformat(timespec="seconds")}
            users.append(user)
            self._write(users)
        self.user_dir(user["id"]).mkdir(parents=True, exist_ok=True)
        return self.public(user)

    def authenticate(self, email, password) -> dict:
        wanted = self.normalise_email(email)
        user = next((u for u in self._read() if u["email"] == wanted), None)
        # Always run one hash check so a wrong email and a wrong password take the same time.
        stored = user["password_hash"] if user else generate_password_hash("placeholder-password")
        valid = check_password_hash(stored, password if isinstance(password, str) else "")
        if not user or not valid:
            raise AuthError("Email or password is incorrect.")
        return self.public(user)

    def get(self, user_id):
        user = next((u for u in self._read() if u["id"] == user_id), None)
        return self.public(user) if user else None

    def update_profile(self, user_id, name) -> dict:
        try:
            clean = validate_text(name, "Name", 60)
        except ValidationError as error:
            raise AuthError(str(error)) from None
        with self._lock:
            users = self._read()
            user = next((u for u in users if u["id"] == user_id), None)
            if user is None:
                raise AuthError("Account not found.")
            user["name"] = clean
            self._write(users)
        return self.public(user)

    def change_password(self, user_id, current, new) -> None:
        self.check_password_rules(new)
        with self._lock:
            users = self._read()
            user = next((u for u in users if u["id"] == user_id), None)
            if user is None or not check_password_hash(user["password_hash"], current or ""):
                raise AuthError("Current password is incorrect.")
            user["password_hash"] = generate_password_hash(new)
            self._write(users)

    @staticmethod
    def public(user: dict) -> dict:
        return {"id": user["id"], "name": user["name"], "email": user["email"], "created_at": user["created_at"]}

    # ------------------------------------------------------------------ per-user data
    def user_dir(self, user_id: str) -> Path:
        return self.root / "users" / user_id

    def lock_for(self, user_id: str) -> threading.RLock:
        with self._lock:
            return self._user_locks.setdefault(user_id, threading.RLock())

    def workspace(self, user_id: str) -> Workspace:
        return Workspace(self.user_dir(user_id))
