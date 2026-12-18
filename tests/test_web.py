"""Tests for the Flask web layer: accounts, CSRF, trips, budgets, reports and per-user isolation."""

import pytest

from web.app import create_app

TRIP = {"budget": 120000, "travellers": 4, "days": 4, "nights": 3, "departure_city": "Lahore",
        "destination": "Murree", "destination_type": "Any", "travel_category": "Standard",
        "transport_preference": "Auto", "accommodation_preference": "Auto"}


class Client:
    """Wraps the Flask test client and sends the CSRF token the way the browser does."""

    def __init__(self, app):
        self.http = app.test_client()
        self.csrf = self.http.get("/api/auth/session").get_json()["csrf"]

    def call(self, method, url, body=None):
        response = getattr(self.http, method)(url, json=body, headers={"X-CSRF-Token": self.csrf})
        if response.is_json and isinstance(response.get_json(), dict) and "csrf" in response.get_json():
            self.csrf = response.get_json()["csrf"]          # the browser app does the same after sign in / out
        return response

    def get(self, url): return self.call("get", url)
    def post(self, url, body=None): return self.call("post", url, body or {})
    def patch(self, url, body=None): return self.call("patch", url, body or {})
    def delete(self, url): return self.call("delete", url)

    def register(self, name="Ayesha Khan", email="ayesha@example.com", password="Planner2026"):
        response = self.post("/api/auth/register", {"name": name, "email": email, "password": password})
        if response.status_code == 201:
            self.csrf = response.get_json()["csrf"]
        return response


@pytest.fixture
def app(tmp_path):
    return create_app(instance_dir=tmp_path / "instance", testing=True)


@pytest.fixture
def client(app):
    c = Client(app)
    assert c.register().status_code == 201
    return c


# ------------------------------------------------------------------ accounts and sessions
def test_api_requires_login(app):
    anonymous = Client(app)
    assert anonymous.get("/api/trips").status_code == 401
    assert anonymous.get("/api/dashboard").status_code == 401


def test_register_logs_in_and_hides_the_password(client):
    session = client.get("/api/auth/session").get_json()
    assert session["user"]["email"] == "ayesha@example.com"
    assert "password" not in str(session).lower()


@pytest.mark.parametrize("password", ["short1", "onlyletters", "12345678"])
def test_weak_passwords_are_rejected(app, password):
    response = Client(app).register(password=password)
    assert response.status_code == 400 and "Password" in response.get_json()["error"]


def test_duplicate_email_is_rejected_case_insensitively(app, client):
    other = Client(app)
    assert other.register(email="AYESHA@example.com").status_code == 400


def test_passwords_are_stored_hashed(app, client):
    text = (app.extensions["store"].users_file).read_text(encoding="utf-8")
    assert "Planner2026" not in text and "password_hash" in text


def test_login_logout_and_wrong_password(app, client):
    client.post("/api/auth/logout")
    assert client.get("/api/trips").status_code == 401
    bad = client.post("/api/auth/login", {"email": "ayesha@example.com", "password": "wrong-pass1"})
    assert bad.status_code == 401
    ok = client.post("/api/auth/login", {"email": " Ayesha@Example.com ", "password": "Planner2026"})
    assert ok.status_code == 200
    client.csrf = ok.get_json()["csrf"]
    assert client.get("/api/trips").status_code == 200


def test_login_locks_after_repeated_failures(app, client):
    client.post("/api/auth/logout")
    for _ in range(5):
        client.post("/api/auth/login", {"email": "ayesha@example.com", "password": "nope-nope1"})
    locked = client.post("/api/auth/login", {"email": "ayesha@example.com", "password": "Planner2026"})
    assert locked.status_code == 429


def test_writes_without_csrf_token_are_blocked(client):
    response = client.http.post("/api/trips/plan", json=TRIP)           # no header
    assert response.status_code == 403


def test_change_password(client):
    assert client.post("/api/auth/password", {"current_password": "bad", "new_password": "Another2026"}).status_code == 400
    assert client.post("/api/auth/password", {"current_password": "Planner2026", "new_password": "Another2026"}).status_code == 200
    client.post("/api/auth/logout")
    assert client.post("/api/auth/login", {"email": "ayesha@example.com", "password": "Another2026"}).status_code == 200


# ------------------------------------------------------------------ trips
def test_meta_lists_destinations(client):
    meta = client.get("/api/meta").get_json()
    assert "Murree" in [d["name"] for d in meta["destinations"]]
    assert "Lahore" in meta["departure_cities"]


