"""Fixtures for the API tests: the real app, real HTTP, a real PostgreSQL database.

Unit tests (tests/test_*.py) check the business rules with fakes. These tests check
what the fakes cannot: routing, request validation, status codes, the error
handlers and the real SQL.

They need an empty PostgreSQL database that the tests may wipe: TEST_DATABASE_URL
if it is set (the Docker build sets it, see the Dockerfile), otherwise the local
test container from the README if it is running. With neither, every API test is
reported as skipped, and the coverage minimum then fails the run, so the API tests
can never be left out of the build unnoticed.
"""

import os
from collections.abc import Iterator
from datetime import date

import pytest
from alembic import command
from alembic.config import Config
from fastapi.testclient import TestClient
from sqlalchemy import Engine, create_engine, text
from sqlalchemy.exc import OperationalError

from app.api.dependencies import get_today
from app.config import Settings
from tests.conftest import TEST_SECRET, TODAY

PASSWORD = "correct-horse-battery"


class Clock:
    """The API's "today", which a test can move forward to make time pass (ADR-008)."""

    def __init__(self) -> None:
        self.today: date = TODAY


# The throwaway test container from the README (taskapi-testdb on port 5433).
LOCAL_TEST_DATABASE_URL = "postgresql+psycopg://postgres:test@localhost:5433/postgres"
# Seconds to wait for it; a stopped container refuses at once, so this rarely matters.
CONNECT_TIMEOUT_SECONDS = 2


def _is_reachable(url: str) -> bool:
    probe = create_engine(url, connect_args={"connect_timeout": CONNECT_TIMEOUT_SECONDS})
    try:
        with probe.connect():
            return True
    except OperationalError:
        return False
    finally:
        probe.dispose()


@pytest.fixture(scope="session")
def database_url() -> str:
    # TEST_DATABASE_URL wins when it is set (the Docker build sets it).
    url = os.environ.get("TEST_DATABASE_URL")
    if url:
        return url
    # On a developer machine the variable was often forgotten in a new terminal, so the
    # API tests skipped and coverage failed. The local test container is used instead,
    # but only if it answers: with no database the tests still skip, and the coverage
    # minimum still fails the run, so leaving them out never goes unnoticed.
    if _is_reachable(LOCAL_TEST_DATABASE_URL):
        return LOCAL_TEST_DATABASE_URL
    pytest.skip(
        "API tests need a real PostgreSQL: start taskapi-testdb or set TEST_DATABASE_URL; see README"
    )


@pytest.fixture(scope="session")
def engine(database_url: str) -> Iterator[Engine]:
    # The real migrations build the schema, so the tests use exactly the tables,
    # constraints and indexes production has (alembic/env.py reads DATABASE_URL).
    os.environ["DATABASE_URL"] = database_url
    command.upgrade(Config("alembic.ini"), "head")
    engine = create_engine(database_url)
    yield engine
    engine.dispose()


@pytest.fixture
def clock() -> Clock:
    return Clock()


@pytest.fixture
def client(database_url: str, engine: Engine, clock: Clock) -> Iterator[TestClient]:
    # Every test starts from empty tables, so tests never depend on each other and
    # pass in any order and on a second run.
    with engine.begin() as connection:
        connection.execute(text("DELETE FROM tasks"))
        connection.execute(text("DELETE FROM users"))

    # Imported here, not at the top: importing app.main also builds the module-level
    # `app` from environment variables, so those must exist first. Without a database
    # the fixture above has already skipped, so this never runs.
    os.environ.setdefault("JWT_SECRET", TEST_SECRET)
    from app.main import create_app

    app = create_app(Settings(database_url=database_url, jwt_secret=TEST_SECRET))
    # The real date is replaced by the test's clock, exactly the way get_today was
    # designed to be replaced.
    app.dependency_overrides[get_today] = lambda: clock.today
    with TestClient(app) as test_client:
        yield test_client


def sign_up(client: TestClient, email: str) -> dict[str, str]:
    """Register and sign in through the real endpoints; return the auth header."""
    registered = client.post("/api/auth/register", json={"email": email, "password": PASSWORD})
    assert registered.status_code == 201, registered.text
    signed_in = client.post("/api/auth/login", json={"email": email, "password": PASSWORD})
    assert signed_in.status_code == 200, signed_in.text
    return {"Authorization": f"Bearer {signed_in.json()['access_token']}"}


@pytest.fixture
def alice(client: TestClient) -> dict[str, str]:
    return sign_up(client, "alice@example.com")


@pytest.fixture
def bob(client: TestClient) -> dict[str, str]:
    return sign_up(client, "bob@example.com")
