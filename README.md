# AI-Powered Road and Dam Construction Project Management and Risk Prediction System

**A Responsive Web-Based Decision-Support Platform for Construction Monitoring, Budget Oversight, Schedule-Delay Risk Estimation, and Material Logistics.**

---

### Project Metadata
* **Student Name:** Zimran Ahmad
* **Degree Program:** BS Computer Science (Final Year Project)
* **Department / College:** Department of Computer Science, Government Postgraduate College Landikotal
* **Affiliated University:** University of Peshawar
* **Academic Year:** 2026

---

## 1. Project Overview & Aim

Civil engineering infrastructure projects—specifically **Roads** and **Dams**—involve multiple capital-intensive activities, large workforce deployments, heavy machinery fleets, dynamic material logistics, and stringent delivery deadlines. In traditional construction environments, project data is often scattered across spreadsheets, paper ledgers, and disjointed logs, delaying the detection of schedule slippages and financial overruns.

This application provides a **centralized, database-connected management and decision-support web application** built strictly according to the approved BS Computer Science Final Year Project proposal.

### Key Capabilities:
1. **Infrastructure Project Lifecycle Management:** Full CRUD tracking for both **Road** (e.g. road length in km) and **Dam** projects (reservoir capacity in MCM, structural dam types: Concrete Gravity, CFRD, RCC, Embankment).
2. **Work Breakdown Structure (WBS) & Task Tracking:** Real-time tracking of planned vs. actual progress percentage, priority levels, and automated detection of overdue tasks with delay calculations.
3. **Budget & Expense Ledger:** Financial appropriation records, category-wise cost allocations (Machinery, Materials, Labor, Fuel, Permits, Subcontractors), remaining liquidity calculations, and multi-tier budget overrun alerts (>75% caution, >85% warning, >100% critical overrun).
4. **Material Inventory & Low-Stock Alerts:** On-site stock levels for Portland cement, Grade 60 steel rebars, aggregates, bitumen, sand, machinery diesel fuel, and geotextile membranes, with automated low-stock warnings when inventory drops below safety thresholds.
5. **AI-Based Decision Support & Risk Prediction:**
   - **Transparent PMBOK Baseline:** Calculates Earned Value Management (EVM) metrics including Cost Performance Index ($CPI = \frac{EV}{AC}$), Schedule Performance Index ($SPI = \frac{EV}{PV}$), Progress Variance, and Burn Rate to classify Budget-Overrun and Schedule-Delay risks (Low, Medium, High) with human-readable contributing factors.
   - **Machine Learning Classification:** Trained `scikit-learn` Random Forest classifiers providing empirical probability distributions and model confidence scores alongside the rule baseline.
6. **Controlled Construction Assistant Chatbot:** Secure NLP assistant providing verified answers to queries regarding budgets, overdue milestones, material stock, and risk levels without executing arbitrary SQL.
7. **Executive Reporting & Data Export:** One-click printable executive dossiers, accounting audit sheets, risk assessment reports (with `@media print` layout), and CSV spreadsheet downloads compatible with Microsoft Excel.

---

## 2. Technology Stack

| Layer | Technology |
| :--- | :--- |
| **Frontend** | HTML5, CSS3, JavaScript (ES6+), Bootstrap 5.3, FontAwesome 6, Chart.js 4.4 |
| **Backend** | Python 3.10+ / 3.14, Flask 3.0 (Modular Blueprints Architecture) |
| **Database** | MySQL 8.0+ (Parameterized queries via `mysql-connector-python`) |
| **Data Analysis & AI/ML** | `pandas`, `numpy`, `scikit-learn` (Random Forest Classifiers, Joblib) |
| **Development Tools** | Visual Studio Code, PowerShell on Windows |

---

## 3. Directory Structure

