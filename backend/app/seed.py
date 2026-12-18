"""Seed the database from the real LoopCasts export under starting-point/LoopCasts/.

Run inside the api container: `python -m app.seed` (scripts/seed_db.sh does this).
Assumes an empty database — re-running against already-seeded data will hit
unique constraint errors (email, invoice_number). Use scripts/reset_env.sh for
a clean re-seed.
"""

import csv
import re
import secrets
from datetime import date, datetime, timedelta
from decimal import Decimal, InvalidOperation
from pathlib import Path

import openpyxl

from app.config import GRACE_PERIOD_DAYS, STARTING_POINT_DIR
from app.database import SessionLocal
from app.lessons import ensure_lessons
from app.migrate import upgrade_database
from app.models import BankTransaction, Course, CourseStatus, Invoice, InvoiceStatus, Order, User
from app.security import hash_password

LOOPCASTS_DIR = Path(STARTING_POINT_DIR) / "LoopCasts"
PASSWORDS_FILE = Path(__file__).resolve().parent.parent / "seed_passwords.txt"

ACCOUNT_CREATED_FILL = "00FF5050"  # red, orders sheet
INVOICE_PAID_FILL = "0092D050"  # green
INVOICE_MISMATCHED_FILL = "00FFC000"  # orange

LEVEL_MAP = {"easy": "beginner", "medium": "intermediate"}
PRODUCT_MAP = {
    "yearly subscription": "yearly",
    "team licence": "team",
    "team license": "team",
    "monthly subscription": "monthly",
    "single course": "single",
}
COUNTRY_MAP = {
    "be": "BE", "belgium": "BE", "belgique": "BE", "belgie": "BE",
    "nl": "NL", "netherlands": "NL",
    "fr": "FR", "france": "FR",
    "de": "DE", "germany": "DE",
    "us": "US", "usa": "US", "united states": "US",
    "pl": "PL", "poland": "PL",
}
MONTHS_NL = {
    "jan": 1, "feb": 2, "mrt": 3, "maa": 3, "apr": 4, "mei": 5, "jun": 6,
    "jul": 7, "aug": 8, "sep": 9, "okt": 10, "nov": 11, "dec": 12,
}


def log(msg: str) -> None:
    print(f"[seed] {msg}")


# --- parsing helpers (real data is messy: mixed date/number formats, typos) ---


def parse_date(value, default_year: int = 2026) -> date | None:
    if value is None:
        return None
    if isinstance(value, datetime):
        return value.date()
    if isinstance(value, date):
        return value
    s = str(value).strip()
    if not s:
        return None
    try:
        m = re.match(r"^(\d{4})-(\d{1,2})-(\d{1,2})$", s)
        if m:
            y, mo, d = map(int, m.groups())
            return date(y, mo, d)
        m = re.match(r"^(\d{1,2})/(\d{1,2})/(\d{4})$", s)
        if m:
            a, b, y = map(int, m.groups())
            # mostly DD/MM/YYYY (BE/NL locale), but a few US-style MM/DD/YYYY
            # rows slipped in (customers typing whatever they felt like).
            if b <= 12:
                d, mo = a, b
            elif a <= 12:
                mo, d = a, b
            else:
                return None
            return date(y, mo, d)
        m = re.match(r"^(\d{1,2})-(\d{1,2})-(\d{2})$", s)
        if m:
            d, mo, y = map(int, m.groups())
            return date(2000 + y, mo, d)
        m = re.match(r"^(\d{1,2})\.(\d{1,2})\.(\d{4})$", s)
        if m:
            d, mo, y = map(int, m.groups())
            return date(y, mo, d)
        m = re.match(r"^(\d{1,2})\s+([a-zA-Z]{3,})$", s)
        if m:
            d, mon_name = m.groups()
            mon_key = mon_name.lower()[:3]
            if mon_key in MONTHS_NL:
                return date(default_year, MONTHS_NL[mon_key], int(d))
    except ValueError:
        return None
    return None


def parse_amount(value) -> Decimal | None:
    if value is None:
        return None
    if isinstance(value, (int, float)):
        return Decimal(str(value))
    s = str(value).strip()
    s = re.sub(r"[^0-9,.\-]", "", s)
    if not s:
        return None
    if "," in s and "." not in s:
        s = s.replace(",", ".")
    elif "," in s and "." in s:
        s = s.replace(".", "").replace(",", ".")
    try:
        return Decimal(s)
    except InvalidOperation:
        return None


