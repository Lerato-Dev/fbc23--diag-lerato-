"""Password hashing with Argon2id, the first choice in the OWASP Password Storage Cheat Sheet.

Each hash includes its own random salt and the cost settings, so the same
password hashed twice gives two different strings, and verify() needs only the
stored hash and the attempted password.
"""

from argon2 import PasswordHasher as _Argon2Hasher
from argon2.exceptions import InvalidHashError, VerificationError, VerifyMismatchError


class Argon2PasswordHasher:
    def __init__(self) -> None:
        # The library defaults follow the RFC 9106 recommended parameters.
        self._hasher = _Argon2Hasher()

    def hash(self, password: str) -> str:
        return self._hasher.hash(password)

    def verify(self, password_hash: str, password: str) -> bool:
        try:
            return self._hasher.verify(password_hash, password)
        except (VerifyMismatchError, VerificationError, InvalidHashError):
            return False
