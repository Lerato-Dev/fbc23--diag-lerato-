"""Request and response shapes for /api/auth. Pydantic plays the role Zod played in Week 2.

FastAPI validates every request body against these classes *before* the route
function runs, so the services only ever receive clean data ("validation at the edge").
"""

from datetime import datetime

from pydantic import BaseModel, ConfigDict, EmailStr, Field, field_validator


class RegisterRequest(BaseModel):
    # extra="forbid": unknown fields (e.g. a typo like "pasword") are a 400, not silently ignored.
    # Reject any fields that are not defined in this schema.
    # For example, "pasword" instead of "password".
    model_config = ConfigDict(extra="forbid")
  # EmailStr checks that the email has a valid email format.
    email: EmailStr

        # Password must be at least 8 characters and no more than 128.

    password: str = Field(min_length=8, max_length=128)
# Run this function whenever the email is provided.
    @field_validator("email")
    @classmethod
    def normalise_email(cls, value: str) -> str:
        # Stored lower-case so "Lerato@Example.com" and "lerato@example.com" are one account.
        return value.strip().lower()


class LoginRequest(BaseModel):
     # Reject fields that are not defined in this schema.
     # Checks login data and normalises the email while allowing invalid email formats for consistent login errors.

    model_config = ConfigDict(extra="forbid")

    # Plain str (not EmailStr) on purpose: any wrong email, even a badly formed
    # one, must get the same 401 "Invalid email or password." (FR-2).
    email: str = Field(min_length=1, max_length=320)
    password: str = Field(min_length=1, max_length=128)

    @field_validator("email")
    @classmethod
    def normalise_email(cls, value: str) -> str:
        return value.strip().lower()


class UserResponse(BaseModel):
    """What the API returns about a user. There is no password field, so it can never leak."""
    # Defines the user details returned by the API without exposing the password.

    model_config = ConfigDict(from_attributes=True)

    id: int
    email: str
    created_at: datetime


class TokenResponse(BaseModel):
     # The login token used to access protected endpoints.
    access_token: str
     # The type of token returned.
    token_type: str = "bearer"
    # Number of seconds before the token expires.
    expires_in: int = Field(description="Seconds until the token expires")
