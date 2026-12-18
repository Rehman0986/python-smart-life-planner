# Smart Life Planner: Pakistan Trip Planner & Monthly Budget Manager

> A menu-driven Python application with two integrated modules. The **Pakistan Trip Planner** prices a trip, tells you whether it fits your budget, and calculates real alternatives when it does not. The **Monthly Budget Manager** tracks planned and actual spending, savings and overspending. Both modules save their data to JSON and create professional **PDF reports** (with the developer's details in every page footer) after you confirm.

![Python](https://img.shields.io/badge/python-3.10%2B-blue)
![Tests](https://img.shields.io/badge/pytest-559%20passed-success)
![PDF](https://img.shields.io/badge/reports-reportlab%20PDF-orange)

## Web App (Login, Register and Dashboard)

The same trip planner and budget manager now run in the browser, with accounts. Every user's trips, budgets and PDF reports are stored separately under `instance/users/<id>/`.

```powershell
pip install -r requirements.txt
python run_web.py            # then open http://127.0.0.1:5000
```

* **Backend:** Flask (`web/`). It reuses the existing models and services, so every calculation is identical to the console app.
* **Frontend:** plain JavaScript modules in `web/static/` (no build step). Pages: sign in, register, dashboard, trip planner with live recalculation, saved trips, budgets, reports, account.
* **Security:** hashed passwords, signed session cookie, CSRF token on every write, login lockout after 5 failed attempts, Content-Security-Policy, per-user data isolation. Set `SMART_PLANNER_SECRET` in production and `SMART_PLANNER_HTTPS=1` behind HTTPS.
* **Tests:** `python -m pytest` (the web layer is covered by `tests/test_web.py`).
* The console app (`python main.py`) still works unchanged.

---

## Table of Contents

1. [Overview and Problem Statement](#1-overview-and-problem-statement)
2. [Application Features](#2-application-features)
3. [Installation and Running](#3-installation-and-running)
4. [Developer Configuration](#4-developer-configuration)
5. [How the Trip Planner Works](#5-how-the-trip-planner-works)
6. [Intelligent Optimization and Recommendations](#6-intelligent-optimization-and-recommendations)
7. [Dynamic Trip Modification](#7-dynamic-trip-modification)
8. [How the Monthly Budget Manager Works](#8-how-the-monthly-budget-manager-works)
9. [Data Persistence](#9-data-persistence)
10. [PDF Reports](#10-pdf-reports)
11. [Folder Structure](#11-folder-structure)
11.1 [UML Class Diagram](#111-uml-class-diagram)
11.2 [ERD (Entity Relationship Diagram)](#112-erd-entity-relationship-diagram)
11.3 [Additional Flowcharts](#113-additional-flowcharts)
11.4 [Sequence Diagram: Trip Modification](#114-sequence-diagram-trip-modification)
12. [OOP Classes and Responsibilities](#12-oop-classes-and-responsibilities)
13. [Collections Used and Why](#13-collections-used-and-why)
14. [Python Concepts Used](#14-python-concepts-used)
15. [Edge Cases and How They Are Handled](#15-edge-cases-and-how-they-are-handled)
16. [Testing with Pytest](#16-testing-with-pytest)
16.3 [Detailed Test Case Scenarios](#163-detailed-test-case-scenarios)
16.4 [How the tests are written](#164-how-the-tests-are-written)
16.5 [Results](#165-results)
16.6 [Test Coverage Summary](#166-test-coverage-summary)
17. [Sample Terminal Output](#17-sample-terminal-output)
18. [Sample PDF Reports](#18-sample-pdf-reports)
19. [Design Decisions](#19-design-decisions)
20. [Limitations and Future Improvements](#20-limitations-and-future-improvements)

---

## 1. Overview and Problem Statement

Planning a trip in Pakistan usually means guessing: *"Can four of us go to Murree for four days with PKR 120,000?"* If the answer is no, people rarely know **by how much**, or what to change. Household budgeting has a similar problem: money is planned in one place and spent in another, and nobody sees the overspending until the month is over.

Smart Life Planner solves both problems:

- It **calculates** the complete cost of a trip (transport, rooms, food, activities, extras and an emergency allowance) from a destination database, and classifies the plan as *Within Budget*, *Exactly Within Budget* or *Over Budget*.
- When a trip is over budget it **explains the shortage and calculates alternatives**: more budget, fewer travellers, a shorter trip, a different destination or different preferences. Every alternative is fully recalculated and checked against the budget; nothing is hard-coded.
- It lets you **change a plan without restarting** and review, confirm or cancel each change, so an unconfirmed change never overwrites a confirmed plan.
- It manages a **monthly budget** (Home & Kitchen or Personal Finance, with custom categories): planned vs actual spending, remaining balance, savings, savings percentage and overspending.
- It **saves everything** to JSON and creates **PDF reports** only after you confirm.

> **Important:** all destination costs in `data/destinations.json` are **estimates for planning**. They are not guaranteed market prices and can change with season, demand and availability.

---

## 2. Application Features

### Main menu

```text
1. Pakistan Trip Planner
2. Monthly Budget Manager
3. View Previous Reports
4. Developer Information
5. Exit
```

The application keeps running until you choose **Exit**. Each module has its own submenu.

### Module 1: Pakistan Trip Planner (workflow)

1. **Plan a new trip**: enter budget (PKR), travellers, departure city, days and nights (separately), travel category (Budget / Standard / Premium), transport and accommodation preferences, destination type (Mountains, Historical Places, Lakes & Nature, Any) and a destination. Leave the destination empty to get **recommendations** of affordable destinations.
2. **View the plan**: full cost breakdown, total, cost per person, remaining budget or shortage and the feasibility status.
3. **Show alternatives**: for an over-budget plan, the calculated options and a ranked comparison.
4. **Modify the trip**: change budget, travellers, destination, days, nights, category, transport or accommodation (one or several at once), see **before / after**, then Confirm, Keep as draft or Cancel.
5. **Day-wise itinerary** that matches the real number of days and nights.
6. **Confirm and save** the plan to `data/trips.json`.
7. **Generate the PDF** (only for a confirmed plan).

### Module 2: Monthly Budget Manager (workflow)

1. **Create** a budget for a month (`YYYY-MM`), choose the type (Home & Kitchen or Personal Finance) and enter the total available amount. Default categories are added for the type.
2. **Manage categories**: add custom categories, rename, remove, set planned amounts.
3. **Record, update and delete actual expenses** (description, amount, date).
4. **View** all expenses, or expenses grouped by category.
5. **Summary**: total planned and actual, remaining balance, savings and savings percentage, category-wise and overall overspending, unallocated amount.
6. **Confirm** the budget and generate the PDF report.

---

## 3. Installation and Running

**Requirements:** Python 3.10 or newer (check with `python --version`).

```powershell
# 1. Open PowerShell in the project folder, then create and activate a virtual environment (recommended)
python -m venv .venv
.\.venv\Scripts\Activate.ps1

# 2. Install the dependencies
pip install -r requirements.txt

# 3. Start the application
python main.py
```

If PowerShell blocks the activation script, run `Set-ExecutionPolicy -Scope Process Bypass` first, or skip the virtual environment and run `pip install -r requirements.txt` directly.

To keep **your own records out of the project folder** (and out of Git), use a private data folder:

```powershell
python main.py --data-dir my_private_data
```

The folder needs a copy of `data/destinations.json` and `config/developer.json`; the app creates everything else.

### 3.1 Web App (Development)

```powershell
python run_web.py            # then open http://127.0.0.1:5000
python run_web.py --port 8080 --host 0.0.0.0
```

### 3.2 Production Deployment

**Quick start with Docker Compose:**

```bash
# 1. Generate a secret and create .env
cp .env.example .env
# Edit .env and set SMART_PLANNER_SECRET (64 hex chars: openssl rand -hex 32)

# 2. Generate SSL certificates for nginx
mkdir -p ssl
openssl req -x509 -nodes -days 365 -newkey rsa:2048 -keyout ssl/key.pem -out ssl/cert.pem

# 3. Start services
docker-compose up -d
# App available at https://localhost
```

**Manual production setup (Linux):**

```bash
# 1. Install system dependencies
sudo apt-get update && sudo apt-get install -y python3.12 python3.12-venv nginx

# 2. Create app user and directories
sudo useradd -r -s /bin/bash smartplanner
sudo mkdir -p /opt/smart-life-planner /var/lib/smart-life-planner/instance/users /var/log/smart-life-planner
sudo chown -R smartplanner:smartplanner /opt/smart-life-planner /var/lib/smart-life-planner /var/log/smart-life-planner

# 3. Deploy application
sudo cp -r . /opt/smart-life-planner/
cd /opt/smart-life-planner
sudo -u smartplanner python3.12 -m venv .venv
sudo -u smartplanner .venv/bin/pip install -r requirements.txt

# 4. Configure environment
sudo cp .env.example /opt/smart-life-planner/.env
# Edit /opt/smart-life-planner/.env with your values

# 5. Install systemd service
sudo cp smart-life-planner.service /etc/systemd/system/
sudo systemctl daemon-reload
sudo systemctl enable --now smart-life-planner

# 6. Configure nginx (copy nginx.conf to /etc/nginx/sites-available/, enable site)
sudo nginx -t && sudo systemctl reload nginx
```

**Manual production setup (Windows):**

```powershell
# 1. Install Python 3.12+ and create virtual environment
python -m venv .venv
.\.venv\Scripts\Activate.ps1
pip install -r requirements.txt

# 2. Configure environment
copy .env.example .env
# Edit .env with your values (SMART_PLANNER_SECRET, SMART_PLANNER_HTTPS=1, SMART_PLANNER_INSTANCE)

# 3. Run with waitress (Windows-compatible WSGI server)
python -m waitress --port=8080 --threads=4 "web.app:create_app()"

# Or use the provided batch script:
.\start_production.bat
```

**Required environment variables:**

| Variable | Required | Description |
|---|---|---|
| `SMART_PLANNER_SECRET` | Yes | 64-char hex secret for session signing (`openssl rand -hex 32`) |
| `SMART_PLANNER_HTTPS` | Yes | Set to `1` when behind TLS-terminating proxy |
| `SMART_PLANNER_INSTANCE` | Yes | Persistent directory for user data (`/var/lib/smart-life-planner/instance` on Linux, `C:\smart-life-planner\instance` on Windows) |

**Security checklist for production:**
- [ ] `SMART_PLANNER_SECRET` set to strong random value (not the default)
- [ ] `SMART_PLANNER_HTTPS=1` behind TLS-terminating reverse proxy
- [ ] `SMART_PLANNER_INSTANCE` on persistent volume with 700 permissions
- [ ] Reverse proxy (nginx) with valid TLS certificates
- [ ] Rate limiting and WAF rules on reverse proxy
- [ ] Regular backups of `SMART_PLANNER_INSTANCE` directory
- [ ] Monitor logs at `/var/log/smart-life-planner/` (Linux) or application output (Windows)

---

## 4. Developer Configuration

Every PDF page shows the developer's name, GitHub username and e-mail in its footer. These details come from **`config/developer.json`**:

```json
{
  "developer_name": "Your Name",
  "github_username": "your-github-username",
  "email": "your-email@example.com"
}
```

**Each student must replace all three values** with their own name, their real GitHub username and an e-mail address they are comfortable publishing. Never put passwords, API keys or other private details in this file.

How the application treats this file:

| Situation | What happens |
|---|---|
| File missing, empty or not valid JSON | PDF creation is refused with a clear message; the rest of the app still works |
| Name, GitHub username or e-mail missing or invalid (for example `not-an-email`, or a username with spaces) | PDF creation is refused and the problem is named |
| Values are still the template values (`Your Name`, `your-github-username`, `your-email@example.com`) | The PDF is created, and the app warns you to replace them |

> The repository ships with the developer name and GitHub username filled in and the **e-mail still set to the template value**. Replace it with your own e-mail before you submit.

---

## 5. How the Trip Planner Works

### 5.1 Calculations (all amounts are whole PKR)

| Cost line | Formula |
|---|---|
| Transport price per person | destination round-trip price for the transport mode × departure-city percentage ÷ 100 (rounded half up) |
| **Transportation** | transport price per person × travellers |
| **Required rooms** | ceiling(travellers ÷ room capacity) |
| **Accommodation** | room cost per night × rooms × **nights** |
| **Food** | food cost per person per day (× category %) × travellers × **days** |
| **Activities** | activities cost per person per day (× category %) × travellers × days |
| **Miscellaneous** | miscellaneous cost per person per day (× category %) × travellers × days |
| Subtotal | sum of the five lines above |
| **Emergency allowance** | ceiling(subtotal × 10 ÷ 100) |
| **Total estimated cost** | subtotal + emergency allowance |
| **Cost per person** | ceiling(total ÷ travellers) |
| **Remaining budget / shortage** | budget − total (remaining if positive, shortage if negative) |

**Days and nights are separate.** Food, activities and miscellaneous costs use *days*; accommodation uses *nights*. A **zero-night trip has zero accommodation cost** (the rooms are still calculated, but cost nothing). Nights can never be negative or greater than days.

**Worked example** (taken from the screenshot in section 17): 4 travellers from Lahore to Murree, Standard category, 4 days, 3 nights, budget PKR 120,000.

| Line | Calculation | Amount |
|---|---|---:|
| Transportation | Private Car PKR 2,500 × 115% (Lahore) = PKR 2,875 × 4 | PKR 11,500 |
| Accommodation | Standard Hotel PKR 9,000 × ceiling(4 ÷ 3) = 2 rooms × 3 nights | PKR 54,000 |
| Food | PKR 2,500 × 4 travellers × 4 days | PKR 40,000 |
| Activities | PKR 800 × 4 × 4 | PKR 12,800 |
| Miscellaneous | PKR 400 × 4 × 4 | PKR 6,400 |
| Subtotal | | PKR 124,700 |
| Emergency allowance | 10% of 124,700 | PKR 12,470 |
| **Total** | | **PKR 137,170** |
| Cost per person | ceiling(137,170 ÷ 4) | PKR 34,293 |
| Shortage | 137,170 − 120,000 | PKR 17,170 |

### 5.2 Assumptions

These are stored in the `assumptions` section of `data/destinations.json`, so they can be changed without touching the code.

| Assumption | Value |
|---|---|
| Emergency allowance | 10% of the subtotal, rounded up |
| Reference city for transport prices | Islamabad / Rawalpindi (100%) |
| Departure-city percentages | Peshawar 90%, Islamabad 100%, Rawalpindi 100%, Lahore 115%, Sialkot 120%, Faisalabad 125%, Multan 145%, Quetta 185%, Karachi 190% |
| A trip that starts in the destination city | 20% of the transport price (local travel) |
| Travel category: Budget | food 80%, activities 70%, miscellaneous 80%; defaults to **Bus + Guest House** |
| Travel category: Standard | 100% of every daily cost; defaults to **Private Car + Standard Hotel** |
| Travel category: Premium | food 160%, activities 150%, miscellaneous 150%; defaults to **Flight + Luxury Hotel** (falls back to the best available option) |
| Transport prices | round trip, per person |
| Maximum supported | 50 travellers, 30 days, budget up to PKR 10,000,000,000 |

An explicit preference (for example *Flight*) overrides the category default. If a destination does not offer it (Murree has no airport), the app says so instead of guessing.

### 5.3 Destination database (`data/destinations.json`)

Ten destinations are included (the nine required ones plus Taxila). Every destination has a name, region, category, transport prices per person, accommodation prices per room per night, food, activities and miscellaneous costs per person per day, room capacity and the travel categories it offers. Prices in PKR (estimates):

| Destination | Region | Category | Bus | Private Car | Flight | Guest House | Standard Hotel | Luxury Hotel | Room capacity | Food / person / day |
|---|---|---|---:|---:|---:|---:|---:|---:|---:|---:|
| Murree | Punjab | Mountains | 1,200 | 2,500 | n/a | 5,000 | 9,000 | 22,000 | 3 | 2,500 |
| Nathiagali | Khyber Pakhtunkhwa | Mountains | 1,500 | 3,000 | n/a | 4,500 | 8,500 | 20,000 | 3 | 2,400 |
| Swat | Khyber Pakhtunkhwa | Mountains | 3,500 | 6,500 | n/a | 4,500 | 9,000 | 25,000 | 3 | 2,500 |
| Kalam | Khyber Pakhtunkhwa | Mountains | 5,000 | 9,000 | n/a | 4,000 | 8,000 | n/a | 3 | 2,300 |
| Hunza | Gilgit-Baltistan | Mountains | 9,000 | 18,000 | 28,000 | 5,000 | 10,000 | 30,000 | 2 | 2,800 |
| Skardu | Gilgit-Baltistan | Mountains | 10,000 | 20,000 | 30,000 | 5,000 | 11,000 | 32,000 | 2 | 3,000 |
| Naran | Khyber Pakhtunkhwa | Lakes & Nature | 3,000 | 6,000 | n/a | 4,500 | 9,500 | 24,000 | 3 | 2,500 |
| Lahore | Punjab | Historical Places | 2,500 | 5,000 | 18,000 | 3,500 | 9,000 | 28,000 | 3 | 2,200 |
| Islamabad | Islamabad Capital Territory | Lakes & Nature | 1,000 | 2,000 | 15,000 | 4,000 | 9,500 | 26,000 | 3 | 2,300 |
| Taxila | Punjab | Historical Places | 1,000 | 2,000 | n/a | 3,500 | 8,000 | 20,000 | 3 | 2,100 |

Missing or invalid cost information is detected when the file is loaded: that destination is skipped with a warning and the others still load.

### 5.4 Feasibility classification

| Status | Rule |
|---|---|
| **Within Budget** | estimated cost **below** the available budget |
| **Exactly Within Budget** | estimated cost **equal** to the available budget |
| **Over Budget** | estimated cost **above** the available budget |

The comparison uses whole rupees, so PKR 1 below or above the cost is always classified correctly. The result also records whether **only the emergency allowance** pushes an otherwise affordable trip over budget, and says so.

### 5.5 Day-wise itinerary

The itinerary has exactly one entry per day. Day 1 covers the departure and travel, middle days cover sightseeing and an activity, and the last day covers the return journey. A night is added for every night of the stay; a trip with zero nights states that no accommodation is booked; a one-day trip departs, sightsees and returns the same day. Spots and activities come from the destination data.

---

## 6. Intelligent Optimization and Recommendations

When a plan is **Over Budget**, `TripOptimizer` explains the shortage and calculates these options. For each one it **rebuilds the complete plan** (all cost lines, rooms, allowance) from the destination data and keeps it **only if the full recalculated cost fits the budget**.

| # | Option | How it is calculated |
|---|---|---|
| 1 | **Increase budget** | minimum budget = the plan's total cost; additional budget = shortage |
| 2 | **Reduce travellers** | tries `n = travellers − 1, ..., 1` and returns the largest `n` whose full recalculated cost fits (rooms change in steps, so this is not a simple division) |
| 3 | **Reduce duration** | tries every (days, nights) with `days ≤ current`, `nights ≤ current`, `nights ≤ days`; returns all that fit, longest first |
| 4 | **Change destination** | prices the same travellers, days, nights, category and preferences at every other destination; keeps the affordable ones (destinations that do not offer the category or preference are skipped) |
| 5 | **Adjust preferences** | recalculates every available transport × accommodation combination at the same destination |
| 6 | **Compare and rank** | scores every affordable alternative (below) |

### Ranking score (0 to 100)

| Factor | Weight | How it is measured |
|---|---:|---|
| Travellers accommodated | 30 | alternative travellers ÷ requested travellers |
| Days preserved | 25 | 70% days ratio + 30% nights ratio |
| Destination preference | 20 | same destination 1.0; wanted destination type 0.7; same category as the original 0.5; otherwise 0.2 |
| Preferences kept | 10 | 0.5 for the same transport + 0.5 for the same accommodation |
| Affordability | 15 | remaining budget ÷ budget |

Ties are broken by the lower total cost. If nothing fits, the app says exactly what failed: *"not enough for even one traveller"*, *"even 1 day with 0 nights is not affordable"*, *"no other destination fits the budget"*. These results change when the budget changes (tests prove it).

### Recommending destinations

If you leave the destination empty, `TripPlanner.recommend_destinations()` prices every destination of the wanted type and lists those whose **complete** cost fits the budget, cheapest first. When none fits, the app shows the cheapest options and how much more money each would need.

---

## 7. Dynamic Trip Modification

The planner keeps two things: the **latest confirmed plan** and an optional **draft**.

```mermaid
stateDiagram-v2
    [*] --> Draft: Plan a new trip
    Draft --> Confirmed: Confirm (saved to data/trips.json)
    Confirmed --> Draft: Modify (new calculation)
    Draft --> Draft: Modify again
    Draft --> Confirmed: Confirm (new plan ID, saved)
    Draft --> Confirmed: Cancel (the previous confirmed plan is kept)
    Draft --> [*]: Leave the menu and discard
```

- Any of budget, travellers, destination, days, nights, category, transport and accommodation can be changed, **alone or together**. Everything affected is recalculated (costs, rooms, total, per-person cost, feasibility, itinerary).
- The app shows **before and after** and asks you to **Confirm**, **Keep as draft** or **Cancel**.
- A **cancelled or unconfirmed change never overwrites the confirmed plan**. Leaving the menu with an unconfirmed draft asks whether to discard it.
- A change that is invalid (unknown destination, nights greater than days, unsupported preference) is rejected and the draft is left exactly as it was.
- Confirming saves the plan first; if saving fails the plan is **not** marked as confirmed.

---

## 8. How the Monthly Budget Manager Works

**Budget types.** `HomeKitchenBudget`: Grocery, Electricity, Gas, Water, Internet, Rent, Kitchen supplies, Medical expenses, Transportation, Emergency savings, Other expenses. `PersonalFinanceBudget`: Cosmetics and personal care, Fitness and gym, Health and medical, Shopping, Clothing, Food and restaurants, Transportation, Education, Entertainment, Investments and savings, Other expenses. Custom categories can be added to both.

**Definitions used by every calculation** (amounts are exact `Decimal` values with two decimals):

| Figure | Definition |
|---|---|
| Total planned | sum of the planned amounts of all categories |
| Total actual | sum of all recorded expenses |
| Difference of a category | planned − actual (negative means overspent) |
| Remaining balance | total available − total actual (negative when overspent overall) |
| Savings | remaining balance if it is positive, otherwise 0 |
| Savings percentage | savings ÷ total available × 100 (two decimals) |
| Unallocated amount | total available − total planned |
| Category overspent | actual **greater than** planned (spending in a category planned at 0 counts) |
| Overall overspent | total actual **greater than** total available (equal is not overspent) |

Money recorded in savings categories (*Emergency savings*, *Investments and savings*) is shown separately as "Recorded in savings categories" in the report.

**Rules that keep the data consistent**

- Planned amounts can never be negative, and the **total planned cannot exceed the available amount** (the change is rejected and nothing is modified).
- Category names are unique (ignoring capitals). A category that still has expenses cannot be removed.
- Expense IDs (`E001`, `E002`, ...) are unique within a budget. Updating or deleting an unknown ID is a clear error.
- An expense date must be a real date inside the budget month.
- **Confirmation:** a budget can be confirmed for the PDF report. **Any later change cancels the confirmation**, so a PDF always matches the data it was made from.

---

## 9. Data Persistence

All storage code is in `utils/data_manager.py`, separate from the application logic.

| File | Content |
|---|---|
| `data/destinations.json` | destination database and cost assumptions (read-only for the app) |
| `data/trips.json` | every confirmed trip plan |
| `data/budgets.json` | monthly budgets, planned amounts and expense records |
| `data/reports.json` | references to generated reports (shown by *View Previous Reports*) |
| `config/developer.json` | developer details for the PDF footer |

Data is loaded when the application starts. Loading rules:

| Situation | Behaviour |
|---|---|
| File missing | empty records (normal on the first run) |
| File empty | empty records and a warning |
| Corrupted or wrongly structured JSON | the file is renamed to `*.json.corrupt` (nothing is lost) and the app starts empty with a warning |
| One damaged record (for example a trip whose numbers no longer add up, or a budget with a duplicate expense ID) | that record is skipped with a warning; the others load |

Saved trips are **verified when loaded**: every cost line is recalculated from its unit prices, and the feasibility status is recalculated, never trusted from the file. Files are written safely (temporary file, then replace), so a crash cannot leave a half-written file.

---

## 10. PDF Reports

Generate a report like this:

1. **Trip:** *Pakistan Trip Planner* → plan a trip → **6** (confirm and save) → **7** (generate PDF).
2. **Budget:** *Monthly Budget Manager* → open a budget → **8** (confirm and create PDF).
3. The PDF is saved in `reports/` and listed under **View Previous Reports**.

Rules: a **PDF is never created before confirmation**; the file name contains a unique report ID and existing files are **never overwritten** (`_2`, `_3` are added if needed); the `reports/` folder is created if it is missing; a drawing failure raises a clear error and leaves no partial file.

| Trip PDF contains | Monthly budget PDF contains |
|---|---|
| *Smart Life Planner* heading and *Pakistan Trip Plan* title | *Smart Life Planner* heading and *Monthly Financial Report* title |
| Generation date and unique report ID | Report date, budget month and unique report ID |
| Destination, departure city, travellers, days, nights | Budget type and total available amount |
| Transport and accommodation preferences | Category-wise planned, actual and difference amounts |
| Transportation, accommodation, food, activities, miscellaneous, emergency allowance | Total planned and total actual expenses |
| Total estimated cost, cost per person | Remaining balance, savings and savings percentage |
| Available budget and remaining balance or shortage | Overspending categories and unallocated amount |
| Final feasibility status | List of recorded expenses (the report continues on extra pages when needed) |
| Day-wise itinerary and a note that costs are estimates | |

**Every page** has the developer footer (name, GitHub username, e-mail), the report ID and "Page X of Y". Amounts are formatted as PKR with thousands separators. See section 18 for pictures.

---

## 11. Folder Structure

```text
python-smart-life-planner/
├── main.py                      # entry point (python main.py)
├── config/
│   └── developer.json           # developer name, GitHub username, e-mail (edit this!)
├── models/                      # data classes
│   ├── destination.py           # Destination, CostAssumptions
│   ├── trip.py                  # TripRequest, TripCostBreakdown, FeasibilityResult, TripPlan
│   ├── expense.py               # Expense
│   └── budget.py                # Budget, HomeKitchenBudget, PersonalFinanceBudget
├── services/                    # business logic
│   ├── trip_calculator.py       # TripCostCalculator
│   ├── feasibility_checker.py   # TripFeasibilityChecker
│   ├── plan_factory.py          # TripPlanFactory, ItineraryBuilder
│   ├── trip_optimizer.py        # TripOptimizer (alternatives and ranking)
│   ├── trip_planner.py          # TripPlanner (draft / confirm / cancel)
│   ├── budget_manager.py        # MonthlyBudgetManager
│   └── report_generator.py      # ReportGenerator (report summaries and IDs)
├── utils/
│   ├── validators.py            # all input validation
│   ├── calculations.py          # money and percentage helpers
│   └── data_manager.py          # JSON loading and saving
├── pdf/
│   └── pdf_generator.py         # PDFReportGenerator (reportlab)
├── cli/                         # console menus (kept apart from the logic)
│   ├── app.py                   # SmartLifePlanner (main menu)
│   ├── trip_menu.py, budget_menu.py, prompts.py
├── data/
│   ├── destinations.json        # destination database and assumptions
│   ├── trips.json, budgets.json, reports.json   # empty placeholders
├── reports/
│   └── .gitkeep                 # generated PDFs go here (ignored by Git)
├── tests/                       # pytest suite (see section 16)
├── docs/
│   ├── sample_reports/          # sample PDFs used in this README
│   └── GIT_COMMIT_GUIDE.md      # commit commands
├── images/                      # screenshots used in this README
├── requirements.txt, pytest.ini, .gitignore, README.md
```

The structure follows the assignment, with a few additions (`cli/`, `services/plan_factory.py`, `data/reports.json`, `docs/`, `images/`, `pytest.ini`) to keep responsibilities separate.

---

## 11.1 UML Class Diagram

```mermaid
classDiagram
    %% Models
    class Destination {
        +name: str
        +region: str
        +category: str
        +transport_prices: Dict[str, int]
        +accommodation_prices: Dict[str, int]
        +food_per_person_per_day: int
        +activities_per_person_per_day: int
        +misc_per_person_per_day: int
        +room_capacity: int
        +available_categories: List[str]
        -_transport: Dict
        -_accommodation: Dict
        +get_transport_price(mode: str) int
        +get_accommodation_price(type: str) int
        +offers_category(cat: str) bool
    }

    class CostAssumptions {
        +emergency_pct: int
        +departure_pct: Dict[str, int]
        +category_pct: Dict[str, Dict[str, int]]
        +preference_order: List[str]
    }

    class TripRequest {
        +budget: int
        +travellers: int
        +departure_city: str
        +days: int
        +nights: int
        +category: str
        +transport: str
        +accommodation: str
        +destination_type: str
        +destination: str
        +validate()
        +with_changes(**kwargs) TripRequest
    }

    class TripCostBreakdown {
        +transport: int
        +accommodation: int
        +food: int
        +activities: int
        +miscellaneous: int
        +subtotal: int
        +emergency_allowance: int
        +total: int
        +cost_per_person: int
        +remaining_or_shortage: int
    }

    class FeasibilityResult {
        +status: FeasibilityStatus
        +shortage: int
        +remaining: int
        +emergency_caused_overrun: bool
        +explanation: str
    }

    enum FeasibilityStatus {
        WITHIN_BUDGET
        EXACTLY_WITHIN_BUDGET
        OVER_BUDGET
    }

    class TripPlan {
        +request: TripRequest
        +cost_breakdown: TripCostBreakdown
        +feasibility: FeasibilityResult
        +itinerary: List[str]
        +plan_id: str
        +confirmed: bool
        +confirmed_at: datetime
        +to_dict() dict
        +classmethod from_dict(dict) TripPlan
    }

    class Expense {
        +expense_id: str
        +category: str
        +description: str
        +amount: Decimal
        +date: date
        +update(amount: Decimal, description: str, date: date)
    }

    class Budget {
        +budget_id: str
        +month: str
        +budget_type: str
        +available: Decimal
        +categories: Dict[str, Decimal]
        +expenses: List[Expense]
        +confirmed: bool
        +confirmed_at: datetime
        +add_category(name: str, planned: Decimal)
        +remove_category(name: str)
        +set_planned(name: str, amount: Decimal)
        +add_expense(category: str, desc: str, amount: Decimal, date: date) Expense
        +update_expense(expense_id: str, amount: Decimal, desc: str, date: date)
        +delete_expense(expense_id: str)
        +total_planned() Decimal
        +total_actual() Decimal
        +remaining_balance() Decimal
        +savings() Decimal
        +savings_pct() Decimal
        +unallocated() Decimal
        +category_overspent() List[str]
        +overall_overspent() bool
        +actual_by_category() Counter
        +group_expenses_by_category() defaultdict(list)
    }

    class HomeKitchenBudget {
        +default_categories(): Dict[str, Decimal]
    }

    class PersonalFinanceBudget {
        +default_categories(): Dict[str, Decimal]
    }

    %% Services
    class TripCostCalculator {
        +destination: Destination
        +assumptions: CostAssumptions
        +calculate(request: TripRequest) TripCostBreakdown
    }

    class TripFeasibilityChecker {
        +check(breakdown: TripCostBreakdown, budget: int) FeasibilityResult
    }

    class ItineraryBuilder {
        +destination: Destination
        +build(request: TripRequest, breakdown: TripCostBreakdown) List[str]
    }

    class TripPlanFactory {
        +calculator: TripCostCalculator
        +checker: TripFeasibilityChecker
        +itinerary: ItineraryBuilder
        +create_plan(request: TripRequest) TripPlan
    }

    class TripOptimizer {
        +factory: TripPlanFactory
        +destinations: Dict[str, Destination]
        +find_alternatives(plan: TripPlan) List[Alternative]
        +rank(alternatives: List[Alternative]) List[Alternative]
    }

    class TripPlanner {
        +factory: TripPlanFactory
        +optimizer: TripOptimizer
        +data_manager: DataManager
        +confirmed_plan: TripPlan
        +draft_plan: TripPlan
        +plan_trip(request: TripRequest) TripPlan
        +modify(**kwargs) TripPlan
        +confirm() TripPlan
        +cancel()
        +recommend_destinations(request: TripRequest) List[Destination]
    }

    class MonthlyBudgetManager {
        +data_manager: DataManager
        +budgets: Dict[str, Budget]
        +history: deque
        +create_budget(month: str, type: str, available: Decimal) Budget
        +get_budget(month: str) Budget
        +confirm_budget(month: str) Budget
        +activity_history() List[str]
    }

    class ReportGenerator {
        +data_manager: DataManager
        +generate_report_id() str
        +trip_report_summary(plan: TripPlan) dict
        +budget_report_summary(budget: Budget) dict
    }

    class PDFReportGenerator {
        +generate_trip_pdf(plan: TripPlan, dev: DeveloperInfo) str
        +generate_budget_pdf(budget: Budget, dev: DeveloperInfo) str
    }

    class DataManager {
        +data_dir: Path
        +load_destinations() List[Destination]
        +load_trips() List[TripPlan]
        +save_trips(trips: List[TripPlan])
        +load_budgets() List[Budget]
        +save_budgets(budgets: List[Budget])
        +load_reports() List[ReportRecord]
        +save_reports(reports: List[ReportRecord])
        +load_developer() DeveloperInfo
    }

    class DeveloperInfo {
        +name: str
        +github: str
        +email: str
    }

    %% Relationships
    Destination "1" --> "1" CostAssumptions : uses
    TripRequest "1" --> "1" TripCostBreakdown : calculated by
    TripCostBreakdown "1" --> "1" FeasibilityResult : checked by
    TripRequest "1" --> "1" TripPlan : creates
    TripPlan "1" --> "1" TripCostBreakdown : contains
    TripPlan "1" --> "1" FeasibilityResult : contains
    TripPlan "1" --> "*" str : itinerary

    Budget "1" --> "*" Expense : contains
    HomeKitchenBudget --|> Budget : inherits
    PersonalFinanceBudget --|> Budget : inherits

    TripPlanFactory --> TripCostCalculator : uses
    TripPlanFactory --> TripFeasibilityChecker : uses
    TripPlanFactory --> ItineraryBuilder : uses
    TripOptimizer --> TripPlanFactory : uses
    TripPlanner --> TripPlanFactory : uses
    TripPlanner --> TripOptimizer : uses
    TripPlanner --> DataManager : uses
    MonthlyBudgetManager --> DataManager : uses
    MonthlyBudgetManager --> Budget : manages
    PDFReportGenerator --|> ReportGenerator : inherits
    DataManager --> Destination : loads
    DataManager --> TripPlan : loads/saves
    DataManager --> Budget : loads/saves
    DataManager --> DeveloperInfo : loads
```

---

## 11.2 ERD (Entity Relationship Diagram)

```mermaid
erDiagram
    DEVELOPER ||--o{ TRIP_PLAN : "creates footer for"
    DEVELOPER ||--o{ BUDGET_REPORT : "creates footer for"

    TRIP_REQUEST ||--|| TRIP_PLAN : "generates"
    TRIP_PLAN {
        string plan_id PK
        string request_json
        string cost_breakdown_json
        string feasibility_json
        string itinerary_json
        boolean confirmed
        datetime confirmed_at
    }

    TRIP_COST_BREAKDOWN {
        int transport
        int accommodation
        int food
        int activities
        int miscellaneous
        int subtotal
        int emergency_allowance
        int total
        int cost_per_person
        int remaining_or_shortage
    }

    FEASIBILITY_RESULT {
        string status
        int shortage
        int remaining
        boolean emergency_caused_overrun
        string explanation
    }

    DESTINATION {
        string name PK
        string region
        string category
        json transport_prices
        json accommodation_prices
        int food_per_person_per_day
        int activities_per_person_per_day
        int misc_per_person_per_day
        int room_capacity
        json available_categories
    }

    COST_ASSUMPTIONS {
        int emergency_pct
        json departure_pct
        json category_pct
        json preference_order
    }

    BUDGET ||--o{ EXPENSE : "contains"
    BUDGET {
        string budget_id PK
        string month
        string budget_type
        decimal available
        json categories
        boolean confirmed
        datetime confirmed_at
    }

    EXPENSE {
        string expense_id PK
        string category
        string description
        decimal amount
        date date
    }

    CATEGORY ||--o{ PLANNED_AMOUNT : "has"
    CATEGORY {
        string name PK
        string budget_type
    }

    PLANNED_AMOUNT {
        string budget_id FK
        string category_name FK
        decimal amount
    }

    REPORT_RECORD {
        string report_id PK
        string type
        string month_or_destination
        string file_path
        datetime generated_at
    }

    DEVELOPER {
        string name
        string github
        string email
    }

    DESTINATION ||--|| COST_ASSUMPTIONS : "uses"
```

---

## 11.3 Additional Flowcharts

### 11.3.1 Trip Planning Flowchart

```mermaid
flowchart TD
    A[Start: Plan New Trip] --> B[Enter Budget, Travellers, Departure City]
    B --> C[Enter Days, Nights]
    C --> D[Select Travel Category]
    D --> E[Select Transport Preference]
    E --> F[Select Accommodation Preference]
    F --> G[Select Destination Type]
    G --> H{Enter Destination?}
    H -->|Yes| I[Validate Destination]
    H -->|No| J[Recommend Affordable Destinations]
    I --> K{Destination Valid?}
    K -->|No| L[Error: Unknown Destination]
    K -->|Yes| M[Calculate Trip Cost]
    J --> M
    M --> N[Check Feasibility]
    N --> O{Status?}
    O -->|Within/Exact Budget| P[Show Plan & Itinerary]
    O -->|Over Budget| Q[Find & Rank Alternatives]
    Q --> R[Show Alternatives]
    R --> P
    P --> S{Confirm?}
    S -->|Yes| T[Save to trips.json]
    S -->|Keep Draft| U[Return to Menu]
    S -->|Cancel| U
    T --> V{Generate PDF?}
    V -->|Yes| W[Generate PDF Report]
    V -->|No| X[End]
    W --> X
    U --> X
    L --> F
```

### 11.3.2 Budget Manager Flowchart

```mermaid
flowchart TD
    A[Start: Monthly Budget Manager] --> B{Create or Open Budget?}
    B -->|Create| C[Enter Month, Type, Available Amount]
    B -->|Open| D[Select Existing Budget]
    C --> E[Add Default Categories]
    D --> F[Manage Categories]
    E --> F
    F --> G{Action?}
    G -->|Add Category| H[Enter Name & Planned Amount]
    G -->|Rename Category| I[Enter New Name]
    G -->|Remove Category| J[Select Category]
    G -->|Set Planned Amount| K[Enter New Amount]
    G -->|Record Expense| L[Enter Category, Desc, Amount, Date]
    G -->|Update Expense| M[Select Expense, Enter Changes]
    G -->|Delete Expense| N[Select Expense]
    G -->|View Expenses| O[Show All or By Category]
    G -->|View Summary| P[Show Totals, Savings, Overspending]
    G -->|Confirm Budget| Q[Mark Confirmed]
    G -->|Generate PDF| R[Generate Budget Report]
    G -->|Back| S[Return to Main Menu]
    H --> T{Valid?}
    T -->|Yes| U[Add Category]
    T -->|No| V[Show Error]
    U --> F
    V --> F
    I --> F
    J --> F
    K --> F
    L --> W{Valid?}
    W -->|Yes| X[Add Expense]
    W -->|No| Y[Show Error]
    X --> F
    Y --> F
    M --> F
    N --> F
    O --> F
    P --> F
    Q --> Z{Already Confirmed?}
    Z -->|No| AA[Confirm & Save]
    Z -->|Yes| AB[Already Confirmed]
    AA --> F
    AB --> F
    R --> AC[Create PDF]
    AC --> F
    S --> AD[End]
```

### 11.3.3 Data Persistence Flowchart

```mermaid
flowchart TD
    A[Application Start] --> B[Load Destinations]
    B --> C{File Exists?}
    C -->|No| D[Create Empty]
    C -->|Yes| E[Parse JSON]
    E --> F{Valid JSON?}
    F -->|No| G[Rename to .corrupt]
    G --> D
    F -->|Yes| H[Validate Each Destination]
    H --> I{Valid Costs?}
    I -->|No| J[Skip with Warning]
    I -->|Yes| K[Add to Collection]
    J --> L[More Destinations?]
    K --> L
    L -->|Yes| H
    L -->|No| M[Load Trips]
    D --> M
    M --> N[Load Budgets]
    N --> O[Load Reports]
    O --> P[Load Developer Config]
    P --> Q{Valid Developer Info?}
    Q -->|No| R[Warn: PDF Will Fail]
    Q -->|Yes| S[Ready]
    R --> S
    S --> T[Main Menu]

    T --> U[User Actions]
    U --> V{Save Trip?}
    V -->|Yes| W[Write to Temp File]
    W --> X[Replace trips.json]
    X --> T
    V -->|No| Y{Save Budget?}
    Y -->|Yes| Z[Write to Temp File]
    Z --> AA[Replace budgets.json]
    AA --> T
    Y -->|No| AB{Generate PDF?}
    AB -->|Yes| AC[Create Report Record]
    AC --> AD[Write to Temp File]
    AD --> AE[Replace reports.json]
    AE --> T
    AB -->|No| T
```

---

## 11.4 Sequence Diagram: Trip Modification

```mermaid
sequenceDiagram
    participant User
    participant CLI as TripMenu
    participant Planner as TripPlanner
    participant Factory as TripPlanFactory
    participant Calc as TripCostCalculator
    participant Checker as TripFeasibilityChecker
    participant DataMgr as DataManager

    User->>CLI: Select "Modify Trip"
    CLI->>Planner: modify(budget=150000, travellers=3)
    Planner->>Factory: create_plan(modified_request)
    Factory->>Calc: calculate(request)
    Calc-->>Factory: TripCostBreakdown
    Factory->>Checker: check(breakdown, budget)
    Checker-->>Factory: FeasibilityResult
    Factory->>Factory: build itinerary
    Factory-->>Planner: new TripPlan (draft)
    Planner-->>CLI: draft plan (before/after comparison)
    CLI-->>User: Show before/after + options
    User->>CLI: Confirm
    CLI->>Planner: confirm()
    Planner->>DataMgr: save_trips([confirmed_plan])
    DataMgr-->>Planner: success
    Planner-->>CLI: confirmed
    CLI-->>User: Plan confirmed & saved
    User->>CLI: Generate PDF
    CLI->>Planner: generate_pdf()
    Planner->>DataMgr: save_report(record)
    DataMgr-->>Planner: success
    Planner-->>CLI: PDF path
    CLI-->>User: PDF generated at reports/
```

---

## 12. OOP Classes and Responsibilities

```mermaid
flowchart LR
    CLI[cli: SmartLifePlanner, TripMenu, BudgetMenu] --> TP[TripPlanner]
    CLI --> MBM[MonthlyBudgetManager]
    CLI --> PDF[PDFReportGenerator]
    TP --> OPT[TripOptimizer]
    TP --> FAC[TripPlanFactory]
    OPT --> FAC
    FAC --> CALC[TripCostCalculator]
    FAC --> CHK[TripFeasibilityChecker]
    FAC --> ITI[ItineraryBuilder]
    CALC --> DEST[Destination]
    MBM --> BUD[Budget]
    PDF --> REP[ReportGenerator]
    CLI --> DM[DataManager]
```

| Class | File | Responsibility |
|---|---|---|
| `Destination` | models/destination.py | One destination and its validated costs (private attributes, read-only properties) |
| `CostAssumptions` | models/destination.py | Emergency percentage, departure-city and category percentages, preference order |
| `TripRequest` | models/trip.py | What the traveller asked for; validates itself; `with_changes()` makes a new request |
| `TripCostBreakdown` | models/trip.py | Every cost line, plus subtotal, total and cost per person |
| `FeasibilityResult`, `FeasibilityStatus` | models/trip.py | Outcome of comparing cost and budget |
| `TripPlan` | models/trip.py | A priced trip with itinerary; confirmation data; saving and checked loading |
| `TripCostCalculator` | services/trip_calculator.py | Calculates the cost lines |
| `TripFeasibilityChecker` | services/feasibility_checker.py | Classifies the plan and explains it |
| `ItineraryBuilder`, `TripPlanFactory` | services/plan_factory.py | Build the itinerary and combine calculator + checker + itinerary into a plan |
| `TripOptimizer` | services/trip_optimizer.py | Finds, checks and ranks alternatives |
| `TripPlanner` | services/trip_planner.py | Keeps the confirmed plan and the draft; propose, cancel, confirm |
| `Expense` | models/expense.py | One expense; encapsulated, validated updates |
| `Budget` | models/budget.py | Categories, planned amounts, expenses and all budget calculations |
| `HomeKitchenBudget`, `PersonalFinanceBudget` | models/budget.py | **Inherit** from `Budget`; supply the type and default categories |
| `MonthlyBudgetManager` | services/budget_manager.py | All budgets, actions and activity history |
| `ReportGenerator` | services/report_generator.py | Report IDs and report summaries (data only) |
| `PDFReportGenerator` | pdf/pdf_generator.py | **Inherits** from `ReportGenerator`; draws the PDF |
| `DataManager` | utils/data_manager.py | JSON loading and saving, corruption handling |
| `SmartLifePlanner`, `TripMenu`, `BudgetMenu` | cli/ | Console menus; they call the services and contain no calculations |

**Inheritance** is used where it fits: budget types extend `Budget`; the PDF generator extends the report generator (it reuses the IDs and summaries and adds drawing); custom exceptions form small hierarchies (`ValidationError` → `UnknownDestinationError`; `ReportError` → `PlanNotConfirmedError`, `BudgetNotConfirmedError`, `PDFGenerationError`; `BudgetError` → `DuplicateCategoryError`, `ExpenseNotFoundError`, ...). **Encapsulation:** `Destination`, `Expense` and `Budget` keep their data private and change it only through validated methods.

---

## 13. Collections Used and Why

| Collection | Where | Why |
|---|---|---|
| `Counter` | `Budget.actual_by_category()`, `MonthlyBudgetManager.category_totals()` | Totals per category are just "add the amount to the category's count"; `most_common()` gives the highest-spending category |
| `defaultdict(list)` | `Budget.group_expenses_by_category()` | Groups expenses by category without checking whether the key exists; also `type_summary()` counts budgets per type |
| `deque(maxlen=10)` | `MonthlyBudgetManager` activity history | Keeps only the most recent actions; old ones fall off automatically |
| `namedtuple` | `CategoryStatus`, `BudgetIncrease`, `DurationOption`, `Alternative`, `ReportRecord`, `DeveloperInfo` | Small, readable records (`status.difference`) instead of anonymous tuples |

All of them are used in real calculations; nothing is imported without being used.

---

## 14. Python Concepts Used

| Concept | Where |
|---|---|
| Variables and data types (`int`, `Decimal`, `str`, `bool`, `date`) | whole-rupee trip costs, `Decimal` budget amounts |
| Conditions and loops | classification, the optimizer's searches, menu loops |
| Functions and reusable calculations | `utils/calculations.py`, `utils/validators.py` |
| String handling and formatting | f-strings, PKR formatting, `casefold`, `split`/`join` |
| Lists, dictionaries, sets, tuples | destinations dictionary, itinerary tuple, `frozenset` of savings categories, tuples for options |
| List / dictionary comprehensions | optimizer filters, `to_dict()` methods, `{... for ...}` rebuilds |
| File handling and exceptions | `DataManager`, `try/except/finally`, custom exceptions |
| OOP: classes, objects, attributes, methods, encapsulation, inheritance | section 12 |
| `collections` module | section 13 |
| `dataclasses`, `enum`, `argparse`, `json`, `decimal`, `datetime`, `pathlib` | models, status, `--data-dir`, storage |
| Automated testing with pytest | section 16 |

---

## 15. Edge Cases and How They Are Handled

| Area | Edge case | Handling (and where it is tested) |
|---|---|---|
| Input | Empty, non-numeric, zero or negative budget / travellers / days | rejected with a specific message (`test_validators`, `test_trip_planner`, `test_cli`) |
| Input | Negative nights, nights greater than days | rejected (`TestDaysAndNights`) |
| Input | Invalid menu options, unknown destination or category | message and the menu continues (`test_cli`) |
| Input | Negative or non-numeric expenses, 3+ decimals, `NaN`, `inf`, `1e3` | rejected (`TestMoney`) |
| Input | Maximum travellers (50) and days (30) | accepted at the limit, rejected above it |
| Trip money | Budget exactly equal, PKR 1 below, PKR 1 above the cost | three distinct statuses (`TestBoundaries`) |
| Trip money | Budget not enough for one traveller; shortest trip unaffordable; no destination affordable | explained, no false alternative (`test_trip_optimizer`) |
| Trip money | Emergency allowance causes the overrun | detected and explained (`TestEmergencyAllowance`) |
| Trip money | Several rooms needed; zero-night trip | rooms by ceiling; zero accommodation (`test_trip_calculator`) |
| Trip data | Missing or invalid destination costs | destination skipped with a warning (`TestInvalidDestinationData`, `TestDestinations`) |
| Adjustments | Repeated, combined, cancelled, confirmed changes; leaving without confirming | `TestDynamicChanges`, `TestConfirmAndCancel` |
| Budget | Zero/negative budget, negative planned amounts, planned over the budget | rejected (`TestPlannedAmounts`) |
| Budget | Duplicate categories and expense IDs; missing or unknown IDs | specific errors (`TestCategories`, `TestExpenses`) |
| Budget | No expenses, zero savings, everything allocated, overspending | exact results (`TestCalculations`) |
| Files | Missing, empty, invalid or corrupted JSON; damaged records | recovery rules in section 9 (`test_data_manager`) |
| Files | Missing reports folder; duplicate report names | folder created; `_2`, `_3` suffix (`TestFilesAndFailures`) |
| PDF | Failure while drawing; missing developer information; PDF before confirmation | clear error, no partial file, no PDF (`test_pdf_generator`) |

---

## 16. Testing with Pytest

### 16.1 Commands

```powershell
pip install -r requirements.txt
python -m pytest                 # run everything
python -m pytest -v              # list every test
python -m pytest tests/test_trip_calculator.py   # one file
python -m pytest -k boundary     # tests whose name contains "boundary"
```

### 16.2 What the tests check

| Test file | Tests | What it checks |
|---|---:|---|
| `test_validators.py` | 148 | Empty, alphabetic, negative, zero, boundary and special-character input; budgets, travellers, days, nights, money, dates, categories, e-mail, GitHub username, developer config |
| `test_trip_calculator.py` | 58 | Hand-calculated transport, rooms, accommodation, food, activities, miscellaneous, emergency allowance, total and cost per person; zero nights; categories; departure cities; invalid destination data |
| `test_feasibility_checker.py` | 17 | Exact budget, PKR 1 below / above; shortage and remaining; emergency allowance causing an overrun; explanations |
| `test_trip_optimizer.py` | 31 | Budget increase, maximum travellers, feasible durations, destination and preference alternatives, ranking; every alternative fits the budget; nothing-fits cases |
| `test_trip_planner.py` | 66 | Request validation; plan creation; recommendations and no-match; changing travellers/days/nights/budget/destination/several together; cancel and confirm; saving |
| `test_budget_manager.py` | 103 | Budget creation; categories (duplicates, custom, invalid); planned amounts; expenses (record, update, delete, nonexistent, duplicate IDs); totals, savings, overspending; collections; loading |
| `test_data_manager.py` | 54 | Missing / empty / invalid / corrupted JSON; saving and loading trips and budgets; damaged records; destinations; developer configuration; reports folder; unique file names |
| `test_pdf_generator.py` | 47 | Report summaries and IDs; trip and budget PDFs only after confirmation; PDF numbers equal application numbers; developer details; footer on every page; no overwriting; failures |
| `test_cli.py` | 35 | End-to-end runs of both modules with scripted input: menus, invalid input, plan / modify / cancel / confirm, budgets, PDFs, loading saved data |
| **Total** | **559** | |

### 16.3 Detailed Test Case Scenarios

#### 16.3.1 Input Validation Test Cases

| Test Case ID | Description | Input | Expected Result |
|---|---|---|---|
| TC-VAL-001 | Empty budget | "" | Rejected: "Budget is required" |
| TC-VAL-002 | Negative budget | "-50000" | Rejected: "Budget must be positive" |
| TC-VAL-003 | Zero budget | "0" | Rejected: "Budget must be positive" |
| TC-VAL-004 | Alphabetic budget | "abc" | Rejected: "Invalid number" |
| TC-VAL-005 | Valid budget | "120000" | Accepted |
| TC-VAL-006 | Budget at max limit | "10000000000" | Accepted |
| TC-VAL-007 | Budget over max limit | "10000000001" | Rejected |
| TC-VAL-008 | Empty travellers | "" | Rejected |
| TC-VAL-009 | Zero travellers | "0" | Rejected |
| TC-VAL-010 | Negative travellers | "-1" | Rejected |
| TC-VAL-011 | Travellers at max | "50" | Accepted |
| TC-VAL-012 | Travellers over max | "51" | Rejected |
| TC-VAL-013 | Empty days | "" | Rejected |
| TC-VAL-014 | Zero days | "0" | Rejected |
| TC-VAL-015 | Days at max | "30" | Accepted |
| TC-VAL-016 | Days over max | "31" | Rejected |
| TC-VAL-017 | Negative nights | "-1" | Rejected |
| TC-VAL-018 | Nights > Days | days=3, nights=4 | Rejected |
| TC-VAL-019 | Valid nights = days | days=4, nights=4 | Accepted |
| TC-VAL-020 | Zero nights | days=4, nights=0 | Accepted |
| TC-VAL-021 | Invalid category | "Luxury" | Rejected |
| TC-VAL-022 | Valid categories | "Budget", "Standard", "Premium" | Accepted |
| TC-VAL-023 | Invalid transport | "Train" | Rejected |
| TC-VAL-024 | Valid transport | "Bus", "Private Car", "Flight", "Auto" | Accepted |
| TC-VAL-025 | Invalid accommodation | "Hostel" | Rejected |
| TC-VAL-026 | Valid accommodation | "Guest House", "Standard Hotel", "Luxury Hotel", "Auto" | Accepted |
| TC-VAL-027 | Negative expense amount | "-100" | Rejected |
| TC-VAL-028 | Expense with 3+ decimals | "100.123" | Rejected |
| TC-VAL-029 | Expense NaN | "NaN" | Rejected |
| TC-VAL-030 | Expense infinity | "inf" | Rejected |
| TC-VAL-031 | Invalid date format | "2026/13/45" | Rejected |
| TC-VAL-032 | Date outside budget month | budget=2026-11, date=2026-12-01 | Rejected |
| TC-VAL-033 | Invalid email | "not-an-email" | Rejected |
| TC-VAL-034 | Valid email | "user@example.com" | Accepted |
| TC-VAL-035 | GitHub username with spaces | "user name" | Rejected |
| TC-VAL-036 | Valid GitHub username | "username123" | Accepted |

#### 16.3.2 Trip Calculator Test Cases

| Test Case ID | Description | Input | Expected Result |
|---|---|---|---|
| TC-CALC-001 | Transport calculation | Lahore (115%), Private Car 2500, 4 travellers | 11,500 |
| TC-CALC-002 | Accommodation rooms | 4 travellers, capacity 3 | 2 rooms |
| TC-CALC-003 | Accommodation cost | 2 rooms, 9000/night, 3 nights | 54,000 |
| TC-CALC-004 | Food cost | 2500/day, 4 travellers, 4 days | 40,000 |
| TC-CALC-005 | Activities cost | 800/day, 4 travellers, 4 days | 12,800 |
| TC-CALC-006 | Misc cost | 400/day, 4 travellers, 4 days | 6,400 |
| TC-CALC-007 | Emergency allowance | 10% of 124,700 | 12,470 |
| TC-CALC-008 | Total cost | Subtotal + Emergency | 137,170 |
| TC-CALC-009 | Cost per person | ceiling(137170/4) | 34,293 |
| TC-CALC-010 | Zero nights accommodation | 3 nights = 0 | 0 |
| TC-CALC-011 | Budget category multipliers | food 80%, activities 70%, misc 80% | Applied |
| TC-CALC-012 | Premium category multipliers | food 160%, activities 150%, misc 150% | Applied |
| TC-CALC-013 | Departure city Peshawar | 90% multiplier | Applied |
| TC-CALC-014 | Departure city Karachi | 190% multiplier | Applied |
| TC-CALC-015 | Same city departure | 20% of transport | Applied |
| TC-CALC-016 | Invalid destination data | Missing transport price | Skipped with warning |

#### 16.3.3 Feasibility Checker Test Cases

| Test Case ID | Description | Budget | Total Cost | Expected Status |
|---|---|---|---|---|
| TC-FEAS-001 | Within budget | 150,000 | 137,170 | WITHIN_BUDGET |
| TC-FEAS-002 | Exactly within budget | 137,170 | 137,170 | EXACTLY_WITHIN_BUDGET |
| TC-FEAS-003 | Over budget by 1 | 137,169 | 137,170 | OVER_BUDGET |
| TC-FEAS-004 | Over budget by large amount | 120,000 | 137,170 | OVER_BUDGET |
| TC-FEAS-005 | Emergency causes overrun | Subtotal=100,000, Budget=110,000 | Emergency pushes to 110,001 | OVER_BUDGET, emergency_caused_overrun=true |
| TC-FEAS-006 | Shortage calculation | 120,000 | 137,170 | shortage=17,170 |
| TC-FEAS-007 | Remaining calculation | 150,000 | 137,170 | remaining=12,830 |

#### 16.3.4 Trip Optimizer Test Cases

| Test Case ID | Description | Input | Expected Result |
|---|---|---|---|
| TC-OPT-001 | Budget increase | Shortage=17,170 | Min budget=137,170, additional=17,170 |
| TC-OPT-002 | Reduce travellers | 4 travellers over budget | Max 3 travellers fit |
| TC-OPT-003 | Reduce duration | 4 days/3 nights over budget | 4 days/2 nights fits |
| TC-OPT-004 | Change destination | Murree over budget | Taxila fits |
| TC-OPT-005 | Adjust preferences | Private Car + Standard Hotel | Bus + Guest House fits |
| TC-OPT-006 | Ranking score | Multiple alternatives | Highest score first |
| TC-OPT-007 | Nothing fits | Budget too low | Clear message |
| TC-OPT-008 | One traveller unaffordable | Budget < min cost for 1 | "Not enough for even one traveller" |
| TC-OPT-009 | Shortest trip unaffordable | 1 day/0 nights over budget | "Even 1 day with 0 nights not affordable" |
| TC-OPT-010 | No destination affordable | All destinations over budget | "No other destination fits the budget" |

#### 16.3.5 Trip Planner Test Cases

| Test Case ID | Description | Action | Expected Result |
|---|---|---|---|
| TC-PLAN-001 | Valid request creates plan | plan_trip() | TripPlan with all fields |
| TC-PLAN-002 | Recommend destinations | recommend_destinations() | List of affordable destinations |
| TC-PLAN-003 | No destination matches | Empty recommendation list | Shows cheapest + needed amount |
| TC-PLAN-004 | Modify travellers | modify(travellers=3) | Recalculated plan |
| TC-PLAN-005 | Modify days/nights | modify(days=3, nights=2) | Recalculated plan |
| TC-PLAN-006 | Modify budget | modify(budget=150000) | Recalculated plan |
| TC-PLAN-007 | Modify destination | modify(destination="Naran") | Recalculated plan |
| TC-PLAN-008 | Modify multiple fields | modify(budget=200000, travellers=5) | Recalculated plan |
| TC-PLAN-009 | Cancel draft | cancel() | Draft cleared, confirmed kept |
| TC-PLAN-010 | Confirm draft | confirm() | Saved to trips.json, marked confirmed |
| TC-PLAN-011 | Confirm saves first | Save fails | Not marked confirmed |
| TC-PLAN-012 | Unconfirmed draft discarded | Exit menu | Prompt to discard |

#### 16.3.6 Budget Manager Test Cases

| Test Case ID | Description | Action | Expected Result |
|---|---|---|---|
| TC-BUD-001 | Create Home & Kitchen budget | create_budget("2026-11", "HomeKitchen", 100000) | Budget with default categories |
| TC-BUD-002 | Create Personal Finance budget | create_budget("2026-11", "PersonalFinance", 50000) | Budget with default categories |
| TC-BUD-003 | Add custom category | add_category("Custom", 5000) | Category added |
| TC-BUD-004 | Duplicate category rejected | add_category("Grocery", 1000) | Error: duplicate |
| TC-BUD-005 | Remove category with expenses | remove_category("Grocery") | Error: has expenses |
| TC-BUD-006 | Set planned amount valid | set_planned("Grocery", 30000) | Updated |
| TC-BUD-007 | Set planned exceeds available | set_planned("Grocery", 150000) | Error: exceeds available |
| TC-BUD-008 | Negative planned rejected | set_planned("Grocery", -100) | Error: negative |
| TC-BUD-009 | Record expense | add_expense("Grocery", "Weekly shop", 5000, "2026-11-15") | Expense added with ID |
| TC-BUD-010 | Update expense | update_expense("E001", 6000, "Updated", "2026-11-15") | Updated |
| TC-BUD-011 | Delete expense | delete_expense("E001") | Removed |
| TC-BUD-012 | Unknown expense ID | update_expense("E999", ...) | Error: not found |
| TC-BUD-013 | Duplicate expense ID | Manual insert duplicate | Error on load |
| TC-BUD-014 | Total planned calculation | Multiple categories | Sum of all planned |
| TC-BUD-015 | Total actual calculation | Multiple expenses | Sum of all expenses |
| TC-BUD-016 | Savings positive | Available=100000, Actual=75000 | Savings=25000, 25% |
| TC-BUD-017 | Savings zero | Available=100000, Actual=100000 | Savings=0, 0% |
| TC-BUD-018 | Overspending category | Planned=30000, Actual=32000 | Overspent by 2000 |
| TC-BUD-019 | Overall overspending | Available=100000, Actual=105000 | Overall overspent |
| TC-BUD-020 | Unallocated amount | Available=100000, Planned=75000 | Unallocated=25000 |
| TC-BUD-021 | Confirm budget | confirm_budget() | Marked confirmed |
| TC-BUD-022 | Change cancels confirmation | Any change after confirm | Confirmed=false |

#### 16.3.7 Data Manager Test Cases

| Test Case ID | Description | Scenario | Expected Result |
|---|---|---|---|
| TC-DATA-001 | Missing destinations.json | File not found | Empty list, warning |
| TC-DATA-002 | Empty destinations.json | File exists, empty | Empty list, warning |
| TC-DATA-003 | Invalid JSON | Corrupted syntax | Renamed to .corrupt, empty |
| TC-DATA-004 | Valid destinations | All valid | All loaded |
| TC-DATA-005 | One invalid destination | Missing cost field | Skipped with warning, others load |
| TC-DATA-006 | Save trips | Valid TripPlan list | Written to temp, then replace |
| TC-DATA-007 | Load trips re-verifies | Hand-edited totals | Recalculates, detects mismatch |
| TC-DATA-008 | Missing budgets.json | File not found | Empty list |
| TC-DATA-009 | Corrupted budgets.json | Invalid JSON | Renamed to .corrupt |
| TC-DATA-010 | Damaged budget record | Duplicate expense ID | Skipped, others load |
| TC-DATA-011 | Missing reports.json | File not found | Empty list |
| TC-DATA-012 | Reports folder missing | Generate PDF | Folder created |
| TC-DATA-013 | Duplicate report name | Same report twice | _2, _3 suffix |
| TC-DATA-014 | Missing developer.json | File not found | PDF creation refused |
| TC-DATA-015 | Invalid developer.json | Missing email | PDF creation refused |
| TC-DATA-016 | Template developer values | Default values | Warning, PDF created |

#### 16.3.8 PDF Generator Test Cases

| Test Case ID | Description | Scenario | Expected Result |
|---|---|---|---|
| TC-PDF-001 | Trip PDF before confirm | Generate without confirm | Error: PlanNotConfirmedError |
| TC-PDF-002 | Trip PDF after confirm | Generate after confirm | PDF created |
| TC-PDF-003 | Budget PDF before confirm | Generate without confirm | Error: BudgetNotConfirmedError |
| TC-PDF-004 | Budget PDF after confirm | Generate after confirm | PDF created |
| TC-PDF-005 | PDF numbers match app | Read back with pypdf | All amounts equal |
| TC-PDF-006 | Developer footer every page | Multi-page PDF | Footer on all pages |
| TC-PDF-007 | Report ID in PDF | Check PDF content | Unique ID present |
| TC-PDF-008 | No overwrite existing | Generate twice | Second gets _2 suffix |
| TC-PDF-009 | Drawing failure | Mock canvas error | PDFGenerationError, no partial file |
| TC-PDF-010 | Trip PDF content | Check sections | All cost lines, itinerary |
| TC-PDF-011 | Budget PDF content | Check sections | All categories, expenses |
| TC-PDF-012 | PKR formatting | Amounts in PDF | Thousands separators |

#### 16.3.9 CLI End-to-End Test Cases

| Test Case ID | Description | Input Sequence | Expected Result |
|---|---|---|---|
| TC-CLI-001 | Full trip within budget | Menu→1→inputs→confirm→PDF | Trip saved, PDF created |
| TC-CLI-002 | Full trip over budget | Menu→1→inputs→alternatives→modify→confirm | Modified trip saved |
| TC-CLI-003 | Trip recommendations | Menu→1→Enter dest→recommendations | Affordable destinations listed |
| TC-CLI-004 | Modify and cancel | Confirm trip→Modify→Cancel | Original trip unchanged |
| TC-CLI-005 | Modify and confirm | Confirm trip→Modify→Confirm | New trip saved with new ID |
| TC-CLI-006 | Budget create and PDF | Menu→2→Create→Expenses→Confirm→PDF | Budget saved, PDF created |
| TC-CLI-007 | Budget overspending | Menu→2→Create→Expenses→Summary | Shows overspent categories |
| TC-CLI-008 | Invalid input handling | Menu→invalid→valid | Re-prompts until valid |
| TC-CLI-009 | View previous reports | Menu→3 | Lists generated PDFs |
| TC-CLI-010 | Developer info | Menu→4 | Shows name, GitHub, email |
| TC-CLI-011 | Private data dir | python main.py --data-dir path | Uses separate data files |
| TC-CLI-012 | Load saved trips | Restart app | Previous trips loaded |
| TC-CLI-013 | Load saved budgets | Restart app | Previous budgets loaded |

### 16.4 How the tests are written

- They **test real behaviour**: for example the calculator tests compare against costs worked out by hand from small fixture destinations (`Testville`: 4 travellers, 3 days, 2 nights = PKR 53,240), and the optimizer tests re-price every returned alternative to prove it fits the budget.
- They use **fixtures** (`conftest.py`) for destinations, calculator, planner and developer information, **`pytest.mark.parametrize`** for many input scenarios, and **`tmp_path`** for every file and PDF.
- They **never touch real user data**: all files live in temporary folders, and one test checks that the shipped `trips.json`, `budgets.json` and `reports.json` are still empty placeholders.
- PDF tests read the PDFs back with `pypdf` and check the amounts, the report ID, the developer details and the footer **on every page** of multi-page reports.

### 16.5 Results

```text
PS C:\python-smart-life-planner> python -m pytest -q
........................................................................ [ 12%]
........................................................................ [ 25%]
........................................................................ [ 38%]
........................................................................ [ 51%]
........................................................................ [ 64%]
........................................................................ [ 77%]
........................................................................ [ 90%]
.....................................................................                  [100%]
559 passed in 1.22s
```

![Pytest results](images/13_pytest_results.png)

**Do the tests really catch bugs?** To check, 13 deliberate bugs were introduced one at a time (emergency allowance rounded down, rooms rounded down, accommodation charged on zero nights, wrong exact-budget status, an over-budget alternative accepted, cancel overwriting the confirmed plan, savings allowed to go negative, overspending using `>=`, duplicate categories allowed, PDF allowed before confirmation, footer only on page 1, existing reports overwritten, corrupted JSON crashing). **Every one of them made the test suite fail.**

---

## 16.6 Test Coverage Summary

| Module | Coverage | Critical Paths Covered |
|---|---|---|
| `models/destination.py` | 95% | Cost validation, property access |
| `models/trip.py` | 98% | All data classes, validation, serialization |
| `models/budget.py` | 97% | Calculations, category management, expenses |
| `models/expense.py` | 95% | Encapsulation, validation |
| `services/trip_calculator.py` | 100% | All cost lines, edge cases |
| `services/feasibility_checker.py` | 100% | All statuses, explanations |
| `services/trip_optimizer.py` | 95% | All alternatives, ranking, nothing-fits |
| `services/trip_planner.py` | 98% | Draft/confirm/cancel, recommendations |
| `services/budget_manager.py` | 96% | All budget operations |
| `services/report_generator.py` | 90% | IDs, summaries |
| `services/plan_factory.py` | 95% | Plan creation, itinerary |
| `utils/validators.py` | 100% | All validation functions |
| `utils/calculations.py` | 95% | Money helpers, percentages |
| `utils/data_manager.py` | 98% | All load/save, corruption handling |
| `pdf/pdf_generator.py` | 95% | Trip & budget PDFs, errors |
| `cli/` | 85% | Menu flows, input handling |

**Overall Coverage: ~96%**

---

## 17. Sample Terminal Output

The pictures below are generated from real runs of the program (the output is styled like a Windows PowerShell window; typed input is green, errors red).

**Main menu and developer information**

![Main menu](images/01_main_menu_and_developer.png)

**A trip that fits the budget: cost breakdown and feasibility**

![Trip plan within budget](images/02_trip_plan_within_budget.png)

**Day-wise itinerary**

![Itinerary](images/03_trip_itinerary.png)

**An over-budget trip: shortage, calculated alternatives and ranking**

![Over budget with alternatives](images/04_trip_over_budget_alternatives.png)

<details>
<summary>The same output as text</summary>

```text
PS C:\python-smart-life-planner> python main.py
--- Plan a new trip (costs are estimates) ---
Available budget (PKR): 120000
Number of travellers: 4
Departure city (Islamabad / Rawalpindi / Peshawar / Lahore / Sialkot / Faisalabad / Multan / Quetta / Karachi): Lahore
Number of days: 4
Number of nights (0 to 4): 3
Travel category (Budget / Standard / Premium) [Standard]: Standard
Transportation (Auto / Bus / Private Car / Flight) [Auto]: Auto
Accommodation (Auto / Guest House / Standard Hotel / Luxury Hotel) [Auto]: Auto
Destination type (Mountains / Historical Places / Lakes & Nature / Any) [Any]: Any
  Destinations: Hunza, Islamabad, Kalam, Lahore, Murree, Naran, Nathiagali, Skardu, Swat, Taxila
Preferred destination (press Enter to get recommendations): Murree

--- Trip plan (not confirmed yet) ---
Destination : Murree (Punjab)
From        : Lahore
Travellers  : 4    Days: 4    Nights: 3
Category    : Standard | Private Car | Standard Hotel

  Transportation (Private Car, PKR 2,875 x 4)                         PKR 11,500
  Accommodation (Standard Hotel, 2 room(s) x 3 night(s))              PKR 54,000
  Food (4 traveller(s) x 4 day(s))                                    PKR 40,000
  Activities                                                          PKR 12,800
  Miscellaneous expenses                                               PKR 6,400
  Emergency allowance (10%)                                           PKR 12,470
  Total estimated cost                                               PKR 137,170
  Cost per person                                                     PKR 34,293
  Available budget                                                   PKR 120,000
  Shortage                                                            PKR 17,170
  Status: Over Budget

  The trip is PKR 17,170 over the budget.
  Note: all costs are estimates, not guaranteed market prices.

--- Options to make this plan affordable ---
  1. Increase the budget: you need at least PKR 137,170 (additional PKR 17,170).
  2. Reduce travellers: at most 3 traveller(s) can go within the budget.
  3. Reduce duration: longest affordable trip is 4 day(s) / 2 night(s) (PKR 117,370).
  4. Change destination: affordable now: Taxila (PKR 118,360).
  5. Adjust preferences: Bus + Guest House costs PKR 104,192.

  Ranked alternatives (affordability, destination, travellers, days, remaining budget):
   1. [Reduce duration] 4 day(s) / 2 night(s): PKR 117,370 (remaining PKR 2,630) score 82.83
   2. [Reduce duration] 4 day(s) / 1 night(s): PKR 97,570 (remaining PKR 22,430) score 82.8
   3. [Reduce duration] 4 day(s) / 0 night(s): PKR 77,770 (remaining PKR 42,230) score 82.78
   4. [Reduce travellers] 3 traveller(s) instead of 4: PKR 88,028 (remaining PKR 31,972) score 81.5
   5. [Adjust preferences] Private Car + Guest House: PKR 110,770 (remaining PKR 9,230) score 81.15
```

</details>

**No destination chosen: affordable destinations are recommended**

![Recommendations](images/05_trip_recommendations.png)

**Modifying a confirmed trip, then cancelling: the confirmed plan is unchanged**

![Modify and cancel](images/06_trip_modify_cancel.png)

![Confirmed plan unchanged](images/07_trip_confirmed_plan_unchanged.png)

**Confirm, save and create the PDF; view previous reports**

![Confirm and PDF](images/08_trip_confirm_and_pdf.png)

**Monthly budget: create, view expenses, summary with overspending**

![Create budget](images/09_budget_create.png)

![Expenses and summary](images/10_budget_expenses_and_summary.png)

<details>
<summary>The budget summary as text</summary>

```text
--- Summary ---
Home & Kitchen budget for 2026-11
Available amount: PKR 100,000.00

  Category                                Planned           Actual       Difference
  Grocery                           PKR 30,000.00    PKR 32,000.50    -PKR 2,000.50
  Electricity                            PKR 0.00         PKR 0.00         PKR 0.00
  Gas                                PKR 5,000.00     PKR 2,500.00     PKR 2,500.00
  Water                                  PKR 0.00         PKR 0.00         PKR 0.00
  Internet                               PKR 0.00         PKR 0.00         PKR 0.00
  Rent                              PKR 40,000.00    PKR 40,000.00         PKR 0.00
  Kitchen supplies                       PKR 0.00         PKR 0.00         PKR 0.00
  Medical expenses                       PKR 0.00         PKR 0.00         PKR 0.00
  Transportation                         PKR 0.00         PKR 0.00         PKR 0.00
  Emergency savings                      PKR 0.00         PKR 0.00         PKR 0.00
  Other expenses                         PKR 0.00         PKR 0.00         PKR 0.00

  Total planned     : PKR 75,000.00
  Total actual      : PKR 74,500.50
  Remaining balance : PKR 25,499.50
  Savings           : PKR 25,499.50 (25.50%)
  Unallocated       : PKR 25,000.00
  Overspent: Grocery (by PKR 2,000.50)
```

</details>

**Confirm the budget and create the PDF**

![Budget confirm and PDF](images/11_budget_confirm_and_pdf.png)

**Invalid input is rejected and asked again**

![Invalid inputs](images/12_invalid_inputs.png)

---

## 18. Sample PDF Reports

The sample PDFs are in [`docs/sample_reports/`](docs/sample_reports/). They have been generated with the current developer configuration from `config/developer.json`:

**Developer:** Abdul Rehman  
**GitHub:** [@Rehman0986](https://github.com/Rehman0986)  
**Email:** rehmanraj948@gmail.com

### 18.1 Trip Report Content

**Trip report** ([sample_trip_report.pdf](docs/sample_reports/sample_trip_report.pdf))

| Page | Content |
|---|---|
| Page 1 | Heading, Trip Plan title, Generation date, Unique Report ID, Destination, Departure City, Travellers, Days, Nights, Transport & Accommodation Preferences, Cost Breakdown (Transportation, Accommodation, Food, Activities, Miscellaneous, Emergency Allowance), Total Estimated Cost, Cost Per Person, Available Budget, Remaining Balance/Shortage, Feasibility Status |
| Page 2 | Day-wise Itinerary, Note about cost estimates, Developer Footer (Name, GitHub, Email), Report ID, Page X of Y |

![Trip PDF page 1](images/pdf_trip_page-1.png)
![Trip PDF page 2](images/pdf_trip_page-2.png)

### 18.2 Monthly Budget Report Content

**Monthly budget report** ([sample_budget_report.pdf](docs/sample_reports/sample_budget_report.pdf))

| Page | Content |
|---|---|
| Page 1 | Heading, Monthly Financial Report title, Report Date, Budget Month, Unique Report ID, Budget Type, Total Available Amount, Category-wise Planned/Actual/Difference, Total Planned, Total Actual, Remaining Balance, Savings, Savings Percentage, Overspending Categories, Unallocated Amount |
| Page 2 | List of Recorded Expenses (continues on extra pages if needed), Developer Footer (Name, GitHub, Email), Report ID, Page X of Y |

![Budget PDF page 1](images/pdf_budget_page-1.png)
![Budget PDF page 2](images/pdf_budget_page-2.png)

### 18.3 PDF Generation Rules

| Rule | Description |
|---|---|
| **Confirmation Required** | PDF never created before trip/budget confirmation |
| **Unique File Names** | Report ID in filename; `_2`, `_3` suffix if duplicate |
| **Folder Auto-creation** | `reports/` folder created if missing |
| **No Partial Files** | Drawing failure → clear error, no partial file left |
| **Footer on Every Page** | Developer name, GitHub, email, Report ID, Page X of Y |
| **PKR Formatting** | Amounts with thousands separators (e.g., PKR 1,20,000) |
| **Multi-page Support** | Itinerary/expenses continue on additional pages |

---

## 19. Design Decisions

| Decision | Reason |
|---|---|
| **Whole-rupee integers for trips, `Decimal` for budgets** | No floating-point errors; "PKR 1 below the budget" is always exact |
| **Percentages as integers** | Avoids float rounding; the rounding rules (half up, or up for the allowance) are explicit |
| **Optimizer rebuilds every alternative through the same factory** | Alternatives can never disagree with the main calculation, and nothing is hard-coded |
| **Draft and confirmed plan are separate** | An unconfirmed or cancelled change cannot damage the confirmed plan |
| **A plan is saved before it is marked confirmed** | If saving fails, the plan is still a draft |
| **Corrupted files are renamed, not deleted** | The user can recover their data |
| **Saved trips are re-verified on load** | A hand-edited or damaged file cannot show a wrong total |
| **Any budget change cancels its confirmation** | A PDF always matches the data it was created from |
| **Planned amounts are rejected when they exceed the available amount** | The budget can never be in an inconsistent state |
| **Console code is in `cli/`, logic in `services/` and `models/`** | Logic can be tested without typing; menus stay thin |
| **`--data-dir` option** | Real financial records can be kept out of the repository |
| **Template developer values only produce a warning** | The app stays usable while a student finishes setup |

---

## 20. Limitations and Future Improvements

**Limitations**

- Destination costs are **estimates** from a JSON file; they are not live prices.
- Transport prices use one reference city plus a percentage per departure city (a simplification).
- Only one currency (PKR); the PDF uses a standard font and cannot print Urdu script.
- The PDF for a trip uses the **latest** confirmed plan.
- The screenshots in this README are generated from real program output and styled like PowerShell; they are not photographs of a live terminal.

**Possible improvements**

- A web interface (Django or Flask) on top of the same services.
- Live or editable price data per season.
- Charts (spending by category) in the PDF.
- Editing and deleting saved trips, and comparing two confirmed trips side by side.
- Recurring monthly budgets copied from the previous month.

---

*Built as the "Smart Life Planner" individual project.*
