"""
create_database.py
===================
Creates the PlaceMux SQLite database schema from scratch.

Run this first:
    python create_database.py

It will DROP any existing tables (clean rebuild) and recreate them with
proper primary keys, foreign keys, and indexes for the KPI queries used
throughout metrics_engine.py.
"""

from config import DB_PATH
from utils import execute_script

SCHEMA_SQL = """
PRAGMA foreign_keys = ON;

DROP TABLE IF EXISTS companies;
DROP TABLE IF EXISTS students;
DROP TABLE IF EXISTS jobs;
DROP TABLE IF EXISTS applications;
DROP TABLE IF EXISTS interviews;
DROP TABLE IF EXISTS offers;
DROP TABLE IF EXISTS payments;
DROP TABLE IF EXISTS login_events;
DROP TABLE IF EXISTS activity_logs;
DROP TABLE IF EXISTS launch_events;

-- ---------------------------------------------------------------------
-- Companies
-- ---------------------------------------------------------------------
CREATE TABLE companies (
    company_id          INTEGER PRIMARY KEY,
    company_name        TEXT NOT NULL,
    industry             TEXT NOT NULL,
    location             TEXT NOT NULL,
    subscription_plan    TEXT NOT NULL,
    registered_date      TEXT NOT NULL
);

-- ---------------------------------------------------------------------
-- Students
-- ---------------------------------------------------------------------
CREATE TABLE students (
    student_id           INTEGER PRIMARY KEY,
    college               TEXT NOT NULL,
    branch                TEXT NOT NULL,
    graduation_year       INTEGER NOT NULL,
    profile_completion    INTEGER NOT NULL CHECK (profile_completion BETWEEN 0 AND 100),
    registered_date       TEXT NOT NULL
);

-- ---------------------------------------------------------------------
-- Jobs
-- ---------------------------------------------------------------------
CREATE TABLE jobs (
    job_id        INTEGER PRIMARY KEY,
    company_id    INTEGER NOT NULL,
    role          TEXT NOT NULL,
    package        REAL NOT NULL,
    posted_date    TEXT NOT NULL,
    status         TEXT NOT NULL,
    FOREIGN KEY (company_id) REFERENCES companies(company_id)
);

-- ---------------------------------------------------------------------
-- Applications
-- ---------------------------------------------------------------------
CREATE TABLE applications (
    application_id    INTEGER PRIMARY KEY,
    job_id             INTEGER NOT NULL,
    student_id         INTEGER NOT NULL,
    applied_date       TEXT NOT NULL,
    status             TEXT NOT NULL,
    FOREIGN KEY (job_id) REFERENCES jobs(job_id),
    FOREIGN KEY (student_id) REFERENCES students(student_id)
);

-- ---------------------------------------------------------------------
-- Interviews
-- ---------------------------------------------------------------------
CREATE TABLE interviews (
    interview_id      INTEGER PRIMARY KEY,
    application_id    INTEGER NOT NULL,
    interview_date     TEXT NOT NULL,
    result             TEXT NOT NULL,
    FOREIGN KEY (application_id) REFERENCES applications(application_id)
);

-- ---------------------------------------------------------------------
-- Offers
-- ---------------------------------------------------------------------
CREATE TABLE offers (
    offer_id        INTEGER PRIMARY KEY,
    interview_id     INTEGER NOT NULL,
    offer_status      TEXT NOT NULL,
    offer_date        TEXT NOT NULL,
    FOREIGN KEY (interview_id) REFERENCES interviews(interview_id)
);

-- ---------------------------------------------------------------------
-- Payments
-- ---------------------------------------------------------------------
CREATE TABLE payments (
    payment_id      INTEGER PRIMARY KEY,
    company_id       INTEGER NOT NULL,
    amount            REAL NOT NULL,
    payment_date      TEXT NOT NULL,
    payment_status    TEXT NOT NULL,
    FOREIGN KEY (company_id) REFERENCES companies(company_id)
);

-- ---------------------------------------------------------------------
-- Login Events
-- ---------------------------------------------------------------------
CREATE TABLE login_events (
    login_id      INTEGER PRIMARY KEY,
    user_type      TEXT NOT NULL,
    login_time     TEXT NOT NULL,
    success        INTEGER NOT NULL CHECK (success IN (0, 1))
);

-- ---------------------------------------------------------------------
-- Activity Logs
-- ---------------------------------------------------------------------
CREATE TABLE activity_logs (
    activity_id      INTEGER PRIMARY KEY,
    activity_type     TEXT NOT NULL,
    timestamp          TEXT NOT NULL
);

-- ---------------------------------------------------------------------
-- Launch Events (system/ops metrics captured during go-live)
-- ---------------------------------------------------------------------
CREATE TABLE launch_events (
    event_id        INTEGER PRIMARY KEY,
    metric_name      TEXT NOT NULL,
    metric_value      REAL NOT NULL,
    event_time        TEXT NOT NULL
);

-- ---------------------------------------------------------------------
-- Indexes to keep dashboard KPI queries fast at production scale
-- ---------------------------------------------------------------------
CREATE INDEX idx_jobs_company ON jobs(company_id);
CREATE INDEX idx_jobs_posted_date ON jobs(posted_date);
CREATE INDEX idx_applications_job ON applications(job_id);
CREATE INDEX idx_applications_student ON applications(student_id);
CREATE INDEX idx_applications_date ON applications(applied_date);
CREATE INDEX idx_interviews_application ON interviews(application_id);
CREATE INDEX idx_interviews_date ON interviews(interview_date);
CREATE INDEX idx_offers_interview ON offers(interview_id);
CREATE INDEX idx_offers_date ON offers(offer_date);
CREATE INDEX idx_payments_company ON payments(company_id);
CREATE INDEX idx_payments_date ON payments(payment_date);
CREATE INDEX idx_login_events_time ON login_events(login_time);
CREATE INDEX idx_activity_logs_time ON activity_logs(timestamp);
CREATE INDEX idx_launch_events_time ON launch_events(event_time);
CREATE INDEX idx_launch_events_metric ON launch_events(metric_name);
"""


def main():
    print(f"Building schema at: {DB_PATH}")
    execute_script(SCHEMA_SQL)
    print("Database schema created successfully (10 tables + indexes).")


if __name__ == "__main__":
    main()