```text
AI_Powered_Road_and_Dam_Contruction_Project/
│
├── app/
│   ├── __init__.py                 # Flask application factory, error handlers, filters
│   ├── config.py                   # Environment configuration classes
│   ├── db.py                       # MySQL connection pool, parameterized query helpers
│   │
│   ├── auth/                       # Role-Based Access Control (RBAC) & Authentication
│   │   ├── __init__.py
│   │   ├── routes.py               # Login, logout, profile, admin user management
│   │   └── utils.py                # Password hashing (Werkzeug scrypt) & decorators
│   │
│   ├── projects/                   # Construction Projects (Roads & Dams)
│   │   ├── __init__.py
│   │   └── routes.py               # Project CRUD, filtering, detail command center
│   │
│   ├── tasks/                      # WBS Tasks & Milestone Progress
│   │   ├── __init__.py
│   │   └── routes.py               # Task CRUD, overdue detector, auto-progress sync
│   │
│   ├── expenses/                   # Budget and Financial Management
│   │   ├── __init__.py
│   │   └── routes.py               # Expense recording, budget utilization, overrun alerts
│   │
│   ├── inventory/                  # Material Inventory & Site Dispatches
│   │   ├── __init__.py
│   │   └── routes.py               # Stock tracking, Stock In/Out movements, alerts
│   │
│   ├── risk/                       # AI-Based Risk Prediction Module
│   │   ├── __init__.py
│   │   ├── routes.py               # Risk matrix, single-project assessment view
│   │   ├── engine.py               # Transparent EVM baseline rules (CPI, SPI, burn rate)
│   │   └── ml_predictor.py         # Scikit-learn Random Forest model inference
│   │
│   ├── chatbot/                    # Controlled Construction Assistant Chatbot
│   │   ├── __init__.py
│   │   ├── routes.py               # Chatbot API endpoint and full-page interface
│   │   └── assistant.py            # Secure intent parser & parameterized SQL retriever
│   │
│   ├── reports/                    # Printable Reports & Excel/CSV Exports
│   │   ├── __init__.py
│   │   └── routes.py               # Printable dossier, financial audit, risk statements
│   │
│   ├── static/
│   │   ├── css/custom.css          # Civil engineering UI theme & print stylesheet
│   │   └── js/
│   │       ├── main.js             # Form confirmations, alert dismissals
│   │       └── chatbot_widget.js   # Floating AI assistant widget
│   │
│   └── templates/                  # Jinja2 HTML Templates
│       ├── base.html               # Responsive master layout with sidebar & chatbot
│       ├── auth/                   # login.html, profile.html, users.html
│       ├── dashboard/              # index.html (KPIs, Chart.js charts, alerts)
│       ├── projects/               # index.html, create.html, edit.html, detail.html
│       ├── tasks/                  # index.html, create.html, edit.html
│       ├── expenses/               # index.html, create.html
│       ├── inventory/              # index.html, create.html, transaction.html, history.html
│       ├── risk/                   # index.html (Matrix), assess.html (Baseline vs ML)
│       ├── chatbot/                # index.html (Interactive assistant workspace)
│       ├── reports/                # index.html, project_summary.html, financial_report.html, risk_report.html
│       └── errors/                 # 403.html, 404.html, 500.html
│
├── database/
│   ├── schema.sql                  # MySQL 8.0 DDL schema with tables, constraints, FKs
│   ├── sample_data.sql             # Demonstration data (Road & Dam projects, tasks, expenses)
│   └── seed_db.py                  # Automated database creation and population script
│
├── ml/
│   ├── generate_synthetic_data.py  # Generates realistic civil construction benchmark dataset
│   ├── train_risk_model.py         # Trains scikit-learn models & outputs evaluation metrics
│   ├── data/
│   │   └── construction_risk_dataset.csv
│   └── models/
│       ├── budget_risk_model.joblib
│       ├── schedule_risk_model.joblib
│       └── model_metrics.json      # Honest evaluation metrics (accuracy, F1, confusion matrix)
│
├── tests/                          # Automated Pytest Suite
│   ├── test_calculations.py        # Hand-calculated mathematical & EVM tests
│   ├── test_auth_routes.py         # Login, session, password hashing, RBAC tests
│   ├── test_risk_engine.py         # Baseline and ML inference tests
│   └── test_chatbot.py             # Chatbot queries and SQL injection safety tests
│
├── .env.example                    # Environment variable template
├── .env                            # Active environment configuration
├── requirements.txt                # Python package dependencies
├── run.py                          # Flask application launcher
├── export_zip.py                   # Project packager script
└── README.md                       # Comprehensive documentation
```

---

## 4. Step-by-Step Windows & VS Code Setup

