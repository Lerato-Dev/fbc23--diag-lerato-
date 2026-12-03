"""Seed script: It adds sample data to your database so you have demo accounts and tasks to test in Swagger.

Run inside the container:   docker compose exec api python -m scripts.seed
It also runs automatically on startup when SEED_ON_STARTUP=true.

It goes through the same services as the API (so passwords are hashed and every
validation rule applies) and is safe to run more than once: a user that already
exists is skipped.

Both demo users share the password in the SEED_PASSWORD environment variable,
so no password is written in the code.
"""

import logging
import os
from datetime import date, timedelta

from app.clock import utc_today
from app.config import get_settings
from app.db.session import create_db_engine, create_session_factory
from app.domain import TaskStatus
from app.logging_config import configure_logging
from app.repositories.task_repository import TaskRepository
from app.repositories.user_repository import UserRepository
from app.schemas.auth import RegisterRequest
from app.schemas.task import TaskCreate
from app.security.passwords import Argon2PasswordHasher
from app.security.tokens import JwtTokenService
from app.services.auth_service import AuthService
from app.services.task_service import TaskService

logger = logging.getLogger("seed")

# Prepare the demo tasks for each demo user.
# The due dates are calculated from the date provided.
def demo_data(today: date) -> dict[str, list[TaskCreate]]:
    return {
        "lerato@example.com": [
            TaskCreate(title="Finish Week 3 API", description="FastAPI + PostgreSQL + Docker",
                       due_date=today + timedelta(days=2), status=TaskStatus.IN_PROGRESS),
            TaskCreate(title="Write decision records", due_date=today + timedelta(days=1)),
            TaskCreate(title="Run the Postman collection", due_date=today + timedelta(days=3)),
            TaskCreate(title="Set up Docker Desktop", status=TaskStatus.DONE),
        ],
        "thabo@example.com": [
            TaskCreate(title="Review Lerato's pull request", due_date=today + timedelta(days=1)),
            TaskCreate(title="Prepare stand-up update", description="Done / next / blockers"),
        ],
    }

# Set up the application services and create the demo users and tasks.
# Existing users are skipped so the script can be run more than once.
def main() -> None:
      # Load the application settings and configure logging.
    settings = get_settings()
    configure_logging(settings.log_level)
    # Get the demo password from the environment.
    # Stop the script if the password is missing or too short.
    password = os.environ.get("SEED_PASSWORD", "")
    if len(password) < 8:
        raise SystemExit("SEED_PASSWORD must be set (at least 8 characters) to seed demo users.")
# Create the database engine and session factory.
    engine = create_db_engine(settings.database_url)
    session_factory = create_session_factory(engine)

    # Open a database session to work with users and tasks.
    with session_factory() as session:
        # Create the repository and service objects.
        users = UserRepository(session)
        auth = AuthService(
            users,
            Argon2PasswordHasher(),
            JwtTokenService(settings.jwt_secret, settings.jwt_algorithm, settings.jwt_expires_minutes),
        )
        # The same "today" as the API (UTC), so a demo due date is never seen as past.
        today = utc_today()
        tasks = TaskService(TaskRepository(session), today)

        for email, task_list in demo_data(today).items():
             # Skip this user if the account already exists.
            if users.get_by_email(email) is not None:
                logger.info("Seed: %s already exists, skipping", email)
                continue
            user = auth.register(RegisterRequest(email=email, password=password))
             # Create each demo task and assign it to this user.
            for task in task_list:
                tasks.create_task(user.id, task)
                  # Log that the user and their tasks were created.
            logger.info("Seed: created %s with %d tasks", email, len(task_list))
  # Close the database engine after the script finishes.
    engine.dispose()

# Run main() only when this file is executed directly.
if __name__ == "__main__":
    main()
