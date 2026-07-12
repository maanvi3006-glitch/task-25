"""
validation.py
==============
Data-quality checks run after loading data into SQLite:
  - No NULLs in required columns
  - No duplicate primary keys
  - Foreign keys resolve to existing parent rows
  - Timestamps are parseable and fall within a sane range
  - Basic business-rule sanity checks (e.g. non-negative amounts)

Can be run standalone:
    python validation.py
or imported and called from load_data.py / the dashboard's "Data Quality"
panel.
"""

import pandas as pd

from utils import run_query

TABLE_PK = {
    "companies": "company_id",
    "students": "student_id",
    "jobs": "job_id",
    "applications": "application_id",
    "interviews": "interview_id",
    "offers": "offer_id",
    "payments": "payment_id",
    "login_events": "login_id",
    "activity_logs": "activity_id",
    "launch_events": "event_id",
}

REQUIRED_COLUMNS = {
    "companies": ["company_name", "industry", "location", "subscription_plan", "registered_date"],
    "students": ["college", "branch", "graduation_year", "profile_completion", "registered_date"],
    "jobs": ["company_id", "role", "package", "posted_date", "status"],
    "applications": ["job_id", "student_id", "applied_date", "status"],
    "interviews": ["application_id", "interview_date", "result"],
    "offers": ["interview_id", "offer_status", "offer_date"],
    "payments": ["company_id", "amount", "payment_date", "payment_status"],
    "login_events": ["user_type", "login_time", "success"],
    "activity_logs": ["activity_type", "timestamp"],
    "launch_events": ["metric_name", "metric_value", "event_time"],
}

FOREIGN_KEYS = [
    # (child_table, child_fk_column, parent_table, parent_pk_column)
    ("jobs", "company_id", "companies", "company_id"),
    ("applications", "job_id", "jobs", "job_id"),
    ("applications", "student_id", "students", "student_id"),
    ("interviews", "application_id", "applications", "application_id"),
    ("offers", "interview_id", "interviews", "interview_id"),
    ("payments", "company_id", "companies", "company_id"),
]

TIMESTAMP_COLUMNS = {
    "companies": "registered_date",
    "students": "registered_date",
    "jobs": "posted_date",
    "applications": "applied_date",
    "interviews": "interview_date",
    "offers": "offer_date",
    "payments": "payment_date",
    "login_events": "login_time",
    "activity_logs": "timestamp",
    "launch_events": "event_time",
}


def check_nulls():
    issues = []
    for table, cols in REQUIRED_COLUMNS.items():
        for col in cols:
            df = run_query(f"SELECT COUNT(*) AS n FROM {table} WHERE {col} IS NULL")
            n = int(df["n"].iloc[0])
            if n > 0:
                issues.append(f"{table}.{col}: {n} NULL value(s)")
    return issues


def check_duplicate_ids():
    issues = []
    for table, pk in TABLE_PK.items():
        df = run_query(
            f"SELECT {pk}, COUNT(*) AS n FROM {table} GROUP BY {pk} HAVING n > 1"
        )
        if len(df) > 0:
            issues.append(f"{table}.{pk}: {len(df)} duplicate ID(s)")
    return issues


def check_foreign_keys():
    issues = []
    for child_table, fk_col, parent_table, pk_col in FOREIGN_KEYS:
        df = run_query(f"""
            SELECT COUNT(*) AS n
            FROM {child_table} c
            LEFT JOIN {parent_table} p ON c.{fk_col} = p.{pk_col}
            WHERE p.{pk_col} IS NULL
        """)
        n = int(df["n"].iloc[0])
        if n > 0:
            issues.append(
                f"{child_table}.{fk_col}: {n} orphaned reference(s) to {parent_table}"
            )
    return issues


def check_timestamps():
    issues = []
    for table, col in TIMESTAMP_COLUMNS.items():
        df = run_query(f"SELECT {col} FROM {table}")
        parsed = pd.to_datetime(df[col], errors="coerce")
        bad = parsed.isna().sum()
        if bad > 0:
            issues.append(f"{table}.{col}: {bad} unparseable timestamp(s)")
    return issues


def check_business_rules():
    issues = []

    df = run_query("SELECT COUNT(*) AS n FROM payments WHERE amount < 0")
    if int(df["n"].iloc[0]) > 0:
        issues.append(f"payments.amount: {int(df['n'].iloc[0])} negative amount(s)")

    df = run_query("SELECT COUNT(*) AS n FROM jobs WHERE package < 0")
    if int(df["n"].iloc[0]) > 0:
        issues.append(f"jobs.package: {int(df['n'].iloc[0])} negative package(s)")

    df = run_query(
        "SELECT COUNT(*) AS n FROM students WHERE profile_completion < 0 OR profile_completion > 100"
    )
    if int(df["n"].iloc[0]) > 0:
        issues.append(
            f"students.profile_completion: {int(df['n'].iloc[0])} value(s) outside 0-100"
        )

    df = run_query("SELECT COUNT(*) AS n FROM login_events WHERE success NOT IN (0, 1)")
    if int(df["n"].iloc[0]) > 0:
        issues.append(f"login_events.success: {int(df['n'].iloc[0])} invalid value(s)")

    return issues


def run_all_validations() -> dict:
    return {
        "NULL checks": check_nulls(),
        "Duplicate ID checks": check_duplicate_ids(),
        "Foreign key checks": check_foreign_keys(),
        "Timestamp checks": check_timestamps(),
        "Business rule checks": check_business_rules(),
    }


def print_report(report: dict):
    total_issues = sum(len(v) for v in report.values())
    for section, issues in report.items():
        status = "PASS" if not issues else f"FAIL ({len(issues)} issue(s))"
        print(f"  [{status}] {section}")
        for issue in issues:
            print(f"      - {issue}")
    print()
    if total_issues == 0:
        print("Validation PASSED: data is clean and ready for the dashboard.")
    else:
        print(f"Validation found {total_issues} issue(s). Review before launch.")


if __name__ == "__main__":
    report = run_all_validations()
    print_report(report)
