"""GET /api/health. Public: no token needed."""

from fastapi import APIRouter  # Groups related endpoints

# HealthServiceDep = "give me a HealthService". FastAPI builds it (see dependencies.py).
from app.api.dependencies import HealthServiceDep
# ErrorResponse documents the 503 body; HealthResponse is the success shape {status, database}.
from app.schemas.common import ErrorResponse, HealthResponse

# Routes here start with /api; tags=["Health"] gives them their own heading in Swagger.
router = APIRouter(prefix="/api", tags=["Health"])


@router.get(
    "/health",  # Full URL: GET /api/health
    response_model=HealthResponse,  # Success body: {"status": "ok", "database": "reachable"}
    responses={503: {"model": ErrorResponse, "description": "Database unreachable"}},  # Swagger docs only
)
def health(service: HealthServiceDep) -> dict[str, str]:
    # No token and no body: the route only asks the service to check the database.
    # If the database cannot be reached, the service raises DatabaseUnavailableError,
    # which error_handlers.py turns into a 503 response.
    return service.check()