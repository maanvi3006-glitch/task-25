"""
metrics_engine.py
==================
Reusable KPI calculation functions for the PlaceMux Launch Monitoring
Dashboard. Every function returns either a scalar (for a KPI card) or a
tidy pandas DataFrame (for a Plotly chart), and accepts an optional
`as_of` date so the same functions work for "today's snapshot" and for
historical trend charts.

Sections:
    1. User Activity        (DAU / WAU / MAU)
    2. Platform Growth       (new students / companies / jobs)
    3. Marketplace Health    (applications / interviews / offers / acceptance)
    4. Revenue               (daily / weekly / monthly)
    5. Engagement             (sessions, login success rate, active companies)
    6. Platform Stability    (error rate, failed logins, payment failures, db growth)
    7. Composite Launch Health Score
    8. Leaderboards / analytics tables for the dashboard's "Analytics" section
"""

from datetime import datetime, timedelta

import numpy as np
import pandas as pd

from config import HEALTH_WEIGHTS, HEALTH_BANDS
from utils import run_query, pct_change, safe_divide, clamp


def _as_of(date=None) -> datetime:
    return date or datetime.now()


# =======================================================================
# 1. USER ACTIVITY
# =======================================================================
def daily_active_users(date=None) -> int:
    """Distinct users (student/company/admin logins) active on a given day."""
    d = _as_of(date).strftime("%Y-%m-%d")
    df = run_query("""
        SELECT COUNT(*) AS n FROM login_events
        WHERE DATE(login_time) = ? AND success = 1
    """, (d,))
    return int(df["n"].iloc[0])


def weekly_active_users(date=None) -> int:
    end = _as_of(date)
    start = end - timedelta(days=6)
    df = run_query("""
        SELECT COUNT(*) AS n FROM login_events
        WHERE DATE(login_time) BETWEEN ? AND ? AND success = 1
    """, (start.strftime("%Y-%m-%d"), end.strftime("%Y-%m-%d")))
    return int(df["n"].iloc[0])


def monthly_active_users(date=None) -> int:
    end = _as_of(date)
    start = end - timedelta(days=29)
    df = run_query("""
        SELECT COUNT(*) AS n FROM login_events
        WHERE DATE(login_time) BETWEEN ? AND ? AND success = 1
    """, (start.strftime("%Y-%m-%d"), end.strftime("%Y-%m-%d")))
    return int(df["n"].iloc[0])


def daily_active_users_trend(days: int = 30) -> pd.DataFrame:
    """DAU for each of the last `days` days -> DataFrame(date, active_users)."""
    return run_query(f"""
        SELECT DATE(login_time) AS date, COUNT(*) AS active_users
        FROM login_events
        WHERE success = 1 AND DATE(login_time) >= DATE('now', '-{days} days')
        GROUP BY DATE(login_time)
        ORDER BY date
    """)


# =======================================================================
# 2. PLATFORM GROWTH
# =======================================================================
def new_student_registrations(date=None) -> int:
    d = _as_of(date).strftime("%Y-%m-%d")
    df = run_query(
        "SELECT COUNT(*) AS n FROM students WHERE DATE(registered_date) = ?", (d,)
    )
    return int(df["n"].iloc[0])


def new_company_registrations(date=None) -> int:
    d = _as_of(date).strftime("%Y-%m-%d")
    df = run_query(
        "SELECT COUNT(*) AS n FROM companies WHERE DATE(registered_date) = ?", (d,)
    )
    return int(df["n"].iloc[0])


def jobs_posted_today(date=None) -> int:
    d = _as_of(date).strftime("%Y-%m-%d")
    df = run_query(
        "SELECT COUNT(*) AS n FROM jobs WHERE DATE(posted_date) = ?", (d,)
    )
    return int(df["n"].iloc[0])


def platform_growth_trend(days: int = 30) -> pd.DataFrame:
    """Combined new-students + new-companies + jobs-posted trend."""
    students = run_query(f"""
        SELECT DATE(registered_date) AS date, COUNT(*) AS new_students
        FROM students WHERE DATE(registered_date) >= DATE('now', '-{days} days')
        GROUP BY DATE(registered_date)
    """)
    companies = run_query(f"""
        SELECT DATE(registered_date) AS date, COUNT(*) AS new_companies
        FROM companies WHERE DATE(registered_date) >= DATE('now', '-{days} days')
        GROUP BY DATE(registered_date)
    """)
    jobs = run_query(f"""
        SELECT DATE(posted_date) AS date, COUNT(*) AS jobs_posted
        FROM jobs WHERE DATE(posted_date) >= DATE('now', '-{days} days')
        GROUP BY DATE(posted_date)
    """)
    merged = students.merge(companies, on="date", how="outer").merge(jobs, on="date", how="outer")
    merged = merged.fillna(0).sort_values("date").reset_index(drop=True)
    for col in ["new_students", "new_companies", "jobs_posted"]:
        merged[col] = merged[col].astype(int)
    return merged


