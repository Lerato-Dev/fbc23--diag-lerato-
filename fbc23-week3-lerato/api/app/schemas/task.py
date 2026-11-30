"""Request and response shapes for /api/tasks (FR-3 to FR-6)."""

from datetime import date, datetime
from typing import Annotated, Self

from pydantic import BaseModel, ConfigDict, StringConstraints, field_validator, model_validator

from app.domain import TaskStatus

# Whitespace is trimmed first, so "   " counts as empty and is rejected.
# Create reusable rules for task titles and descriptions.
# strip_whitespace removes spaces at the beginning and end.
# A title must have 1-100 characters.
# A description can have up to 1000 characters.
Title = Annotated[str, StringConstraints(strip_whitespace=True, min_length=1, max_length=100)]
Description = Annotated[str, StringConstraints(strip_whitespace=True, max_length=1000)]


class TaskCreate(BaseModel):
    """FR-3: title required (1-100 chars); description and due date optional; status defaults to todo."""
    # Checks the information sent when creating a task.
    # Title is required, while description and due date are optional.
    # Status defaults to todo if the user does not provide one.
    model_config = ConfigDict(extra="forbid")

    title: Title
    description: Description | None = None
    due_date: date | None = None  # "YYYY-MM-DD"
    status: TaskStatus = TaskStatus.TODO


class TaskUpdate(BaseModel):
    """FR-6: partial update. Only the fields that are sent are changed."""
    # Allows a user to update only the fields they provide.
    # All fields are optional, but title and status cannot be null.
    model_config = ConfigDict(extra="forbid")

    title: Title | None = None
    description: Description | None = None
    due_date: date | None = None
    status: TaskStatus | None = None

    @field_validator("title", "status")
    @classmethod
    def not_null(cls, value: object) -> object:
        # description and due_date may be set to null to clear them,
        # but a task must always have a title and a status.
        if value is None:
            raise ValueError("cannot be null")
        return value

    @model_validator(mode="after")
    def at_least_one_field(self) -> Self:
        # Check that the user provided at least one field to update.
        # An empty request body would not change anything.
        if not self.model_fields_set:
            raise ValueError("Provide at least one field to update.")
        return self


class TaskResponse(BaseModel):
        # Defines the task information returned by the API.
    # It reads the values from a task object and includes its timestamps.
    model_config = ConfigDict(from_attributes=True)

    id: int
    title: str
    description: str | None
    due_date: date | None
    status: TaskStatus
    created_at: datetime
    updated_at: datetime
