import logging
import secrets
import smtplib
from datetime import timedelta

from fastapi import APIRouter, Depends, HTTPException, Request, status
from sqlalchemy.exc import IntegrityError
from sqlalchemy.orm import Session

from app.config import (
    EMAIL_VERIFICATION_TOKEN_MINUTES,
    FRONTEND_URL,
    LOGIN_OTP_MINUTES,
    PASSWORD_RESET_TOKEN_MINUTES,
    RATE_LIMIT_LOGIN,
    RATE_LIMIT_LOGIN_IP,
    RATE_LIMIT_OTP,
    RATE_LIMIT_OTP_SEND,
    RATE_LIMIT_PASSWORD_RESET_REQUEST,
    RATE_LIMIT_REGISTER,
    RATE_LIMIT_RESEND_VERIFICATION,
    RATE_LIMIT_RESET_PASSWORD,
    TERMS_VERSION,
)
from app.database import get_db
from app.deps import get_current_user
from app.email import (
    send_account_exists_email,
    send_login_otp_email,
    send_password_changed_email,
    send_password_reset_email,
    send_safely,
    send_verification_email,
)
from app.models import AuthToken, AuthTokenPurpose, User, utcnow_naive
from app.rate_limit import (
    check_rate_limit,
    clear_attempts,
    ensure_not_limited,
    record_attempt,
)
from app.schemas import (
    ChangePasswordRequest,
    LoginRequest,
    LoginStepResponse,
    RegisterRequest,
    RequestPasswordResetRequest,
    ResendVerificationRequest,
    ResetPasswordRequest,
    StatusResponse,
    TokenResponse,
    VerifyEmailRequest,
    VerifyOtpRequest,
)
from app.security import create_access_token, hash_password, verify_password

logger = logging.getLogger(__name__)
router = APIRouter(prefix="/auth")


def _client_ip(request: Request) -> str:
    return request.client.host if request.client else "unknown"


def _revoke_unused_tokens(db: Session, user_id: int, purpose: AuthTokenPurpose) -> None:
    db.query(AuthToken).filter(
        AuthToken.user_id == user_id, AuthToken.purpose == purpose, AuthToken.used.is_(False)
    ).update({"used": True})


def _purge_expired_tokens(db: Session) -> None:
    # Housekeeping so expired codes/links don't pile up (the Privacy Policy
    # promises they're purged). Runs whenever a new one is issued — there's no
    # scheduler in this app, and that's often enough for a table this small.
    db.query(AuthToken).filter(AuthToken.expires_at < utcnow_naive() - timedelta(days=1)).delete()


def _issue_token(db: Session, user: User, purpose: AuthTokenPurpose, minutes: int, *, numeric: bool = False) -> str:
    _purge_expired_tokens(db)
    # Only the newest link/code works: asking for a new one (resend) kills the
    # old one, so a stale email can't be used later.
    _revoke_unused_tokens(db, user.id, purpose)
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
def register(payload: RegisterRequest, request: Request, db: Session = Depends(get_db)):
    check_rate_limit(f"register:{_client_ip(request)}", *RATE_LIMIT_REGISTER)

    existing = db.query(User).filter(User.email == payload.email).first()
    if existing:
        # Same response as a brand-new signup, so this endpoint can't be used
        # to find out who has an account. The owner of the address gets told
        # by email instead (or, if they never confirmed, a fresh link).
        if not existing.email_verified:
            token = _issue_token(db, existing, AuthTokenPurpose.verify_email, EMAIL_VERIFICATION_TOKEN_MINUTES)
            send_safely(send_verification_email, existing.email, token, FRONTEND_URL)
        else:
            send_safely(send_account_exists_email, existing.email, FRONTEND_URL)
        return StatusResponse()

    user = User(
        email=payload.email,
        password_hash=hash_password(payload.password),
        product="trial",
        start_date=utcnow_naive().date(),
        end_date=None,
        active=True,
        email_verified=False,
        terms_accepted_at=utcnow_naive(),
        terms_version=TERMS_VERSION,
    )
    db.add(user)
    try:
        db.commit()
    except IntegrityError:
        # Two signups for the same address raced past the check above.
        db.rollback()
        return StatusResponse()
    db.refresh(user)

    token = _issue_token(db, user, AuthTokenPurpose.verify_email, EMAIL_VERIFICATION_TOKEN_MINUTES)
    send_safely(send_verification_email, user.email, token, FRONTEND_URL)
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


@router.post("/resend-verification", response_model=StatusResponse)
def resend_verification(payload: ResendVerificationRequest, db: Session = Depends(get_db)):
    check_rate_limit(f"resend-verification:{payload.email}", *RATE_LIMIT_RESEND_VERIFICATION)

    user = db.query(User).filter(User.email == payload.email).first()
    if user and not user.email_verified:
        token = _issue_token(db, user, AuthTokenPurpose.verify_email, EMAIL_VERIFICATION_TOKEN_MINUTES)
        send_safely(send_verification_email, user.email, token, FRONTEND_URL)
    # Always 200 — same no-enumeration reasoning as request-password-reset.
    return StatusResponse()


