import os
from pathlib import Path

DATABASE_URL = os.environ["DATABASE_URL"]
JWT_SECRET = os.environ["JWT_SECRET"]
INTERNAL_API_KEY = os.environ["INTERNAL_API_KEY"]
# A second, narrower key for AI clients that use the MCP server: it acts as a support-level staff member
# (no catalogue, promo codes, payment matching, refunds or accounting export). Empty = no such key.
MCP_API_KEY = os.environ.get("MCP_API_KEY", "")

# Refuse to start with a guessable secret rather than quietly run with one —
# "changeme" in a real deployment would let anyone forge logins or call the
# internal API. (Generate with: openssl rand -hex 32)
if len(JWT_SECRET) < 32:
    raise RuntimeError("JWT_SECRET must be at least 32 characters long")
if len(INTERNAL_API_KEY) < 16:
    raise RuntimeError("INTERNAL_API_KEY must be at least 16 characters long")
if MCP_API_KEY and (len(MCP_API_KEY) < 16 or MCP_API_KEY == INTERNAL_API_KEY):
    raise RuntimeError("MCP_API_KEY must be at least 16 characters long and differ from INTERNAL_API_KEY")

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

# "Carry on with your course" emails: a started, unfinished course that has sat untouched for
# NUDGE_IDLE_DAYS (but not longer than NUDGE_GIVE_UP_DAYS: after that it's nagging), and never
# more than one nudge per customer per NUDGE_COOLDOWN_DAYS.
NUDGE_IDLE_DAYS = 7
NUDGE_GIVE_UP_DAYS = 60
NUDGE_COOLDOWN_DAYS = 21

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
# Referral programme (app/referral.py): what a friend saves and what the inviter gets.
REFERRAL_PERCENT_OFF = int(os.getenv("REFERRAL_PERCENT_OFF", "10"))
REFERRAL_REWARD_DAYS = int(os.getenv("REFERRAL_REWARD_DAYS", "30"))

PRODUCT_RENEWAL_DAYS = {"monthly": 30, "yearly": 365, "team": 365}

# A team licence: this many people in all, the buyer included (see app/team.py).
TEAM_SEATS = 5
TEAM_INVITE_DAYS = 14

# Where customers send bank transfers. Not hardcoded: these are the company's
# real bank details, set per environment (see .env.example).
PAYMENT_IBAN = os.environ.get("PAYMENT_IBAN", "")
PAYMENT_BENEFICIARY = os.environ.get("PAYMENT_BENEFICIARY", "")

# Card payments through Stripe Checkout. Both keys empty = the feature is off and
# customers only see the bank-transfer instructions. Keys come from the Stripe
# dashboard (the webhook secret from the endpoint pointing at POST /webhooks/stripe).
STRIPE_SECRET_KEY = os.environ.get("STRIPE_SECRET_KEY", "")
STRIPE_WEBHOOK_SECRET = os.environ.get("STRIPE_WEBHOOK_SECRET", "")
PAYMENT_CURRENCY = "eur"

# Version of the Terms of Service / Privacy Policy a user accepted at signup
# or checkout. Must match LEGAL_VERSION in frontend/src/config/company.js —
# bump both together whenever the legal pages change materially.
TERMS_VERSION = "2026-12-19"

# Rate limits (see app/rate_limit.py). With REDIS_URL set the attempts live in Redis (shared by every
# worker); without it they are in this process's memory.
REDIS_URL = os.getenv("REDIS_URL", "")
RATE_LIMIT_LOGIN = (5, 15 * 60)  # 5 *failed* attempts / 15 min, keyed by email
RATE_LIMIT_LOGIN_IP = (30, 15 * 60)  # 30 failed attempts / 15 min, keyed by client IP
RATE_LIMIT_OTP_SEND = (5, 15 * 60)  # 5 login-code emails / 15 min, keyed by email
RATE_LIMIT_OTP = (5, LOGIN_OTP_MINUTES * 60)  # 5 attempts per OTP window, keyed by email
RATE_LIMIT_PASSWORD_RESET_REQUEST = (3, 60 * 60)  # 3 / hour, keyed by email
RATE_LIMIT_RESET_PASSWORD = (5, PASSWORD_RESET_TOKEN_MINUTES * 60)  # keyed by token
RATE_LIMIT_REGISTER = (5, 60 * 60)  # 5 / hour, keyed by client IP
RATE_LIMIT_RESEND_VERIFICATION = (3, 60 * 60)  # 3 / hour, keyed by email

# Lesson videos. A lesson's video_url is either "/media/<file>" (a file in
# VIDEO_DIR, streamed by the API to a customer holding a signed link) or an
# https URL (the API redirects to it, so it stays out of the page's data). Either
# way the player only ever sees a short-lived signed link, never video_url itself.
# Largest video a staff member can upload from the dashboard.
MAX_VIDEO_MB = int(os.environ.get("MAX_VIDEO_MB", "1024"))
VIDEO_DIR = Path(os.environ.get("VIDEO_DIR", Path(__file__).resolve().parent.parent / "videos"))
DEMO_VIDEO_URL = os.environ.get("DEMO_VIDEO_URL", "/media/demo-lesson.webm")

# Right of withdrawal in days (consumers). Keep identical to WITHDRAWAL_DAYS in
# frontend/src/config/company.js: the Refund Policy and the help answers quote it.
WITHDRAWAL_DAYS = 14

# Support: the assistant and the ticket notifications run as n8n workflows
# (n8n/workflows/support-*.json); the API calls their webhooks with the internal
# key. If n8n is down the site keeps working: tickets are still saved and the
# assistant says it is unavailable.
SUPPORT_EMAIL = os.environ.get("SUPPORT_EMAIL", "support@loopcasts.example")
N8N_ASSISTANT_URL = os.environ.get("N8N_ASSISTANT_URL", "http://n8n:5678/webhook/support-assistant")
N8N_TICKET_URL = os.environ.get("N8N_TICKET_URL", "http://n8n:5678/webhook/support-ticket")
SUPPORT_TICKET_RETENTION_DAYS = 365

# Seller details printed on invoices. Real registration details can't be invented:
# leave a value empty and that line is simply left off the invoice. A legally valid
# Belgian invoice needs at least the company's name, address and VAT number, so set
# all of them before real customers are invoiced (see docs/COMPLIANCE.md).
COMPANY_NAME = os.environ.get("COMPANY_NAME", "LoopCasts BV")
COMPANY_ADDRESS = [line.strip() for line in os.environ.get("COMPANY_ADDRESS", "").split("|") if line.strip()]
COMPANY_VAT_NUMBER = os.environ.get("COMPANY_VAT_NUMBER", "")
COMPANY_REG_NUMBER = os.environ.get("COMPANY_REG_NUMBER", "")