### Prerequisites
* Windows 10 or 11
* Python 3.10 or higher installed (ensure *"Add Python to PATH"* is checked)
* MySQL Server 8.0+ running on `localhost:3306`
* Visual Studio Code

---

### Step 1: Open the Project in VS Code
1. Open Visual Studio Code.
2. Select **File &rarr; Open Folder...** and select:
   `c:\Users\LAPTOPS HUB\Desktop\AI_Powered_Road_and_Dam_Contruction_Project`
3. Open an integrated PowerShell terminal in VS Code: `Ctrl + ~` (or **Terminal &rarr; New Terminal**).

---

### Step 2: Configure Environment Variables (`.env`)
The `.env` file is located in the project root. Ensure the database credentials match your local MySQL configuration:

```env
# Flask Configuration
SECRET_KEY=road-dam-construction-secure-key-2026-peshawar-fyp
FLASK_ENV=development
FLASK_DEBUG=1

# MySQL Database Configuration
DB_HOST=localhost
DB_PORT=3306
DB_USER=root
DB_PASSWORD=khan2566
DB_NAME=road_dam_db
```

*(If your local MySQL root password differs, update `DB_PASSWORD` accordingly).*

---

### Step 3: Install Required Python Packages
Run the following command in the VS Code terminal:

```powershell
pip install -r requirements.txt
```

---

### Step 4: Initialize and Seed the MySQL Database
Run the automated seed script to create the database `road_dam_db`, execute the schema, and insert sample data:

```powershell
python database\seed_db.py
```

**Expected Console Output:**
```text
=================================================================
AI-Powered Road and Dam Construction Project Management System
Database Initializer and Data Seeder
=================================================================
Connecting to MySQL at localhost:3306 as 'root'...
Creating database 'road_dam_db' if not exists...
Executing: schema.sql...
Schema created successfully.
Executing: sample_data.sql...
Sample data populated successfully.

--- Database Verification Counts ---
  * Table 'users': 4 records
  * Table 'projects': 6 records
  * Table 'tasks': 22 records
  * Table 'expenses': 26 records
  * Table 'materials': 8 records
  * Table 'material_transactions': 6 records
  * Table 'risk_assessments': 3 records

[SUCCESS] Database initialization completed without errors!
```

---

### Step 5: (Optional) Retrain the Machine Learning Models
Pre-trained models are already included in `ml/models/`. If you wish to retrain them on the synthetic construction benchmark dataset:

```powershell
python ml\train_risk_model.py
```

---

### Step 6: Launch the Web Application
Start the Flask development server:

```powershell
python run.py
```

Open your web browser and navigate to:
**`http://127.0.0.1:5000`**

---

## 5. Demonstration User Accounts & Roles

The system enforces Role-Based Access Control (RBAC). For quick testing during your academic viva, one-click demo credentials buttons are provided on the login page:

| Role | Username | Password | Key Permissions |
| :--- | :--- | :--- | :--- |
| **Admin** | `admin` | `Admin@123` | Full access: User management, project CRUD, expenses, risk analysis, audits. |
| **Project Manager** | `manager` | `Manager@123` | Create/edit projects, WBS tasks, approve budgets, run risk assessments, reports. |
| **Site Supervisor** | `supervisor` | `Supervisor@123` | Update task progress %, log material usage (Stock Out), record site observations. |
| **Data Entry Staff** | `dataentry` | `Data@123` | Record expense receipts, log incoming material stock (Stock In), view reports. |

---

## 6. Seeded Demonstration Projects

The system comes pre-populated with 6 realistic Pakistani civil infrastructure projects (3 Roads, 3 Dams) demonstrating various construction stages and risk profiles:

1. **`RD-2026-001` — Karakoram Highway Section 4 Expansion (N-35):**
   - **Type:** Road (42.5 km mountain terrain) &bull; **Budget:** PKR 85,000,000 &bull; **Status:** Active (64% Progress)
   - **Risk Profile:** Healthy / Low Risk ($CPI = 0.99$, $SPI = 0.94$).
2. **`RD-2026-002` — Indus Highway Dualization (N-55) Link:**
   - **Type:** Road (31.2 km) &bull; **Budget:** PKR 62,000,000 &bull; **Status:** Delayed (38% Progress)
   - **Risk Profile:** High Overrun & Delay Risk ($CPI = 0.49$, $SPI = 0.63$, 3 Overdue critical milestone tasks).
