"""What we can answer without a human: the FAQ page and the assistant's only source.

Everything here restates what the Terms, the Refund Policy and the checkout
already say, with numbers read from the config so they can't drift. If a fact
isn't in this list the assistant is told not to answer it (it hands over to
support instead).
"""

from app.config import (
    GRACE_PERIOD_DAYS,
    PRODUCT_PRICES,
    PRODUCT_RENEWAL_DAYS,
    SUPPORT_EMAIL,
    TEAM_SEATS,
    VAT_RATE,
    WITHDRAWAL_DAYS,
)
from app.knowledge_i18n import INCLUDING_VAT, LANGUAGES, PERIOD, PLAN_NAME, TEXT, TOPICS


def _plans() -> str:
    lines = []
    for product, net in PRODUCT_PRICES.items():
        total = round(net * (1 + VAT_RATE), 2)
        days = PRODUCT_RENEWAL_DAYS.get(product)
        period = f"{days} days of access" if days else "one-off purchase"
        lines.append(f"{product.capitalize()}: EUR {total:.2f} including VAT (EUR {net:.2f} + VAT), {period}")
    return "; ".join(lines)


def _english_entries() -> list[dict]:
    vat = round(VAT_RATE * 100)
    return [
        {
            "id": "how-to-order",
            "topic": "Ordering",
            "question": "How do I order a plan?",
            "answer": (
                "Log in, open My account and choose a plan. You review the price and tick the consent box, then "
                "place the order. We create an invoice and email you the bank-transfer details. Nothing is charged "
                "automatically."
            ),
        },
        {
            "id": "prices",
            "topic": "Ordering",
            "question": "How much do the plans cost?",
            "answer": f"{_plans()}. Prices include {vat}% VAT and there are no extra fees. Every plan includes all courses.",
        },
        {
            "id": "how-to-pay",
            "topic": "Ordering",
            "question": "How do I pay?",
            "answer": (
                "By bank transfer. Use the invoice number from your order email as the payment reference: we match "
                "payments to invoices by it. We don't take card payments at the moment."
            ),
        },
        {
            "id": "when-access-starts",
            "topic": "Ordering",
            "question": "When does my access start after I pay?",
            "answer": (
                "Once we have matched your payment. Payments are processed daily, so this usually takes up to one "
                "business day after the money reaches us; it can take longer if a payment is unclear and we need "
                "to ask you."
            ),
        },
        {
            "id": "cancel-order",
            "topic": "Ordering",
            "question": "Can I cancel an order?",
            "answer": (
                "An order you haven't paid can be cancelled at any time in the Purchase history section of your "
                "account. It costs nothing. For a paid order see the refund question below."
            ),
        },
        {
            "id": "auto-renewal",
            "topic": "Plans",
            "question": "Do plans renew automatically?",
            "answer": (
                "No. A plan ends on its end date and we never charge you for a new period unless you place a new "
                "order. We email a reminder shortly before it ends; you can switch reminders off in your account."
            ),
        },
        {
            "id": "plan-ends",
            "topic": "Plans",
            "question": "What happens when my plan ends?",
            "answer": (
                f"Access stays on for a {GRACE_PERIOD_DAYS}-day grace period and is then switched off. Your account "
                "and data remain until you delete them, and you can order again at any time."
            ),
        },
        {
            "id": "team-licence",
            "topic": "Plans",
            "question": "Who is covered by a team licence?",
            "answer": (
                f"A team licence covers {TEAM_SEATS} people: the person who buys it and up to {TEAM_SEATS - 1} colleagues. "
                "The buyer invites colleagues by email from the Team section of their account page, and can swap "
                "them at any time. Everyone has access for as long as the team plan runs, and renewing it renews "
                "all seats. An individual plan is for one person: please don't share your login."
            ),
        },
        {
            "id": "refund",
            "topic": "Refunds",
            "question": "Can I get a refund?",
            "answer": (
                f"Consumers can withdraw from a paid order within {WITHDRAWAL_DAYS} days without giving a reason: "
                f"email {SUPPORT_EMAIL} with your invoice number. For plans with a period, if access has already "
                "started the refund is reduced in proportion to the days used. For one-off purchases the right "
                "ends once access has started. You get a full refund, including VAT, if you paid twice or the "
                "wrong amount, or we couldn't give you the access you paid for. Refunds go back by bank "
                "transfer. The Refund Policy has the details."
            ),
            "link": "/refunds",
        },
        {
            "id": "login-code",
            "topic": "Account",
            "question": "I didn't get my login code",
            "answer": (
                "Every login needs a one-time code that we email to you. Check your spam folder, then use Resend "
                "code on the login page. A code is valid for a few minutes."
            ),
        },
        {
            "id": "forgot-password",
            "topic": "Account",
            "question": "I forgot my password",
            "answer": (
                "Use Forgot password on the login page. We email you a reset link that works for one hour. "
                "Resetting your password signs you out everywhere else."
            ),
            "link": "/forgot-password",
        },
        {
            "id": "verify-email",
            "topic": "Account",
            "question": "I didn't get the email to confirm my address",
            "answer": (
                "Check your spam folder. If it isn't there, try to log in: the page then offers "
                "Resend verification email."
            ),
        },
        {
            "id": "watching",
            "topic": "Courses",
            "question": "Why can't I watch a lesson?",
            "answer": (
                "Videos need an active plan: the course outline is open to everyone, the videos are not. Check My "
                "account to see whether your plan is active and when it ends. If it is active and a video still "
                "won't play, try another browser and contact support."
            ),
        },
        {
            "id": "downloads",
            "topic": "Courses",
            "question": "Can I download the videos?",
            "answer": (
                "No. The licence is for watching the courses yourself while your plan is active; copying, "
                "downloading, re-uploading or sharing them isn't allowed."
            ),
        },
        {
            "id": "your-data",
            "topic": "Privacy",
            "question": "How do I download or delete my data?",
            "answer": (
                "In My account, Your data & privacy: download everything we hold about you as a file, or delete "
                "your account (you confirm with your password). Invoices are kept, detached from your account, "
                "because accounting law requires it."
            ),
            "link": "/privacy",
        },
        {
            "id": "contact",
            "topic": "Support",
            "question": "How do I contact a person?",
            "answer": f"Use the contact form on the Help page, or email {SUPPORT_EMAIL}. We reply by email.",
            "link": "/help#contact",
        },
    ]


