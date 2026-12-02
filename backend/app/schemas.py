from datetime import date

from pydantic import BaseModel, ConfigDict, EmailStr


class LoginRequest(BaseModel):
    email: EmailStr
    password: str


class LoginStepResponse(BaseModel):
    # Login never returns a token directly — it always hands off to the
    # email-OTP step (see POST /auth/verify-otp).
    otp_required: bool = True


class VerifyOtpRequest(BaseModel):
    email: EmailStr
    code: str


class TokenResponse(BaseModel):
    access_token: str
    token_type: str = "bearer"


class RegisterRequest(BaseModel):
    email: EmailStr
    password: str


class VerifyEmailRequest(BaseModel):
    token: str


class RequestPasswordResetRequest(BaseModel):
    email: EmailStr


class ResetPasswordRequest(BaseModel):
    token: str
    new_password: str


class StatusResponse(BaseModel):
    status: str = "ok"


class ResendVerificationRequest(BaseModel):
    email: EmailStr


class ChangePasswordRequest(BaseModel):
    current_password: str
    new_password: str


class ProductOut(BaseModel):
    product: str
    price: float


class CreateOrderRequest(BaseModel):
    product: str


class OrderOut(BaseModel):
    model_config = ConfigDict(from_attributes=True)

    id: int
    product: str
    price: float
    order_date: date
    invoice_status: str | None = None


class CourseOut(BaseModel):
    model_config = ConfigDict(from_attributes=True)

    id: int
    title: str
    level: str
    num_videos: int | None
    total_duration: int | None
    price: float | None


class MeOut(BaseModel):
    model_config = ConfigDict(from_attributes=True)

    email: str
    product: str
    start_date: date | None
    end_date: date | None
    active: bool


class AccountOut(BaseModel):
    model_config = ConfigDict(from_attributes=True)

    id: int
    email: str
    product: str
    end_date: date | None
    active: bool


class PaymentOut(BaseModel):
    model_config = ConfigDict(from_attributes=True)

    id: int
    date: date
    counterparty_name: str
    amount: float
    remark: str | None


class InvoiceCandidateOut(BaseModel):
    model_config = ConfigDict(from_attributes=True)

    id: int
    invoice_number: str
    invoice_date: date
    amount: float
    vat_amount: float
    status: str


class MatchPaymentRequest(BaseModel):
    invoice_id: int
    # Which workflow branch made the call — surfaced as a Prometheus label
    # (see app/metrics.py) so the Grafana dashboard can split auto-matched
    # payments from ones a human approved.
    source: str = "manual"
