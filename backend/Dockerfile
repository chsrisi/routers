# syntax=docker/dockerfile:1


ARG PYTHON_VERSION=3.14.4
ARG UV_VERSION=0.13.10
FROM ghcr.io/astral-sh/uv:${UV_VERSION} AS uv

FROM docker.io/library/python:${PYTHON_VERSION}-slim AS base

# Prevents Python from writing pyc files.
ENV PYTHONDONTWRITEBYTECODE=1

# Keeps Python from buffering stdout and stderr to avoid situations where
# the application crashes without emitting any logs due to buffering.
ENV PYTHONUNBUFFERED=1

WORKDIR /app

# Create a non-privileged user that the app will run under.
# See https://docs.docker.com/go/dockerfile-user-best-practices/
ARG UID=10001
RUN adduser \
    --disabled-password \
    --gecos "" \
    --home "/nonexistent" \
    --shell "/sbin/nologin" \
    --no-create-home \
    --uid "${UID}" \
    appuser

# Ensure appuser owns /app and pre-create the photo and log directories
RUN mkdir -p /app/data/photos /app/data/releases/app /app/logs && chown -R appuser:appuser /app


# Dependencies straight from pyproject.toml with uv: --locked refuses a uv.lock that is out of
# date with pyproject.toml, --no-dev leaves the dev group out, --no-install-project installs
# only the dependencies (the code is copied below). The virtualenv lives outside /app so the
# source copy can't shadow it; the image's own Python is used (no download). The uv binary
# stays in the build only through the bind mount, not in the image.
ENV UV_PROJECT_ENVIRONMENT=/opt/venv \
    UV_PYTHON_DOWNLOADS=0 \
    UV_LINK_MODE=copy \
    UV_COMPILE_BYTECODE=1 \
    PATH="/opt/venv/bin:$PATH"
RUN --mount=type=cache,target=/root/.cache/uv \
    --mount=from=uv,source=/uv,target=/usr/local/bin/uv \
    --mount=type=bind,source=pyproject.toml,target=pyproject.toml \
    --mount=type=bind,source=uv.lock,target=uv.lock \
    uv sync --locked --no-dev --no-install-project

# Switch to the non-privileged user to run the application.
USER appuser

# Copy the source code into the container.
COPY --chown=appuser:appuser . .

# Expose the port that the application listens on.
EXPOSE 8000

# Run the application.
CMD alembic upgrade head && uvicorn src.main:app --host=0.0.0.0 --port=8000
