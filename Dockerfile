# RetailIQ — All-in-One Single-Container Production Dockerfile
# Builds the React/TypeScript SPA and serves both the frontend and FastAPI backend
# (including K-Means ML, Plotly/Kaleido SVG charts, and Playwright Chromium PDFs)
# on a single dynamic $PORT (ideal for Render, Railway, Fly.io, Cloud Run, and Koyeb).

FROM node:22-alpine AS frontend-builder

WORKDIR /frontend
COPY frontend/package*.json ./
RUN npm ci

COPY frontend/ ./
ARG VITE_API_URL=/api/v1
ENV VITE_API_URL=$VITE_API_URL
RUN npm run build

# ------------------------------------------------------------------------------

FROM python:3.12-slim

ENV PYTHONDONTWRITEBYTECODE=1 \
    PYTHONUNBUFFERED=1 \
    PIP_NO_CACHE_DIR=1 \
    PLAYWRIGHT_BROWSERS_PATH=/ms-playwright \
    ENVIRONMENT=production \
    DATA_DIR=/app/data \
    FRONTEND_DIST_DIR=/app/static

WORKDIR /app

# Install system dependencies for Chromium / Playwright / psycopg2 / Kaleido / Unicode INR glyph rendering
RUN apt-get update && apt-get install -y --no-install-recommends \
    build-essential \
    libpq-dev \
    curl \
    fonts-liberation \
    fonts-dejavu-core \
    fonts-noto-core \
    && rm -rf /var/lib/apt/lists/*

COPY backend/requirements.txt ./
RUN pip install --upgrade pip && pip install -r requirements.txt

# Install Playwright Chromium in shared path readable by non-root user
RUN mkdir -p /ms-playwright \
    && playwright install --with-deps chromium \
    && chmod -R a+rX /ms-playwright

# Copy backend application & compiled frontend SPA
COPY backend/ ./
COPY --from=frontend-builder /frontend/dist ./static

# Create runtime directories & run as non-root user
RUN useradd --create-home --shell /bin/bash appuser \
    && mkdir -p /app/data/uploads /app/data/models /app/data/reports /app/data/logos /app/data/samples \
    && chown -R appuser:appuser /app

USER appuser

EXPOSE 8000

HEALTHCHECK --interval=30s --timeout=5s --start-period=25s --retries=3 \
    CMD python -c "import os, urllib.request; p = os.environ.get('PORT', '8000'); urllib.request.urlopen(f'http://127.0.0.1:{p}/api/v1/health')"

CMD ["sh", "-c", "alembic upgrade head && uvicorn app.main:app --host 0.0.0.0 --port ${PORT:-8000} --workers 1 --proxy-headers --forwarded-allow-ips='*'"]
