"""Logging setup. Logs go to stdout, which Docker collects (docker compose logs api)."""

import logging


def configure_logging(level: str) -> None:
    logging.basicConfig(
        level=level.upper(),
        format="%(asctime)s %(levelname)-5s [%(name)s] %(message)s",
        force=True,
    )
