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
