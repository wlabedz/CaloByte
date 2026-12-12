"""Login sessions. The client gets a random token; the database (`auth_sessions`) stores only
its SHA-256, so a leaked database does not give away usable sessions."""

import hashlib
import secrets
from datetime import UTC, datetime, timedelta

from sqlalchemy import delete
from sqlalchemy.orm import Session

from calobyte.users.models import AuthSession, User

SESSION_TTL = timedelta(days=30)


def _token_hash(token: str) -> str:
    return hashlib.sha256(token.encode()).hexdigest()


def create_session(db: Session, user: User) -> str:
    token = secrets.token_urlsafe(32)
    db.add(
        AuthSession(
            token_hash=_token_hash(token),
            user_id=user.id,
            expires_at=datetime.now(UTC) + SESSION_TTL,
        )
    )
    # Clean up this user's expired sessions along the way.
    db.execute(
        delete(AuthSession).where(
            AuthSession.user_id == user.id, AuthSession.expires_at < datetime.now(UTC)
        )
    )
    db.commit()
    return token


def delete_session(db: Session, token: str) -> None:
    db.execute(delete(AuthSession).where(AuthSession.token_hash == _token_hash(token)))
    db.commit()


def find_session_user(db: Session, token: str) -> User | None:
    session = db.get(AuthSession, _token_hash(token))
    if session is None or session.expires_at <= datetime.now(UTC):
        return None
    return session.user
