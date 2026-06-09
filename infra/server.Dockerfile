# Server image. Pinned to Python 3.12 because parts of the ML stack don't yet
# ship wheels for 3.14 (the host's Python).
FROM python:3.12-slim AS base

# uv for fast, reproducible installs.
COPY --from=ghcr.io/astral-sh/uv:latest /uv /uvx /bin/

ENV UV_LINK_MODE=copy \
    UV_COMPILE_BYTECODE=1 \
    PYTHONUNBUFFERED=1

WORKDIR /app

# Copy only what's needed to resolve the workspace, then sync. Copying the
# package manifests first keeps the dependency layer cached across code changes.
COPY pyproject.toml uv.lock* ./
COPY packages/protocol/pyproject.toml packages/protocol/pyproject.toml
COPY apps/server/pyproject.toml apps/server/pyproject.toml
COPY apps/console/pyproject.toml apps/console/pyproject.toml

# Source needed so the workspace members are installable.
COPY packages/protocol packages/protocol
COPY apps/server apps/server

# Install just the server package (and its workspace deps) into a venv.
RUN uv sync --no-dev --package notario-server

EXPOSE 8000
CMD ["uv", "run", "--no-dev", "--package", "notario-server", \
     "uvicorn", "notario_server.app:app", "--host", "0.0.0.0", "--port", "8000"]
