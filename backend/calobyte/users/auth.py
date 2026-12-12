"""FastAPI dependencies resolving the user from the `Authorization: Bearer <token>` header."""

from typing import Annotated

from fastapi import Depends, Header, HTTPException

from calobyte.core.db import DbSession
from calobyte.users.models import User
from calobyte.users.sessions import find_session_user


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
    db: DbSession,
    token: Annotated[str | None, Depends(bearer_token)],
) -> User | None:
    if token is None:
        return None
    user = find_session_user(db, token)
    if user is None:
        raise HTTPException(401, "Sesja wygasła. Zaloguj się ponownie.")
    return user


def current_user(user: Annotated[User | None, Depends(optional_user)]) -> User:
    if user is None:
        raise HTTPException(401, "Zaloguj się, aby wykonać tę operację.")
    return user


CurrentUser = Annotated[User, Depends(current_user)]
OptionalUser = Annotated[User | None, Depends(optional_user)]
BearerToken = Annotated[str | None, Depends(bearer_token)]
