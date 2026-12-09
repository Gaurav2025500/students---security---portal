"""Backend settings. Edit this file to change college details. Secrets go in environment variables (see README)."""

import os
from pathlib import Path

BACKEND_DIR = Path(__file__).resolve().parent
ROOT_DIR = BACKEND_DIR.parent
FRONTEND_DIR = ROOT_DIR / "frontend"

DB_PATH = Path(
    os.getenv(
        "UIVP_DB",
        ROOT_DIR / "database" / "campus.db"
    )
)

SCHEMA_PATH = ROOT_DIR / "database" / "schema.sql"
STORAGE_DIR = Path(os.getenv("UIVP_STORAGE", BACKEND_DIR / "storage"))


COLLEGE_NAME = "VIT Pune"

COLLEGE_FULL_NAME = "Vishwakarma Institute of Technology, Pune"

EMAIL_DOMAINS = ["vit.edu"]

DEPARTMENTS = [
    "Computer Engineering",
    "Information Technology",
    "Electronics & Telecommunication",
    "Mechanical Engineering",
    "Civil Engineering",
    "Artificial Intelligence & Data Science",
    "Chemical Engineering",
    "Instrumentation & Control"
]

YEARS = [
    "1st Year",
    "2nd Year",
    "3rd Year",
    "4th Year"
]


RESEND_API_KEY = os.getenv("RESEND_API_KEY", "")
RESEND_FROM = os.getenv("RESEND_FROM", "onboarding@resend.dev")

EMAILJS_READY = all(os.getenv(k) for k in (
    "EMAILJS_SERVICE_ID", "EMAILJS_TEMPLATE_ID", "EMAILJS_PUBLIC_KEY", "EMAILJS_PRIVATE_KEY"
))
MAIL_CONFIGURED = bool(RESEND_API_KEY or EMAILJS_READY)

SHOW_OTP_ON_SCREEN = (
    os.getenv("UIVP_SHOW_OTP", "1") == "1"
    and not MAIL_CONFIGURED
)

OTP_MINUTES = 10
OTP_MAX_ATTEMPTS = 5

SESSION_HOURS = 8

LOGIN_MAX_FAILS = 5
LOGIN_LOCK_MINUTES = 5

MAX_UPLOAD_MB = 25

LOW_ATTENDANCE = 75

SHOW_ERRORS = os.getenv("UIVP_SHOW_ERRORS", "1") == "1"


# First-run accounts
DEFAULT_HOD = dict(
    name="Dr. R. Kulkarni",
    email="hod@vit.edu",
    password="Hod@12345",
    department="Computer Engineering"
)

DEFAULT_FACULTY = dict(
    name="Prof. S. Iyer",
    email="faculty@vit.edu",
    password="Faculty@123",
    department="Computer Engineering"
)

DEFAULT_SECURITY = dict(
    name="V. Naik",
    email="security@vit.edu",
    password="Security@123",
    gate="Gate A"
)

DEFAULT_SUBJECTS = [
    "Data Structures",
    "Database Systems",
    "Computer Networks",
    "Operating Systems"
]
