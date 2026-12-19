import enum
from datetime import UTC, date, datetime

from sqlalchemy import (
    Boolean,
    Date,
    DateTime,
    Enum,
    ForeignKey,
    Integer,
    Numeric,
    String,
    Text,
    UniqueConstraint,
)
from sqlalchemy import false as sa_false
from sqlalchemy.orm import Mapped, mapped_column, relationship

from app.database import Base


class CourseStatus(str, enum.Enum):
    live = "live"
    draft = "draft"
    retired = "retired"


class InvoiceStatus(str, enum.Enum):
    unpaid = "unpaid"
    paid = "paid"
    mismatched = "mismatched"
    # Set when the customer cancels an order they haven't paid for yet. A
    # cancelled invoice is never a payment-matching candidate.
    cancelled = "cancelled"


class AuthTokenPurpose(str, enum.Enum):
    verify_email = "verify_email"
    reset_password = "reset_password"
    login_otp = "login_otp"


def utcnow_naive() -> datetime:
    # MySQL's DATETIME (and SQLAlchemy's plain DateTime column) has no
    # timezone, so a tz-aware datetime compared against one read back from
    # the DB raises TypeError. Keep everything naive-UTC instead.
    return datetime.now(UTC).replace(tzinfo=None)


class User(Base):
    __tablename__ = "users"

    id: Mapped[int] = mapped_column(Integer, primary_key=True)
    email: Mapped[str] = mapped_column(String(255), unique=True, nullable=False, index=True)
    password_hash: Mapped[str] = mapped_column(String(255), nullable=False)
    product: Mapped[str] = mapped_column(String(20), nullable=False)
    start_date: Mapped[date | None] = mapped_column(Date, nullable=True)
    end_date: Mapped[date | None] = mapped_column(Date, nullable=True)
    active: Mapped[bool] = mapped_column(Boolean, nullable=False, default=True)
    # Defaults to True: existing/seeded accounts come from a trusted historical
    # export, not self-registration, so they're already "verified". New
    # self-registered accounts start False (see POST /auth/register).
    email_verified: Mapped[bool] = mapped_column(Boolean, nullable=False, default=True)
    # Bumped on password change/reset: every JWT carries the version it was
    # issued under, so old sessions stop working the moment it changes.
    token_version: Mapped[int] = mapped_column(Integer, nullable=False, default=0)
    # Which Terms/Privacy version the user ticked at signup, and when. NULL for
    # accounts that came from the historical export and never signed up here.
    terms_accepted_at: Mapped[datetime | None] = mapped_column(DateTime, nullable=True)
    terms_version: Mapped[str | None] = mapped_column(String(20), nullable=True)
    # Renewal-reminder emails (sent by the n8n workflow). Opt-out via account
    # settings or the unsubscribe link in the email itself.
    email_reminders: Mapped[bool] = mapped_column(Boolean, nullable=False, default=True)
    # "A new course is out" emails: opt-in (marketing), so off until the customer ticks it.
    # The code this customer gives to friends (app/referral.py); made on first use.
    referral_code: Mapped[str | None] = mapped_column(String(20), nullable=True)
    # "Carry on with your course" nudges: their own opt-in, separate from renewal reminders.
    email_course_nudges: Mapped[bool] = mapped_column(Boolean, nullable=False, default=False, server_default=sa_false())
    email_new_courses: Mapped[bool] = mapped_column(Boolean, nullable=False, default=False, server_default=sa_false())
    # Staff may open the ops dashboard with their own login. Granted from the
    # command line only (python -m app.staff grant <email>), never through the site.
    is_staff: Mapped[bool] = mapped_column(Boolean, nullable=False, default=False)
    # "admin" (everything) or "support" (customers, reviews, reminders; no catalogue, promo codes,
    # payment matching or refunds). Only meaningful for staff; see deps.admin_actor.
    staff_role: Mapped[str] = mapped_column(String(10), nullable=False, default="admin", server_default="admin")
    # Set for a colleague who joined someone's team licence: their access follows
    # that account's plan (app/team.py). A plain number, no foreign key: the owner's
    # deletion clears it by hand (routers/account.py).
    team_owner_id: Mapped[int | None] = mapped_column(Integer, nullable=True)
    # When we last nudged this customer to carry on with a course (app/nudges.py),
    # so nobody is nudged twice within the cooldown.
    nudged_at: Mapped[datetime | None] = mapped_column(DateTime, nullable=True)


