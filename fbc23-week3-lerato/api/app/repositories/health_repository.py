"""Database reachability check for FR-9."""

import logging

from sqlalchemy import text
from sqlalchemy.exc import SQLAlchemyError
from sqlalchemy.orm import Session

from app.errors import DatabaseUnavailableError

logger = logging.getLogger(__name__)


class HealthRepository:
    def __init__(self, session: Session) -> None:
        self.session = session

    def ping(self) -> None:
        try:
            self.session.execute(text("SELECT 1"))
        except SQLAlchemyError as exc:
            # The detail goes to the log; the client only hears "unreachable".
            logger.error("Health check could not reach the database: %s", exc)
            raise DatabaseUnavailableError("Database is unreachable.") from exc
