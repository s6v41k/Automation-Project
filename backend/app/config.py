import os

DATABASE_URL = os.environ["DATABASE_URL"]
JWT_SECRET = os.environ["JWT_SECRET"]
INTERNAL_API_KEY = os.environ["INTERNAL_API_KEY"]

JWT_ALGORITHM = "HS256"
JWT_EXPIRE_MINUTES = int(os.environ.get("JWT_EXPIRE_MINUTES", "60"))

# How many days after end_date an account must stay active before it counts
# as "lapsed" for the deactivation branch (grace window for payment delays).
GRACE_PERIOD_DAYS = int(os.environ.get("GRACE_PERIOD_DAYS", "5"))

STARTING_POINT_DIR = os.environ.get("STARTING_POINT_DIR", "/starting-point")

SMTP_HOST = os.environ.get("SMTP_HOST", "mailpit")
SMTP_PORT = int(os.environ.get("SMTP_PORT", "1025"))
MAIL_FROM = os.environ.get("MAIL_FROM", "automation@loopcasts.example")

# Used to build links in verification/reset emails (not reachable from inside
# the backend container itself — this is where the user's browser is).
FRONTEND_URL = os.environ.get("FRONTEND_URL", "http://localhost:5173")

EMAIL_VERIFICATION_TOKEN_MINUTES = 60 * 24
PASSWORD_RESET_TOKEN_MINUTES = 60
LOGIN_OTP_MINUTES = 10

# Matches the real historical order prices in starting-point/LoopCasts/
# (orders 2026.xlsx) — every order for a given product has the same price
# there, so these are real list prices, not invented numbers.
PRODUCT_PRICES = {"single": 39.00, "monthly": 15.00, "yearly": 149.00, "team": 599.00}
VAT_RATE = 0.21  # Belgium standard rate

# How many days a paid invoice extends end_date by, for subscription
# products. "single" is a one-off course purchase (lifetime access, no
# recurring end_date), so it's not in this map.
PRODUCT_RENEWAL_DAYS = {"monthly": 30, "yearly": 365, "team": 365}

# Simple in-memory rate limits (see app/rate_limit.py) — per-process, so this
# resets on restart, which is fine for a single-container dev deployment.
RATE_LIMIT_LOGIN = (5, 15 * 60)  # 5 attempts / 15 min, keyed by email
RATE_LIMIT_OTP = (5, LOGIN_OTP_MINUTES * 60)  # 5 attempts per OTP window, keyed by email
RATE_LIMIT_PASSWORD_RESET_REQUEST = (3, 60 * 60)  # 3 / hour, keyed by email
RATE_LIMIT_RESET_PASSWORD = (5, PASSWORD_RESET_TOKEN_MINUTES * 60)  # keyed by token
RATE_LIMIT_REGISTER = (5, 60 * 60)  # 5 / hour, keyed by client IP
RATE_LIMIT_RESEND_VERIFICATION = (3, 60 * 60)  # 3 / hour, keyed by email