class Review(Base):
    """A customer's rating of a course, public on the course page. One per customer per course.
    `author` is the name the customer chose to show, never their email."""

    __tablename__ = "reviews"
    __table_args__ = (UniqueConstraint("user_id", "course_id", name="uq_review_user_course"),)

    id: Mapped[int] = mapped_column(Integer, primary_key=True)
    user_id: Mapped[int] = mapped_column(ForeignKey("users.id"), nullable=False)
    course_id: Mapped[int] = mapped_column(ForeignKey("courses.id"), nullable=False, index=True)
    rating: Mapped[int] = mapped_column(Integer, nullable=False)
    author: Mapped[str] = mapped_column(String(40), nullable=False)
    text: Mapped[str | None] = mapped_column(String(1000), nullable=True)
    created_at: Mapped[datetime] = mapped_column(DateTime, nullable=False, default=utcnow_naive)
    updated_at: Mapped[datetime] = mapped_column(DateTime, nullable=False, default=utcnow_naive)


class Favorite(Base):
    """A course a customer saved for later. Personal data: in the export, erased with the account."""

    __tablename__ = "favorites"
    __table_args__ = (UniqueConstraint("user_id", "course_id", name="uq_favorite_user_course"),)

    id: Mapped[int] = mapped_column(Integer, primary_key=True)
    user_id: Mapped[int] = mapped_column(ForeignKey("users.id"), nullable=False, index=True)
    course_id: Mapped[int] = mapped_column(ForeignKey("courses.id"), nullable=False)
    created_at: Mapped[datetime] = mapped_column(DateTime, nullable=False, default=utcnow_naive)


class CourseView(Base):
    """How many times a course page was opened on a day. Only a count: no who, no IP, no cookie."""

    __tablename__ = "course_views"
    __table_args__ = (UniqueConstraint("course_id", "day", name="uq_view_course_day"),)

    id: Mapped[int] = mapped_column(Integer, primary_key=True)
    course_id: Mapped[int] = mapped_column(ForeignKey("courses.id"), nullable=False, index=True)
    day: Mapped[date] = mapped_column(Date, nullable=False)
    views: Mapped[int] = mapped_column(Integer, nullable=False, default=0)


class ReviewReport(Base):
    """A customer flagging someone else's review for staff to look at. One per reporter per review."""

    __tablename__ = "review_reports"
    __table_args__ = (UniqueConstraint("user_id", "review_id", name="uq_report_user_review"),)

    id: Mapped[int] = mapped_column(Integer, primary_key=True)
    user_id: Mapped[int] = mapped_column(ForeignKey("users.id"), nullable=False)
    review_id: Mapped[int] = mapped_column(ForeignKey("reviews.id"), nullable=False, index=True)
    reason: Mapped[str] = mapped_column(String(20), nullable=False)
    created_at: Mapped[datetime] = mapped_column(DateTime, nullable=False, default=utcnow_naive)


class TeamInvite(Base):
    """A colleague invited to a team licence who hasn't joined yet. Holds a seat until it
    is accepted, cancelled or expires."""

    __tablename__ = "team_invites"

    id: Mapped[int] = mapped_column(Integer, primary_key=True)
    owner_id: Mapped[int] = mapped_column(ForeignKey("users.id"), nullable=False, index=True)
    email: Mapped[str] = mapped_column(String(255), nullable=False)
    token: Mapped[str] = mapped_column(String(64), unique=True, nullable=False, index=True)
    created_at: Mapped[datetime] = mapped_column(DateTime, nullable=False, default=utcnow_naive)
    expires_at: Mapped[datetime] = mapped_column(DateTime, nullable=False)


