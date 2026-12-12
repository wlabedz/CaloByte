from psycopg.errors import UniqueViolation
from sqlalchemy import func, select
from sqlalchemy.exc import IntegrityError
from sqlalchemy.orm import Session

from calobyte.users.models import User
from calobyte.users.passwords import hash_password, verify_password
from calobyte.users.schemas import UserCreate


class EmailTakenError(Exception):
    pass


class InvalidCredentialsError(Exception):
    pass


def register(db: Session, data: UserCreate) -> User:
    user = User(
        **data.model_dump(exclude={"password"}), password_hash=hash_password(data.password)
    )
    db.add(user)
    try:
        db.commit()
    except IntegrityError as e:
        db.rollback()
        if isinstance(e.orig, UniqueViolation):
            raise EmailTakenError from e
        raise
    db.refresh(user)
    return user


def authenticate(db: Session, email: str, password: str) -> User:
    user = db.scalar(select(User).where(func.lower(User.email) == email.lower()))
    if user is None:
        raise InvalidCredentialsError
    if user.password_hash is None:
        # Accounts from before passwords: the first login sets the password.
        user.password_hash = hash_password(password)
        db.commit()
    elif not verify_password(password, user.password_hash):
        raise InvalidCredentialsError
    return user