def job_posting_trend(days: int = 30) -> pd.DataFrame:
    return run_query(f"""
        SELECT DATE(posted_date) AS date, COUNT(*) AS jobs_posted
        FROM jobs
        WHERE DATE(posted_date) >= DATE('now', '-{days} days')
        GROUP BY DATE(posted_date)
        ORDER BY date
    """)


# =======================================================================
# 3. MARKETPLACE HEALTH
# =======================================================================
def applications_today(date=None) -> int:
    d = _as_of(date).strftime("%Y-%m-%d")
    df = run_query(
        "SELECT COUNT(*) AS n FROM applications WHERE DATE(applied_date) = ?", (d,)
    )
    return int(df["n"].iloc[0])


def interviews_scheduled(date=None) -> int:
    d = _as_of(date).strftime("%Y-%m-%d")
    df = run_query(
        "SELECT COUNT(*) AS n FROM interviews WHERE DATE(interview_date) = ?", (d,)
    )
    return int(df["n"].iloc[0])


def offers_released(date=None) -> int:
    d = _as_of(date).strftime("%Y-%m-%d")
    df = run_query(
        "SELECT COUNT(*) AS n FROM offers WHERE DATE(offer_date) = ?", (d,)
    )
    return int(df["n"].iloc[0])


def offer_acceptance_rate(date=None, window_days: int = 7) -> float:
    """% of offers accepted within a trailing window (more stable than single-day)."""
    end = _as_of(date)
    start = end - timedelta(days=window_days - 1)
    df = run_query("""
        SELECT offer_status, COUNT(*) AS n FROM offers
        WHERE DATE(offer_date) BETWEEN ? AND ?
        GROUP BY offer_status
    """, (start.strftime("%Y-%m-%d"), end.strftime("%Y-%m-%d")))
    total = df["n"].sum()
    accepted = df.loc[df["offer_status"] == "Accepted", "n"].sum() if not df.empty else 0
    return round(safe_divide(accepted, total) * 100, 2)


def applications_trend(days: int = 30) -> pd.DataFrame:
    return run_query(f"""
        SELECT DATE(applied_date) AS date, COUNT(*) AS applications
        FROM applications
        WHERE DATE(applied_date) >= DATE('now', '-{days} days')
        GROUP BY DATE(applied_date)
        ORDER BY date
    """)


def interview_funnel() -> pd.DataFrame:
    """Applications -> Interviews -> Selected -> Offered -> Accepted funnel."""
    total_apps = run_query("SELECT COUNT(*) AS n FROM applications")["n"].iloc[0]
    total_interviews = run_query("SELECT COUNT(*) AS n FROM interviews")["n"].iloc[0]
    selected = run_query(
        "SELECT COUNT(*) AS n FROM interviews WHERE result = 'Selected'"
    )["n"].iloc[0]
    offered = run_query("SELECT COUNT(*) AS n FROM offers")["n"].iloc[0]
    accepted = run_query(
        "SELECT COUNT(*) AS n FROM offers WHERE offer_status = 'Accepted'"
    )["n"].iloc[0]
    return pd.DataFrame({
        "stage": ["Applications", "Interviews", "Selected", "Offers", "Accepted"],
        "count": [int(total_apps), int(total_interviews), int(selected),
                  int(offered), int(accepted)],
    })


def offer_funnel() -> pd.DataFrame:
    df = run_query("""
        SELECT offer_status, COUNT(*) AS n FROM offers GROUP BY offer_status
    """)
    return df.rename(columns={"offer_status": "stage", "n": "count"})


# =======================================================================
# 4. REVENUE
# =======================================================================
def _revenue_between(start: datetime, end: datetime) -> float:
    df = run_query("""
        SELECT COALESCE(SUM(amount), 0) AS total FROM payments
        WHERE DATE(payment_date) BETWEEN ? AND ? AND payment_status = 'Success'
    """, (start.strftime("%Y-%m-%d"), end.strftime("%Y-%m-%d")))
    return float(df["total"].iloc[0])


def daily_revenue(date=None) -> float:
    d = _as_of(date)
    return _revenue_between(d, d)


def weekly_revenue(date=None) -> float:
    end = _as_of(date)
    start = end - timedelta(days=6)
    return _revenue_between(start, end)