class AuditEntry(Base):
    """Who changed what in the back office. Written by the staff endpoints (app/audit.py)."""

    __tablename__ = "audit_log"

    id: Mapped[int] = mapped_column(Integer, primary_key=True)
    created_at: Mapped[datetime] = mapped_column(DateTime, nullable=False, default=utcnow_naive, index=True)
    # "staff:<email>", "automation" (n8n with the internal key), "mcp" (an AI client with the narrower MCP key) or "cli"
    actor: Mapped[str] = mapped_column(String(255), nullable=False)
    action: Mapped[str] = mapped_column(String(60), nullable=False)
    target: Mapped[str] = mapped_column(String(120), nullable=False)
    detail: Mapped[str | None] = mapped_column(String(500), nullable=True)


class AuthToken(Base):
    """One-time tokens/codes for email verification, password reset, and
    login 2FA. A single table covers all three (purpose column) instead of
    near-identical ones for each."""

    __tablename__ = "auth_tokens"

    id: Mapped[int] = mapped_column(Integer, primary_key=True)
    user_id: Mapped[int] = mapped_column(ForeignKey("users.id"), nullable=False, index=True)
    purpose: Mapped[AuthTokenPurpose] = mapped_column(Enum(AuthTokenPurpose), nullable=False)
    # Opaque hex token for verify_email/reset_password links; a 6-digit code
    # for login_otp. Same column, different shape, since it's never both at once.
    token: Mapped[str] = mapped_column(String(64), nullable=False, index=True)
    expires_at: Mapped[datetime] = mapped_column(DateTime, nullable=False)
    used: Mapped[bool] = mapped_column(Boolean, nullable=False, default=False)
    created_at: Mapped[datetime] = mapped_column(DateTime, nullable=False, default=utcnow_naive)


class Course(Base):
    __tablename__ = "courses"

    id: Mapped[int] = mapped_column(Integer, primary_key=True)
    title: Mapped[str] = mapped_column(String(255), nullable=False)
    level: Mapped[str] = mapped_column(String(20), nullable=False)
    num_videos: Mapped[int | None] = mapped_column(Integer, nullable=True)
    total_duration: Mapped[int | None] = mapped_column(Integer, nullable=True)  # minutes
    status: Mapped[CourseStatus] = mapped_column(
        Enum(CourseStatus), nullable=False, default=CourseStatus.draft
    )
    price: Mapped[float | None] = mapped_column(Numeric(8, 2), nullable=True)
    # When subscribers were emailed about this course (app/announce.py); NULL = not yet.
    announced_at: Mapped[datetime | None] = mapped_column(DateTime, nullable=True)


class Lesson(Base):
    """One video in a course. Courses only record *how many* videos they have;
    the lessons are what a customer actually sits down and watches."""

    __tablename__ = "lessons"
    __table_args__ = (UniqueConstraint("course_id", "position", name="uq_lessons_course_position"),)

    id: Mapped[int] = mapped_column(Integer, primary_key=True)
    course_id: Mapped[int] = mapped_column(ForeignKey("courses.id"), nullable=False, index=True)
    position: Mapped[int] = mapped_column(Integer, nullable=False)  # 1-based order in the course
    title: Mapped[str] = mapped_column(String(255), nullable=False)
    summary: Mapped[str | None] = mapped_column(Text, nullable=True)
    duration_seconds: Mapped[int] = mapped_column(Integer, nullable=False, default=0)
    # Where the file lives (CDN / object storage). Only ever sent to customers
    # with an active plan; NULL means "not uploaded yet".
    video_url: Mapped[str | None] = mapped_column(String(500), nullable=True)


