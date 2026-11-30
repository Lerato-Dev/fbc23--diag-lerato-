# Image for the Task API.
# Build:  docker compose build api   (docker-compose.yml points here)

FROM python:3.13-slim

# No .pyc files, and print logs straight away instead of buffering them.
ENV PYTHONDONTWRITEBYTECODE=1 \
    PYTHONUNBUFFERED=1 \
    PIP_NO_CACHE_DIR=1 \
    PIP_DISABLE_PIP_VERSION_CHECK=1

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
