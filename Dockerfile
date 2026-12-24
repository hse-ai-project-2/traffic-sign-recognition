# образ сервиса, он же у нас используется для миграций

FROM python:3.12-slim

ENV PYTHONDONTWRITEBYTECODE=1 \
    PYTHONUNBUFFERED=1 \
    PIP_NO_CACHE_DIR=1 \
    UV_PYTHON_DOWNLOADS=never \
    PATH="/app/.venv/bin:$PATH"

WORKDIR /app

# uv ставим через pip, чтобы не зависеть от других реестров
RUN pip install uv

# пользователя создаем до USER
RUN groupadd --system appgroup && useradd --system --gid appgroup --create-home appuser

# сначала подтягиваем зависимости, чтобы правки не сбрасывали кэш этого слоя
COPY pyproject.toml uv.lock ./
# --no-default-groups, иначе у нас поставятся dev и train (тесты и torch)
RUN uv sync --frozen --no-default-groups --no-install-project

COPY alembic.ini ./
COPY alembic ./alembic
COPY app ./app
COPY models ./models

# папка для sqlite, права на нее отдаем до USER, иначе этот том будет у root
RUN mkdir -p /app/data && chown appuser:appgroup /app/data

USER appuser

EXPOSE 8000

# exec форма, чтобы uvicorn получал сигнал остановки
CMD ["uvicorn", "app.main:app", "--host", "0.0.0.0", "--port", "8000"]
