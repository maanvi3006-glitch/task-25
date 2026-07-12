"""
config.py
=========
Central configuration for the PlaceMux Launch Monitoring Analytics System.

Every other module (create_database, generate_data, load_data, metrics_engine,
alerts, validation, dashboard) imports its constants from here so that the
project has a single source of truth for paths, volumes, and thresholds.
"""

from pathlib import Path

# --------------------------------------------------------------------------
# Paths
# --------------------------------------------------------------------------
BASE_DIR = Path(__file__).resolve().parent
DATA_DIR = BASE_DIR / "data"
DOCS_DIR = BASE_DIR / "docs"
DB_PATH = BASE_DIR / "placemux.db"

DATA_DIR.mkdir(exist_ok=True)
DOCS_DIR.mkdir(exist_ok=True)

# --------------------------------------------------------------------------
# Random seed (kept fixed so demo data / screenshots are reproducible)
# --------------------------------------------------------------------------
RANDOM_SEED = 42

# --------------------------------------------------------------------------
# Faker data volumes (production-scale simulated launch data)
# --------------------------------------------------------------------------
NUM_COMPANIES = 1000
NUM_STUDENTS = 8000
NUM_JOBS = 5000
NUM_APPLICATIONS = 25000
NUM_INTERVIEWS = 12000
NUM_OFFERS = 5000
NUM_PAYMENTS = 6000
NUM_LOGIN_EVENTS = 50000
NUM_ACTIVITY_LOGS = 100000
NUM_LAUNCH_EVENTS = 10000

# --------------------------------------------------------------------------
# Simulated launch window
# --------------------------------------------------------------------------
# The whole simulated dataset spans this many days, ending "today" (i.e. the
# day generate_data.py is run). This gives the dashboard a rolling trend of
# daily KPIs leading up to and through the go-live window.
LAUNCH_WINDOW_DAYS = 60

# --------------------------------------------------------------------------
# Reference lists used for realistic categorical data
# --------------------------------------------------------------------------
INDUSTRIES = [
    "Information Technology", "Financial Services", "E-Commerce",
    "Healthcare", "EdTech", "Manufacturing", "Telecommunications",
    "Logistics & Supply Chain", "Consulting", "Automotive",
    "Media & Entertainment", "Energy", "FMCG", "Real Estate", "Insurance",
]

SUBSCRIPTION_PLANS = ["Free", "Starter", "Professional", "Enterprise"]

COLLEGES = [
    "Indian Institute of Technology, Delhi", "Indian Institute of Technology, Bombay",
    "National Institute of Technology, Trichy", "Birla Institute of Technology and Science, Pilani",
    "Delhi Technological University", "Vellore Institute of Technology",
    "Manipal Institute of Technology", "Punjab Engineering College",
    "Thapar Institute of Engineering and Technology", "PEC Chandigarh",
    "Guru Nanak Dev Engineering College", "SRM Institute of Science and Technology",
    "Anna University", "Jadavpur University", "College of Engineering, Pune",
]

BRANCHES = [
    "Computer Science", "Information Technology", "Electronics & Communication",
    "Mechanical Engineering", "Electrical Engineering", "Civil Engineering",
    "Artificial Intelligence & Data Science", "Chemical Engineering",
    "Biotechnology", "Instrumentation Engineering",
]

JOB_ROLES = [
    "Software Development Engineer", "Data Analyst", "Data Scientist",
    "Product Manager", "DevOps Engineer", "QA Engineer", "Business Analyst",
    "Backend Developer", "Frontend Developer", "Full Stack Developer",
    "Machine Learning Engineer", "Cloud Engineer", "UI/UX Designer",
    "Sales Development Representative", "HR Executive",
]

JOB_STATUSES = ["Open", "Closed", "On Hold"]
APPLICATION_STATUSES = ["Applied", "Shortlisted", "Rejected", "Selected", "Withdrawn"]
INTERVIEW_RESULTS = ["Selected", "Rejected", "On Hold", "No Show"]
OFFER_STATUSES = ["Released", "Accepted", "Declined", "Withdrawn"]
USER_TYPES = ["Student", "Company", "Admin"]
ACTIVITY_TYPES = [
    "Profile Update", "Resume Upload", "Job Search", "Job View",
    "Application Submit", "Interview Schedule View", "Offer Letter View",
    "Payment Initiated", "Dashboard View", "Message Sent",
]
LAUNCH_METRIC_NAMES = [
    "api_latency_ms", "server_uptime_pct", "error_rate_pct",
    "concurrent_users", "cache_hit_ratio", "queue_depth",
    "db_connections", "cpu_utilization_pct", "memory_utilization_pct",
]

# --------------------------------------------------------------------------
# KPI / Alert thresholds
# --------------------------------------------------------------------------
THRESHOLDS = {
    "revenue_drop_pct": 20,          # Alert if revenue drops more than this %
    "dau_drop_pct": 25,              # Alert if daily active users drop more than this %
    "failed_login_count": 150,       # Alert if failed logins in a day exceed this
    "application_drop_pct": 20,      # Alert if applications decline more than this %
    "interview_completion_drop_pct": 15,
    "payment_failure_rate_pct": 8,   # Alert if payment failure rate exceeds this %
    "offer_acceptance_drop_pct": 15,
}

# Payments are simulated with a status column; this is the failure rate baked
# into the generator so alerts.py has something realistic to detect.
PAYMENT_FAILURE_BASE_RATE = 0.06
LOGIN_FAILURE_BASE_RATE = 0.08

# --------------------------------------------------------------------------
# Dashboard behaviour
# --------------------------------------------------------------------------
AUTO_REFRESH_SECONDS = 30
APP_TITLE = "PlaceMux — Go-Live Launch Monitoring Dashboard"

# Health score weights (must sum to 1.0)
HEALTH_WEIGHTS = {
    "user_activity": 0.30,
    "revenue": 0.30,
    "job_activity": 0.20,
    "platform_stability": 0.20,
}

HEALTH_BANDS = [
    (85, 100, "Excellent"),
    (70, 85, "Good"),
    (50, 70, "Average"),
    (0, 50, "Critical"),
]