class LessonProgress(Base):
    """A customer's place in a lesson. Personal data: included in the data
    export and erased with the account."""

    __tablename__ = "lesson_progress"
    __table_args__ = (UniqueConstraint("user_id", "lesson_id", name="uq_progress_user_lesson"),)

    id: Mapped[int] = mapped_column(Integer, primary_key=True)
    user_id: Mapped[int] = mapped_column(ForeignKey("users.id"), nullable=False, index=True)
    lesson_id: Mapped[int] = mapped_column(ForeignKey("lessons.id"), nullable=False, index=True)
    position_seconds: Mapped[int] = mapped_column(Integer, nullable=False, default=0)
    completed_at: Mapped[datetime | None] = mapped_column(DateTime, nullable=True)
    updated_at: Mapped[datetime] = mapped_column(DateTime, nullable=False, default=utcnow_naive)


class Certificate(Base):
    """Proof that a customer finished every lesson of a course. The name on it is
    whatever the customer typed when they claimed it (we don't collect names at
    signup). Anyone holding the code can check it, so it is personal data:
    exported, and erased with the account."""

    __tablename__ = "certificates"
    __table_args__ = (UniqueConstraint("user_id", "course_id", name="uq_certificate_user_course"),)

    id: Mapped[int] = mapped_column(Integer, primary_key=True)
    user_id: Mapped[int] = mapped_column(ForeignKey("users.id"), nullable=False, index=True)
    course_id: Mapped[int] = mapped_column(ForeignKey("courses.id"), nullable=False)
    code: Mapped[str] = mapped_column(String(19), unique=True, nullable=False)  # XXXX-XXXX-XXXX-XXXX
    name: Mapped[str] = mapped_column(String(80), nullable=False)
    issued_at: Mapped[datetime] = mapped_column(DateTime, nullable=False, default=utcnow_naive)


class SupportTicket(Base):
    """A message to the support team, from the contact form or handed over by the
    assistant. Personal data: kept for SUPPORT_TICKET_RETENTION_DAYS, included in
    the data export, erased with the account."""

    __tablename__ = "support_tickets"

    id: Mapped[int] = mapped_column(Integer, primary_key=True)
    # NULL when the sender wasn't logged in
    user_id: Mapped[int | None] = mapped_column(ForeignKey("users.id"), nullable=True, index=True)
    email: Mapped[str] = mapped_column(String(255), nullable=False, index=True)
    subject: Mapped[str] = mapped_column(String(150), nullable=False)
    message: Mapped[str] = mapped_column(Text, nullable=False)
    source: Mapped[str] = mapped_column(String(20), nullable=False, default="form")  # form | assistant
    created_at: Mapped[datetime] = mapped_column(DateTime, nullable=False, default=utcnow_naive)


class Order(Base):
    __tablename__ = "orders"

    id: Mapped[int] = mapped_column(Integer, primary_key=True)
    customer_name: Mapped[str] = mapped_column(String(255), nullable=False)
    email: Mapped[str] = mapped_column(String(255), nullable=False, index=True)
    company: Mapped[str | None] = mapped_column(String(255), nullable=True)
    vat_number: Mapped[str | None] = mapped_column(String(30), nullable=True)
    country: Mapped[str | None] = mapped_column(String(100), nullable=True)
    product: Mapped[str] = mapped_column(String(20), nullable=False)
    price: Mapped[float] = mapped_column(Numeric(8, 2), nullable=False)
    order_date: Mapped[date] = mapped_column(Date, nullable=False)
    account_created: Mapped[bool] = mapped_column(Boolean, nullable=False, default=False)
    # NULL for historical orders imported from the original Excel export
    # (matched to a user by email only, same as the real export was). Set for
    # anything bought live through the new checkout flow (see routers/orders.py).
    user_id: Mapped[int | None] = mapped_column(ForeignKey("users.id"), nullable=True, index=True)
    # When the customer ticked "I agree to the Terms / request immediate access"
    # at checkout. NULL for historical orders.
    consent_at: Mapped[datetime | None] = mapped_column(DateTime, nullable=True)
    # The promo code used at checkout and how much it took off the price (excl. VAT).
    # `price` is already the discounted amount, which is what the invoice carries.
    promo_code: Mapped[str | None] = mapped_column(String(30), nullable=True)
    discount_amount: Mapped[float | None] = mapped_column(Numeric(8, 2), nullable=True)
    # Set when the customer used a friend's invite code: who gets the reward once this is paid,
    # and when they got it. A plain number, not a foreign key: it must survive the friend's account deletion.
    referrer_id: Mapped[int | None] = mapped_column(Integer, nullable=True)
    referral_rewarded_at: Mapped[datetime | None] = mapped_column(DateTime, nullable=True)

    invoices: Mapped[list["Invoice"]] = relationship(back_populates="order")


