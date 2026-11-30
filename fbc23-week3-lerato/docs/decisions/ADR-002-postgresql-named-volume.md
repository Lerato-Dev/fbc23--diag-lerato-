# ADR-002: PostgreSQL with a named volume

**Status:** accepted (replaces Week 2's SQLite decision)

## Context
Week 2 used SQLite in a file. Week 3 requires PostgreSQL as the only database, with data that survives a restart (H2). The data now has users and ownership, which suits a relational model with foreign keys.

## Decision
- Official image `postgres:17-alpine`. Version 17 is used because version 18 changed the data directory layout, and the brief's reading uses the documented `/var/lib/postgresql/data` mount.
- Data lives in the named volume `pgdata` mounted at `/var/lib/postgresql/data`.
- The database port is **not** published to the host. Only the `api` container reaches it (hostname `db`). Smaller attack surface; no clash with a local PostgreSQL on 5432.
- The database enforces its own rules too: `UNIQUE(email)`, `FOREIGN KEY ... ON DELETE CASCADE`, `CHECK (status IN (...))`, `CHECK (char_length(title) BETWEEN 1 AND 100)`.

## Consequences
- + `docker compose down` keeps data; `docker compose down -v` gives a truly empty database for the "migrations on a fresh DB" test.
- + Invalid data cannot be stored even by a buggy code path.
- − To inspect the DB from the host you use `docker compose exec db psql -U taskapi taskapi` rather than a desktop client (or temporarily add a `ports:` entry).
