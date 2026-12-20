"""Help: the FAQ, the contact form, and the AI assistant that sits in front of them.

The assistant and the ticket notification emails are n8n workflows. This API
only (1) hands the question plus our FAQ text to n8n, (2) stores tickets, and
(3) tells n8n a ticket exists. The assistant never sees account data, and it
cannot do anything: it can only answer from the FAQ or say "ask a person".
"""

import json
import logging
import urllib.error
import urllib.request
from datetime import timedelta
from typing import Literal

from fastapi import APIRouter, Depends, HTTPException, Query, Request, status
from fastapi.security import HTTPAuthorizationCredentials, HTTPBearer
from pydantic import BaseModel, EmailStr, Field, field_validator
from sqlalchemy.orm import Session

from app.config import (
    INTERNAL_API_KEY,
    N8N_ASSISTANT_URL,
    N8N_TICKET_URL,
    SUPPORT_TICKET_RETENTION_DAYS,
)
from app.database import get_db
from app.knowledge import faq_entries, knowledge_text
from app.models import SupportTicket, User, utcnow_naive
from app.rate_limit import check_rate_limit
from app.security import decode_access_token

logger = logging.getLogger(__name__)
router = APIRouter()
optional_bearer = HTTPBearer(auto_error=False)

MAX_ANSWER_CHARS = 1200
ASSISTANT_TIMEOUT_SECONDS = 30
RATE_LIMIT_ASSISTANT = (20, 10 * 60)  # messages / 10 min, per client IP
RATE_LIMIT_TICKETS = (5, 60 * 60)  # tickets / hour, per client IP and per email

UNAVAILABLE_ANSWER = (
    "I can't answer questions right now. You can browse the Help page, or send a message to our team and we'll "
    "reply by email."
)


class FaqOut(BaseModel):
    id: str
    topic: str
    question: str
    answer: str
    link: str | None = None


class Turn(BaseModel):
    role: Literal["user", "assistant"]
    content: str = Field(min_length=1, max_length=1200)


class AssistantIn(BaseModel):
    message: str = Field(min_length=1, max_length=500)
    history: list[Turn] = Field(default_factory=list, max_length=8)


class AssistantOut(BaseModel):
    answer: str
    # true = the assistant can't (or shouldn't) answer: offer the contact form
    escalate: bool


class TicketIn(BaseModel):
    email: EmailStr
    subject: str = Field(min_length=3, max_length=150)
    message: str = Field(min_length=10, max_length=4000)
    source: Literal["form", "assistant"] = "form"

    @field_validator("subject")
    @classmethod
    def _one_line(cls, value: str) -> str:
        # The subject ends up in an email header: no line breaks.
        return " ".join(value.split())


class TicketOut(BaseModel):
    id: int


def _client_ip(request: Request) -> str:
    return request.client.host if request.client else "unknown"


def _optional_user(credentials: HTTPAuthorizationCredentials | None, db: Session) -> User | None:
    """Tickets work logged out too; a valid token just links the ticket to the account."""
    if credentials is None:
        return None
    try:
        user_id, token_version = decode_access_token(credentials.credentials)
    except HTTPException:  # an expired or bad token must not block someone asking for help
        return None
    user = db.query(User).filter(User.id == int(user_id)).first()
    return user if user and user.token_version == token_version else None


def _post_to_n8n(url: str, payload: dict, timeout: int) -> dict | None:
    request = urllib.request.Request(
        url,
        data=json.dumps(payload).encode(),
        headers={"Content-Type": "application/json", "x-internal-key": INTERNAL_API_KEY},
        method="POST",
    )
    try:
        with urllib.request.urlopen(request, timeout=timeout) as resp:
            body = resp.read()
    except (urllib.error.URLError, TimeoutError, OSError):
        logger.warning("n8n webhook %s unreachable", url)
        return None
    try:
        return json.loads(body) if body else {}
    except json.JSONDecodeError:
        return None


@router.get("/faq", response_model=list[FaqOut])
def faq(lang: str = Query("en", max_length=5)):
    return faq_entries(lang)


@router.post("/assistant/message", response_model=AssistantOut)
def assistant_message(payload: AssistantIn, request: Request):
    check_rate_limit(f"assistant:{_client_ip(request)}", *RATE_LIMIT_ASSISTANT)

    result = _post_to_n8n(
        N8N_ASSISTANT_URL,
        {
            "question": payload.message,
            "history": [turn.model_dump() for turn in payload.history],
            "knowledge": knowledge_text(),
        },
        ASSISTANT_TIMEOUT_SECONDS,
    )
    answer = result.get("answer") if isinstance(result, dict) else None
    if not isinstance(answer, str) or not answer.strip():
        return AssistantOut(answer=UNAVAILABLE_ANSWER, escalate=True)
    return AssistantOut(answer=answer.strip()[:MAX_ANSWER_CHARS], escalate=bool(result.get("escalate")))


@router.post("/support/tickets", response_model=TicketOut, status_code=status.HTTP_201_CREATED)
def create_ticket(
    payload: TicketIn,
    request: Request,
    credentials: HTTPAuthorizationCredentials | None = Depends(optional_bearer),
    db: Session = Depends(get_db),
):
    email = payload.email.lower()
    check_rate_limit(f"ticket-ip:{_client_ip(request)}", *RATE_LIMIT_TICKETS)
    check_rate_limit(f"ticket-email:{email}", *RATE_LIMIT_TICKETS)

    # Housekeeping, like the expired login tokens: the Privacy Policy promises a retention limit.
    db.query(SupportTicket).filter(
        SupportTicket.created_at < utcnow_naive() - timedelta(days=SUPPORT_TICKET_RETENTION_DAYS)
    ).delete()

    user = _optional_user(credentials, db)
    ticket = SupportTicket(
        user_id=user.id if user else None,
        email=email,
        subject=payload.subject.strip(),
        message=payload.message.strip(),
        source=payload.source,
    )
    db.add(ticket)
    db.commit()
    db.refresh(ticket)

    # Best effort: the ticket is saved either way, n8n only does the emailing.
    _post_to_n8n(
        N8N_TICKET_URL,
        {
            "ticket_id": ticket.id,
            "email": ticket.email,
            "subject": ticket.subject,
            "message": ticket.message,
            "source": ticket.source,
            "logged_in": user is not None,
        },
        10,
    )
    return TicketOut(id=ticket.id)
