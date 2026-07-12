"""
generate_data.py
=================
Generates production-scale, realistic fake data for the PlaceMux platform
using Faker + NumPy, and writes each table out as a CSV under data/.

Design notes
------------
- All entities are generated in dependency order (Companies/Students first,
  then Jobs -> Applications -> Interviews -> Offers) so foreign keys are
  always valid.
- Timestamps are spread over LAUNCH_WINDOW_DAYS days ending "today", with a
  mild upward growth trend plus day-of-week seasonality (weekdays busier
  than weekends) so the dashboard's trend charts look like a real launch
  ramping up rather than flat random noise.
- A handful of deliberate "incident days" are injected (a revenue dip, a
  login-failure spike, an applications dip) so the Alert System in
  alerts.py has real anomalies to detect out of the box.

Run:
    python generate_data.py
"""

import numpy as np
import pandas as pd
from faker import Faker
from datetime import datetime, timedelta

import config as cfg

fake = Faker()
Faker.seed(cfg.RANDOM_SEED)
np.random.seed(cfg.RANDOM_SEED)

LAUNCH_END = datetime.now()
LAUNCH_START = LAUNCH_END - timedelta(days=cfg.LAUNCH_WINDOW_DAYS)

# Days (relative to LAUNCH_START) that simulate real incidents for the
# alert engine to catch. Picked inside the last 2 weeks of the window.
INCIDENT_DAY_REVENUE_DROP = cfg.LAUNCH_WINDOW_DAYS - 10
INCIDENT_DAY_LOGIN_SPIKE = cfg.LAUNCH_WINDOW_DAYS - 6
INCIDENT_DAY_APPLICATIONS_DIP = cfg.LAUNCH_WINDOW_DAYS - 3


def _growth_weight(day_index: int, total_days: int) -> float:
    """
    Returns a multiplier >0 that grows mildly over the launch window to
    simulate ramping adoption, modulated by a weekday/weekend cycle.
    """
    progress = day_index / max(total_days, 1)
    growth = 0.6 + 0.8 * progress  # ramps from 0.6x to 1.4x over the window
    date = LAUNCH_START + timedelta(days=day_index)
    weekday_factor = 1.15 if date.weekday() < 5 else 0.7
    return growth * weekday_factor


def _random_datetime_in_window(day_index: int) -> datetime:
    base_date = LAUNCH_START + timedelta(days=day_index)
    seconds_offset = np.random.randint(0, 24 * 3600)
    return base_date + timedelta(seconds=int(seconds_offset))


def _weighted_day_indices(n: int, total_days: int) -> np.ndarray:
    """Sample `n` day-indices in [0, total_days] weighted by growth curve."""
    weights = np.array([_growth_weight(d, total_days) for d in range(total_days + 1)])
    weights = weights / weights.sum()
    return np.random.choice(np.arange(total_days + 1), size=n, p=weights)


# ---------------------------------------------------------------------
# Companies
# ---------------------------------------------------------------------
def generate_companies() -> pd.DataFrame:
    day_idx = _weighted_day_indices(cfg.NUM_COMPANIES, cfg.LAUNCH_WINDOW_DAYS)
    rows = []
    for i in range(1, cfg.NUM_COMPANIES + 1):
        reg_dt = _random_datetime_in_window(int(day_idx[i - 1]))
        rows.append({
            "company_id": i,
            "company_name": fake.unique.company(),
            "industry": np.random.choice(cfg.INDUSTRIES),
            "location": fake.city(),
            "subscription_plan": np.random.choice(
                cfg.SUBSCRIPTION_PLANS, p=[0.35, 0.30, 0.25, 0.10]
            ),
            "registered_date": reg_dt.strftime("%Y-%m-%d %H:%M:%S"),
        })
    return pd.DataFrame(rows)


# ---------------------------------------------------------------------
# Students
# ---------------------------------------------------------------------
def generate_students() -> pd.DataFrame:
    day_idx = _weighted_day_indices(cfg.NUM_STUDENTS, cfg.LAUNCH_WINDOW_DAYS)
    rows = []
    for i in range(1, cfg.NUM_STUDENTS + 1):
        reg_dt = _random_datetime_in_window(int(day_idx[i - 1]))
        rows.append({
            "student_id": i,
            "college": np.random.choice(cfg.COLLEGES),
            "branch": np.random.choice(cfg.BRANCHES),
            "graduation_year": int(np.random.choice([2025, 2026, 2027, 2028])),
            "profile_completion": int(np.clip(np.random.normal(75, 18), 5, 100)),
            "registered_date": reg_dt.strftime("%Y-%m-%d %H:%M:%S"),
        })
    return pd.DataFrame(rows)