def monthly_revenue(date=None) -> float:
    end = _as_of(date)
    start = end - timedelta(days=29)
    return _revenue_between(start, end)


def revenue_trend(days: int = 30) -> pd.DataFrame:
    return run_query(f"""
        SELECT DATE(payment_date) AS date, COALESCE(SUM(amount), 0) AS revenue
        FROM payments
        WHERE DATE(payment_date) >= DATE('now', '-{days} days') AND payment_status = 'Success'
        GROUP BY DATE(payment_date)
        ORDER BY date
    """)


# =======================================================================
# 5. ENGAGEMENT
# =======================================================================
def average_session_count(days: int = 7) -> float:
    """Average activity-log events per active day (proxy for session count)."""
    df = run_query(f"""
        SELECT DATE(timestamp) AS date, COUNT(*) AS n
        FROM activity_logs
        WHERE DATE(timestamp) >= DATE('now', '-{days} days')
        GROUP BY DATE(timestamp)
    """)
    if df.empty:
        return 0.0
    return round(float(df["n"].mean()), 2)


def login_success_rate(date=None, window_days: int = 7) -> float:
    end = _as_of(date)
    start = end - timedelta(days=window_days - 1)
    df = run_query("""
        SELECT success, COUNT(*) AS n FROM login_events
        WHERE DATE(login_time) BETWEEN ? AND ?
        GROUP BY success
    """, (start.strftime("%Y-%m-%d"), end.strftime("%Y-%m-%d")))
    total = df["n"].sum()
    success = df.loc[df["success"] == 1, "n"].sum() if not df.empty else 0
    return round(safe_divide(success, total) * 100, 2)


def active_companies(days: int = 7) -> int:
    """Companies that posted a job or made a payment in the trailing window."""
    df = run_query(f"""
        SELECT COUNT(DISTINCT company_id) AS n FROM (
            SELECT company_id FROM jobs WHERE DATE(posted_date) >= DATE('now', '-{days} days')
            UNION
            SELECT company_id FROM payments WHERE DATE(payment_date) >= DATE('now', '-{days} days')
        )
    """)
    return int(df["n"].iloc[0])


def login_trend(days: int = 30) -> pd.DataFrame:
    return run_query(f"""
        SELECT DATE(login_time) AS date,
               SUM(CASE WHEN success = 1 THEN 1 ELSE 0 END) AS successful_logins,
               SUM(CASE WHEN success = 0 THEN 1 ELSE 0 END) AS failed_logins
        FROM login_events
        WHERE DATE(login_time) >= DATE('now', '-{days} days')
        GROUP BY DATE(login_time)
        ORDER BY date
    """)


def activity_heatmap_data(days: int = 30) -> pd.DataFrame:
    """Activity count by day-of-week x hour-of-day, for a Plotly heatmap."""
    df = run_query(f"""
        SELECT timestamp FROM activity_logs
        WHERE DATE(timestamp) >= DATE('now', '-{days} days')
    """)
    if df.empty:
        return pd.DataFrame(columns=["day_of_week", "hour", "count"])
    ts = pd.to_datetime(df["timestamp"])
    out = pd.DataFrame({
        "day_of_week": ts.dt.day_name(),
        "hour": ts.dt.hour,
    })
    grouped = out.groupby(["day_of_week", "hour"]).size().reset_index(name="count")
    return grouped


# =======================================================================
# 6. PLATFORM STABILITY
# =======================================================================
def error_rate_today(date=None) -> float:
    """Average of the error_rate_pct launch-event metric for the day."""
    d = _as_of(date).strftime("%Y-%m-%d")
    df = run_query("""
        SELECT AVG(metric_value) AS avg_val FROM launch_events
        WHERE metric_name = 'error_rate_pct' AND DATE(event_time) = ?
    """, (d,))
    val = df["avg_val"].iloc[0]
    return round(float(val), 2) if val is not None else 0.0


def failed_logins_today(date=None) -> int:
    d = _as_of(date).strftime("%Y-%m-%d")
    df = run_query("""
        SELECT COUNT(*) AS n FROM login_events
        WHERE success = 0 AND DATE(login_time) = ?
    """, (d,))
    return int(df["n"].iloc[0])


def payment_failures_today(date=None) -> int:
    d = _as_of(date).strftime("%Y-%m-%d")
    df = run_query("""
        SELECT COUNT(*) AS n FROM payments
        WHERE payment_status = 'Failed' AND DATE(payment_date) = ?
    """, (d,))
    return int(df["n"].iloc[0])


