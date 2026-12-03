# Image for the Task API.
# Build:  docker compose build api   (docker-compose.yml points here)
#
# Two stages (Week 4.2: "building the image runs the test suite"):
#   1. test     installs a throwaway PostgreSQL, runs every unit and API test with
#               coverage. Any failing test, or coverage under 80%, stops the build here.
#   2. runtime  the image that actually runs the API. It copies a marker file from
#               the test stage, so Docker cannot build it without running the tests.

# ---------- Stage 1: test ----------
FROM python:3.13-slim AS test

ENV PYTHONDONTWRITEBYTECODE=1 \
    PYTHONUNBUFFERED=1 \
    PIP_NO_CACHE_DIR=1 \
    PIP_DISABLE_PIP_VERSION_CHECK=1

# PostgreSQL only for the API tests. It never reaches the final image.
RUN apt-get update \
    && apt-get install -y --no-install-recommends postgresql \
    && rm -rf /var/lib/apt/lists/*

WORKDIR /app
COPY requirements.txt .
RUN pip install -r requirements.txt
COPY . .

# One RUN on purpose: a database started in one RUN is gone by the next one.
# Every step is joined with &&, so the first failure (a failing test, or coverage
# below the minimum in .coveragerc) fails the whole build.
RUN pg_ctlcluster "$(ls /etc/postgresql)" main start \
    && su postgres -c "psql -q -c \"CREATE ROLE tester LOGIN SUPERUSER PASSWORD 'tester'\"" \
    && su postgres -c "createdb -O tester taskapi_test" \
    && TEST_DATABASE_URL="postgresql+psycopg://tester:tester@localhost:5432/taskapi_test" \
       pytest --cov --cov-report=term-missing \
    && touch /tests-passed

# ---------- Stage 2: runtime ----------
FROM python:3.13-slim AS runtime

# No .pyc files, and print logs straight away instead of buffering them.
ENV PYTHONDONTWRITEBYTECODE=1 \
    PYTHONUNBUFFERED=1 \
    PIP_NO_CACHE_DIR=1 \
    PIP_DISABLE_PIP_VERSION_CHECK=1

# The link to stage 1: this file only exists if every test passed. Without this
# line, Docker would skip the test stage because nothing in this stage uses it.
COPY --from=test /tests-passed /tmp/tests-passed

WORKDIR /app

# Dependencies first: this layer is cached and only rebuilt when requirements.txt changes,
# so editing the code does not reinstall every package.
COPY requirements.txt .
RUN pip install -r requirements.txt

# Then the application code.
COPY . .

# Strip Windows line endings from the entrypoint (in case Git converted them),
# and run as an unprivileged user rather than root.
RUN sed -i 's/\r$//' docker-entrypoint.sh \
    && chmod +x docker-entrypoint.sh \
    && useradd --system --uid 1001 --no-create-home appuser
USER appuser

EXPOSE 8000

ENTRYPOINT ["./docker-entrypoint.sh"]
