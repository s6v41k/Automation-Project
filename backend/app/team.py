"""Team licences: one buyer, up to TEAM_SEATS people.

The buyer (the "owner") invites colleagues by email. A colleague who accepts gets
access for as long as the owner's plan runs: their end date follows the owner's, and
renewing the plan renews everyone. Nothing here charges or invoices anyone; it only
decides who may watch.
"""

import secrets
from datetime import timedelta

from sqlalchemy.orm import Session

from app.config import TEAM_INVITE_DAYS, TEAM_SEATS
from app.models import Invoice, InvoiceStatus, Order, TeamInvite, User, utcnow_naive


def is_owner(db: Session, user: User) -> bool:
    if user.product == "team":
        return True
    return (
        db.query(Order.id)
        .join(Invoice, Invoice.order_id == Order.id)
        .filter(Order.user_id == user.id, Order.product == "team", Invoice.status == InvoiceStatus.paid)
        .first()
        is not None
    )


def members_of(db: Session, owner: User) -> list[User]:
    return db.query(User).filter(User.team_owner_id == owner.id).order_by(User.email).all()


def open_invites(db: Session, owner: User) -> list[TeamInvite]:
    return (
        db.query(TeamInvite)
        .filter(TeamInvite.owner_id == owner.id, TeamInvite.expires_at > utcnow_naive())
        .order_by(TeamInvite.id)
        .all()
    )


def seats_used(db: Session, owner: User) -> int:
    """The owner, the colleagues who joined, and invitations still waiting for an answer."""
    return 1 + len(members_of(db, owner)) + len(open_invites(db, owner))


def free_seats(db: Session, owner: User) -> int:
    return TEAM_SEATS - seats_used(db, owner)


def new_invite(owner: User, email: str) -> TeamInvite:
    return TeamInvite(
        owner_id=owner.id,
        email=email.strip().lower(),
        token=secrets.token_urlsafe(32),
        expires_at=utcnow_naive() + timedelta(days=TEAM_INVITE_DAYS),
    )


def sync_members(db: Session, owner: User) -> None:
    """Call after the owner's plan changed: everyone on the team runs until at least as long."""
    for member in members_of(db, owner):
        if owner.end_date and (member.end_date is None or member.end_date < owner.end_date):
            member.end_date = owner.end_date
        member.active = True


def release_member(member: User, owner: User) -> None:
    """Take a colleague off the team. They keep access only if they have a plan of their own
    that runs longer than the team's."""
    member.team_owner_id = None
    if member.end_date is None or owner.end_date is None or member.end_date <= owner.end_date:
        member.active = False

