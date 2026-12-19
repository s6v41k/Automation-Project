"""The customer's own invite code and what it has earned."""

from fastapi import APIRouter, Depends
from sqlalchemy.orm import Session

from app import referral
from app.database import get_db
from app.deps import get_current_user
from app.models import User
from app.schemas import ReferralOut

router = APIRouter()


@router.get("/referrals/me", response_model=ReferralOut)
def my_referrals(user: User = Depends(get_current_user), db: Session = Depends(get_db)):
    referral.ensure_code(db, user)
    db.commit()
    return referral.stats(db, user)
