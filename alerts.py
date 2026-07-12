"""
alerts.py
=========
Anomaly / threshold-based alert engine for the launch monitoring dashboard.

Each `check_*` function compares "today" against a trailing baseline and
returns an alert dict if the configured threshold in config.THRESHOLDS is
breached, otherwise None. `get_active_alerts()` runs every check and
returns the list of currently firing alerts, ready to render as red
warning boxes in dashboard.py.
"""

from datetime import datetime, timedelta

import metrics_engine as me
from config import THRESHOLDS
from utils import run_query, pct_change, safe_divide


def _alert(severity: str, title: str, message: str) -> dict:
    return {
        "severity": severity,   # "critical" | "warning"
        "title": title,
        "message": message,
        "checked_at": datetime.now().strftime("%Y-%m-%d %H:%M:%S"),
    }


def _baseline_daily_revenue(date=None, window_days: int = 7) -> float:
    end = (date or datetime.now()) - timedelta(days=1)
    start = end - timedelta(days=window_days - 1)
    df = run_query("""
        SELECT AVG(daily) AS avg_rev FROM (
            SELECT DATE(payment_date) AS day, SUM(amount) AS daily
            FROM payments WHERE payment_status = 'Success'
            AND DATE(payment_date) BETWEEN ? AND ?
            GROUP BY DATE(payment_date)
        )
    """, (start.strftime("%Y-%m-%d"), end.strftime("%Y-%m-%d")))["avg_rev"].iloc[0]
    return float(df) if df else 0.0


def _baseline_dau(date=None, window_days: int = 7) -> float:
    end = (date or datetime.now()) - timedelta(days=1)
    start = end - timedelta(days=window_days - 1)
    df = run_query("""
        SELECT AVG(daily) AS avg_dau FROM (
            SELECT DATE(login_time) AS day, COUNT(*) AS daily
            FROM login_events WHERE success = 1
            AND DATE(login_time) BETWEEN ? AND ?
            GROUP BY DATE(login_time)
        )
    """, (start.strftime("%Y-%m-%d"), end.strftime("%Y-%m-%d")))["avg_dau"].iloc[0]
    return float(df) if df else 0.0


def _baseline_applications(date=None, window_days: int = 7) -> float:
    end = (date or datetime.now()) - timedelta(days=1)
    start = end - timedelta(days=window_days - 1)
    df = run_query("""
        SELECT AVG(daily) AS avg_apps FROM (
            SELECT DATE(applied_date) AS day, COUNT(*) AS daily
            FROM applications
            WHERE DATE(applied_date) BETWEEN ? AND ?
            GROUP BY DATE(applied_date)
        )
    """, (start.strftime("%Y-%m-%d"), end.strftime("%Y-%m-%d")))["avg_apps"].iloc[0]
    return float(df) if df else 0.0


def _baseline_interview_completion(date=None, window_days: int = 7) -> float:
    """Baseline % of interviews that reach a definitive (non 'On Hold') result."""
    end = (date or datetime.now()) - timedelta(days=1)
    start = end - timedelta(days=window_days - 1)
    df = run_query("""
        SELECT result, COUNT(*) AS n FROM interviews
        WHERE DATE(interview_date) BETWEEN ? AND ?
        GROUP BY result
    """, (start.strftime("%Y-%m-%d"), end.strftime("%Y-%m-%d")))
    total = df["n"].sum()
    completed = df.loc[df["result"] != "On Hold", "n"].sum() if not df.empty else 0
    return safe_divide(completed, total) * 100


def _today_interview_completion(date=None) -> float:
    d = (date or datetime.now()).strftime("%Y-%m-%d")
    df = run_query("""
        SELECT result, COUNT(*) AS n FROM interviews
        WHERE DATE(interview_date) = ?
        GROUP BY result
    """, (d,))
    total = df["n"].sum()
    completed = df.loc[df["result"] != "On Hold", "n"].sum() if not df.empty else 0
    return safe_divide(completed, total) * 100


def _baseline_offer_acceptance(date=None, window_days: int = 7) -> float:
    end = (date or datetime.now()) - timedelta(days=1)
    start = end - timedelta(days=window_days - 1)
    df = run_query("""
        SELECT offer_status, COUNT(*) AS n FROM offers
        WHERE DATE(offer_date) BETWEEN ? AND ?
        GROUP BY offer_status
    """, (start.strftime("%Y-%m-%d"), end.strftime("%Y-%m-%d")))
    total = df["n"].sum()
    accepted = df.loc[df["offer_status"] == "Accepted", "n"].sum() if not df.empty else 0
    return safe_divide(accepted, total) * 100


