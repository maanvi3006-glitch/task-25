# PlaceMux — Go-Live Launch Monitoring Dashboard

A production-style Python analytics system that simulates how executives
monitor a marketplace platform's **launch health in real time**: user
activity, revenue, marketplace throughput (jobs/applications/interviews/
offers), and platform stability — with automatic alerting when any KPI
moves outside a healthy range.

Built for the PlaceMux Industry Immersion Project, Task 25 — "Go-Live:
Launch Monitoring."

---

## 1. Project Overview

The system simulates a placement marketplace (companies hiring students
through jobs, applications, interviews and offers) that has just gone
live, and gives executives a single dashboard to answer: **"Is the launch
healthy right now?"**

It does this with:
- A realistic, referentially-clean SQLite database
- A Faker-based generator that produces production-scale data with a
  built-in growth trend, weekday/weekend seasonality, and a handful of
  **deliberately injected incidents** (a revenue dip, a login-failure
  spike, an applications dip, a late-window drop in offer acceptance) so
  the alert engine has real anomalies to catch out of the box
- A reusable KPI calculation engine (`metrics_engine.py`)
- A rule-based alert engine (`alerts.py`)
- A Streamlit + Plotly executive dashboard (`dashboard.py`)

## 2. Architecture

```
                ┌─────────────────┐
                │ create_database │  → builds SQLite schema (10 tables)
                └────────┬────────┘
                         │
                ┌────────▼────────┐
                │  generate_data   │  → Faker + NumPy → CSVs in data/
                └────────┬────────┘
                         │
                ┌────────▼────────┐
                │    load_data     │  → CSVs → SQLite + validation.py
                └────────┬────────┘
                         │
        ┌────────────────┼─────────────────┐
        │                │                  │
┌───────▼──────┐  ┌───────▼───────┐  ┌───────▼──────┐
│metrics_engine │  │    alerts      │  │  validation   │
│ (KPI queries) │  │ (threshold /   │  │ (data quality)│
│               │  │  anomaly rules)│  │               │
└───────┬──────┘  └───────┬───────┘  └──────────────┘
        │                 │
        └────────┬────────┘
                 │
          ┌───────▼───────┐
          │  dashboard.py  │  → Streamlit UI (filters, KPI cards,
          │                │     health score, alerts, charts,
          │                │     leaderboards)
          └───────────────┘
```

`config.py` and `utils.py` are shared across every module: `config.py`
holds every constant (paths, data volumes, thresholds, health-score
weights); `utils.py` centralizes the SQLite connection handling and small
math helpers (`pct_change`, `safe_divide`, `clamp`) so every KPI function
computes percentages and rates the same way.

## 3. Folder Structure

```
placemux_launch_monitor/
│
├── create_database.py    # Builds the SQLite schema
├── generate_data.py       # Faker-based data generation → data/*.csv
├── load_data.py            # Loads CSVs into SQLite + runs validation
├── metrics_engine.py       # All KPI calculation functions
├── alerts.py                # Threshold/anomaly alert engine
├── validation.py            # Data-quality checks
├── config.py                 # Central configuration & thresholds
├── utils.py                   # Shared DB / math helpers
├── dashboard.py               # Streamlit executive dashboard
├── requirements.txt
├── README.md
├── SCHEMA.md
├── placemux.db                # Generated after running the pipeline
│
├── data/                       # Generated CSVs (companies, students, jobs, ...)
│
└── docs/
    ├── ER_Diagram.png          # (add your own export, see Section 8)
    ├── Dashboard_Screenshots/  # (add your own screenshots, see Section 8)
    └── Project_Report.pdf      # (optional write-up)
```

## 4. Installation

Requires Python 3.10+ (developed and tested on 3.12).

```bash
cd placemux_launch_monitor
pip install -r requirements.txt
```

## 5. Dependencies

| Library | Purpose |
|---|---|
| pandas | data wrangling, SQL result frames |
| numpy | random sampling / distributions for the data generator |
| Faker | realistic names, companies, cities, etc. |
| streamlit | the dashboard web app |
| plotly | interactive charts (line, bar, funnel, heatmap, pie) |
| SQLite (stdlib `sqlite3`) | the database engine — no separate install needed |

## 6. How to Run

Run these four steps in order from inside `placemux_launch_monitor/`:

```bash
# 1. Create the database schema
python create_database.py

# 2. Generate realistic fake data (CSV files in data/)
python generate_data.py

# 3. Load the CSVs into SQLite + run data-quality validation
python load_data.py

# 4. Launch the dashboard
streamlit run dashboard.py
```

The dashboard opens at `http://localhost:8501`.

To regenerate everything from a clean slate, just re-run steps 1–3 — both
`create_database.py` and `load_data.py` drop/replace existing tables, so
it's safe to re-run any time.

### Re-running data generation only

If you just want a fresh dataset (new random seed, different day), edit
`RANDOM_SEED` in `config.py` and re-run steps 2–3.

## 7. Dashboard Walkthrough

- **Sidebar Filters** — date range, company, industry, college, branch,
  job role, subscription plan, plus a manual "Refresh Now" button and an
  optional auto-refresh toggle (default interval: 30 seconds, configurable
  in the sidebar or via `AUTO_REFRESH_SECONDS` in `config.py`).
- **Executive Summary** — KPI cards for Total Users, Total Companies, Jobs
  Posted, Applications, Revenue, and 7-day Active Users, plus the
  **Launch Health Score** (0–100, weighted 30% User Activity / 30% Revenue
  / 20% Job Activity / 20% Platform Stability) labeled Excellent / Good /
  Average / Critical.
- **Alert System** — red/amber warning boxes for any KPI that has breached
  its threshold today (revenue drop, DAU drop, failed-login spike,
  applications decline, interview-completion drop, payment-failure spike,
  offer-acceptance drop). The bundled dataset has several of these
  triggered by design so you can see the alert system working immediately.
- **Launch Trends** — tabbed Plotly charts: DAU trend, revenue trend,
  login success/failure trend, job-posting trend, applications trend,
  interview funnel, offer-status breakdown, platform growth trend, and an
  hour-by-day-of-week activity heatmap.
- **Analytics & Leaderboards** — top growing companies, most active
  colleges, highest-hiring companies, best-performing industries, revenue
  leaderboard, and recent platform (ops) events.

## 8. Example Screenshots

Screenshots aren't bundled in this repo — after running the dashboard,
save your own into `docs/Dashboard_Screenshots/` (e.g. `executive_summary.png`,
`alerts.png`, `trends.png`) and reference them here for your submission.
Similarly, `docs/ER_Diagram.png` is a placeholder for an entity-relationship
diagram you can export from a tool like dbdiagram.io using the tables
described in `SCHEMA.md`.

## 9. Future Improvements

- Swap SQLite for Postgres and add a lightweight ingestion API so the
  dashboard reflects genuinely live production events rather than a
  static Faker snapshot.
- Add authentication/role-based views (exec vs. ops vs. finance).
- Persist alert history to a table so past incidents can be reviewed on a
  timeline instead of only showing what's active right now.
- Add anomaly detection based on rolling z-scores instead of fixed
  percentage thresholds, for KPIs with high natural variance.
- Export the Executive Summary + Alerts as a scheduled PDF/email digest.

## 10. Data Note

All companies, students, colleges, jobs, and financial figures are
synthetic, generated with Faker/NumPy for demonstration purposes only —
no real user, company, or transaction data is used anywhere in this
project.
"# task-25" 
