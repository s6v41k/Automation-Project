"""Erasing a customer account, whoever asks for it (the customer, or an admin).

Invoices and the orders behind them are *kept* but detached from the account:
accounting/tax law obliges us to retain them, which is a lawful ground for keeping
them despite an erasure request (GDPR Art. 17(3)(b)). The Privacy Policy says exactly this.
"""

from sqlalchemy import func, or_
from sqlalchemy.orm import Session

from app.models import (
    AuthToken,
    Certificate,
    Favorite,
    LessonProgress,
    Order,
    Review,
    ReviewReport,
    SupportTicket,
    TeamInvite,
    User,
)


def tickets_of(db: Session, user: User):
    # Sent while logged in, or while logged out from the same address: same person.
    return db.query(SupportTicket).filter(
        or_(SupportTicket.user_id == user.id, func.lower(SupportTicket.email) == user.email.lower())
    )


def erase_user(db: Session, user: User) -> None:
    """Delete the account and what's tied to it. Does not commit: the caller does."""
    db.query(AuthToken).filter(AuthToken.user_id == user.id).delete()
    db.query(LessonProgress).filter(LessonProgress.user_id == user.id).delete()
    db.query(Certificate).filter(Certificate.user_id == user.id).delete()
    db.query(Favorite).filter(Favorite.user_id == user.id).delete()
    # reports they made, and reports about their own reviews, go with them
    db.query(ReviewReport).filter(ReviewReport.user_id == user.id).delete()
    own = db.query(Review.id).filter(Review.user_id == user.id)
    db.query(ReviewReport).filter(ReviewReport.review_id.in_(own)).delete(synchronize_session=False)
    db.query(Review).filter(Review.user_id == user.id).delete()
    tickets_of(db, user).delete(synchronize_session=False)
    db.query(Order).filter(Order.user_id == user.id).update({"user_id": None})
    # orders their code discounted stay (they are invoices) but no longer point at them
    db.query(Order).filter(Order.referrer_id == user.id).update({"referrer_id": None})
    # A team licence ends with its owner's account: pending invitations go, and the
    # colleagues are no longer linked (they keep access until their end date).
    db.query(TeamInvite).filter(TeamInvite.owner_id == user.id).delete()
    db.query(User).filter(User.team_owner_id == user.id).update({"team_owner_id": None})
    db.delete(user)
