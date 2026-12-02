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