def payment_failure_rate(date=None, window_days: int = 7) -> float:
    end = _as_of(date)
    start = end - timedelta(days=window_days - 1)
    df = run_query("""
        SELECT payment_status, COUNT(*) AS n FROM payments
        WHERE DATE(payment_date) BETWEEN ? AND ?
        GROUP BY payment_status
    """, (start.strftime("%Y-%m-%d"), end.strftime("%Y-%m-%d")))
    total = df["n"].sum()
    failed = df.loc[df["payment_status"] == "Failed", "n"].sum() if not df.empty else 0
    return round(safe_divide(failed, total) * 100, 2)


def database_growth(days: int = 30) -> pd.DataFrame:
    """Cumulative row-count growth across the main entity tables, as a proxy
    for overall database growth during the launch window."""
    tables_dates = {
        "companies": "registered_date",
        "students": "registered_date",
        "jobs": "posted_date",
        "applications": "applied_date",
    }
    frames = []
    for table, col in tables_dates.items():
        df = run_query(f"""
            SELECT DATE({col}) AS date, COUNT(*) AS n
            FROM {table}
            WHERE DATE({col}) >= DATE('now', '-{days} days')
            GROUP BY DATE({col})
            ORDER BY date
        """)
        df["table"] = table
        df["cumulative_rows"] = df["n"].cumsum()
        frames.append(df)
    return pd.concat(frames, ignore_index=True) if frames else pd.DataFrame()


def platform_stability_score(date=None) -> float:
    """0-100 composite stability score from error rate + failed logins + payment failures."""
    err = error_rate_today(date)
    fails = failed_logins_today(date)
    pay_fail_rate = payment_failure_rate(date, window_days=1)

    err_score = clamp(100 - err * 10)          # 0% error -> 100, 10% error -> 0
    login_score = clamp(100 - fails / 5)        # every 5 failed logins costs 1 point
    pay_score = clamp(100 - pay_fail_rate * 4)  # 0% failures -> 100, 25% -> 0

    return round((err_score + login_score + pay_score) / 3, 2)


# =======================================================================
# 7. COMPOSITE LAUNCH HEALTH SCORE
# =======================================================================
def launch_health_score(date=None) -> dict:
    """
    Composite health score (0-100) using the weights defined in config.py:
        30% User Activity, 30% Revenue, 20% Job Activity, 20% Platform Stability

    Each component is normalized against its trailing-7-day average so the
    score reflects "how today compares to the recent baseline" rather than
    an arbitrary fixed target.
    """
    d = _as_of(date)
    baseline_start = d - timedelta(days=8)
    baseline_end = d - timedelta(days=1)

    # --- User activity component ---
    dau_today = daily_active_users(d)
    baseline_dau = run_query("""
        SELECT AVG(daily) AS avg_dau FROM (
            SELECT DATE(login_time) AS day, COUNT(*) AS daily
            FROM login_events WHERE success = 1
            AND DATE(login_time) BETWEEN ? AND ?
            GROUP BY DATE(login_time)
        )
    """, (baseline_start.strftime("%Y-%m-%d"), baseline_end.strftime("%Y-%m-%d")))["avg_dau"].iloc[0] or 0
    user_activity_score = clamp(safe_divide(dau_today, baseline_dau) * 100) if baseline_dau else 70.0

    # --- Revenue component ---
    rev_today = daily_revenue(d)
    baseline_rev = run_query("""
        SELECT AVG(daily) AS avg_rev FROM (
            SELECT DATE(payment_date) AS day, SUM(amount) AS daily
            FROM payments WHERE payment_status = 'Success'
            AND DATE(payment_date) BETWEEN ? AND ?
            GROUP BY DATE(payment_date)
        )
    """, (baseline_start.strftime("%Y-%m-%d"), baseline_end.strftime("%Y-%m-%d")))["avg_rev"].iloc[0] or 0
    revenue_score = clamp(safe_divide(rev_today, baseline_rev) * 100) if baseline_rev else 70.0

    # --- Job activity component ---
    jobs_today = jobs_posted_today(d)
    baseline_jobs = run_query("""
        SELECT AVG(daily) AS avg_jobs FROM (
            SELECT DATE(posted_date) AS day, COUNT(*) AS daily
            FROM jobs WHERE DATE(posted_date) BETWEEN ? AND ?
            GROUP BY DATE(posted_date)
        )
    """, (baseline_start.strftime("%Y-%m-%d"), baseline_end.strftime("%Y-%m-%d")))["avg_jobs"].iloc[0] or 0
    job_activity_score = clamp(safe_divide(jobs_today, baseline_jobs) * 100) if baseline_jobs else 70.0

    # --- Platform stability component ---
    stability_score = platform_stability_score(d)

    weighted = (
        user_activity_score * HEALTH_WEIGHTS["user_activity"]
        + revenue_score * HEALTH_WEIGHTS["revenue"]
        + job_activity_score * HEALTH_WEIGHTS["job_activity"]
        + stability_score * HEALTH_WEIGHTS["platform_stability"]
    )
    weighted = round(clamp(weighted), 2)

    label = "Critical"
    for low, high, name in HEALTH_BANDS:
        if low <= weighted <= high:
            label = name
            break

    return {
        "score": weighted,
        "label": label,
        "components": {
            "user_activity": round(user_activity_score, 2),
            "revenue": round(revenue_score, 2),
            "job_activity": round(job_activity_score, 2),
            "platform_stability": round(stability_score, 2),
        },
    }


