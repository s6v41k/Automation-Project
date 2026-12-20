"""Staff-side customer accounts and the audit trail.

Same guard as the rest of /internal: a staff login or the internal key. Turning an
account on or off is in routers/internal.py (the automation uses those too); here is
what only people need: finding a customer, giving them extra time, reading the log.
"""

from datetime import date, datetime, timedelta

from fastapi import APIRouter, Depends, HTTPException, Query, status
from pydantic import BaseModel, ConfigDict, Field
from sqlalchemy.orm import Session

from app import audit
from app.database import get_db
from app.deps import admin_actor, staff_actor
from app.email import send_account_removed_email, send_safely
from app.erasure import erase_user
from app.models import AuditEntry, User
from app.team import sync_members

router = APIRouter(prefix="/internal", dependencies=[Depends(staff_actor)])


class UserRow(BaseModel):
    model_config = ConfigDict(from_attributes=True)

    id: int
    email: str
    product: str
    active: bool
    end_date: date | None
    email_verified: bool
    is_staff: bool
    staff_role: str


class UserPage(BaseModel):
    items: list[UserRow]
    total: int


class ExtendIn(BaseModel):
    days: int = Field(ge=1, le=366)


class AuditRow(BaseModel):
    model_config = ConfigDict(from_attributes=True)

    id: int
    created_at: datetime
    actor: str
    action: str
    target: str
    detail: str | None


class AuditPage(BaseModel):
    items: list[AuditRow]
    total: int


@router.get("/users", response_model=UserPage)
def search_users(
    q: str | None = Query(default=None, max_length=100),
    limit: int = Query(default=20, ge=1, le=100),
    offset: int = Query(default=0, ge=0),
    db: Session = Depends(get_db),
):
    query = db.query(User)
    if q and q.strip():
        query = query.filter(User.email.icontains(q.strip(), autoescape=True))
    total = query.count()
    return UserPage(items=query.order_by(User.email).offset(offset).limit(limit).all(), total=total)


@router.post("/users/{user_id}/extend", response_model=UserRow)
def extend_plan(user_id: int, payload: ExtendIn, db: Session = Depends(get_db), actor: str = Depends(staff_actor)):
    """Give a customer more time (a goodwill gesture, a missed payment sorted out by hand).
    Counts from today, or from the current end if that is still ahead, and switches the account on."""
    user = db.get(User, user_id)
    if not user:
        raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="Account not found")
    today = date.today()
    base = user.end_date if user.end_date and user.end_date > today else today
    user.end_date = base + timedelta(days=payload.days)
    user.active = True
    sync_members(db, user)
    audit.record(db, actor, "user.extend", f"user:{user.id}", f"+{payload.days} days, now until {user.end_date}")
    db.commit()
    db.refresh(user)
    return user


@router.delete("/users/{user_id}", status_code=status.HTTP_204_NO_CONTENT)
def delete_user(user_id: int, db: Session = Depends(get_db), actor: str = Depends(admin_actor)):
    """Erase a customer's account the way they could themselves (what is kept: app/erasure.py).

    Only an admin signed in on the site: the automation key can't do this, and neither can
    staff accounts be erased here, so nobody locks the team out by a misclick.
    """
    if not actor.startswith("staff:"):
        raise HTTPException(status_code=status.HTTP_403_FORBIDDEN, detail="Accounts are erased from a signed-in admin session only")
    user = db.get(User, user_id)
    if not user:
        raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="Account not found")
    if user.is_staff:
        raise HTTPException(status_code=status.HTTP_409_CONFLICT, detail="Staff accounts can't be erased here; remove the staff role first")
    email = user.email
    erase_user(db, user)
    # the log keeps the id only: the address is exactly what was erased
    audit.record(db, actor, "user.delete", f"user:{user_id}", "account erased")
    db.commit()
    send_safely(send_account_removed_email, email)


@router.get("/audit", response_model=AuditPage)
def read_audit_log(
    limit: int = Query(default=25, ge=1, le=100),
    offset: int = Query(default=0, ge=0),
    db: Session = Depends(get_db),
):
    query = db.query(AuditEntry)
    total = query.count()
    items = query.order_by(AuditEntry.id.desc()).offset(offset).limit(limit).all()
    return AuditPage(items=items, total=total)
