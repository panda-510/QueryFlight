FROM node:24-bookworm-slim AS frontend
WORKDIR /frontend
COPY frontend/package*.json ./
RUN npm ci
COPY frontend/ ./
RUN npm run build

FROM ghcr.io/astral-sh/uv:0.9.21 AS uv
FROM python:3.12-slim-bookworm AS backend-base
COPY --from=uv /uv /uvx /bin/
ENV PYTHONDONTWRITEBYTECODE=1 PYTHONUNBUFFERED=1 UV_LINK_MODE=copy
WORKDIR /app
COPY backend/pyproject.toml backend/uv.lock ./

FROM backend-base AS test
RUN uv sync --frozen
COPY backend/ ./
CMD ["uv", "run", "--frozen", "pytest", "-q"]

FROM backend-base AS runtime
RUN uv sync --frozen --no-dev && useradd --create-home --uid 10001 queryflight && mkdir /data && chown queryflight:queryflight /data
COPY backend/app ./app
COPY --from=frontend /frontend/dist ./static
ENV PATH="/app/.venv/bin:$PATH" STATIC_DIR=/app/static DOCS_DIR=/app/static/docs METADATA_PATH=/data/metadata.db
RUN chmod -R a+rX,go-w ./app ./static && chmod 700 /data
USER queryflight
EXPOSE 8000
CMD ["sh", "-c", "umask 077 && python -m app.bootstrap && exec uvicorn app.main:create_app --factory --host 0.0.0.0 --port 8000"]
