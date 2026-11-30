"""FR-9: report whether the API can reach the database."""

from app.services.interfaces import HealthRepositoryProtocol


class HealthService:
    def __init__(self, health: HealthRepositoryProtocol) -> None:
        self.health = health

    def check(self) -> dict[str, str]:
        # ping() raises DatabaseUnavailableError (-> 503) if PostgreSQL is unreachable.
        self.health.ping()
        return {"status": "ok", "database": "reachable"}
