"""POST /api/auth/register (FR-1) and POST /api/auth/login (FR-2). Both public.

Routes stay thin, like Week 2's controllers: the body is already validated by
the time the function runs, so each one just calls the service and shapes the response.
"""
# APIRouter groups related endpoints; `status` holds readable HTTP status code names.
from fastapi import APIRouter, status

# AuthServiceDep = "give me an AuthService". FastAPI builds it for us (see dependencies.py).
from app.api.dependencies import AuthServiceDep
# Pydantic schemas: the shape of the JSON going in (Request) and coming out (Response).
from app.schemas.auth import LoginRequest, RegisterRequest, TokenResponse, UserResponse
# The shape of every error body; used here only to document errors in Swagger.
from app.schemas.common import ErrorResponse

router = APIRouter(prefix="/api/auth", tags=["Auth"])


@router.post(
    "/register",
    status_code=status.HTTP_201_CREATED,
    response_model=UserResponse,
    responses={
        400: {"model": ErrorResponse, "description": "Invalid email or password under 8 characters"},
        409: {"model": ErrorResponse, "description": "Email already registered"},
    },
)
def register(data: RegisterRequest, service: AuthServiceDep) -> object:
    # response_model=UserResponse filters the output, so password_hash is never sent.
    return service.register(data) # Business rules live in the service: email must be new, password gets hashed



@router.post(
    "/login",
    response_model=TokenResponse,
    responses={401: {"model": ErrorResponse, "description": "Invalid email or password"}},
)
def login(data: LoginRequest, service: AuthServiceDep) -> TokenResponse:
        # `data` is the validated LoginRequest (email + password).
    token = service.login(data)
        # Wrap the token string in the response shape and tell the client how long it lasts.
    return TokenResponse(access_token=token, expires_in=service.tokens.expires_in_seconds)
