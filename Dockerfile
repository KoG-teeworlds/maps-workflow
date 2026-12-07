# syntax=docker/dockerfile:1
# The toolchain of the action: Python, the locked dependencies (twmap, polars, ...) and the
# maps_workflow code with its rules. Built by .github/workflows/release.yml.
FROM ghcr.io/astral-sh/uv:0.13.13@sha256:b22461f453ec935bce4a4c3f81f6a0b108868936a28d19ba268187a561bb27af AS uv

FROM python:3.12-slim@sha256:5b5fe805d367f8f5a359ded6ab2652b7f9a206453ee6ee789c0045ba6ec15016 AS build
ENV UV_PROJECT_ENVIRONMENT=/opt/venv \
    UV_COMPILE_BYTECODE=1 \
    UV_LINK_MODE=copy \
    UV_PYTHON_DOWNLOADS=never
WORKDIR /app
COPY --from=uv /uv /usr/local/bin/uv
COPY pyproject.toml uv.lock README.md ./
RUN --mount=type=cache,target=/root/.cache/uv \
    uv sync --frozen --no-dev --no-install-project
COPY maps_workflow ./maps_workflow
COPY map_rules ./map_rules
RUN --mount=type=cache,target=/root/.cache/uv \
    uv sync --frozen --no-dev

FROM python:3.12-slim@sha256:5b5fe805d367f8f5a359ded6ab2652b7f9a206453ee6ee789c0045ba6ec15016
ARG VERSION=dev
ARG REVISION=unknown
LABEL org.opencontainers.image.title="maps-workflow-tools" \
      org.opencontainers.image.description="Toolchain of the KoG maps-workflow action" \
      org.opencontainers.image.source="https://github.com/KoG-teeworlds/maps-workflow" \
      org.opencontainers.image.licenses="AGPL-3.0-only" \
      org.opencontainers.image.version="${VERSION}" \
      org.opencontainers.image.revision="${REVISION}"
ENV PATH=/opt/venv/bin:$PATH \
    PYTHONDONTWRITEBYTECODE=1 \
    PYTHONUNBUFFERED=1
RUN useradd --system --uid 10001 --no-create-home --shell /usr/sbin/nologin maps
COPY --from=build /opt/venv /opt/venv
COPY --from=build --chown=root:root /app/maps_workflow /app/maps_workflow
COPY --from=build --chown=root:root /app/map_rules /app/map_rules
WORKDIR /app
USER 10001
ENTRYPOINT ["python", "/app/maps_workflow/main.py"]
