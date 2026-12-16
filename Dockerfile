# syntax=docker/dockerfile:1
# The toolchain of the action: Python, the locked dependencies (twmap, polars, ...) and the
# maps_workflow code with its rules. Built by .github/workflows/release.yml.
FROM ghcr.io/astral-sh/uv:0.13.15@sha256:9e1afff0fa28872489c48436636abdb8b81f1a7cb4ad2052e73cb28b834f0027 AS uv

FROM python:3.15-slim@sha256:b70a7fb3e60ceaf202ec9643be7d05cfddd334840ec58c54cda64242d743e41d AS build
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

FROM python:3.15-slim@sha256:b70a7fb3e60ceaf202ec9643be7d05cfddd334840ec58c54cda64242d743e41d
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
