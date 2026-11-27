FROM python:3.11-slim

ENV PYTHONDONTWRITEBYTECODE=1 \
    PYTHONUNBUFFERED=1 \
    PIP_NO_CACHE_DIR=1

WORKDIR /code

COPY requirements.txt .
RUN pip install -r requirements.txt

COPY alembic.ini .
COPY alembic ./alembic
COPY app ./app

RUN useradd --create-home stockflow
USER stockflow

EXPOSE 8000

# Apply migrations, seed roles/demo users (idempotent), add mock data to an
# empty database when SEED_DEMO_DATA=true, then start the API.
CMD ["sh", "-c", "alembic upgrade head && python -m app.db.seed && { [ \"$SEED_DEMO_DATA\" != true ] || python -m app.db.seed_demo; } && uvicorn app.main:app --host 0.0.0.0 --port 8000"]
