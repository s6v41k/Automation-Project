from fastapi import Depends
from fastapi.security import HTTPAuthorizationCredentials, HTTPBearer
from sqlalchemy.orm import Session

from app.database import get_db
from app.models import User
from app.security import decode_access_token, invalid_token_error

bearer_scheme = HTTPBearer()


def get_current_user(
    credentials: HTTPAuthorizationCredentials = Depends(bearer_scheme),
    db: Session = Depends(get_db),
) -> User:
    user_id, token_version = decode_access_token(credentials.credentials)
    user = db.query(User).filter(User.id == int(user_id)).first()
    # A password change/reset bumps token_version; a token issued before that
    # carries the old number and is rejected here.
    if not user or user.token_version != token_version:
        raise invalid_token_error()
    return user