3. **`RD-2026-003` — Swat Expressway Phase II Bypass Road:**
   - **Type:** Road (55.0 km) &bull; **Budget:** PKR 110,000,000 &bull; **Status:** Planning (10% Progress).
4. **`DM-2026-001` — Kurram Tangi Water Storage & Hydropower Dam:**
   - **Type:** Dam (148 MCM, Concrete Gravity & Embankment) &bull; **Budget:** PKR 145,000,000 &bull; **Status:** Active (52% Progress) &bull; **Risk Profile:** Moderate Risk ($CPI = 0.98$, $SPI = 0.92$).
5. **`DM-2026-002` — Mohmand Multi-Purpose River Dam Project:**
   - **Type:** Dam (1,293 MCM, CFRD) &bull; **Budget:** PKR 280,000,000 &bull; **Status:** Active (45.5% Progress).
6. **`DM-2026-003` — Gomal Zam Dam Canal Rehabilitation:**
   - **Type:** Dam (RCC Spillway & Canal Lining) &bull; **Budget:** PKR 48,000,000 &bull; **Status:** Completed (100% Progress).

---

## 7. AI & Decision Support Documentation

In strict alignment with Section 8 of the approved proposal, the risk prediction and chatbot features are implemented with transparent methodology:

### A. Transparent Rule-Based Baseline Engine (`app/risk/engine.py`)
Computes construction Earned Value Management (EVM) parameters:
- **Earned Value ($EV$):** $Approved Budget \times \left(\frac{Actual Progress}{100}\right)$
- **Planned Value ($PV$):** $Approved Budget \times \left(\frac{Planned Progress}{100}\right)$
- **Cost Performance Index ($CPI$):** $\frac{EV}{Actual Cost}$
  - $CPI \ge 1.0$: Cost under budget (Low Risk)
  - $0.88 \le CPI < 1.0$: Moderate cost burn (Medium Risk)
  - $CPI < 0.70$: Severe cost overrun hazard (High Risk)
- **Schedule Performance Index ($SPI$):** $\frac{EV}{PV}$
  - $SPI \ge 1.0$: Schedule on track (Low Risk)
  - $0.88 \le SPI < 1.0$: Moderate delivery lag (Medium Risk)
  - $SPI < 0.70$: Critical path delay hazard (High Risk)
- **Overdue Task Penalties:** Direct critical path penalties added for delayed milestones.

### B. Machine Learning Modeling (`ml/`)
- **Dataset:** 1,200 synthetic construction observations simulating real road and dam project indicators (budget utilization, schedule elapsed ratio, progress variance, CPI, SPI, burn rate, overdue task ratio).
- **Algorithm:** Random Forest Classifiers (`scikit-learn`) with holdout validation (80% train / 20% test).
- **Evaluation Results:**
  - Budget Overrun Model: **99.6% Accuracy**, **0.9958 Weighted F1-Score**.
  - Schedule Delay Model: **99.6% Accuracy**, **0.9958 Weighted F1-Score**.
- **Transparency Disclosure:** The user interface explicitly informs reviewers that model training was conducted on a simulated civil infrastructure benchmark dataset for FYP evaluation, and that the deterministic EVM baseline acts as the engineering ground truth.

### C. Construction Assistant Chatbot (`app/chatbot/`)
- Operates via **controlled intent mapping and parameterized database retrieval**.
- Resolves questions regarding:
  - Budget status and expenditure (*"What is the remaining budget for Karakoram Highway?"*)
  - Overdue schedule tasks (*"Which tasks are overdue?"*)
  - Material inventory and shortages (*"Which materials are below minimum stock?"*, *"How much cement do we have?"*)
  - Risk ratings (*"What is the risk level for Indus Highway?"*)
- **Security:** Completely eliminates SQL injection risks by preventing arbitrary LLM SQL generation.

---

## 8. Automated Test Results

The project includes an automated test suite verifying core calculations, authentication, risk logic, and chatbot safety. Run tests via:

```powershell
python -m pytest tests/ -v
```

