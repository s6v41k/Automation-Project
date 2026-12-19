"""Fills a throwaway database for the accessibility check (e2e/a11y.mjs) and writes two login tokens.

Run from backend/ with DATABASE_URL, JWT_SECRET and INTERNAL_API_KEY set:
    python ../frontend/e2e/seed.py ../frontend/e2e/tokens.json
"""

import json
import sys
from datetime import date, timedelta

from app.database import SessionLocal
from app.lessons import ensure_lessons
from app.migrate import upgrade_database
from app.models import Course, CourseStatus, Invoice, InvoiceStatus, Order, Review, User
from app.security import create_access_token, hash_password

COURSES = [
    ("Webhooks from zero", "beginner", 4, 40, 19),
    ("n8n basics", "beginner", 6, 75, 29),
    ("Automating invoices end to end", "advanced", 5, 90, 49),
]


def main(out_path: str) -> None:
    upgrade_database()
    with SessionLocal() as db:
        for title, level, videos, minutes, price in COURSES:
            db.add(Course(title=title, level=level, num_videos=videos, total_duration=minutes, status=CourseStatus.live, price=price))
        db.commit()
        ensure_lessons(db)

        today = date.today()
        customer = User(
            email="customer@a11y.example",
            password_hash=hash_password("not-used-in-this-check"),
            product="monthly",
            start_date=today - timedelta(days=5),
            end_date=today + timedelta(days=25),
            active=True,
        )
        admin = User(
            email="admin@a11y.example",
            password_hash=hash_password("not-used-in-this-check"),
            product="pro",
            end_date=today + timedelta(days=300),
            active=True,
            is_staff=True,
            staff_role="admin",
        )
        db.add_all([customer, admin])
        db.commit()

        order = Order(customer_name="Ada Customer", email=customer.email, product="monthly", price=15, order_date=today - timedelta(days=5), user_id=customer.id)
        db.add(order)
        db.flush()
        db.add(
            Invoice(invoice_number="LC-A11Y-1", order_id=order.id, invoice_date=order.order_date, amount=15, vat_amount=3.15, status=InvoiceStatus.paid)
        )
        db.add(Review(user_id=customer.id, course_id=1, rating=5, author="Ada", text="Clear and practical."))
        db.commit()

        tokens = {
            "customer": create_access_token(str(customer.id), customer.token_version),
            "admin": create_access_token(str(admin.id), admin.token_version),
        }
    with open(out_path, "w", encoding="utf-8") as handle:
        json.dump(tokens, handle)


if __name__ == "__main__":
    main(sys.argv[1])
