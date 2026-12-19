import hmac

from fastapi import Depends, Header, HTTPException, Request, status
from fastapi.security import HTTPAuthorizationCredentials, HTTPBearer
from sqlalchemy.orm import Session

from app.config import INTERNAL_API_KEY, MCP_API_KEY
from app.database import get_db
from app.models import User
from app.security import BEARER_CHALLENGE, decode_access_token, invalid_token_error

bearer_scheme = HTTPBearer()
optional_bearer_scheme = HTTPBearer(auto_error=False)


def _user_from_token(token: str, db: Session) -> User:
    user_id, token_version = decode_access_token(token)
    user = db.query(User).filter(User.id == int(user_id)).first()
    # A password change/reset bumps token_version; a token issued before that
    # carries the old number and is rejected here.
    if not user or user.token_version != token_version:
        raise invalid_token_error()
    return user


def get_current_user(
    credentials: HTTPAuthorizationCredentials = Depends(bearer_scheme),
    db: Session = Depends(get_db),
) -> User:
    return _user_from_token(credentials.credentials, db)


def staff_actor(
    request: Request,
    x_internal_key: str | None = Header(default=None),
    credentials: HTTPAuthorizationCredentials | None = Depends(optional_bearer_scheme),
    db: Session = Depends(get_db),
) -> str:
    """Guards the back-office endpoints. Two kinds of caller: the automation (n8n, the
    MCP server) with the internal key, and a staff member signed in with their own
    account. Returns who it was, for the audit log."""
    if x_internal_key is not None:
        key = x_internal_key.encode()
        if hmac.compare_digest(key, INTERNAL_API_KEY.encode()):
            request.state.staff_role = "admin"
            return "automation"
        if MCP_API_KEY and hmac.compare_digest(key, MCP_API_KEY.encode()):
            request.state.staff_role = "support"
            return "mcp"
        raise HTTPException(status_code=status.HTTP_403_FORBIDDEN, detail="Invalid internal API key")
    if credentials is None:
        raise HTTPException(
            status_code=status.HTTP_401_UNAUTHORIZED, detail="Staff sign-in required", headers=BEARER_CHALLENGE
        )
    user = _user_from_token(credentials.credentials, db)
    if not user.is_staff:
        raise HTTPException(status_code=status.HTTP_403_FORBIDDEN, detail="This account isn't staff")
    request.state.staff_role = user.staff_role
    return f"staff:{user.email}"


def admin_actor(request: Request, actor: str = Depends(staff_actor)) -> str:
    """For what only an admin may do: change the catalogue and promo codes, match payments, give
    refunds. Support staff can do the rest of the back office. The automation counts as admin."""
    if request.state.staff_role != "admin":
        raise HTTPException(status_code=status.HTTP_403_FORBIDDEN, detail="This needs an admin account, not support")
    return actor