class PromoCode(Base):
    __tablename__ = "promo_codes"

    id: Mapped[int] = mapped_column(Integer, primary_key=True)
    code: Mapped[str] = mapped_column(String(30), unique=True, nullable=False, index=True)
    percent_off: Mapped[int] = mapped_column(Integer, nullable=False)
    # NULL = unlimited uses / never expires
    max_uses: Mapped[int | None] = mapped_column(Integer, nullable=True)
    used_count: Mapped[int] = mapped_column(Integer, nullable=False, default=0)
    expires_on: Mapped[date | None] = mapped_column(Date, nullable=True)
    active: Mapped[bool] = mapped_column(Boolean, nullable=False, default=True)
    created_at: Mapped[datetime] = mapped_column(DateTime, nullable=False, default=utcnow_naive)


class Invoice(Base):
    __tablename__ = "invoices"

    id: Mapped[int] = mapped_column(Integer, primary_key=True)
    invoice_number: Mapped[str] = mapped_column(String(20), unique=True, nullable=False, index=True)
    order_id: Mapped[int | None] = mapped_column(ForeignKey("orders.id"), nullable=True)
    # Not in the original field list, but added: the candidates endpoint needs
    # to filter open invoices by date proximity to a bank transaction, and the
    # real invoice register has this column anyway (Facturen 2026.xlsx).
    invoice_date: Mapped[date] = mapped_column(Date, nullable=False)
    amount: Mapped[float] = mapped_column(Numeric(8, 2), nullable=False)
    vat_amount: Mapped[float] = mapped_column(Numeric(8, 2), nullable=False)
    status: Mapped[InvoiceStatus] = mapped_column(
        Enum(InvoiceStatus), nullable=False, default=InvoiceStatus.unpaid
    )
    # The Stripe Checkout session of the latest card attempt; NULL for invoices
    # paid (or still to be paid) by bank transfer. Kept for support and refunds.
    stripe_session_id: Mapped[str | None] = mapped_column(String(100), nullable=True)
    # The Stripe payment that settled the invoice, if it was paid by card: what a refund is made against.
    stripe_payment_intent: Mapped[str | None] = mapped_column(String(100), nullable=True)
    # Set when the money went back to the customer (app/billing.py::refund_invoice). The invoice
    # stays "paid" in the books; this says it was reversed. `refund_ref` is Stripe's refund id,
    # "stripe-dashboard" for one made on Stripe's side, or "manual" for a bank transfer staff made.
    refunded_at: Mapped[datetime | None] = mapped_column(DateTime, nullable=True)
    refund_ref: Mapped[str | None] = mapped_column(String(100), nullable=True)
    # What went back, VAT included. NULL on a refund means the whole invoice total.
    refund_amount: Mapped[float | None] = mapped_column(Numeric(8, 2), nullable=True)

    order: Mapped["Order | None"] = relationship(back_populates="invoices")
    bank_transactions: Mapped[list["BankTransaction"]] = relationship(back_populates="matched_invoice")


class BankTransaction(Base):
    __tablename__ = "bank_transactions"

    id: Mapped[int] = mapped_column(Integer, primary_key=True)
    date: Mapped[date] = mapped_column(Date, nullable=False)
    counterparty_name: Mapped[str] = mapped_column(String(255), nullable=False)
    amount: Mapped[float] = mapped_column(Numeric(8, 2), nullable=False)
    remark: Mapped[str | None] = mapped_column(String(255), nullable=True)
    matched_invoice_id: Mapped[int | None] = mapped_column(ForeignKey("invoices.id"), nullable=True)

    matched_invoice: Mapped["Invoice | None"] = relationship(back_populates="bank_transactions")
