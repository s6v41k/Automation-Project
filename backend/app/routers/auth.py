import secrets
from datetime import timedelta

from fastapi import APIRouter, Depends, HTTPException, status
from sqlalchemy.orm import Session

from app.config import (
    EMAIL_VERIFICATION_TOKEN_MINUTES,
    FRONTEND_URL,
    LOGIN_OTP_MINUTES,
    PASSWORD_RESET_TOKEN_MINUTES,
)
from app.database import get_db
from app.email import (
    send_login_otp_email,
    send_password_changed_email,
    send_password_reset_email,
    send_verification_email,
)
from app.models import AuthToken, AuthTokenPurpose, User, utcnow_naive
from app.schemas import (
    LoginRequest,
    LoginStepResponse,
    RegisterRequest,
    RequestPasswordResetRequest,
    ResetPasswordRequest,
    StatusResponse,
    TokenResponse,
    VerifyEmailRequest,
    VerifyOtpRequest,
)
from app.security import create_access_token, hash_password, verify_password

router = APIRouter(prefix="/auth")


def _issue_token(db: Session, user: User, purpose: AuthTokenPurpose, minutes: int, *, numeric: bool = False) -> str:
    value = f"{secrets.randbelow(1_000_000):06d}" if numeric else secrets.token_hex(32)
    db.add(
        AuthToken(
            user_id=user.id,
            purpose=purpose,
            token=value,
            expires_at=utcnow_naive() + timedelta(minutes=minutes),
        )
    )
    db.commit()
    return value


def _consume_token(
    db: Session, purpose: AuthTokenPurpose, value: str, *, user_id: int | None = None
) -> AuthToken | None:
    query = db.query(AuthToken).filter(
        AuthToken.purpose == purpose, AuthToken.token == value, AuthToken.used.is_(False)
    )
    if user_id is not None:
        query = query.filter(AuthToken.user_id == user_id)
    record = query.order_by(AuthToken.id.desc()).first()
    if not record or record.expires_at < utcnow_naive():
        return None
    record.used = True
    db.commit()
    return record


@router.post("/register", response_model=StatusResponse, status_code=status.HTTP_201_CREATED)
def register(payload: RegisterRequest, db: Session = Depends(get_db)):
    if db.query(User).filter(User.email == payload.email).first():
        raise HTTPException(status_code=status.HTTP_409_CONFLICT, detail="Email already registered")

    user = User(
        email=payload.email,
        password_hash=hash_password(payload.password),
        product="trial",
        start_date=utcnow_naive().date(),
        end_date=None,
        active=True,
        email_verified=False,
    )
    db.add(user)
    db.commit()
    db.refresh(user)

    token = _issue_token(db, user, AuthTokenPurpose.verify_email, EMAIL_VERIFICATION_TOKEN_MINUTES)
    send_verification_email(user.email, token, FRONTEND_URL)
    return StatusResponse()


@router.post("/verify-email", response_model=StatusResponse)
def verify_email(payload: VerifyEmailRequest, db: Session = Depends(get_db)):
    record = _consume_token(db, AuthTokenPurpose.verify_email, payload.token)
    if not record:
        raise HTTPException(status_code=status.HTTP_400_BAD_REQUEST, detail="Invalid or expired token")
    user = db.query(User).filter(User.id == record.user_id).first()
    user.email_verified = True
    db.commit()
    return StatusResponse()


@router.post("/login", response_model=LoginStepResponse)
def login(payload: LoginRequest, db: Session = Depends(get_db)):
    user = db.query(User).filter(User.email == payload.email).first()
    if not user or not user.active or not verify_password(payload.password, user.password_hash):
        raise HTTPException(status_code=status.HTTP_401_UNAUTHORIZED, detail="Invalid email or password")
    if not user.email_verified:
        raise HTTPException(status_code=status.HTTP_403_FORBIDDEN, detail="Verify your email before logging in")

    code = _issue_token(db, user, AuthTokenPurpose.login_otp, LOGIN_OTP_MINUTES, numeric=True)
    send_login_otp_email(user.email, code)
    return LoginStepResponse()


@router.post("/verify-otp", response_model=TokenResponse)
def verify_otp(payload: VerifyOtpRequest, db: Session = Depends(get_db)):
    user = db.query(User).filter(User.email == payload.email).first()
    if not user:
        raise HTTPException(status_code=status.HTTP_401_UNAUTHORIZED, detail="Invalid code")
    record = _consume_token(db, AuthTokenPurpose.login_otp, payload.code, user_id=user.id)
    if not record:
        raise HTTPException(status_code=status.HTTP_401_UNAUTHORIZED, detail="Invalid or expired code")
    token = create_access_token(subject=str(user.id))
    return TokenResponse(access_token=token)


@router.post("/request-password-reset", response_model=StatusResponse)
def request_password_reset(payload: RequestPasswordResetRequest, db: Session = Depends(get_db)):
    user = db.query(User).filter(User.email == payload.email).first()
    if user:
        token = _issue_token(db, user, AuthTokenPurpose.reset_password, PASSWORD_RESET_TOKEN_MINUTES)
        send_password_reset_email(user.email, token, FRONTEND_URL)
    # Always 200 regardless of whether the email exists, so this endpoint
    # can't be used to enumerate registered addresses.
    return StatusResponse()


@router.post("/reset-password", response_model=StatusResponse)
def reset_password(payload: ResetPasswordRequest, db: Session = Depends(get_db)):
    record = _consume_token(db, AuthTokenPurpose.reset_password, payload.token)
    if not record:
        raise HTTPException(status_code=status.HTTP_400_BAD_REQUEST, detail="Invalid or expired token")
    user = db.query(User).filter(User.id == record.user_id).first()
    user.password_hash = hash_password(payload.new_password)
    db.commit()
    send_password_changed_email(user.email)
    return StatusResponse()
