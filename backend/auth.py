"""Logowanie e-mailem i hasłem. Po zalogowaniu klient dostaje losowy token sesji i wysyła go
w nagłówku `Authorization: Bearer <token>`. W bazie (`auth_sessions`) jest tylko skrót
SHA-256 tokenu, więc wyciek bazy nie daje gotowych sesji. Hasła haszujemy scryptem
z biblioteki standardowej, z losową solą dla każdego konta."""

import hashlib
import hmac
import secrets
from datetime import UTC, datetime, timedelta
from typing import Annotated

from fastapi import Depends, Header, HTTPException
from sqlalchemy import delete
from sqlalchemy.orm import Session

from db import get_db
from models import AuthSession, User

SESSION_TTL = timedelta(days=30)
MIN_PASSWORD_LENGTH = 8

# Parametry scrypt: N=2^14, r=8, p=1 (~16 MB pamięci), zalecane minimum OWASP.
_SCRYPT_N, _SCRYPT_R, _SCRYPT_P = 2**14, 8, 1


def hash_password(password: str) -> str:
    salt = secrets.token_bytes(16)
    digest = hashlib.scrypt(
        password.encode(), salt=salt, n=_SCRYPT_N, r=_SCRYPT_R, p=_SCRYPT_P
    )
    return f"scrypt${_SCRYPT_N}${_SCRYPT_R}${_SCRYPT_P}${salt.hex()}${digest.hex()}"


def verify_password(password: str, stored: str) -> bool:
    try:
        scheme, n, r, p, salt, digest = stored.split("$")
        if scheme != "scrypt":
            return False
        candidate = hashlib.scrypt(
            password.encode(), salt=bytes.fromhex(salt), n=int(n), r=int(r), p=int(p)
        )
    except ValueError:
        return False
    return hmac.compare_digest(candidate.hex(), digest)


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
    # Przy okazji sprzątamy wygasłe sesje tego użytkownika.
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


def bearer_token(
    authorization: Annotated[str | None, Header()] = None,
) -> str | None:
    if authorization is None:
        return None
    scheme, _, token = authorization.partition(" ")
    if scheme.lower() != "bearer" or not token:
        raise HTTPException(401, "Nieprawidłowy nagłówek uwierzytelniania.")
    return token


def optional_user(
    db: Annotated[Session, Depends(get_db)],
    token: Annotated[str | None, Depends(bearer_token)],
) -> User | None:
    if token is None:
        return None
    session = db.get(AuthSession, _token_hash(token))
    if session is None or session.expires_at <= datetime.now(UTC):
        raise HTTPException(401, "Sesja wygasła. Zaloguj się ponownie.")
    return session.user


def current_user(user: Annotated[User | None, Depends(optional_user)]) -> User:
    if user is None:
        raise HTTPException(401, "Zaloguj się, aby wykonać tę operację.")
    return user


CurrentUser = Annotated[User, Depends(current_user)]
OptionalUser = Annotated[User | None, Depends(optional_user)]
BearerToken = Annotated[str | None, Depends(bearer_token)]
