"""The back-office audit trail: one row per change made through the staff endpoints."""

from sqlalchemy.orm import Session

from app.models import AuditEntry


def record(db: Session, actor: str, action: str, target: str, detail: str | None = None) -> None:
    """Add an entry to the session. The caller commits, so the entry lands together
    with the change it describes (or not at all)."""
    db.add(AuditEntry(actor=actor[:255], action=action, target=target[:120], detail=detail[:500] if detail else None))
