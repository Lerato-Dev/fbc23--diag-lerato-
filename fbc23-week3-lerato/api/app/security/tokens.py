"""Signed access tokens (JSON Web Tokens) for FR-2 and every protected route.

The token carries the user's id ("sub") and an expiry ("exp") and is signed
with JWT_SECRET. The API stores no session: on each request it checks the
signature and expiry, then reads the user id back out of the token.
"""

from datetime import UTC, datetime, timedelta

import jwt

from app.errors import AuthenticationError


class JwtTokenService:
    def __init__(self, secret: str, algorithm: str = "HS256", expires_minutes: int = 60) -> None:
        self._secret = secret
        self._algorithm = algorithm
        self.expires_in_seconds = expires_minutes * 60

    def create_access_token(self, user_id: int) -> str:
        now = datetime.now(UTC)
        payload = {
            "sub": str(user_id),  # the JWT standard requires "sub" to be a string
            "iat": now,
            "exp": now + timedelta(seconds=self.expires_in_seconds),
        }
        return jwt.encode(payload, self._secret, algorithm=self._algorithm)

    def decode_access_token(self, token: str) -> int:
        try:
            payload = jwt.decode(
                token,
                self._secret,
                # A fixed list stops an attacker choosing the algorithm (e.g. "none").
                algorithms=[self._algorithm],
                options={"require": ["exp", "sub"]},
            )
            return int(payload["sub"])
        except (jwt.PyJWTError, ValueError, KeyError) as exc:
            raise AuthenticationError("Invalid or expired token.") from exc