def parse_duration_minutes(value) -> int | None:
    if value is None:
        return None
    s = str(value).strip()
    if not s or s == "?":
        return None
    m = re.match(r"^(\d+):(\d{2})(?::(\d{2}))?$", s)
    if m:
        return int(m.group(1)) * 60 + int(m.group(2))
    m = re.match(r"^(\d+)\s*h\s*(\d+)?$", s, re.IGNORECASE)
    if m:
        return int(m.group(1)) * 60 + int(m.group(2) or 0)
    m = re.match(r"^(\d+)\s*min$", s, re.IGNORECASE)
    if m:
        return int(m.group(1))
    if s.isdigit():
        return int(s)
    return None


def normalize_level(value) -> str | None:
    if not value:
        return None
    key = str(value).strip().lower()
    return LEVEL_MAP.get(key, key)


def normalize_product(value) -> str | None:
    if not value:
        return None
    key = str(value).strip().lower()
    return PRODUCT_MAP.get(key, key)


def normalize_country(value) -> str | None:
    if not value:
        return None
    s = str(value).strip().replace("�", "")
    if not s:
        return None
    key = s.lower()
    return COUNTRY_MAP.get(key, s.upper() if len(s) == 2 else s)


def fill_of(cell) -> str | None:
    if cell.fill and cell.fill.fgColor:
        rgb = cell.fill.fgColor.rgb
        if rgb and rgb != "00000000":
            return rgb
    return None


# --- seed steps ---


def seed_users(db) -> None:
    sql_path = LOOPCASTS_DIR / "dropbox" / "Website" / "users table export 2026-06-30.sql"
    text = sql_path.read_text(encoding="latin1")
    rows = re.findall(
        r"\((\d+), '([^']*)', '([^']*)', (?:'([^']*)'|NULL), "
        r"(?:'([^']*)'|NULL), (?:'([^']*)'|NULL), (\d)\)",
        text,
    )
    log(f"users: {len(rows)} rows found in export")

    credentials = []
    seen_emails: set[str] = set()
    inserted = 0
    skipped_blank = 0
    skipped_dupe = 0
    for row_id, email, _old_md5_hash, product, start, end, active in rows:
        email = email.strip()
        if not email:
            skipped_blank += 1
            continue
        if email in seen_emails:
            log(f"users: row id={row_id} email {email!r} duplicates an earlier row, skipped")
            skipped_dupe += 1
            continue
        seen_emails.add(email)
        password = secrets.token_urlsafe(9)
        user = User(
            email=email,
            password_hash=hash_password(password),
            product=product or "unknown",
            start_date=parse_date(start),
            end_date=parse_date(end),
            active=bool(int(active)),
        )
        db.add(user)
        credentials.append((email, password))
        inserted += 1
    db.commit()
    log(f"users: inserted {inserted}, skipped {skipped_blank} blank-email, "
        f"{skipped_dupe} duplicate-email (kept first occurrence of each)")

    PASSWORDS_FILE.write_text(
        "\n".join(f"{email}\t{pwd}" for email, pwd in credentials) + "\n", encoding="utf-8"
    )
    log(f"users: fresh bcrypt test passwords written to {PASSWORDS_FILE} (gitignored)")
    for email, pwd in credentials[:5]:
        log(f"users: sample login -> {email} / {pwd}")

    today = date.today()
    cutoff = today - timedelta(days=GRACE_PERIOD_DAYS)
    lapsed = (
        db.query(User)
        .filter(User.active.is_(True), User.end_date.isnot(None), User.end_date < cutoff)
        .count()
    )
    log(f"users: {lapsed} accounts are already active=true with end_date passed "
        f"(the lapsed-account bug, grace={GRACE_PERIOD_DAYS}d) — reproduced from real data, no fabrication needed")


