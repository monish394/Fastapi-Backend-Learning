# ==========================================
# Stage 1: Build stage (builder)
# ==========================================
FROM python:3.13-slim AS builder

# Install uv binary directly from official Astral image
COPY --from=ghcr.io/astral-sh/uv:latest /uv /uvx /bin/

# Environment settings for build stage
ENV UV_LINK_MODE=copy \
    PYTHONDONTWRITEBYTECODE=1 \
    PYTHONUNBUFFERED=1 \
    UV_PROJECT_ENVIRONMENT=/opt/venv

WORKDIR /build

# Copy dependency definition files first for optimal Docker layer caching
COPY pyproject.toml uv.lock ./

# Install runtime and dev dependencies directly from uv.lock in parallel into /opt/venv
RUN --mount=type=cache,target=/root/.cache/uv \
    uv sync --frozen --no-install-project

# ==========================================
# Stage 2: Runtime stage (runtime)
# ==========================================
FROM python:3.13-slim AS runtime

# Prevent Python from writing .pyc files and enable unbuffered output
ENV PYTHONDONTWRITEBYTECODE=1 \
    PYTHONUNBUFFERED=1 \
    PATH="/opt/venv/bin:$PATH"

WORKDIR /app

# Copy the virtual environment, including dependencies needed by the startup test gate.
COPY --from=builder /opt/venv /opt/venv

# Copy application, migration, pre-deployment, and test files.
COPY app/ ./app/
COPY alembic/ ./alembic/
COPY tests/ ./tests/
COPY alembic.ini .
COPY pyproject.toml .
COPY pre_deployment.py .
COPY pre_deployment.sh .
COPY entrypoint.sh .

# Ensure startup scripts have execution permissions.
RUN chmod +x /app/entrypoint.sh /app/pre_deployment.sh

# Expose FastAPI application port
EXPOSE 8000

# Entrypoint executes Alembic migrations and seed script before starting FastAPI
ENTRYPOINT ["/app/entrypoint.sh"]

# Default command to run FastAPI application via Uvicorn
CMD ["uvicorn", "app.main:app", "--host", "0.0.0.0", "--port", "8000"]
