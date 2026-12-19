"""Promo codes: checking one, and what it does to a price."""

from datetime import date

from sqlalchemy import or_, update
from sqlalchemy.orm import Session

from app.config import VAT_RATE
from app.models import PromoCode


class PromoError(Exception):
    """A code that can't be used. The message is shown to the customer as is."""


def normalise(code: str) -> str:
    return code.strip().upper()


def find_usable(db: Session, code: str, today: date | None = None) -> PromoCode:
    promo = db.query(PromoCode).filter(PromoCode.code == normalise(code)).first()
    # A paused code and one that never existed look the same from outside.
    if promo is None or not promo.active:
        raise PromoError("That code isn't valid")
    if promo.expires_on is not None and promo.expires_on < (today or date.today()):
        raise PromoError("That code has expired")
    if promo.max_uses is not None and promo.used_count >= promo.max_uses:
        raise PromoError("That code has been used up")
    return promo


def discounted(price: float, percent_off: int) -> tuple[float, float, float, float]:
    """(net, vat, total, discount) for a list price excl. VAT."""
    net = round(price * (100 - percent_off) / 100, 2)
    vat = round(net * VAT_RATE, 2)
    return net, vat, round(net + vat, 2), round(price - net, 2)


def take_one_use(db: Session, promo: PromoCode) -> None:
    """Count a use, atomically: two customers racing for the last use can't both get it."""
    taken = db.execute(
        update(PromoCode)
        .where(
            PromoCode.id == promo.id,
            or_(PromoCode.max_uses.is_(None), PromoCode.used_count < PromoCode.max_uses),
        )
        .values(used_count=PromoCode.used_count + 1)
    ).rowcount
    if not taken:
        raise PromoError("That code has been used up")


def give_back_one_use(db: Session, code: str) -> None:
    """An order that was cancelled unpaid frees its use again."""
    db.execute(update(PromoCode).where(PromoCode.code == code, PromoCode.used_count > 0).values(used_count=PromoCode.used_count - 1))
