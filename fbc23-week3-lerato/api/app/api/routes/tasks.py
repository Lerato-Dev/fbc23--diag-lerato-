"""/api/tasks endpoints (FR-3 to FR-7). Every route requires a valid token (CurrentUser)."""

from collections.abc import Sequence
from typing import Annotated

from fastapi import APIRouter, Path, Query, Response, status

from app.api.dependencies import CurrentUser, TaskServiceDep
from app.domain import TaskStatus
from app.schemas.common import ErrorResponse
from app.schemas.task import TaskCreate, TaskResponse, TaskUpdate

router = APIRouter(
    prefix="/api/tasks",
    tags=["Tasks"],
    responses={
        400: {"model": ErrorResponse, "description": "Validation failed"},
        401: {"model": ErrorResponse, "description": "Missing or invalid token"},
    },
)

# ge/le keep the id inside PostgreSQL's INTEGER range, so a huge id is a 400, not a database error.
TaskId = Annotated[int, Path(ge=1, le=2_147_483_647)]


@router.post("", status_code=status.HTTP_201_CREATED, response_model=TaskResponse)
def create_task(
    data: TaskCreate, response: Response, user: CurrentUser, service: TaskServiceDep
) -> object:
    task = service.create_task(user.id, data)
    response.headers["Location"] = f"{router.prefix}/{task.id}"
    return task


@router.get("", response_model=list[TaskResponse])
def list_tasks(
    user: CurrentUser,
    service: TaskServiceDep,
    # An unknown value such as ?status=finished fails validation -> 400.
    status_filter: Annotated[TaskStatus | None, Query(alias="status")] = None,
) -> Sequence[object]:
    return service.list_tasks(user.id, status_filter)

# GET /api/tasks/{task_id}  
@router.get(
    "/{task_id}",
    response_model=TaskResponse,
    responses={404: {"model": ErrorResponse, "description": "Task not found"}},
)
def get_task(task_id: TaskId, user: CurrentUser, service: TaskServiceDep) -> object:
        # Raises NotFoundError (404) if the task doesn't exist OR belongs to another user.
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
