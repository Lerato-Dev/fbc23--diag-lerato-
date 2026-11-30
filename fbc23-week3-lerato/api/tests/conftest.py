"""Shared pytest fixtures. Each test gets fresh fakes, so tests never affect each other."""

import pytest

from app.security.tokens import JwtTokenService
from app.services.auth_service import AuthService
from app.services.task_service import TaskService
from tests.fakes import FakePasswordHasher, FakeTaskRepository, FakeUserRepository

TEST_SECRET = "test-secret-that-is-at-least-32-characters-long"


@pytest.fixture
def task_repo() -> FakeTaskRepository:
    return FakeTaskRepository()


@pytest.fixture
def task_service(task_repo: FakeTaskRepository) -> TaskService:
    # The same constructor the API uses, with a fake passed in instead of TaskRepository.
    return TaskService(task_repo)


@pytest.fixture
def user_repo() -> FakeUserRepository:
    return FakeUserRepository()


@pytest.fixture
def token_service() -> JwtTokenService:
    # The real token service: it is pure code with no database, so no fake is needed.
    return JwtTokenService(secret=TEST_SECRET, expires_minutes=5)


@pytest.fixture
def auth_service(user_repo: FakeUserRepository, token_service: JwtTokenService) -> AuthService:
    return AuthService(user_repo, FakePasswordHasher(), token_service)
