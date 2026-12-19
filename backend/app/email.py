import logging
import smtplib
from collections.abc import Callable
from email.message import EmailMessage

from app.config import MAIL_FROM, PAYMENT_BENEFICIARY, PAYMENT_IBAN, SMTP_HOST, SMTP_PORT

logger = logging.getLogger(__name__)


def send_email(to: str, subject: str, body: str, attachments: list[tuple[str, bytes, str]] | None = None) -> None:
    """attachments: (filename, content, "maintype/subtype")."""
    msg = EmailMessage()
    msg["From"] = MAIL_FROM
    msg["To"] = to
    msg["Subject"] = subject
    msg.set_content(body)
    for filename, content, mime in attachments or []:
        maintype, _, subtype = mime.partition("/")
        msg.add_attachment(content, maintype=maintype, subtype=subtype, filename=filename)

    with smtplib.SMTP(SMTP_HOST, SMTP_PORT, timeout=10) as smtp:
        smtp.send_message(msg)


def send_safely(send: Callable[..., None], *args) -> bool:
    """Run one of the send_*_email helpers, logging instead of raising if the
    mail server is down. For flows whose HTTP response is deliberately the same
    either way (registration, password reset), a 500 here would both lose the
    user's request and leak that something email-related went wrong."""
    try:
        send(*args)
    except (smtplib.SMTPException, OSError):
        logger.exception("Could not send email via %s", send.__name__)
        return False
    return True


def send_verification_email(to: str, token: str, frontend_url: str) -> None:
    link = f"{frontend_url}/verify-email?token={token}"
    send_email(
        to,
        "Confirm your LoopCasts account",
        f"Welcome to LoopCasts!\n\nConfirm your email address to activate your account:\n{link}\n\n"
        "This link expires in 24 hours. If you didn't create an account, you can ignore this email.",
    )


def send_account_exists_email(to: str, frontend_url: str) -> None:
    send_email(
        to,
        "You already have a LoopCasts account",
        "Someone (hopefully you) tried to sign up for LoopCasts with this email address, "
        "but an account for it already exists.\n\n"
        f"Log in: {frontend_url}/login\n"
        f"Forgot your password? Reset it: {frontend_url}/forgot-password\n\n"
        "If this wasn't you, you can ignore this email — nothing has changed on your account.",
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
        "Your password was just changed, and any other devices that were logged in have been "
        "logged out. If this wasn't you, reset your password immediately and contact support.",
    )


def send_login_otp_email(to: str, code: str) -> None:
    send_email(
        to,
        "Your LoopCasts login code",
        f"Your one-time login code is: {code}\n\nIt expires in 10 minutes. "
        "If you didn't try to log in, change your password.",
    )


def send_account_deleted_email(to: str) -> None:
    send_email(
        to,
        "Your LoopCasts account was deleted",
        "Your LoopCasts account and the personal data tied to it have been deleted, as you "
        "requested.\n\n"
        "Invoices and order records are kept for as long as accounting and tax law requires "
        "(see our Privacy Policy). If you didn't ask for this, contact us right away.",
    )


def send_referral_reward_email(to: str, days: int, new_end_date: str) -> None:
    send_email(
        to,
        "A friend joined LoopCasts with your code",
        f"A friend just paid for their first plan with your invite code, so we've added {days} days to your access.\n\n"
        f"Your plan now runs until {new_end_date}.\n\n"
        "Thanks for spreading the word. Your code and what it has earned are in your account.\n",
    )