# =======================================================================
# 8. EXECUTIVE SUMMARY TOTALS
# =======================================================================
def executive_summary_totals() -> dict:
    totals = {}
    totals["total_users"] = int(
        run_query("SELECT COUNT(*) AS n FROM students")["n"].iloc[0]
    )
    totals["total_companies"] = int(
        run_query("SELECT COUNT(*) AS n FROM companies")["n"].iloc[0]
    )
    totals["jobs_posted"] = int(
        run_query("SELECT COUNT(*) AS n FROM jobs")["n"].iloc[0]
    )
    totals["applications"] = int(
        run_query("SELECT COUNT(*) AS n FROM applications")["n"].iloc[0]
    )
    totals["total_revenue"] = float(
        run_query(
            "SELECT COALESCE(SUM(amount),0) AS n FROM payments WHERE payment_status='Success'"
        )["n"].iloc[0]
    )
    totals["active_users_7d"] = weekly_active_users()
    return totals


# =======================================================================
# 9. ANALYTICS / LEADERBOARDS
# =======================================================================
def top_growing_companies(limit: int = 10) -> pd.DataFrame:
    """Companies with the most jobs posted in the trailing 14 days."""
    return run_query(f"""
        SELECT c.company_name, COUNT(j.job_id) AS jobs_posted_14d
        FROM jobs j
        JOIN companies c ON j.company_id = c.company_id
        WHERE DATE(j.posted_date) >= DATE('now', '-14 days')
        GROUP BY c.company_name
        ORDER BY jobs_posted_14d DESC
        LIMIT {limit}
    """)


def most_active_colleges(limit: int = 10) -> pd.DataFrame:
    return run_query(f"""
        SELECT s.college, COUNT(a.application_id) AS applications
        FROM applications a
        JOIN students s ON a.student_id = s.student_id
        GROUP BY s.college
        ORDER BY applications DESC
        LIMIT {limit}
    """)


def highest_hiring_companies(limit: int = 10) -> pd.DataFrame:
    return run_query(f"""
        SELECT c.company_name, COUNT(o.offer_id) AS offers_accepted
        FROM offers o
        JOIN interviews i ON o.interview_id = i.interview_id
        JOIN applications a ON i.application_id = a.application_id
        JOIN jobs j ON a.job_id = j.job_id
        JOIN companies c ON j.company_id = c.company_id
        WHERE o.offer_status = 'Accepted'
        GROUP BY c.company_name
        ORDER BY offers_accepted DESC
        LIMIT {limit}
    """)


def best_performing_industries(limit: int = 10) -> pd.DataFrame:
    return run_query(f"""
        SELECT c.industry, COUNT(o.offer_id) AS offers_accepted
        FROM offers o
        JOIN interviews i ON o.interview_id = i.interview_id
        JOIN applications a ON i.application_id = a.application_id
        JOIN jobs j ON a.job_id = j.job_id
        JOIN companies c ON j.company_id = c.company_id
        WHERE o.offer_status = 'Accepted'
        GROUP BY c.industry
        ORDER BY offers_accepted DESC
        LIMIT {limit}
    """)


def revenue_leaderboard(limit: int = 10) -> pd.DataFrame:
    return run_query(f"""
        SELECT c.company_name, COALESCE(SUM(p.amount), 0) AS total_revenue
        FROM payments p
        JOIN companies c ON p.company_id = c.company_id
        WHERE p.payment_status = 'Success'
        GROUP BY c.company_name
        ORDER BY total_revenue DESC
        LIMIT {limit}
    """)


def recent_platform_events(limit: int = 15) -> pd.DataFrame:
    return run_query(f"""
        SELECT metric_name, metric_value, event_time
        FROM launch_events
        ORDER BY event_time DESC
        LIMIT {limit}
    """)