# ---------------------------------------------------------------------
# Jobs
# ---------------------------------------------------------------------
def generate_jobs(company_ids: np.ndarray) -> pd.DataFrame:
    day_idx = _weighted_day_indices(cfg.NUM_JOBS, cfg.LAUNCH_WINDOW_DAYS)
    rows = []
    for i in range(1, cfg.NUM_JOBS + 1):
        posted_dt = _random_datetime_in_window(int(day_idx[i - 1]))
        rows.append({
            "job_id": i,
            "company_id": int(np.random.choice(company_ids)),
            "role": np.random.choice(cfg.JOB_ROLES),
            "package": round(float(np.random.uniform(3.5, 45.0)), 2),
            "posted_date": posted_dt.strftime("%Y-%m-%d %H:%M:%S"),
            "status": np.random.choice(cfg.JOB_STATUSES, p=[0.55, 0.35, 0.10]),
        })
    return pd.DataFrame(rows)


# ---------------------------------------------------------------------
# Applications  (with an injected dip on INCIDENT_DAY_APPLICATIONS_DIP)
# ---------------------------------------------------------------------
def generate_applications(job_ids: np.ndarray, student_ids: np.ndarray) -> pd.DataFrame:
    day_idx = _weighted_day_indices(cfg.NUM_APPLICATIONS, cfg.LAUNCH_WINDOW_DAYS)

    # Suppress ~55% of the applications that would have landed on the
    # incident day, redistributing them a day earlier -> visible dip.
    mask = day_idx == INCIDENT_DAY_APPLICATIONS_DIP
    suppress = np.random.rand(len(day_idx)) < 0.55
    day_idx[mask & suppress] = INCIDENT_DAY_APPLICATIONS_DIP - 1

    rows = []
    for i in range(1, cfg.NUM_APPLICATIONS + 1):
        applied_dt = _random_datetime_in_window(int(day_idx[i - 1]))
        rows.append({
            "application_id": i,
            "job_id": int(np.random.choice(job_ids)),
            "student_id": int(np.random.choice(student_ids)),
            "applied_date": applied_dt.strftime("%Y-%m-%d %H:%M:%S"),
            "status": np.random.choice(
                cfg.APPLICATION_STATUSES, p=[0.30, 0.25, 0.25, 0.15, 0.05]
            ),
        })
    return pd.DataFrame(rows)


# ---------------------------------------------------------------------
# Interviews
# ---------------------------------------------------------------------
def generate_interviews(applications_df: pd.DataFrame) -> pd.DataFrame:
    eligible = applications_df[
        applications_df["status"].isin(["Shortlisted", "Selected", "Rejected"])
    ]
    n = min(cfg.NUM_INTERVIEWS, len(eligible))
    sampled = eligible.sample(n=n, random_state=cfg.RANDOM_SEED, replace=False)

    rows = []
    for i, (_, app) in enumerate(sampled.iterrows(), start=1):
        applied_dt = datetime.strptime(app["applied_date"], "%Y-%m-%d %H:%M:%S")
        interview_dt = applied_dt + timedelta(days=int(np.random.randint(1, 10)))
        interview_dt = min(interview_dt, LAUNCH_END)
        rows.append({
            "interview_id": i,
            "application_id": int(app["application_id"]),
            "interview_date": interview_dt.strftime("%Y-%m-%d %H:%M:%S"),
            "result": np.random.choice(
                cfg.INTERVIEW_RESULTS, p=[0.35, 0.40, 0.15, 0.10]
            ),
        })
    return pd.DataFrame(rows)


