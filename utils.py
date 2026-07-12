"""
utils.py
========
Shared, low-level helper functions used across the project:
- SQLite connection management
- Safe query execution into pandas DataFrames
- Common date helpers

Keeping these in one place avoids duplicating boilerplate in
metrics_engine.py, alerts.py, validation.py, and dashboard.py.
"""

import sqlite3
from contextlib import contextmanager
from datetime import datetime, timedelta

import pandas as pd

from config import DB_PATH


@contextmanager
def get_connection(db_path=DB_PATH):
    """Yield a SQLite connection and guarantee it is closed afterwards."""
    conn = sqlite3.connect(str(db_path))
    try:
        conn.execute("PRAGMA foreign_keys = ON;")
        yield conn
    finally:
        conn.close()


def run_query(query: str, params: tuple = (), db_path=DB_PATH) -> pd.DataFrame:
    """Run a SQL query and return the result as a pandas DataFrame."""
    with get_connection(db_path) as conn:
        return pd.read_sql_query(query, conn, params=params)


def execute_script(sql_script: str, db_path=DB_PATH) -> None:
    """Execute a multi-statement SQL script (used for schema creation)."""
    with get_connection(db_path) as conn:
        conn.executescript(sql_script)
        conn.commit()


def to_sql_table(df: pd.DataFrame, table_name: str, db_path=DB_PATH, if_exists="append") -> None:
    """Bulk-insert a DataFrame into a SQLite table."""
    with get_connection(db_path) as conn:
        df.to_sql(table_name, conn, if_exists=if_exists, index=False)


def daterange(start_date: datetime, end_date: datetime):
    """Yield each date from start_date to end_date inclusive."""
    days = (end_date.date() - start_date.date()).days
    for i in range(days + 1):
        yield start_date + timedelta(days=i)


def pct_change(current: float, previous: float) -> float:
    """
    Percentage change from `previous` to `current`.
    Returns 0.0 if previous is 0 (avoids divide-by-zero and misleading spikes).
    """
    if previous in (0, None) or pd.isna(previous):
        return 0.0
    return ((current - previous) / previous) * 100


def safe_divide(numerator: float, denominator: float) -> float:
    """Divide safely, returning 0.0 when the denominator is 0 or missing."""
    if not denominator:
        return 0.0
    return numerator / denominator


def clamp(value: float, low: float = 0.0, high: float = 100.0) -> float:
    """Clamp a numeric value into [low, high]."""
    return max(low, min(high, value))


def today_str() -> str:
    return datetime.now().strftime("%Y-%m-%d")