def send_order_confirmation_email(
    to: str,
    invoice_number: str,
    product: str,
    amount: float,
    vat_amount: float,
    invoice_pdf: bytes | None = None,
) -> None:
    total = amount + vat_amount
    if PAYMENT_IBAN:
        how_to_pay = (
            f"Pay {total:.2f} EUR by bank transfer:\n"
            f"  To: {PAYMENT_BENEFICIARY or 'LoopCasts BV'}\n"
            f"  IBAN: {PAYMENT_IBAN}\n"
            f"  Reference: {invoice_number}  (please include it — it's how we match your payment)\n"
        )
    else:
        how_to_pay = f"Pay {total:.2f} EUR by bank transfer, quoting {invoice_number} as the reference.\n"
    send_email(
        to,
        f"Your LoopCasts order ({invoice_number})",
        "Thanks for your order!\n\n"
        f"Plan: {product}\n"
        f"Invoice: {invoice_number}\n"
        f"Amount: {amount:.2f} + {vat_amount:.2f} VAT = {total:.2f} EUR\n\n"
        f"{how_to_pay}\n"
        "Your plan activates once we've matched your payment (payments are processed daily). "
        "It does not renew automatically — we'll email you before it ends, and nothing is "
        "charged unless you place a new order.\n\n"
        "Ordered by mistake? You can cancel an unpaid order any time from your account."
        + ("\n\nThe invoice is attached as a PDF." if invoice_pdf else ""),
        attachments=[(f"invoice-{invoice_number}.pdf", invoice_pdf, "application/pdf")] if invoice_pdf else None,
    )


def send_certificate_email(to: str, course_title: str, code: str, verify_url: str, pdf: bytes | None) -> None:
    send_email(
        to,
        f"Your LoopCasts certificate: {course_title}",
        f"Congratulations, you finished {course_title}!\n\n"
        + ("Your certificate is attached as a PDF. " if pdf else "You can download your certificate from your account. ")
        + "It also lives in your account under Certificates.\n\n"
        f"Anyone you share the code with can check it is genuine:\n  Code: {code}\n  {verify_url}\n",
        attachments=[(f"certificate-{code}.pdf", pdf, "application/pdf")] if pdf else None,
    )


def send_continue_course_email(
    to: str, course_title: str, completed: int, total: int, link: str, unsubscribe_url: str
) -> None:
    send_email(
        to,
        f"Pick up where you left off: {course_title}",
        f"You've done {completed} of {total} lessons of {course_title}. "
        f"The next one is waiting:\n\n{link}\n\n"
        "Your progress is saved, so it opens right where you stopped.\n\n"
        "-- \nDon't want these? Stop reminder emails with one click:\n"
        f"{unsubscribe_url}\n",
    )


def send_refund_email(
    to: str, invoice_number: str, amount: float, by_card: bool, credit_note: bytes | None = None
) -> None:
    how = (
        "It goes back to the card you paid with; your bank usually shows it within 5 to 10 days."
        if by_card
        else "We'll send it back by bank transfer to the account it came from; reply to this email if that account has changed."
    )
    send_email(
        to,
        f"Your LoopCasts refund ({invoice_number})",
        f"We've refunded {amount:.2f} EUR of invoice {invoice_number}.\n\n{how}\n\n"
        "The access that order gave you has ended. Your account and your progress are kept, "
        "and you can place a new order any time.\n"
        + ("\nThe credit note is attached as a PDF." if credit_note else ""),
        attachments=[(f"credit-note-CN-{invoice_number}.pdf", credit_note, "application/pdf")] if credit_note else None,
    )


def send_new_course_email(
    to: str, title: str, level: str, minutes: int, link: str, unsubscribe_url: str
) -> None:
    hours, rest = divmod(minutes, 60)
    length = f"{hours}h {rest:02d}m" if hours else f"{rest} min"
    send_email(
        to,
        f"New on LoopCasts: {title}",
        f"A new {level} course just went live: {title} ({length}).\n\n"
        f"Have a look: {link}\n\n"
        "It's included in every plan.\n\n"
        "-- \nYou get this because you asked for new-course emails. Stop them with one click:\n"
        f"{unsubscribe_url}\n",
    )


def send_team_invite_email(to: str, owner_email: str, link: str, days_valid: int) -> None:
    send_email(
        to,
        f"{owner_email} invited you to their LoopCasts team",
        f"{owner_email} has a LoopCasts team licence and invited you to join it.\n\n"
        "Accepting gives you access to all courses for as long as their plan runs. "
        "Sign in (or create an account) with this email address, then open:\n\n"
        f"{link}\n\n"
        f"The invitation is valid for {days_valid} days and only works for {to}.\n"
        "If you don't know this person, ignore this email: nothing happens unless you accept.\n",
    )