def seed_courses(db) -> None:
    path = LOOPCASTS_DIR / "dropbox" / "Courses" / "course catalogue.xlsx"
    wb = openpyxl.load_workbook(path, data_only=True)
    ws = wb["catalogue"]

    inserted = 0
    fixed = 0
    for i, row in enumerate(ws.iter_rows(values_only=True)):
        if i == 0:
            continue
        title, level, videos, duration, status, _published, price = row
        if not title:
            log(f"courses: row {i} skipped, no title")
            continue

        num_videos = int(videos) if videos not in (None, "") else None
        total_duration = parse_duration_minutes(duration)
        if duration not in (None, "") and total_duration is None:
            log(f"courses: row {i} ({title!r}) duration {duration!r} unparseable, left null")
            fixed += 1

        norm_level = normalize_level(level) or "beginner"
        if norm_level != (str(level).lower() if level else None):
            fixed += 1

        try:
            course_status = CourseStatus(str(status).strip().lower()) if status else CourseStatus.draft
        except ValueError:
            log(f"courses: row {i} ({title!r}) unknown status {status!r}, defaulted to draft")
            course_status = CourseStatus.draft
            fixed += 1

        course_price = parse_amount(price)

        db.add(Course(
            title=str(title).strip(),
            level=norm_level,
            num_videos=num_videos,
            total_duration=total_duration,
            status=course_status,
            price=course_price,
        ))
        inserted += 1
    db.commit()
    log(f"courses: inserted {inserted}, {fixed} values normalized/defaulted")


def seed_orders(db) -> dict:
    path = LOOPCASTS_DIR / "dropbox" / "ADMIN (new)" / "orders 2026.xlsx"
    wb = openpyxl.load_workbook(path, data_only=True)
    ws = wb["orders"]

    invoice_nr_to_order_id: dict[str, int] = {}
    inserted = 0
    skipped = 0
    for i, row in enumerate(ws.iter_rows()):
        if i == 0:
            continue
        values = [c.value for c in row]
        order_date_raw, name, email, company, vat_number, country, product, price_raw, invoice_nr, _remark = values

        order_date = parse_date(order_date_raw)
        if not name or not email or order_date is None:
            log(f"orders: row {i} skipped, missing name/email/date "
                f"(name={name!r} email={email!r} date={order_date_raw!r})")
            skipped += 1
            continue

        price = parse_amount(price_raw)
        if price is None:
            log(f"orders: row {i} ({name!r}) price {price_raw!r} unparseable, skipped")
            skipped += 1
            continue

        account_created = fill_of(row[0]) == ACCOUNT_CREATED_FILL

        order = Order(
            customer_name=str(name).strip(),
            email=str(email).strip(),
            company=str(company).strip() if company else None,
            vat_number=str(vat_number).strip() if vat_number else None,
            country=normalize_country(country),
            product=normalize_product(product) or "unknown",
            price=price,
            order_date=order_date,
            account_created=account_created,
        )
        db.add(order)
        db.flush()  # need order.id for the invoice_nr link map
        inserted += 1

        if invoice_nr and re.match(r"^\d{4}-\d{4}$", str(invoice_nr).strip()):
            key = str(invoice_nr).strip()
            if key in invoice_nr_to_order_id:
                log(f"orders: row {i} invoice_nr {key} already links another order "
                    f"(order {invoice_nr_to_order_id[key]}) — keeping the later one")
            invoice_nr_to_order_id[key] = order.id

    db.commit()
    log(f"orders: inserted {inserted}, skipped {skipped}")
    return invoice_nr_to_order_id


def _scan_max_suffix_per_prefix(wb) -> dict[str, int]:
    """Historical max numeric suffix per invoice_number prefix, across both
    sheets. Duplicates get renumbered starting above this, so the fix never
    collides with a real number that hasn't been processed yet (a plain
    "next used + 1" scheme cascades: fixing one duplicate produces a new
    collision with the very next real row, which was off-by-one by design).
    """
    max_suffix: dict[str, int] = {}
    for sheet_name in ("2026", "monthly"):
        for row in wb[sheet_name].iter_rows(min_row=2, values_only=True):
            nr = row[0]
            if not nr:
                continue
            prefix, _, suffix = str(nr).strip().rpartition("-")
            if prefix and suffix.isdigit():
                max_suffix[prefix] = max(max_suffix.get(prefix, 0), int(suffix))
    return max_suffix