def _plans_in(lang: str) -> str:
    lines = []
    for product, net in PRODUCT_PRICES.items():
        days = PRODUCT_RENEWAL_DAYS.get(product)
        period = PERIOD[lang]["days"].format(n=days) if days else PERIOD[lang]["once"]
        total = f"{round(net * (1 + VAT_RATE), 2):.2f}"
        lines.append(
            f"{PLAN_NAME[lang].get(product, product.capitalize())}: "
            + INCLUDING_VAT[lang].format(total=total, net=f"{net:.2f}", period=period)
        )
    return "; ".join(lines)


def faq_entries(lang: str = "en") -> list[dict]:
    """The FAQ in English, Dutch ("nl") or French ("fr"); anything else gives English. The ids, order,
    links and numbers are the same in every language."""
    entries = _english_entries()
    if lang not in LANGUAGES:
        return entries
    context = {
        "plans": _plans_in(lang),
        "vat": round(VAT_RATE * 100),
        "grace": GRACE_PERIOD_DAYS,
        "seats": TEAM_SEATS,
        "colleagues": TEAM_SEATS - 1,
        "withdrawal": WITHDRAWAL_DAYS,
        "email": SUPPORT_EMAIL,
    }
    translated = []
    for entry in entries:
        question, answer = TEXT[lang][entry["id"]]
        translated.append(
            {**entry, "topic": TOPICS[lang][entry["topic"]], "question": question, "answer": answer.format(**context)}
        )
    return translated


def knowledge_text() -> str:
    """The same entries as one block of text for the assistant's prompt."""
    return "\n\n".join(f"Q: {e['question']}\nA: {e['answer']}" for e in faq_entries())