# ---------------------------------------------------------------------
# Offers  (with an injected acceptance-rate drop in the last week)
# ---------------------------------------------------------------------
def generate_offers(interviews_df: pd.DataFrame) -> pd.DataFrame:
    eligible = interviews_df[interviews_df["result"] == "Selected"]
    n = min(cfg.NUM_OFFERS, len(eligible))
    if n < cfg.NUM_OFFERS:
        # top up with a few more interviews if "Selected" pool is short
        extra_pool = interviews_df.drop(eligible.index)
        extra_needed = cfg.NUM_OFFERS - n
        extra = extra_pool.sample(
            n=min(extra_needed, len(extra_pool)), random_state=cfg.RANDOM_SEED
        )
        eligible = pd.concat([eligible, extra])
        n = len(eligible)

    sampled = eligible.sample(n=n, random_state=cfg.RANDOM_SEED, replace=False)

    rows = []
    for i, (_, interview) in enumerate(sampled.iterrows(), start=1):
        interview_dt = datetime.strptime(interview["interview_date"], "%Y-%m-%d %H:%M:%S")
        offer_dt = interview_dt + timedelta(days=int(np.random.randint(1, 5)))
        offer_dt = min(offer_dt, LAUNCH_END)

        days_from_start = (offer_dt - LAUNCH_START).days
        # Depress acceptance probability in the final week to create a
        # realistic "offer acceptance rate dropped" alert.
        if days_from_start >= cfg.LAUNCH_WINDOW_DAYS - 7:
            probs = [0.45, 0.35, 0.15, 0.05]  # Released, Accepted, Declined, Withdrawn
        else:
            probs = [0.30, 0.55, 0.10, 0.05]

        rows.append({
            "offer_id": i,
            "interview_id": int(interview["interview_id"]),
            "offer_status": np.random.choice(cfg.OFFER_STATUSES, p=probs),
            "offer_date": offer_dt.strftime("%Y-%m-%d %H:%M:%S"),
        })
    return pd.DataFrame(rows)


# ---------------------------------------------------------------------
# Payments  (with an injected revenue dip + failure spike)
# ---------------------------------------------------------------------
def generate_payments(company_ids: np.ndarray) -> pd.DataFrame:
    day_idx = _weighted_day_indices(cfg.NUM_PAYMENTS, cfg.LAUNCH_WINDOW_DAYS)

    # Suppress ~60% of payments that would land on the revenue-drop day.
    mask = day_idx == INCIDENT_DAY_REVENUE_DROP
    suppress = np.random.rand(len(day_idx)) < 0.60
    day_idx[mask & suppress] = INCIDENT_DAY_REVENUE_DROP - 2

    rows = []
    for i in range(1, cfg.NUM_PAYMENTS + 1):
        pay_dt = _random_datetime_in_window(int(day_idx[i - 1]))
        days_from_start = (pay_dt - LAUNCH_START).days
        fail_rate = cfg.PAYMENT_FAILURE_BASE_RATE
        if days_from_start == INCIDENT_DAY_REVENUE_DROP:
            fail_rate = 0.35  # payment failure spike on the incident day
        status = np.random.choice(
            ["Success", "Failed"], p=[1 - fail_rate, fail_rate]
        )
        amount = round(float(np.random.uniform(5000, 250000)), 2)
        rows.append({
            "payment_id": i,
            "company_id": int(np.random.choice(company_ids)),
            "amount": amount if status == "Success" else 0.0,
            "payment_date": pay_dt.strftime("%Y-%m-%d %H:%M:%S"),
            "payment_status": status,
        })
    return pd.DataFrame(rows)


# ---------------------------------------------------------------------
# Login Events  (with an injected failed-login spike)
# ---------------------------------------------------------------------
def generate_login_events() -> pd.DataFrame:
    day_idx = _weighted_day_indices(cfg.NUM_LOGIN_EVENTS, cfg.LAUNCH_WINDOW_DAYS)
    rows = []
    for i in range(1, cfg.NUM_LOGIN_EVENTS + 1):
        d = int(day_idx[i - 1])
        login_dt = _random_datetime_in_window(d)
        fail_rate = cfg.LOGIN_FAILURE_BASE_RATE
        if d == INCIDENT_DAY_LOGIN_SPIKE:
            fail_rate = 0.45  # security/outage style spike
        success = np.random.choice([1, 0], p=[1 - fail_rate, fail_rate])
        rows.append({
            "login_id": i,
            "user_type": np.random.choice(cfg.USER_TYPES, p=[0.7, 0.25, 0.05]),
            "login_time": login_dt.strftime("%Y-%m-%d %H:%M:%S"),
            "success": int(success),
        })
    return pd.DataFrame(rows)


# ---------------------------------------------------------------------
# Activity Logs
# ---------------------------------------------------------------------
def generate_activity_logs() -> pd.DataFrame:
    day_idx = _weighted_day_indices(cfg.NUM_ACTIVITY_LOGS, cfg.LAUNCH_WINDOW_DAYS)
    rows = []
    for i in range(1, cfg.NUM_ACTIVITY_LOGS + 1):
        ts = _random_datetime_in_window(int(day_idx[i - 1]))
        rows.append({
            "activity_id": i,
            "activity_type": np.random.choice(cfg.ACTIVITY_TYPES),
            "timestamp": ts.strftime("%Y-%m-%d %H:%M:%S"),
        })
    return pd.DataFrame(rows)


