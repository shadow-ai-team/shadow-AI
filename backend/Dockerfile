# Backend image (Jhanavi). Build from the REPO ROOT so data/ai_catalog.json is included:
#   docker compose up --build
FROM python:3.11-slim

# Don't write .pyc files; print logs straight away
ENV PYTHONDONTWRITEBYTECODE=1 \
    PYTHONUNBUFFERED=1 \
    CATALOG_PATH=/app/data/ai_catalog.json \
    DB_URL=sqlite:////db/shadow_ai.db

WORKDIR /app/backend
COPY backend/requirements.txt .
RUN pip install --no-cache-dir -r requirements.txt

COPY backend/ /app/backend/
COPY data/ai_catalog.json /app/data/ai_catalog.json
COPY data/ai_desktop_apps.json /app/data/ai_desktop_apps.json
COPY data/cloud_fixtures/ /app/data/cloud_fixtures/

# Run as a normal user, not root (least privilege)
RUN useradd --create-home --uid 10001 appuser && mkdir -p /db && chown appuser /db
USER appuser

EXPOSE 8000
HEALTHCHECK --interval=30s --timeout=3s CMD python -c "import urllib.request; urllib.request.urlopen('http://localhost:8000/health')"
CMD ["uvicorn", "app.main:app", "--host", "0.0.0.0", "--port", "8000"]
