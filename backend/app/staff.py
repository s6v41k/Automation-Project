"""Give or take away staff access:  python -m app.staff grant|revoke <email>

Deliberately a command line tool and not an endpoint: whoever can run it already
controls the server, so nobody can promote themselves through the website.
"""

import sys

from app import audit
from app.database import SessionLocal
from app.migrate import upgrade_database
from app.models import User


def main(argv: list[str]) -> int:
    if len(argv) != 3 or argv[1] not in ("grant", "revoke"):
        print("usage: python -m app.staff grant|revoke <email>")
        return 2
    action, email = argv[1], argv[2].strip().lower()
    upgrade_database()
    with SessionLocal() as db:
        user = db.query(User).filter(User.email == email).first()
        if not user:
            print(f"No account with the email {email}.")
            return 1
        user.is_staff = action == "grant"
        audit.record(db, "cli", f"staff.{action}", f"user:{user.id}")
        db.commit()
    print(f"{email} is {'now' if action == 'grant' else 'no longer'} staff.")
    return 0


if __name__ == "__main__":
    sys.exit(main(sys.argv))
