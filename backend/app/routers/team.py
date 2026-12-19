"""Team licences: seats, invitations, joining and leaving. See app/team.py for the rules."""

from datetime import date, datetime

from fastapi import APIRouter, Depends, HTTPException, Request, Response, status
from pydantic import BaseModel, EmailStr
from sqlalchemy.orm import Session

from app import team
from app.config import FRONTEND_URL, TEAM_INVITE_DAYS, TEAM_SEATS
from app.database import get_db
from app.deps import get_current_user
from app.email import send_safely, send_team_invite_email
from app.models import TeamInvite, User, utcnow_naive
from app.rate_limit import check_rate_limit

router = APIRouter()

RATE_LIMIT_INVITES = (20, 60 * 60)  # per owner
RATE_LIMIT_LOOKUP = (30, 10 * 60)  # per client IP


class MemberOut(BaseModel):
    id: int
    email: str
    end_date: date | None


class InviteOut(BaseModel):
    id: int
    email: str
    expires_at: datetime


class TeamOut(BaseModel):
    role: str  # "owner" | "member" | "none"
    seats: int = TEAM_SEATS
    seats_used: int = 0
    members: list[MemberOut] = []
    invites: list[InviteOut] = []
    owner_email: str | None = None  # for a member: whose team this is
    valid_until: date | None = None
    plan_active: bool = True


class InviteRequest(BaseModel):
    email: EmailStr


class InvitePreview(BaseModel):
    owner_email: str
    email: str


class JoinRequest(BaseModel):
    token: str


def _team_view(db: Session, user: User) -> TeamOut:
    if user.team_owner_id:
        owner = db.get(User, user.team_owner_id)
        return TeamOut(
            role="member",
            owner_email=owner.email if owner else None,
            valid_until=user.end_date,
            plan_active=user.active,
        )
    if team.is_owner(db, user):
        members = team.members_of(db, user)
        invites = team.open_invites(db, user)
        return TeamOut(
            role="owner",
            seats_used=1 + len(members) + len(invites),
            members=[MemberOut(id=m.id, email=m.email, end_date=m.end_date) for m in members],
            invites=[InviteOut(id=i.id, email=i.email, expires_at=i.expires_at) for i in invites],
            valid_until=user.end_date,
            plan_active=user.active,
        )
    return TeamOut(role="none")


def _owner_or_403(db: Session, user: User) -> None:
    if user.team_owner_id or not team.is_owner(db, user):
        raise HTTPException(status_code=status.HTTP_403_FORBIDDEN, detail="Only the buyer of a team licence can do this")


@router.get("/team", response_model=TeamOut)
def my_team(user: User = Depends(get_current_user), db: Session = Depends(get_db)):
    return _team_view(db, user)


@router.post("/team/invites", response_model=TeamOut, status_code=status.HTTP_201_CREATED)
def invite_colleague(payload: InviteRequest, user: User = Depends(get_current_user), db: Session = Depends(get_db)):
    _owner_or_403(db, user)
    if not user.active:
        raise HTTPException(status_code=status.HTTP_403_FORBIDDEN, detail="Your team plan isn't active. Renew it to invite people")
    check_rate_limit(f"team-invite:{user.id}", *RATE_LIMIT_INVITES)

    email = payload.email.strip().lower()
    if email == user.email.lower():
        raise HTTPException(status_code=status.HTTP_400_BAD_REQUEST, detail="That's your own email address")
    if team.free_seats(db, user) <= 0:
        raise HTTPException(status_code=status.HTTP_409_CONFLICT, detail=f"All {TEAM_SEATS} seats are taken")
    if any(m.email.lower() == email for m in team.members_of(db, user)) or any(
        i.email == email for i in team.open_invites(db, user)
    ):
        raise HTTPException(status_code=status.HTTP_409_CONFLICT, detail="That person is already on your team or invited")
    existing = db.query(User).filter(User.email == email).first()
    if existing and (existing.team_owner_id or team.is_owner(db, existing)):
        raise HTTPException(status_code=status.HTTP_409_CONFLICT, detail="That person already has a team licence")

    invite = team.new_invite(user, email)
    db.add(invite)
    db.commit()
    send_safely(
        send_team_invite_email, email, user.email, f"{FRONTEND_URL}/team/join?token={invite.token}", TEAM_INVITE_DAYS
    )
    return _team_view(db, user)


@router.delete("/team/invites/{invite_id}", response_model=TeamOut)
def cancel_invite(invite_id: int, user: User = Depends(get_current_user), db: Session = Depends(get_db)):
    _owner_or_403(db, user)
    invite = db.query(TeamInvite).filter(TeamInvite.id == invite_id, TeamInvite.owner_id == user.id).first()
    if not invite:
        raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="Invitation not found")
    db.delete(invite)
    db.commit()
    return _team_view(db, user)


@router.delete("/team/members/{member_id}", response_model=TeamOut)
def remove_member(member_id: int, user: User = Depends(get_current_user), db: Session = Depends(get_db)):
    _owner_or_403(db, user)
    member = db.query(User).filter(User.id == member_id, User.team_owner_id == user.id).first()
    if not member:
        raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="That person isn't on your team")
    team.release_member(member, user)
    db.commit()
    return _team_view(db, user)


@router.post("/team/leave", status_code=status.HTTP_204_NO_CONTENT)
def leave_team(user: User = Depends(get_current_user), db: Session = Depends(get_db)):
    owner = db.get(User, user.team_owner_id) if user.team_owner_id else None
    if owner is None:
        raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="You aren't on a team")
    team.release_member(user, owner)
    db.commit()
    return Response(status_code=status.HTTP_204_NO_CONTENT)


def _live_invite(db: Session, token: str) -> TeamInvite:
    invite = db.query(TeamInvite).filter(TeamInvite.token == token).first()
    if not invite or invite.expires_at <= utcnow_naive():
        raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="This invitation is no longer valid")
    return invite


@router.get("/team/invites/{token}", response_model=InvitePreview)
def preview_invite(token: str, request: Request, db: Session = Depends(get_db)):
    """What the join page shows before anyone signs in: who invited, and for which address."""
    check_rate_limit(f"team-lookup:{request.client.host if request.client else 'unknown'}", *RATE_LIMIT_LOOKUP)
    invite = _live_invite(db, token)
    owner = db.get(User, invite.owner_id)
    return InvitePreview(owner_email=owner.email, email=invite.email)


@router.post("/team/join", response_model=TeamOut)
def join_team(payload: JoinRequest, user: User = Depends(get_current_user), db: Session = Depends(get_db)):
    invite = _live_invite(db, payload.token)
    if invite.email != user.email.lower():
        raise HTTPException(
            status_code=status.HTTP_403_FORBIDDEN, detail=f"This invitation was sent to {invite.email}. Sign in with that address"
        )
    owner = db.get(User, invite.owner_id)
    if user.team_owner_id or team.is_owner(db, user):
        raise HTTPException(status_code=status.HTTP_409_CONFLICT, detail="You already have a team licence")
    if owner is None or not owner.active:
        raise HTTPException(status_code=status.HTTP_409_CONFLICT, detail="This team's plan has ended")

    user.team_owner_id = owner.id
    user.active = True
    if owner.end_date and (user.end_date is None or user.end_date < owner.end_date):
        user.end_date = owner.end_date
    db.delete(invite)
    db.commit()
    return _team_view(db, user)
