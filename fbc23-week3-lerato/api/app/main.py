"""Entry point of the API (Week 2's server.ts).

Uvicorn imports this module and serves the `app` object at the bottom:
    uvicorn app.main:app --host 0.0.0.0 --port 8000

create_app() runs the startup sequence in the same order as Week 2:
    1. config          read and validate environment variables
    2. logging
    3. shared objects  database engine + session factory, password hasher, token service
    4. create app      FastAPI(...)
    5. middleware      request logging
    6. error handlers  (Express needed these last; FastAPI registers them by exception type)
    7. routes          health, auth, tasks
Uvicorn then starts listening. Migrations have already run in docker-entrypoint.sh.
"""

# --- Standard library imports -------------------------------------------------
import logging  # Python's built-in logging, used for the startup/shutdown messages
from collections.abc import AsyncIterator  # Type hint for the lifespan function below
from contextlib import asynccontextmanager  # Turns the lifespan function into a startup/shutdown manager

# --- Third-party imports ------------------------------------------------------
from fastapi import FastAPI  # The web framework: the FastAPI class IS our application

# --- Our own modules (each one is explained in its own file) ------------------
from app.api.error_handlers import register_error_handlers  # Turns errors into JSON + status codes (401, 404, 409...)
from app.api.middleware import log_requests  # Logs one line per request: method, path, status, duration
from app.api.routes import auth, health, tasks  # The three groups of endpoints
from app.config import Settings, get_settings  # Settings read from environment variables (.env)
from app.db.session import create_db_engine, create_session_factory  # Database connection helpers
from app.logging_config import configure_logging  # Sets the log format and level
from app.security.passwords import Argon2PasswordHasher  # Hashes and checks passwords
from app.security.tokens import JwtTokenService  # Creates and checks JWT sign-in tokens

# A named logger. Messages sent through it appear in `docker compose logs api`.
logger = logging.getLogger("app")


def create_app(settings: Settings | None = None) -> FastAPI:
    """Build and return the fully configured FastAPI application.

    `settings` is optional so tests can pass in their own settings;
    when nothing is passed, the real settings are read from the environment.
    """

    # 1-2. Config and logging. A missing DATABASE_URL or JWT_SECRET fails here.
    settings = settings or get_settings()  # Use the settings given, otherwise read them from the environment
    configure_logging(settings.log_level)  # Apply the log level from .env (e.g. INFO)

    # 3. Long-lived objects, created once and shared by every request.
    engine = create_db_engine(settings.database_url)  # A pool of open PostgreSQL connections, created once

    @asynccontextmanager
    async def lifespan(_app: FastAPI) -> AsyncIterator[None]:
        """Code that runs once when the server starts and once when it stops."""
        logger.info("Task API started. Docs at /docs")  # Startup: runs before the first request is served
        yield  # The server runs and handles requests while we are paused here
        # Runs on shutdown (Ctrl+C / docker compose down): close pooled connections.
        engine.dispose()  # Close every open database connection cleanly
        logger.info("Task API stopped")  # Shutdown message

    # 4. Create the app.
    app = FastAPI(
        title="FBC23 Containerised Task API",  # Shown at the top of the Swagger page (/docs)
        version="1.0.0",  # API version, also shown in Swagger
        description="Week 3 Pt 1: task tracker API with user accounts (FastAPI + PostgreSQL).",  # Swagger subtitle
        lifespan=lifespan,  # Register the startup/shutdown function defined above
    )

    # app.state is a shared storage box on the app. Anything put here lives as long as the
    # server does, and every request can read it (dependencies.py reads these objects).
    app.state.settings = settings  # The validated settings
    app.state.session_factory = create_session_factory(engine)  # Makes one database Session per request
    app.state.password_hasher = Argon2PasswordHasher()  # One shared password hasher
    app.state.token_service = JwtTokenService(  # One shared token creator/checker
        secret=settings.jwt_secret,  # Secret key used to sign tokens (from JWT_SECRET in .env)
        algorithm=settings.jwt_algorithm,  # Signing algorithm (HS256)
        expires_minutes=settings.jwt_expires_minutes,  # How long a token stays valid (60 minutes)
    )

    # 5. Middleware: wraps every request, including ones that end in an error.
    app.middleware("http")(log_requests)  # Every HTTP request now passes through log_requests

    # 6. Error handlers.
    register_error_handlers(app)  # Tells FastAPI which exception becomes which JSON response and status code

    # 7. Routes.
    app.include_router(health.router)  # GET /api/health
    app.include_router(auth.router)  # POST /api/auth/register and /api/auth/login
    app.include_router(tasks.router)  # /api/tasks endpoints (create, list, get, update, delete)

    return app  # Hand the finished application back to the caller


# Run create_app() once when this module is imported. Uvicorn looks for this variable,
# which is why docker-entrypoint.sh says `app.main:app` (module app.main, variable app).
app = create_app()