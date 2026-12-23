FROM python:3.12-slim

WORKDIR /app

ENV PYTHONDONTWRITEBYTECODE=1 \
    PYTHONUNBUFFERED=1

RUN apt-get update && apt-get install -y --no-install-recommends \
    build-essential \
    libpq-dev \
    libgl1 \
    libglib2.0-0 \
    && rm -rf /var/lib/apt/lists/*

COPY pyproject.toml ./
RUN pip install --no-cache-dir -e ".[postgres,orchestration]"

COPY . .

EXPOSE 8000
CMD ["sh", "-c", "alembic upgrade head && python -m app.seed.bootstrap && uvicorn app.main:app --host 0.0.0.0 --port 8000"]