**Verification Output:**
```text
============================= test session starts =============================
platform win32 -- Python 3.14.0, pytest-9.2.0, pluggy-1.7.0
rootdir: C:\Users\LAPTOPS HUB\Desktop\AI_Powered_Road_and_Dam_Contruction_Project

tests/test_auth_routes.py::test_password_hashing PASSED                  [  5%]
tests/test_auth_routes.py::test_login_and_session PASSED                 [ 11%]
tests/test_auth_routes.py::test_unauthenticated_redirect PASSED          [ 17%]
tests/test_auth_routes.py::test_role_based_restriction PASSED            [ 23%]
tests/test_calculations.py::test_budget_calculations PASSED              [ 29%]
tests/test_calculations.py::test_earned_value_metrics PASSED             [ 35%]
tests/test_calculations.py::test_inventory_stock_logic PASSED            [ 41%]
tests/test_chatbot.py::test_budget_inquiry PASSED                        [ 47%]
tests/test_chatbot.py::test_overdue_tasks_inquiry PASSED                 [ 52%]
tests/test_chatbot.py::test_low_stock_inquiry PASSED                     [ 58%]
tests/test_chatbot.py::test_specific_project_mention PASSED              [ 64%]
tests/test_chatbot.py::test_help_inquiry PASSED                          [ 70%]
tests/test_chatbot.py::test_fallback_out_of_scope PASSED                 [ 76%]
tests/test_chatbot.py::test_sql_injection_safety PASSED                  [ 82%]
tests/test_risk_engine.py::test_baseline_risk_calculation PASSED         [ 88%]
tests/test_risk_engine.py::test_delayed_project_risk_detection PASSED    [ 94%]
tests/test_risk_engine.py::test_ml_model_loading_and_inference PASSED    [100%]

============================= 17 passed in 18.88s =============================
```

---

## 9. Viva Demonstration Guide

When presenting this Final Year Project to your supervisor and external examiners, follow this walkthrough:

1. **Sign in as Admin:** Click the `admin` demo button on the login screen.
2. **Executive Dashboard:** Point out the real-time KPI cards, the focus project switcher, Chart.js visualizations, and the overdue tasks / low-stock alert badges.
3. **Projects Management:** Navigate to *Projects*. Filter by *Road* and *Dam*. Open `RD-2022-002` (Indus Highway) to show the Project Detail command center.
4. **WBS & Schedule Progress:** Update a task's progress percentage and show how the parent project's overall progress recalculates automatically.
5. **Budget & Expenses:** Record a new expense. Demonstrate how entering an expense that pushes utilization beyond 85% or 100% triggers automated warning badges.
6. **Material Inventory:** Go to *Material Inventory*. Show the low-stock alert for Ordinary Portland Cement. Click *Movement* to record a *Stock In* delivery and show the alert clearing.
7. **AI Risk Prediction:** Open the *AI Risk Prediction* module. Present the 3x3 Risk Matrix, the scikit-learn model evaluation metrics card, and open the single-project assessment for Indus Highway to highlight the side-by-side comparison between the EVM baseline factors and the Random Forest classification.
8. **Construction Assistant Chatbot:** Open the floating chatbot widget or the full Chatbot page. Click prompt chips such as *"What is the remaining budget?"* or type *"Which tasks are overdue?"* to showcase controlled, parameterized database retrieval.
9. **Reports & Exports:** Open *Reports & Data Exports*. Generate the *Project Executive Dossier* and click *Print / Save as PDF*. Export a CSV spreadsheet and show it opening cleanly in Excel.

---

## 10. Known Limitations

In accordance with Section 5.2 and Section 15 of the approved project proposal:
- The system is an academic software management prototype; it does not directly control physical site machinery or interface with hydrological IoT sensors.
- Machine learning risk predictions are trained on synthetic benchmark indicators simulating civil engineering project dynamics. Predictions serve as decision-support indicators for review by responsible project engineers.
- Chatbot capabilities are bounded to verified queries regarding project data, preventing unauthorized arbitrary SQL execution.

---

## 11. Author & Acknowledgments

* **Student Developer:** Zimran Ahmad (BS Computer Science)
* **Institution:** Government Postgraduate College Landikotal / University of Peshawar
* **Academic Year:** 2026
