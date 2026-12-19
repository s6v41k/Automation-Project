from datetime import date

from pydantic import BaseModel, ConfigDict, EmailStr, Field, field_validator, model_validator

from app.security import validate_password_policy


class _EmailIn(BaseModel):
    """Lowercases/strips emails on the way in. MySQL's default collation
    already compares case-insensitively, but sqlite (tests) and anything we
    do in Python (rate-limit keys) don't — normalise once, at the boundary."""

    email: EmailStr

    @field_validator("email", mode="before")
    @classmethod
    def _normalise_email(cls, v):
        return v.strip().lower() if isinstance(v, str) else v


class LoginRequest(_EmailIn):
    # No password-policy check here: login must accept whatever the account
    # already has, including passwords set before the policy existed.
    password: str


class LoginStepResponse(BaseModel):
    # Login never returns a token directly — it always hands off to the
    # email-OTP step (see POST /auth/verify-otp).
    otp_required: bool = True


class VerifyOtpRequest(_EmailIn):
    code: str


class TokenResponse(BaseModel):
    access_token: str
    token_type: str = "bearer"


class RegisterRequest(_EmailIn):
    password: str
    # Must be an explicit true: enforced here (not just a disabled button in
    # the UI) because the API is callable without the UI. Required (no
    # default) — pydantic doesn't run validators on defaults, so a default of
    # False would let a request that omits the field straight through.
    accept_terms: bool

    @field_validator("password")
    @classmethod
    def _password_policy(cls, v):
        return validate_password_policy(v)

    @field_validator("accept_terms")
    @classmethod
    def _terms_required(cls, v):
        if v is not True:
            raise ValueError("You must accept the Terms of Service and Privacy Policy to sign up")
        return v

    @model_validator(mode="after")
    def _password_not_email(self):
        if self.password.lower() == self.email:
            raise ValueError("Password must not be your email address")
        return self


class VerifyEmailRequest(BaseModel):
    token: str


class RequestPasswordResetRequest(_EmailIn):
    pass


class ResetPasswordRequest(BaseModel):
    token: str
    new_password: str

    @field_validator("new_password")
    @classmethod
    def _password_policy(cls, v):
        return validate_password_policy(v)


class StatusResponse(BaseModel):
    status: str = "ok"


class ResendVerificationRequest(_EmailIn):
    pass


class ChangePasswordRequest(BaseModel):
    current_password: str
    new_password: str

    @field_validator("new_password")
    @classmethod
    def _password_policy(cls, v):
        return validate_password_policy(v)


class UnsubscribeRequest(BaseModel):
    token: str


class PreferencesRequest(BaseModel):
    # send only what you want to change
    email_reminders: bool | None = None
    email_new_courses: bool | None = None
    email_course_nudges: bool | None = None


class DeleteAccountRequest(BaseModel):
    password: str


class ProductOut(BaseModel):
    product: str
    price: float  # excl. VAT
    vat_amount: float
    total: float  # incl. VAT — what the customer actually pays
    # How long access lasts after payment; None = one-off purchase, no expiry.
    duration_days: int | None
    # For a team licence: how many people it covers, the buyer included.
    seats: int | None = None


class CreateOrderRequest(BaseModel):
    product: str
    # "I agree to the Terms and ask for immediate access" — see the Refund
    # Policy for what that means for the 14-day withdrawal right. Required
    # (no default) for the same reason as RegisterRequest.accept_terms.
    accept_terms: bool
    promo_code: str | None = Field(default=None, max_length=30)

    @field_validator("accept_terms")
    @classmethod
    def _terms_required(cls, v):
        if v is not True:
            raise ValueError("You must accept the Terms of Service to place an order")
        return v


class PromoCheckRequest(BaseModel):
    code: str = Field(max_length=30)
    product: str


class ReferralOut(BaseModel):
    code: str
    percent_off: int
    reward_days: int
    friends_paid: int
    days_earned: int


class PromoCheckOut(BaseModel):
    code: str
    percent_off: int
    discount: float
    price: float  # excl. VAT, after the discount
    vat_amount: float
    total: float


class OrderOut(BaseModel):
    model_config = ConfigDict(from_attributes=True)

    id: int
    product: str
    price: float
    vat_amount: float | None = None
    total: float | None = None
    order_date: date
    invoice_number: str | None = None
    invoice_status: str | None = None
    promo_code: str | None = None
    discount_amount: float | None = None


class CourseOut(BaseModel):
    model_config = ConfigDict(from_attributes=True)

    id: int
    title: str
    level: str
    num_videos: int | None
    total_duration: int | None
    price: float | None
    # From customers' reviews; None until the first one.
    rating_average: float | None = None
    rating_count: int = 0
    view_count: int = 0


class MeOut(BaseModel):
    model_config = ConfigDict(from_attributes=True)

    email: str
    product: str
    start_date: date | None
    end_date: date | None
    active: bool
    email_reminders: bool
    email_new_courses: bool = False
    email_course_nudges: bool = False
    is_staff: bool
    staff_role: str | None = None  # "admin" or "support"; None for customers

    @model_validator(mode="after")
    def _role_only_for_staff(self):
        if not self.is_staff:
            self.staff_role = None
        return self


class AccountOut(BaseModel):
    model_config = ConfigDict(from_attributes=True)

    id: int
    email: str
    product: str
    end_date: date | None
    active: bool


class ExpiringAccountOut(AccountOut):
    # Only filled in when the caller asks for it (the n8n renewal email does) —
    # it's a capability link that unsubscribes the account, so it isn't handed
    # to the ops dashboard / MCP tools that list the same accounts.
    unsubscribe_url: str | None = None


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
