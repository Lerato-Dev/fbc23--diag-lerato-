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
from typing import Annotated
# FastAPI tools for dependencies and accessing the request
from fastapi import Depends, Request
from fastapi.security import HTTPAuthorizationCredentials, HTTPBearer

# SQLAlchemy database session
from sqlalchemy.orm import Session

# Custom error for login and authentication problems
from app.errors import AuthenticationError
# Repository files that communicate with the database
from app.repositories.health_repository import HealthRepository
from app.repositories.task_repository import TaskRepository
from app.repositories.user_repository import UserRepository

# Service files that contain the application's logic
from app.services.auth_service import AuthService
from app.services.health_service import HealthService
from app.services.interfaces import PasswordHasher, TokenService, UserRecord
from app.services.task_service import TaskService

# Gets a database session for the current request
def get_db_session(request: Request) -> Iterator[Session]:
    """One Session per request, always closed afterwards (the code after yield)."""
     # Create a new database session
    session: Session = request.app.state.session_factory()
    try:
        # Give the session to the route or other dependency
        yield session
    finally:
        session.close()

# Gets the password hasher created when the app started
def get_password_hasher(request: Request) -> PasswordHasher:
    return request.app.state.password_hasher

# Gets the token service created when the app started
def get_token_service(request: Request) -> TokenService:
    return request.app.state.token_service

# This is a shortcut for getting a database session
# FastAPI calls get_db_session to provide the session
DbSession = Annotated[Session, Depends(get_db_session)]

# Creates a user repository using the database session
def get_user_repository(session: DbSession) -> UserRepository:
    return UserRepository(session)


# Creates a task repository using the database session
def get_task_repository(session: DbSession) -> TaskRepository:
    return TaskRepository(session)

# Creates the authentication service
# It needs the user repository, password hasher and token service
def get_auth_service(
    users: Annotated[UserRepository, Depends(get_user_repository)],
    hasher: Annotated[PasswordHasher, Depends(get_password_hasher)],
    tokens: Annotated[TokenService, Depends(get_token_service)],
) -> AuthService:
    return AuthService(users, hasher, tokens)

# Creates the task service
# The task service needs the task repository
def get_task_service(
    tasks: Annotated[TaskRepository, Depends(get_task_repository)],
) -> TaskService:
     # Connect the task service to the task repository
    return TaskService(tasks)

# Creates the health service
# The health service uses the health repository
def get_health_service(session: DbSession) -> HealthService:
    return HealthService(HealthRepository(session))


# auto_error=False: we raise our own AuthenticationError so a missing or
# malformed header is a 401 in the same JSON shape as every other error.
bearer_scheme = HTTPBearer(auto_error=False)

# Checks who the logged-in user is
def get_current_user(
    credentials: Annotated[HTTPAuthorizationCredentials | None, Depends(bearer_scheme)],
    auth_service: Annotated[AuthService, Depends(get_auth_service)],
) -> UserRecord:
    """The guard on every protected route: no valid token, no access (401)."""
      # If the user did not send a token, stop the request
    if credentials is None:
        raise AuthenticationError("Authentication required.")
      # Check the token and return the user
    return auth_service.get_user_from_token(credentials.credentials)


# Gets the authentication service
AuthServiceDep = Annotated[AuthService, Depends(get_auth_service)]
TaskServiceDep = Annotated[TaskService, Depends(get_task_service)]
HealthServiceDep = Annotated[HealthService, Depends(get_health_service)]
CurrentUser = Annotated[UserRecord, Depends(get_current_user)]
