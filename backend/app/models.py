import enum
from datetime import date

from sqlalchemy import Boolean, Date, Enum, ForeignKey, Integer, Numeric, String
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


class User(Base):
    __tablename__ = "users"

    id: Mapped[int] = mapped_column(Integer, primary_key=True)
    email: Mapped[str] = mapped_column(String(255), unique=True, nullable=False, index=True)
    password_hash: Mapped[str] = mapped_column(String(255), nullable=False)
    product: Mapped[str] = mapped_column(String(20), nullable=False)
    start_date: Mapped[date | None] = mapped_column(Date, nullable=True)
    end_date: Mapped[date | None] = mapped_column(Date, nullable=True)
    active: Mapped[bool] = mapped_column(Boolean, nullable=False, default=True)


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

    invoices: Mapped[list["Invoice"]] = relationship(back_populates="order")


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
