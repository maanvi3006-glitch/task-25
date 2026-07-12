"""
load_data.py
=============
Loads the CSV files produced by generate_data.py into the SQLite database
created by create_database.py, then runs validation.py to confirm the
loaded data is clean.

Run:
    python load_data.py
"""

import pandas as pd

import config as cfg
from utils import get_connection
import validation


# Order matters: parents before children, to respect foreign keys.
LOAD_ORDER = [
    ("companies.csv", "companies"),
    ("students.csv", "students"),
    ("jobs.csv", "jobs"),
    ("applications.csv", "applications"),
    ("interviews.csv", "interviews"),
    ("offers.csv", "offers"),
    ("payments.csv", "payments"),
    ("login_events.csv", "login_events"),
    ("activity_logs.csv", "activity_logs"),
    ("launch_events.csv", "launch_events"),
]


def load_all():
    print(f"Loading CSVs into database: {cfg.DB_PATH}")
    with get_connection() as conn:
        for csv_name, table_name in LOAD_ORDER:
            csv_path = cfg.DATA_DIR / csv_name
            if not csv_path.exists():
                raise FileNotFoundError(
                    f"Missing {csv_path}. Run 'python generate_data.py' first."
                )
            df = pd.read_csv(csv_path)
            df.to_sql(table_name, conn, if_exists="replace", index=False)
            print(f"  {table_name:<16} <- {len(df):,} rows loaded")
        conn.commit()
    print("All tables loaded.\n")


def main():
    load_all()
    print("Running validation checks ...")
    report = validation.run_all_validations()
    validation.print_report(report)


if __name__ == "__main__":
    main()
