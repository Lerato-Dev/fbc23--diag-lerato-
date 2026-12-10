"""Dependency injection wiring: how each route gets its service.

FastAPI's Depends(...) works like this: when a request arrives, FastAPI looks
at the route function's parameters, finds those marked with Depends(fn), calls
fn first (resolving fn's own Depends parameters the same way), and passes the
result in. Within one request each dependency runs only once and the result is
reused, so the user repository and the task repository share one Session.

The chain for a protected task route is:

    get_db_session ──> get_task_repository ──> get_task_service ──┐
          │                                                       ├──> route function
          └──────> get_user_repository ──> get_auth_service ──> get_current_user
                                  (+ hasher, token service from app.state)

Long-lived objects (session factory, password hasher, token service) are created
once in app/main.py and stored on app.state; per-request objects (Session,
repositories, services) are built here. This replaces Week 2's "constructor
arguments, wired at startup".
"""

from collections.abc import Iterator
from datetime import date
from typing import Annotated

from fastapi import Depends, Request
from fastapi.security import HTTPAuthorizationCredentials, HTTPBearer
from sqlalchemy.orm import Session

from app.clock import utc_today
from app.errors import AuthenticationError
from app.repositories.health_repository import HealthRepository
from app.repositories.task_repository import TaskRepository
from app.repositories.user_repository import UserRepository
from app.services.auth_service import AuthService
from app.services.health_service import HealthService
from app.services.interfaces import PasswordHasher, TokenService, UserRecord
from app.services.task_service import TaskService


def get_db_session(request: Request) -> Iterator[Session]:
    """One Session per request, always closed afterwards (the code after yield)."""
    session: Session = request.app.state.session_factory()
    try:
        yield session
    finally:
        # finally runs even when the route raises, so a failed request never
        # leaves a database connection open.
        session.close()


# The hasher and token service are created once at startup (app/main.py), not per
# request: they hold no per-user state, and building them each time is wasted work.
def get_password_hasher(request: Request) -> PasswordHasher:
    return request.app.state.password_hasher


def get_token_service(request: Request) -> TokenService:
    return request.app.state.token_service


DbSession = Annotated[Session, Depends(get_db_session)]


def get_user_repository(session: DbSession) -> UserRepository:
    return UserRepository(session)


def get_task_repository(session: DbSession) -> TaskRepository:
    return TaskRepository(session)


def get_auth_service(
    users: Annotated[UserRepository, Depends(get_user_repository)],
    hasher: Annotated[PasswordHasher, Depends(get_password_hasher)],
    tokens: Annotated[TokenService, Depends(get_token_service)],
) -> AuthService:
    return AuthService(users, hasher, tokens)


# NR#: A dependency of its own so API tests can replace it with a fixed date
# through app.dependency_overrides[get_today] (ADR-008).
def get_today() -> date:
    return utc_today()


def get_task_service(
    tasks: Annotated[TaskRepository, Depends(get_task_repository)],
    today: Annotated[date, Depends(get_today)],
) -> TaskService:
    return TaskService(tasks, today)


def get_health_service(session: DbSession) -> HealthService:
    return HealthService(HealthRepository(session))


# auto_error=False: we raise our own AuthenticationError so a missing or
# malformed header is a 401 in the same JSON shape as every other error.
bearer_scheme = HTTPBearer(auto_error=False)


def get_current_user(
    credentials: Annotated[HTTPAuthorizationCredentials | None, Depends(bearer_scheme)],
    auth_service: Annotated[AuthService, Depends(get_auth_service)],
) -> UserRecord:
    """The guard on every protected route: no valid token, no access (401)."""
    if credentials is None:
        raise AuthenticationError("Authentication required.")
    return auth_service.get_user_from_token(credentials.credentials)


# Short names for route signatures, e.g. `service: TaskServiceDep`.
AuthServiceDep = Annotated[AuthService, Depends(get_auth_service)]
TaskServiceDep = Annotated[TaskService, Depends(get_task_service)]
HealthServiceDep = Annotated[HealthService, Depends(get_health_service)]
CurrentUser = Annotated[UserRecord, Depends(get_current_user)]