# ---------------------------------------------------------------------
# Individual checks
# ---------------------------------------------------------------------
def check_revenue_drop(date=None):
    today_rev = me.daily_revenue(date)
    baseline = _baseline_daily_revenue(date)
    change = pct_change(today_rev, baseline)
    if baseline > 0 and change <= -THRESHOLDS["revenue_drop_pct"]:
        return _alert(
            "critical", "Revenue Drop Detected",
            f"Daily revenue is ₹{today_rev:,.0f}, down {abs(change):.1f}% "
            f"vs. the 7-day average of ₹{baseline:,.0f}."
        )
    return None


def check_dau_drop(date=None):
    today_dau = me.daily_active_users(date)
    baseline = _baseline_dau(date)
    change = pct_change(today_dau, baseline)
    if baseline > 0 and change <= -THRESHOLDS["dau_drop_pct"]:
        return _alert(
            "critical", "Daily Active Users Dropped",
            f"DAU is {today_dau:,}, down {abs(change):.1f}% vs. the "
            f"7-day average of {baseline:,.0f}."
        )
    return None


def check_failed_logins(date=None):
    failed = me.failed_logins_today(date)
    if failed >= THRESHOLDS["failed_login_count"]:
        return _alert(
            "warning", "Elevated Failed Logins",
            f"{failed:,} failed login attempts today, exceeding the "
            f"threshold of {THRESHOLDS['failed_login_count']:,}."
        )
    return None


def check_applications_decline(date=None):
    today_apps = me.applications_today(date)
    baseline = _baseline_applications(date)
    change = pct_change(today_apps, baseline)
    if baseline > 0 and change <= -THRESHOLDS["application_drop_pct"]:
        return _alert(
            "warning", "Applications Declining",
            f"Applications today: {today_apps:,}, down {abs(change):.1f}% "
            f"vs. the 7-day average of {baseline:,.0f}."
        )
    return None


def check_interview_completion(date=None):
    today_rate = _today_interview_completion(date)
    baseline = _baseline_interview_completion(date)
    change = pct_change(today_rate, baseline)
    if baseline > 0 and change <= -THRESHOLDS["interview_completion_drop_pct"]:
        return _alert(
            "warning", "Interview Completion Rate Down",
            f"Interview completion is {today_rate:.1f}% today vs. a "
            f"baseline of {baseline:.1f}%."
        )
    return None


def check_payment_failures(date=None):
    rate = me.payment_failure_rate(date, window_days=1)
    if rate >= THRESHOLDS["payment_failure_rate_pct"]:
        return _alert(
            "critical", "Payment Failures Rising",
            f"Payment failure rate is {rate:.1f}% today, above the "
            f"{THRESHOLDS['payment_failure_rate_pct']}% threshold."
        )
    return None


def check_offer_acceptance_drop(date=None):
    today_rate = me.offer_acceptance_rate(date, window_days=1)
    baseline = _baseline_offer_acceptance(date)
    change = pct_change(today_rate, baseline)
    if baseline > 0 and change <= -THRESHOLDS["offer_acceptance_drop_pct"]:
        return _alert(
            "warning", "Offer Acceptance Rate Dropped",
            f"Offer acceptance is {today_rate:.1f}% today vs. a baseline "
            f"of {baseline:.1f}%."
        )
    return None


ALL_CHECKS = [
    check_revenue_drop,
    check_dau_drop,
    check_failed_logins,
    check_applications_decline,
    check_interview_completion,
    check_payment_failures,
    check_offer_acceptance_drop,
]


def get_active_alerts(date=None) -> list:
    """Run every check and return the list of alerts currently firing."""
    alerts = []
    for check in ALL_CHECKS:
        result = check(date)
        if result:
            alerts.append(result)
    # Critical alerts first
    alerts.sort(key=lambda a: 0 if a["severity"] == "critical" else 1)
    return alerts


if __name__ == "__main__":
    active = get_active_alerts()
    if not active:
        print("No active alerts. All monitored KPIs are within threshold.")
    else:
        print(f"{len(active)} active alert(s):\n")
        for a in active:
            print(f"[{a['severity'].upper()}] {a['title']}")
            print(f"  {a['message']}\n")
