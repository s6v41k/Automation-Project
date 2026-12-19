"""Staff-side promo codes: create them, pause them, see how often they were used.

Same guard as the rest of /internal (a staff login or the internal key). A code is
never deleted, only paused, so old orders keep pointing at a code that still exists.
"""

import re
from datetime import date, datetime

from fastapi import APIRouter, Depends, HTTPException, status
from pydantic import BaseModel, ConfigDict, Field, field_validator
from sqlalchemy.exc import IntegrityError
from sqlalchemy.orm import Session

from app import audit
from app.database import get_db
from app.deps import admin_actor, staff_actor
from app.models import PromoCode
from app.promo import normalise

router = APIRouter(prefix="/internal", dependencies=[Depends(staff_actor)])

# 100 % is left out on purpose: a free order has nothing to pay, and so nothing to match.
MAX_PERCENT = 90
CODE_PATTERN = re.compile(r"^[A-Z0-9][A-Z0-9-]{2,29}$")


class PromoIn(BaseModel):
    code: str = Field(max_length=30)
    percent_off: int = Field(ge=1, le=MAX_PERCENT)
    max_uses: int | None = Field(default=None, ge=1, le=1_000_000)
    expires_on: date | None = None

    @field_validator("code")
    @classmethod
    def _code(cls, value: str) -> str:
        value = normalise(value)
        if not CODE_PATTERN.match(value):
            raise ValueError("A code is 3 to 30 letters, digits or dashes")
        return value

    @field_validator("expires_on")
    @classmethod
    def _future(cls, value: date | None) -> date | None:
        if value is not None and value < date.today():
            raise ValueError("The expiry date is in the past")
        return value


class PromoPatch(BaseModel):
    active: bool | None = None
    max_uses: int | None = Field(default=None, ge=1, le=1_000_000)
    expires_on: date | None = None


class PromoOut(BaseModel):
    model_config = ConfigDict(from_attributes=True)

    id: int
    code: str
    percent_off: int
    max_uses: int | None
    used_count: int
    expires_on: date | None
    active: bool
    created_at: datetime


@router.get("/promos", response_model=list[PromoOut])
def list_promos(db: Session = Depends(get_db)):
    return db.query(PromoCode).order_by(PromoCode.id.desc()).all()


@router.post("/promos", response_model=PromoOut, status_code=status.HTTP_201_CREATED)
def create_promo(payload: PromoIn, db: Session = Depends(get_db), actor: str = Depends(admin_actor)):
    promo = PromoCode(**payload.model_dump())
    db.add(promo)
    try:
        db.flush()
    except IntegrityError as exc:
        db.rollback()
        raise HTTPException(status_code=status.HTTP_409_CONFLICT, detail="That code already exists") from exc
    audit.record(db, actor, "promo.create", f"promo:{promo.code}", f"{promo.percent_off}% off")
    db.commit()
    db.refresh(promo)
    return promo


@router.patch("/promos/{promo_id}", response_model=PromoOut)
def update_promo(promo_id: int, payload: PromoPatch, db: Session = Depends(get_db), actor: str = Depends(admin_actor)):
    promo = db.get(PromoCode, promo_id)
    if not promo:
        raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="Code not found")
    data = payload.model_dump(exclude_unset=True)
    if "active" in data and data["active"] is None:
        raise HTTPException(status_code=422, detail="active can't be empty")
    if data.get("expires_on") and data["expires_on"] < date.today():
        raise HTTPException(status_code=422, detail="The expiry date is in the past")
    for field, value in data.items():
        setattr(promo, field, value)
    audit.record(db, actor, "promo.update", f"promo:{promo.code}", ", ".join(f"{k}={v}" for k, v in data.items()))
    db.commit()
    db.refresh(promo)
    return promo
