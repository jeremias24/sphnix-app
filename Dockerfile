# Production image (development uses Dockerfile.python). Settings come from environment
# variables at run time; see src/backend/.env.example.
FROM python:3.13-slim

WORKDIR /app

ENV PYTHONDONTWRITEBYTECODE=1 \
    PYTHONUNBUFFERED=1 \
    PIP_ROOT_USER_ACTION=ignore \
    DOCS_ENABLED=0

COPY src/backend/requirements.txt .
RUN pip install --no-cache-dir -r requirements.txt

# .dockerignore keeps .env and the tests out.
COPY src/backend .

RUN useradd --system --no-create-home --uid 10001 sphnix
USER sphnix

EXPOSE 9100

HEALTHCHECK --interval=30s --timeout=5s --start-period=15s \
    CMD ["python", "-c", "import urllib.request; urllib.request.urlopen('http://127.0.0.1:9100/api/ping', timeout=4)"]

CMD ["uvicorn", "main:app", "--host", "0.0.0.0", "--port", "9100"]