# ---------------------------------------------------------------------
# Launch Events (ops/system metrics)
# ---------------------------------------------------------------------
def generate_launch_events() -> pd.DataFrame:
    day_idx = _weighted_day_indices(cfg.NUM_LAUNCH_EVENTS, cfg.LAUNCH_WINDOW_DAYS)
    rows = []
    metric_ranges = {
        "api_latency_ms": (80, 420),
        "server_uptime_pct": (97.0, 100.0),
        "error_rate_pct": (0.1, 4.5),
        "concurrent_users": (50, 3000),
        "cache_hit_ratio": (0.70, 0.99),
        "queue_depth": (0, 150),
        "db_connections": (10, 400),
        "cpu_utilization_pct": (15, 92),
        "memory_utilization_pct": (20, 88),
    }
    for i in range(1, cfg.NUM_LAUNCH_EVENTS + 1):
        d = int(day_idx[i - 1])
        ts = _random_datetime_in_window(d)
        metric = np.random.choice(cfg.LAUNCH_METRIC_NAMES)
        low, high = metric_ranges[metric]
        value = float(np.random.uniform(low, high))
        # Degrade stability metrics on the login-spike incident day.
        if d == INCIDENT_DAY_LOGIN_SPIKE and metric in (
            "error_rate_pct", "api_latency_ms", "cpu_utilization_pct"
        ):
            value *= 1.8
        rows.append({
            "event_id": i,
            "metric_name": metric,
            "metric_value": round(value, 3),
            "event_time": ts.strftime("%Y-%m-%d %H:%M:%S"),
        })
    return pd.DataFrame(rows)


def main():
    print("Generating PlaceMux launch data ...")

    companies_df = generate_companies()
    companies_df.to_csv(cfg.DATA_DIR / "companies.csv", index=False)
    print(f"  companies.csv        -> {len(companies_df):,} rows")

    students_df = generate_students()
    students_df.to_csv(cfg.DATA_DIR / "students.csv", index=False)
    print(f"  students.csv         -> {len(students_df):,} rows")

    jobs_df = generate_jobs(companies_df["company_id"].values)
    jobs_df.to_csv(cfg.DATA_DIR / "jobs.csv", index=False)
    print(f"  jobs.csv             -> {len(jobs_df):,} rows")

    applications_df = generate_applications(
        jobs_df["job_id"].values, students_df["student_id"].values
    )
    applications_df.to_csv(cfg.DATA_DIR / "applications.csv", index=False)
    print(f"  applications.csv     -> {len(applications_df):,} rows")

    interviews_df = generate_interviews(applications_df)
    interviews_df.to_csv(cfg.DATA_DIR / "interviews.csv", index=False)
    print(f"  interviews.csv       -> {len(interviews_df):,} rows")

    offers_df = generate_offers(interviews_df)
    offers_df.to_csv(cfg.DATA_DIR / "offers.csv", index=False)
    print(f"  offers.csv           -> {len(offers_df):,} rows")

    payments_df = generate_payments(companies_df["company_id"].values)
    payments_df.to_csv(cfg.DATA_DIR / "payments.csv", index=False)
    print(f"  payments.csv         -> {len(payments_df):,} rows")

    login_events_df = generate_login_events()
    login_events_df.to_csv(cfg.DATA_DIR / "login_events.csv", index=False)
    print(f"  login_events.csv     -> {len(login_events_df):,} rows")

    activity_logs_df = generate_activity_logs()
    activity_logs_df.to_csv(cfg.DATA_DIR / "activity_logs.csv", index=False)
    print(f"  activity_logs.csv    -> {len(activity_logs_df):,} rows")

    launch_events_df = generate_launch_events()
    launch_events_df.to_csv(cfg.DATA_DIR / "launch_events.csv", index=False)
    print(f"  launch_events.csv    -> {len(launch_events_df):,} rows")

    print("\nAll CSV files generated successfully in ./data/")
    print(f"Simulated launch window: {LAUNCH_START.date()} to {LAUNCH_END.date()}")
    print("Injected incidents for the alert engine to detect:")
    print(f"  - Revenue/payment-failure dip around day {INCIDENT_DAY_REVENUE_DROP}")
    print(f"  - Login failure spike around day {INCIDENT_DAY_LOGIN_SPIKE}")
    print(f"  - Applications dip around day {INCIDENT_DAY_APPLICATIONS_DIP}")
    print(f"  - Offer acceptance rate drop in the final 7 days")


if __name__ == "__main__":
    main()