def test_plan_is_priced_by_the_existing_services(client):
    body = client.post("/api/trips/plan", TRIP).get_json()
    plan = body["plan"]
    assert body["mode"] == "plan" and plan["total"] == sum(line["amount"] for line in plan["lines"])
    assert plan["is_confirmed"] is False and plan["itinerary"]


def test_over_budget_plan_returns_alternatives(client):
    body = client.post("/api/trips/plan", {**TRIP, "budget": 20000}).get_json()
    assert body["plan"]["feasibility"]["over"] is True
    assert body["optimization"]["budget_increase"]["additional_needed"] == body["plan"]["feasibility"]["shortage"]


def test_recommendations_when_no_destination(client):
    body = client.post("/api/trips/plan", {**TRIP, "destination": ""}).get_json()
    assert body["mode"] in ("recommendations", "none_affordable")


def test_invalid_trip_input_gives_a_readable_error(client):
    response = client.post("/api/trips/plan", {**TRIP, "travellers": 0})
    assert response.status_code == 400 and response.get_json()["error"]
    assert client.post("/api/trips/plan", {**TRIP, "destination": "Atlantis"}).status_code == 400


def test_confirm_saves_once_and_pdf_can_be_downloaded(client):
    first = client.post("/api/trips/confirm", TRIP)
    assert first.status_code == 201
    plan_id = first.get_json()["plan"]["plan_id"]
    assert client.post("/api/trips/confirm", TRIP).get_json()["already_saved"] is True      # double click is safe
    assert len(client.get("/api/trips").get_json()["trips"]) == 1
    report = client.post(f"/api/trips/{plan_id}/pdf").get_json()["report"]
    download = client.get(f"/api/reports/{report['report_id']}/download")
    assert download.status_code == 200 and download.data.startswith(b"%PDF")
    assert [r["exists"] for r in client.get("/api/reports").get_json()["reports"]] == [True]


# ------------------------------------------------------------------ budgets
def make_budget(client, month="2026-12"):
    return client.post("/api/budgets", {"type": "home_kitchen", "month": month, "total_available": "100000"})


def test_budget_full_flow(client):
    assert make_budget(client).status_code == 201
    assert make_budget(client).status_code == 400                                   # duplicate month + type
    base = "/api/budgets/2026-12/home_kitchen"
    assert client.patch(f"{base}/categories?name=Grocery", {"planned": "30000"}).status_code == 200
    spent = client.post(f"{base}/expenses", {"category": "Grocery", "description": "Monthly ration",
                                              "amount": "12500.50", "date": "2026-12-03"})
    assert spent.status_code == 201
    budget = spent.get_json()["budget"]
    assert budget["total_actual"] == 12500.5 and budget["remaining"] == 87499.5
    expense_id = budget["expenses"][0]["id"]
    assert client.patch(f"{base}/expenses/{expense_id}", {"amount": "9000"}).get_json()["budget"]["total_actual"] == 9000
    assert client.post(f"{base}/expenses", {"category": "Grocery", "description": "x", "amount": "5",
                                             "date": "2026-11-30"}).status_code == 400   # wrong month
    confirmed = client.post(f"{base}/confirm").get_json()
    assert confirmed["budget"]["confirmed"] is True and confirmed["report"]["kind"] == "budget"
    client.delete(f"{base}/expenses/{expense_id}")
    assert client.get(base).get_json()["budget"]["confirmed"] is False                # editing cancels confirmation
    assert client.delete(base).status_code == 200
    assert client.get(base).status_code == 404


def test_planned_total_cannot_exceed_available(client):
    make_budget(client)
    response = client.patch("/api/budgets/2026-12/home_kitchen/categories?name=Rent", {"planned": "150000"})
    assert response.status_code == 400 and "more than" in response.get_json()["error"]


# ------------------------------------------------------------------ isolation
def test_users_cannot_see_each_others_data(app, client):
    client.post("/api/trips/confirm", TRIP)
    make_budget(client)
    plan_id = client.get("/api/trips").get_json()["trips"][0]["plan_id"]
    report = client.post(f"/api/trips/{plan_id}/pdf").get_json()["report"]

    other = Client(app)
    assert other.register(name="Bilal", email="bilal@example.com").status_code == 201
    assert other.get("/api/trips").get_json()["trips"] == []
    assert other.get("/api/budgets").get_json()["budgets"] == []
    assert other.get(f"/api/trips/{plan_id}").status_code == 404
    assert other.get(f"/api/reports/{report['report_id']}/download").status_code == 404


def test_dashboard_counts(client):
    client.post("/api/trips/confirm", TRIP)
    counts = client.get("/api/dashboard").get_json()["counts"]
    assert counts == {"trips": 1, "budgets": 0, "reports": 0}
