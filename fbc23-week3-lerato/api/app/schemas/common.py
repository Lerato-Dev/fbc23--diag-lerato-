"""Response shapes shared by several endpoints."""

from pydantic import BaseModel


class ErrorResponse(BaseModel):
    """Every error the API returns has this shape (same idea as Week 2's { success, message })."""

    success: bool = False
    message: str
    # Only for 400 validation errors: one message per invalid field.
    errors: dict[str, str] | None = None


class HealthResponse(BaseModel):
    status: str
    database: str
