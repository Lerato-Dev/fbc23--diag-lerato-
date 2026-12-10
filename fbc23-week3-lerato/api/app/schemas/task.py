"""Request and response shapes for /api/tasks (FR-3 to FR-6)."""

from datetime import date, datetime
from typing import Annotated, Self

from pydantic import BaseModel, ConfigDict, StringConstraints, field_validator, model_validator

from app.domain import TaskStatus

MAX_TITLE_LENGTH = 100
MAX_DESCRIPTION_LENGTH = 1000

# Whitespace is trimmed before the length check, so a title of "   " counts as
# empty and is rejected instead of being saved as a blank task.
Title = Annotated[
    str, StringConstraints(strip_whitespace=True, min_length=1, max_length=MAX_TITLE_LENGTH)
]
Description = Annotated[
    str, StringConstraints(strip_whitespace=True, max_length=MAX_DESCRIPTION_LENGTH)
]


class TaskCreate(BaseModel):
    """FR-3: title required (1-100 chars); description and due date optional; status defaults to todo."""

    # extra="forbid": an unknown field (a typo such as "titel") is a 400, not silently ignored.
    model_config = ConfigDict(extra="forbid")

    title: Title
    description: Description | None = None
    due_date: date | None = None  # "YYYY-MM-DD"
    status: TaskStatus = TaskStatus.TODO


class TaskUpdate(BaseModel):
    """FR-6: partial update. Only the fields that are sent are changed."""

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
        # An empty body would change nothing, so it is more likely a client bug than
        # a real request; rejecting it makes the mistake visible.
        if not self.model_fields_set:
            raise ValueError("Provide at least one field to update.")
        return self


class TaskResponse(BaseModel):
    """What the API returns for a task. user_id is left out on purpose: the client already knows who it is."""

    # from_attributes: build the response straight from a database row (task.title, ...).
    model_config = ConfigDict(from_attributes=True)

    id: int
    title: str
    description: str | None
    due_date: date | None
    status: TaskStatus
    created_at: datetime
    updated_at: datetime


class TaskListResponse(BaseModel):
    """NR-1: one page of tasks (ADR-009).

    total is every matching task. next_cursor goes into ?cursor= to get the next page;
    it is null on the last page.
    """

    items: list[TaskResponse]
    total: int
    limit: int
    next_cursor: str | None


class TaskSummaryResponse(BaseModel):
    """NR-4: todo + in_progress + done == total. overdue is extra: those tasks are also todo or in_progress."""

    # from_attributes: built straight from the service's TaskSummary dataclass.
    model_config = ConfigDict(from_attributes=True)

    todo: int
    in_progress: int
    done: int
    overdue: int
    total: int
