"""Service-layer tests for accounts and sign-in (FR-1, FR-2), using FakeUserRepository."""

import pytest

from app.errors import AuthenticationError, EmailAlreadyRegisteredError, InvalidCredentialsError
from app.schemas.auth import LoginRequest, RegisterRequest
from app.security.tokens import JwtTokenService
from app.services.auth_service import AuthService
from tests.conftest import TEST_SECRET
from tests.fakes import FakeUserRepository


def register(auth: AuthService, email: str = "lerato@cloud.com", password: str = "secret123"):
    return auth.register(RegisterRequest(email=email, password=password))


def test_register_stores_a_hash_not_the_password(
    auth_service: AuthService, user_repo: FakeUserRepository
) -> None:  # FR-1
    user = register(auth_service, password="secret123")

    stored = user_repo.get_by_id(user.id)
    assert stored is not None
    assert stored.password_hash != "secret123"
    assert stored.password_hash == "hashed::secret123"


def test_register_rejects_duplicate_email_ignoring_case(auth_service: AuthService) -> None:  # FR-1 (409)
    register(auth_service, email="lerato@example.com")

    with pytest.raises(EmailAlreadyRegisteredError):
        register(auth_service, email="LERATO@Example.com")


def test_login_returns_a_token_for_the_right_user(
    auth_service: AuthService, token_service: JwtTokenService
) -> None:  # FR-2
    user = register(auth_service)

    token = auth_service.login(LoginRequest(email="lerato@example.com", password="secret123"))

    assert token_service.decode_access_token(token) == user.id


def test_wrong_password_and_unknown_email_give_the_same_error(auth_service: AuthService) -> None:  # FR-2
    register(auth_service)

    with pytest.raises(InvalidCredentialsError) as wrong_password:
        auth_service.login(LoginRequest(email="lerato@example.com", password="not-it-at-all"))
    with pytest.raises(InvalidCredentialsError) as unknown_email:
        auth_service.login(LoginRequest(email="nobody@example.com", password="secret123"))

    assert wrong_password.value.message == unknown_email.value.message == "Invalid email or password."


def test_token_resolves_to_the_signed_in_user(
    auth_service: AuthService, token_service: JwtTokenService
) -> None:  # protected routes
    user = register(auth_service)
    token = token_service.create_access_token(user.id)

    assert auth_service.get_user_from_token(token).email == "lerato@example.com"


@pytest.mark.parametrize(
    "token",
    [
        "not-a-jwt",
        JwtTokenService(secret="a-different-secret-of-at-least-32-chars").create_access_token(1),
        JwtTokenService(secret=TEST_SECRET, expires_minutes=-1).create_access_token(1),  # expired
    ],
    ids=["garbage", "wrong-signature", "expired"],
)
def test_invalid_tokens_are_rejected(auth_service: AuthService, token: str) -> None:  # NFR 401
    register(auth_service)

    with pytest.raises(AuthenticationError):
        auth_service.get_user_from_token(token)


def test_token_for_deleted_user_is_rejected(
    auth_service: AuthService, user_repo: FakeUserRepository, token_service: JwtTokenService
) -> None:
    user = register(auth_service)
    token = token_service.create_access_token(user.id)
    del user_repo.users[user.id]

    with pytest.raises(AuthenticationError):
        auth_service.get_user_from_token(token)
