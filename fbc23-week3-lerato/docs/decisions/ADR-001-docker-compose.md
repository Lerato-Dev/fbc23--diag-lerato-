# ADR-001: Docker Compose for API + database

**Status:** accepted

## Context
A reviewer must be able to clone the repo on a clean machine and bring the whole
system up with nothing installed but Docker (hard requirement H1).

## Decision
- `api/Dockerfile` builds the API image from `python:3.13-slim`. Dependencies are installed in their own layer (`COPY requirements.txt` → `pip install` → `COPY . .`) so code changes do not reinstall packages. The container runs as a non-root user.
- `docker-compose.yml` defines two services, `db` and `api`, on Compose's default private network.
- `api` uses `depends_on: db: condition: service_healthy`, and `db` has a `pg_isready` healthcheck. `depends_on` alone only waits for the container to *start*, not for PostgreSQL to *accept connections*, so without the healthcheck the migrations could fail on first boot.
- `docker-entrypoint.sh` runs `alembic upgrade head`, optionally the seed, then `exec uvicorn`. `exec` makes uvicorn PID 1 so `docker compose down` stops it cleanly.
- Startup commands: `cp .env.example .env` then `docker compose up --build`.

## Consequences
- + Same environment on every machine; versions pinned in `requirements.txt` and image tags.
- + Startup order is explicit and documented.
- − Windows line endings would break the shell script inside Linux; handled by `.gitattributes` (`*.sh eol=lf`) and a `sed` in the Dockerfile.
- − Code changes need `docker compose up --build` (no hot reload). Acceptable for a review build.
