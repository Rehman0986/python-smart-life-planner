# Making meaningful commits (Windows PowerShell)

The assignment asks for meaningful commits throughout development, not one final upload.
Create the repository `python-smart-life-planner` on GitHub first (Public, **without** README/.gitignore), then run:

```powershell
cd C:\path\to\python-smart-life-planner
git init
git branch -M main

git add .gitignore requirements.txt
git commit -m "Add project setup: requirements and .gitignore"

git add utils/__init__.py utils/calculations.py utils/validators.py
git commit -m "Add money calculations and input validators"

git add models/__init__.py models/destination.py models/trip.py data/destinations.json
git commit -m "Add destination and trip models with the destination cost database"

git add services/__init__.py services/trip_calculator.py services/feasibility_checker.py services/plan_factory.py
git commit -m "Add trip cost calculator, feasibility checker and itinerary builder"

git add services/trip_optimizer.py services/trip_planner.py
git commit -m "Add trip optimizer and planner with confirm/cancel of changes"

git add models/expense.py models/budget.py services/budget_manager.py
git commit -m "Add monthly budget models and budget manager using collections"

git add utils/data_manager.py data/trips.json data/budgets.json data/reports.json config/developer.json
git commit -m "Add JSON data manager and developer configuration"

git add services/report_generator.py pdf/__init__.py pdf/pdf_generator.py reports/.gitkeep
git commit -m "Add report summaries and reportlab PDF generator with developer footer"

git add cli/ main.py
git commit -m "Add console menus and main application"

git add pytest.ini tests/__init__.py tests/conftest.py tests/test_validators.py tests/test_trip_calculator.py tests/test_feasibility_checker.py
git commit -m "Add pytest tests for validation, trip calculation and feasibility"

git add tests/test_trip_optimizer.py tests/test_trip_planner.py tests/test_budget_manager.py
git commit -m "Add pytest tests for optimizer, planner and budget manager"

git add tests/test_data_manager.py tests/test_pdf_generator.py tests/test_cli.py
git commit -m "Add pytest tests for persistence, PDF reports and the console app"

git add README.md docs images
git commit -m "Add README with screenshots, sample PDFs and test results"

git remote add origin https://github.com/waleedshehbazdev/python-smart-life-planner.git
git push -u origin main
```

## Before you push: replace the developer details

Open `config/developer.json` and enter **your own** name, GitHub username and an email you are happy to publish.
Then regenerate the sample reports if you want your details in the README pictures.

## Keep private records out of the public repository

`data/trips.json`, `data/budgets.json` and `data/reports.json` are committed as **empty placeholders**.
Real records are created when you use the app. Either:

- run the app with a private folder: `python main.py --data-dir my_private_data` (ignored by `.gitignore`), or
- before committing, restore the placeholders: `git checkout -- data/trips.json data/budgets.json data/reports.json`

Generated PDFs in `reports/` are ignored automatically.
