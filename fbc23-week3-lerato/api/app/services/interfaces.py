"""The contracts the services depend on.

A Protocol describes "anything with these methods". The services are written
against these contracts, not against SQLAlchemy or Argon2 directly, so:
  * in the running API, the real classes (app/repositories, app/security) are passed in;
  * in the tests, small in-memory fakes (tests/fakes.py) are passed in instead.
That is what "dependencies are passed in, not created inside the classes that use them" buys us.
"""

from collections.abc import Sequence
from datetime import date
from typing import Any, Protocol

from app.domain import TaskStatus


class UserRecord(Protocol):
    id: int
    email: str
    password_hash: str


class TaskRecord(Protocol):
    id: int
    user_id: int
    title: str
    description: str | None
    due_date: date | None
    status: TaskStatus


class UserRepositoryProtocol(Protocol):
    def get_by_id(self, user_id: int) -> UserRecord | None: ...
    def get_by_email(self, email: str) -> UserRecord | None: ...
    def create(self, *, email: str, password_hash: str) -> UserRecord: ...


class TaskRepositoryProtocol(Protocol):
    def list_for_user(self, user_id: int, status: TaskStatus | None = None) -> Sequence[TaskRecord]: ...
    def get_for_user(self, task_id: int, user_id: int) -> TaskRecord | None: ...
    def create(
        self,
        *,
        user_id: int,
        title: str,
        description: str | None,
        due_date: date | None,
        status: TaskStatus,
    ) -> TaskRecord: ...
    def update(self, task: TaskRecord, changes: dict[str, Any]) -> TaskRecord: ...
    def delete(self, task: TaskRecord) -> None: ...


class HealthRepositoryProtocol(Protocol):
    def ping(self) -> None: ...


class PasswordHasher(Protocol):
    def hash(self, password: str) -> str: ...
    def verify(self, password_hash: str, password: str) -> bool: ...


class TokenService(Protocol):
    expires_in_seconds: int

    def create_access_token(self, user_id: int) -> str: ...
    def decode_access_token(self, token: str) -> int: ...
