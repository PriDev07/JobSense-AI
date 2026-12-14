FROM python:3.11-slim
COPY --from=ghcr.io/astral-sh/uv:0.11.2 /uv /usr/local/bin/uv

WORKDIR /app
ENV UV_PROJECT_ENVIRONMENT=/opt/venv PATH=/opt/venv/bin:$PATH MODEL_CACHE_DIR=/opt/models

COPY pyproject.toml uv.lock ./
RUN uv sync --frozen --no-dev --no-install-project

# Bake the embedding model into the image: no download at first request, and it
# survives hosts with throwaway disks.
RUN python -c "from fastembed import TextEmbedding; TextEmbedding('BAAI/bge-small-en-v1.5', cache_dir='/opt/models')"

COPY alembic.ini ./
COPY migrations ./migrations
COPY jobsense ./jobsense
COPY eval ./eval

EXPOSE 8000
# The package is imported from /app, so it does not need installing.
CMD ["sh", "-c", "alembic upgrade head && uvicorn jobsense.api:app --host 0.0.0.0 --port ${PORT:-8000}"]
