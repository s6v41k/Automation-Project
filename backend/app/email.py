import smtplib
from email.message import EmailMessage

from app.config import MAIL_FROM, SMTP_HOST, SMTP_PORT


def send_email(to: str, subject: str, body: str) -> None:
    msg = EmailMessage()
    msg["From"] = MAIL_FROM
    msg["To"] = to
    msg["Subject"] = subject
    msg.set_content(body)

    with smtplib.SMTP(SMTP_HOST, SMTP_PORT, timeout=10) as smtp:
        smtp.send_message(msg)


def send_verification_email(to: str, token: str, frontend_url: str) -> None:
    link = f"{frontend_url}/verify-email?token={token}"
    send_email(
        to,
        "Confirm your LoopCasts account",
        f"Welcome to LoopCasts!\n\nConfirm your email address to activate your account:\n{link}\n\n"
        "This link expires in 24 hours.",
    )


def send_password_reset_email(to: str, token: str, frontend_url: str) -> None:
    link = f"{frontend_url}/reset-password?token={token}"
    send_email(
        to,
        "Reset your LoopCasts password",
        f"Someone requested a password reset for this account.\n\n"
        f"Reset your password:\n{link}\n\n"
        "This link expires in 1 hour. If you didn't request this, you can ignore this email.",
    )


def send_password_changed_email(to: str) -> None:
    send_email(
        to,
        "Your LoopCasts password was changed",
        "Your password was just changed. If this wasn't you, reset your password immediately "
        "and contact support.",
    )


def send_login_otp_email(to: str, code: str) -> None:
    send_email(
        to,
        "Your LoopCasts login code",
        f"Your one-time login code is: {code}\n\nIt expires in 10 minutes.",
    )


def send_order_confirmation_email(
    to: str, invoice_number: str, product: str, amount: float, vat_amount: float
) -> None:
    total = amount + vat_amount
    send_email(
        to,
        f"Your LoopCasts order ({invoice_number})",
        f"Thanks for your order!\n\n"
        f"Plan: {product}\n"
        f"Invoice: {invoice_number}\n"
        f"Amount: {amount:.2f} + {vat_amount:.2f} VAT = {total:.2f}\n\n"
        "This invoice is unpaid until a matching payment comes in — your plan activates "
        "automatically once that happens.",
    )
