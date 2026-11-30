"""Database connection setup.

create_db_engine() builds the connection pool once at startup (called from
app/main.py). create_session_factory() returns a factory; each HTTP request gets
its own Session from it through the get_db_session dependency.
"""

from sqlalchemy import Engine, create_engine
from sqlalchemy.orm import Session, sessionmaker


def create_db_engine(database_url: str, connect_timeout_seconds: int = 3) -> Engine:
    # pool_pre_ping checks a pooled connection before using it, so the API
    # recovers by itself if PostgreSQL restarts.
    # connect_timeout: without it, a request (e.g. the health check) can hang
    # for a long time when the database is down, instead of failing with a 503.
    connect_args = (
        {"connect_timeout": connect_timeout_seconds}
        if database_url.startswith("postgresql")
        else {}
    )
    return create_engine(database_url, pool_pre_ping=True, connect_args=connect_args)


def create_session_factory(engine: Engine) -> sessionmaker[Session]:
    # expire_on_commit=False keeps loaded values readable after commit, so a
    # route can return the object it just saved without another query.
    return sessionmaker(bind=engine, autoflush=False, expire_on_commit=False)