def seed_invoices(db, invoice_nr_to_order_id: dict[str, int]) -> None:
    path = LOOPCASTS_DIR / "dropbox" / "ADMIN (new)" / "Facturen 2026.xlsx"
    wb = openpyxl.load_workbook(path, data_only=True)

    next_renumber = {prefix: n + 1 for prefix, n in _scan_max_suffix_per_prefix(wb).items()}
    used_numbers: set[str] = set()
    inserted = 0
    renumbered = 0
    linked = 0

    for sheet_name in ("2026", "monthly"):
        ws = wb[sheet_name]
        has_email_col = sheet_name == "monthly"  # monthly sheet: invoice_nr,date,customer,email,amount,vat,total
        for i, row in enumerate(ws.iter_rows()):
            if i == 0:
                continue
            values = [c.value for c in row]
            if has_email_col:
                invoice_nr, inv_date_raw, customer, _email, amount_raw, vat_raw, _total = values
            else:
                invoice_nr, inv_date_raw, customer, amount_raw, vat_raw, _total, _remark = values

            if not invoice_nr:
                continue
            invoice_nr = str(invoice_nr).strip()
            inv_date = parse_date(inv_date_raw)
            amount = parse_amount(amount_raw)
            vat_amount = parse_amount(vat_raw)

            if inv_date is None or amount is None or vat_amount is None:
                log(f"invoices[{sheet_name}]: row {i} ({customer!r}) unparseable "
                    f"date/amount/vat, skipped")
                continue

            final_number = invoice_nr
            if final_number in used_numbers:
                prefix = final_number.split("-")[0]
                new_suffix = next_renumber.get(prefix, 1)
                next_renumber[prefix] = new_suffix + 1
                final_number = f"{prefix}-{new_suffix:04d}"
                log(f"invoices[{sheet_name}]: row {i} duplicate invoice_number "
                    f"{invoice_nr} (customer {customer!r}) -> renumbered to {final_number}")
                renumbered += 1
            used_numbers.add(final_number)

            fill = fill_of(row[0])
            if fill == INVOICE_PAID_FILL:
                inv_status = InvoiceStatus.paid
            elif fill == INVOICE_MISMATCHED_FILL:
                inv_status = InvoiceStatus.mismatched
            else:
                inv_status = InvoiceStatus.unpaid

            order_id = invoice_nr_to_order_id.get(invoice_nr)
            if order_id:
                linked += 1

            db.add(Invoice(
                invoice_number=final_number,
                order_id=order_id,
                invoice_date=inv_date,
                amount=amount,
                vat_amount=vat_amount,
                status=inv_status,
            ))
            inserted += 1

    db.commit()
    log(f"invoices: inserted {inserted}, {renumbered} duplicate numbers fixed, "
        f"{linked} linked to an order")


def seed_bank_transactions(db) -> None:
    path = LOOPCASTS_DIR / "dropbox" / "ADMIN (new)" / "bank" / "KBC export 2026-01-01 to 2026-06-30.csv"
    inserted = 0
    skipped = 0
    empty_remark = 0
    with path.open(encoding="utf-8-sig", newline="") as f:
        reader = csv.DictReader(f, delimiter=";")
        for i, row in enumerate(reader, start=2):
            txn_date = parse_date(row.get("Datum"))
            amount = parse_amount(row.get("Bedrag"))
            counterparty = (row.get("Naam tegenpartij") or "").strip()
            remark = (row.get("Vrije mededeling") or "").strip() or None

            if txn_date is None or amount is None or not counterparty:
                log(f"bank: row {i} skipped, unparseable (date={row.get('Datum')!r} "
                    f"amount={row.get('Bedrag')!r} counterparty={counterparty!r})")
                skipped += 1
                continue
            if remark is None:
                empty_remark += 1

            db.add(BankTransaction(
                date=txn_date,
                counterparty_name=counterparty,
                amount=amount,
                remark=remark,
            ))
            inserted += 1
    db.commit()
    pct = (empty_remark / inserted * 100) if inserted else 0
    log(f"bank: inserted {inserted}, skipped {skipped}, {empty_remark} ({pct:.0f}%) with empty remark")


def main() -> None:
    if not LOOPCASTS_DIR.exists():
        raise SystemExit(f"starting-point data not found at {LOOPCASTS_DIR}")

    upgrade_database()
    db = SessionLocal()
    try:
        log("seeding users...")
        seed_users(db)
        log("seeding courses...")
        seed_courses(db)
        log("generating lessons...")
        ensure_lessons(db)
        log("seeding orders...")
        invoice_links = seed_orders(db)
        log("seeding invoices...")
        seed_invoices(db, invoice_links)
        log("seeding bank transactions...")
        seed_bank_transactions(db)
        log("done.")
    finally:
        db.close()


if __name__ == "__main__":
    main()
