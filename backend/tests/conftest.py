import os
from contextlib import contextmanager
from pathlib import Path
from urllib.parse import urlparse

DEFAULT_TEST_URL = "postgresql://postgres:postgres@localhost:5432/calobyte_test"
LOCAL_HOSTS = {"localhost", "127.0.0.1", "::1", "postgres"}

# Must be set before `calobyte` / `app` are imported (core/db.py reads CALOBYTE_TESTING at import).
os.environ["CALOBYTE_TESTING"] = "1"
os.environ.setdefault("DATABASE_URL", DEFAULT_TEST_URL)
os.environ.setdefault("DATABASE_URL_UNPOOLED", os.environ["DATABASE_URL"])


def assert_local_database_url(url: str) -> None:
    host = urlparse(url).hostname
    if host not in LOCAL_HOSTS:
        raise RuntimeError(f"Refusing to run tests against non-local database host: {host!r}")


for _name in ("DATABASE_URL", "DATABASE_URL_UNPOOLED"):
    assert_local_database_url(os.environ[_name])

import pytest
from alembic import command
from alembic.config import Config
from fastapi.testclient import TestClient
from sqlalchemy import create_engine, event, text
from sqlalchemy.orm import sessionmaker
from sqlalchemy.pool import NullPool

from app import app
from calobyte.core.db import database_url, get_db


@pytest.fixture(scope="session")
def engine():
    command.upgrade(Config(str(Path(__file__).parent.parent / "alembic.ini")), "head")
    engine = create_engine(database_url(), poolclass=NullPool)
    yield engine
    engine.dispose()


@pytest.fixture
def db_session(engine):
    with sessionmaker(engine)() as session:
        yield session
    with engine.begin() as conn:
        tables = conn.execute(
            text("select tablename from pg_tables where schemaname = 'public' and tablename <> 'alembic_version'")
        ).scalars().all()
        if tables:
            names = ", ".join(f'"{t}"' for t in tables)
            conn.execute(text(f"TRUNCATE {names} CASCADE"))


@pytest.fixture
def client(db_session):
    app.dependency_overrides[get_db] = lambda: db_session
    yield TestClient(app)
    app.dependency_overrides.clear()


@pytest.fixture
def make_user(db_session):
    from datetime import date

    from calobyte.users.models import Sex, User

    def make(email="anna@example.com", name="Anna"):
        user = User(name=name, surname="Nowak", email=email, birth_date=date(2000, 1, 1),
                    weight_kg=60, height_cm=170, sex=Sex.female)
        db_session.add(user)
        db_session.commit()
        return user

    return make


@pytest.fixture
def headers_for(db_session):
    """Header with a fresh session token of the given user."""
    from calobyte.users.sessions import create_session

    def make(user):
        return {"Authorization": f"Bearer {create_session(db_session, user)}"}

    return make


@pytest.fixture
def auth_user(make_user):
    return make_user()


@pytest.fixture
def auth(auth_user, headers_for):
    """Header of the logged-in `auth_user`."""
    return headers_for(auth_user)


@pytest.fixture
def count_queries(engine):
    @contextmanager
    def record():
        queries = []

        def on_execute(conn, cursor, statement, parameters, context, executemany):
            queries.append(statement)

        event.listen(engine, "before_cursor_execute", on_execute)
        try:
            yield queries
        finally:
            event.remove(engine, "before_cursor_execute", on_execute)

    return record