@router.post("/login", response_model=LoginStepResponse)
def login(payload: LoginRequest, request: Request, db: Session = Depends(get_db)):
    ip = _client_ip(request)
    email_key, ip_key = f"login:{payload.email}", f"login-ip:{ip}"
    # Only *failed* attempts count towards these limits, so someone logging in
    # (or asking for a fresh code) a few times in a row is never locked out.
    ensure_not_limited(email_key, *RATE_LIMIT_LOGIN)
    ensure_not_limited(ip_key, *RATE_LIMIT_LOGIN_IP)

    user = db.query(User).filter(User.email == payload.email).first()
    # verify_password still does a full bcrypt check when there's no such user,
    # so unknown-email and wrong-password take the same time.
    if not verify_password(payload.password, user.password_hash if user else None):
        record_attempt(email_key, RATE_LIMIT_LOGIN[1])
        record_attempt(ip_key, RATE_LIMIT_LOGIN_IP[1])
        raise HTTPException(status_code=status.HTTP_401_UNAUTHORIZED, detail="Invalid email or password")
    clear_attempts(email_key)

    # Lapsed (active=False) accounts can still log in: they need to, to renew,
    # export their data, or delete the account. `active` only gates content.
    if not user.email_verified:
        raise HTTPException(status_code=status.HTTP_403_FORBIDDEN, detail="Verify your email before logging in")

    check_rate_limit(f"otp-send:{user.email}", *RATE_LIMIT_OTP_SEND)
    code = _issue_token(db, user, AuthTokenPurpose.login_otp, LOGIN_OTP_MINUTES, numeric=True)
    try:
        send_login_otp_email(user.email, code)
    except (smtplib.SMTPException, OSError):
        logger.exception("Could not send login code")
        raise HTTPException(
            status_code=status.HTTP_503_SERVICE_UNAVAILABLE,
            detail="We couldn't send your login code. Please try again in a moment.",
        ) from None
    return LoginStepResponse()


@router.post("/verify-otp", response_model=TokenResponse)
def verify_otp(payload: VerifyOtpRequest, db: Session = Depends(get_db)):
    key = f"verify-otp:{payload.email}"
    ensure_not_limited(key, *RATE_LIMIT_OTP)

    user = db.query(User).filter(User.email == payload.email).first()
    record = _consume_token(db, AuthTokenPurpose.login_otp, payload.code, user_id=user.id) if user else None
    if not record:
        record_attempt(key, RATE_LIMIT_OTP[1])
        raise HTTPException(status_code=status.HTTP_401_UNAUTHORIZED, detail="Invalid or expired code")
    clear_attempts(key)
    return TokenResponse(access_token=create_access_token(str(user.id), user.token_version))


@router.post("/request-password-reset", response_model=StatusResponse)
def request_password_reset(payload: RequestPasswordResetRequest, db: Session = Depends(get_db)):
    check_rate_limit(f"request-password-reset:{payload.email}", *RATE_LIMIT_PASSWORD_RESET_REQUEST)

    user = db.query(User).filter(User.email == payload.email).first()
    if user:
        token = _issue_token(db, user, AuthTokenPurpose.reset_password, PASSWORD_RESET_TOKEN_MINUTES)
        send_safely(send_password_reset_email, user.email, token, FRONTEND_URL)
    # Always 200 regardless of whether the email exists, so this endpoint
    # can't be used to enumerate registered addresses.
    return StatusResponse()


@router.post("/reset-password", response_model=StatusResponse)
def reset_password(payload: ResetPasswordRequest, db: Session = Depends(get_db)):
    check_rate_limit(f"reset-password:{payload.token}", *RATE_LIMIT_RESET_PASSWORD)

    record = _consume_token(db, AuthTokenPurpose.reset_password, payload.token)
    if not record:
        raise HTTPException(status_code=status.HTTP_400_BAD_REQUEST, detail="Invalid or expired token")
    user = db.query(User).filter(User.id == record.user_id).first()
    user.password_hash = hash_password(payload.new_password)
    # Being able to open the reset link proves control of the mailbox — which
    # is all email verification asks for.
    user.email_verified = True
    # Log out every existing session: if the old password (or a session token)
    # was compromised, resetting it must actually shut that attacker out.
    user.token_version += 1
    db.commit()
    send_safely(send_password_changed_email, user.email)
    return StatusResponse()


@router.post("/change-password", response_model=TokenResponse)
def change_password(
    payload: ChangePasswordRequest,
    user: User = Depends(get_current_user),
    db: Session = Depends(get_db),
):
    key = f"change-password:{user.id}"
    ensure_not_limited(key, *RATE_LIMIT_LOGIN)
    if not verify_password(payload.current_password, user.password_hash):
        record_attempt(key, RATE_LIMIT_LOGIN[1])
        raise HTTPException(status_code=status.HTTP_401_UNAUTHORIZED, detail="Current password is incorrect")
    clear_attempts(key)

    user.password_hash = hash_password(payload.new_password)
    user.token_version += 1  # logs out every *other* session
    db.commit()
    send_safely(send_password_changed_email, user.email)
    # Hand back a token under the new version so this session carries on.
    return TokenResponse(access_token=create_access_token(str(user.id), user.token_version))
