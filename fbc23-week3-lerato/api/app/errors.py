"""Domain errors raised by the service and repository layers.

These classes deliberately know nothing about HTTP. The services say *what* went
wrong ("not found", "conflict"); app/api/error_handlers.py decides which HTTP
status code each one becomes. This is the FastAPI equivalent of Week 2's
next(err) -> errorHandler middleware.
"""


class AppError(Exception):
    """Base class for every expected, client-safe error."""

    def __init__(self, message: str) -> None:
        super().__init__(message)
        self.message = message


class AuthenticationError(AppError):
    """Missing, invalid or expired credentials. Becomes 401."""


class InvalidCredentialsError(AuthenticationError):
    """Wrong email or password. Same message for both cases (FR-2)."""

    def __init__(self) -> None:
        super().__init__("Invalid email or password.")


class BadRequestError(AppError):
    """The request is well-formed but breaks a business rule. Becomes 400."""


class PastDueDateError(BadRequestError):
    """NR-2: a due date cannot be earlier than today."""

    def __init__(self) -> None:
        super().__init__("Due date cannot be in the past.")


class NotFoundError(AppError):
    """The resource does not exist, or belongs to another user. Becomes 404."""


class ConflictError(AppError):
    """The request clashes with existing state. Becomes 409."""


class EmailAlreadyRegisteredError(ConflictError):
    def __init__(self) -> None:
        super().__init__("An account with this email already exists.")


class InvalidStatusTransitionError(ConflictError):
    """FR-8: a task that is done cannot be moved back to todo."""


class DatabaseUnavailableError(AppError):
    """The database cannot be reached. Becomes 503."""
