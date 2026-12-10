"""/api/tasks endpoints (FR-3 to FR-7). Every route requires a valid token (CurrentUser)."""

from typing import Annotated

from fastapi import APIRouter, Depends, Path, Query, Response, status

from app.api.cursor import encode_cursor, get_after_cursor
from app.api.dependencies import CurrentUser, TaskServiceDep
from app.domain import DEFAULT_PAGE_LIMIT, MAX_PAGE_LIMIT, MAX_TASK_ID, TaskStatus
from app.schemas.common import ErrorResponse
from app.schemas.task import (
    TaskCreate,
    TaskListResponse,
    TaskResponse,
    TaskSummaryResponse,
    TaskUpdate,
)
from app.services.interfaces import TaskCursor

router = APIRouter(
    prefix="/api/tasks",
    tags=["Tasks"],
    responses={
        400: {"model": ErrorResponse, "description": "Validation failed"},
        401: {"model": ErrorResponse, "description": "Missing or invalid token"},
    },
)

# ge/le keep the id inside PostgreSQL's INTEGER range, so a huge id is a 400, not a database error.
TaskId = Annotated[int, Path(ge=1, le=MAX_TASK_ID)]


@router.post("", status_code=status.HTTP_201_CREATED, response_model=TaskResponse)
def create_task(
    data: TaskCreate, response: Response, user: CurrentUser, service: TaskServiceDep
) -> object:
    task = service.create_task(user.id, data)
    response.headers["Location"] = f"{router.prefix}/{task.id}"
    return task


@router.get("", response_model=TaskListResponse)
def list_tasks(
    user: CurrentUser,
    service: TaskServiceDep,
    # An unknown value such as ?status=finished fails validation -> 400.
    status_filter: Annotated[TaskStatus | None, Query(alias="status")] = None,
    # NR-1: checked here, at the boundary. limit=0, limit=51, limit=abc or a broken
    # cursor fail validation, which handle_validation_error turns into 400 with a
    # per-field message.
    limit: Annotated[int, Query(ge=1, le=MAX_PAGE_LIMIT)] = DEFAULT_PAGE_LIMIT,
    after: Annotated[TaskCursor | None, Depends(get_after_cursor)] = None,
) -> dict[str, object]:
    page = service.list_tasks(user.id, status_filter, limit=limit, after=after)
    return {
        "items": page.items,
        "total": page.total,
        "limit": limit,
        "next_cursor": encode_cursor(page.next_cursor),
    }


# NR-3. Must stay ABOVE "/{task_id}": FastAPI matches routes in order, and
# "/{task_id}" would otherwise catch "overdue" and reject it as a bad id (400).
@router.get("/overdue", response_model=list[TaskResponse])
def list_overdue_tasks(user: CurrentUser, service: TaskServiceDep) -> list[object]:
    return list(service.list_overdue(user.id))


# NR-4. Also above "/{task_id}", for the same reason as /overdue.
@router.get("/summary", response_model=TaskSummaryResponse)
def task_summary(user: CurrentUser, service: TaskServiceDep) -> object:
    return service.summary(user.id)

# GET /api/tasks/{task_id}  
@router.get(
    "/{task_id}",
    response_model=TaskResponse,
    responses={404: {"model": ErrorResponse, "description": "Task not found"}},
)
def get_task(task_id: TaskId, user: CurrentUser, service: TaskServiceDep) -> object:
    # 404 both when the task doesn't exist and when it belongs to another user.
    return service.get_task(user.id, task_id)

# PATCH /api/tasks/{task_id}  (FR-6: update a task; FR-8: a done task can't go back to todo)
@router.patch(
    "/{task_id}",
    response_model=TaskResponse,
    responses={
        404: {"model": ErrorResponse, "description": "Task not found"},
        409: {"model": ErrorResponse, "description": "A done task cannot move back to todo"},
    },
)
def update_task(
    task_id: TaskId, data: TaskUpdate, user: CurrentUser, service: TaskServiceDep
) -> object:
    # The service changes only the fields sent, and raises 409 for done -> todo.
    return service.update_task(user.id, task_id, data)


@router.delete(
    "/{task_id}",
    status_code=status.HTTP_204_NO_CONTENT,
    responses={404: {"model": ErrorResponse, "description": "Task not found"}},
)
def delete_task(task_id: TaskId, user: CurrentUser, service: TaskServiceDep) -> Response:
    service.delete_task(user.id, task_id)
    return Response(status_code=status.HTTP_204_NO_CONTENT)  # Empty response: nothing to send back
