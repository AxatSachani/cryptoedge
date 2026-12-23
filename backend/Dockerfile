FROM python:3.12.16-slim@sha256:d348349087e79cfc52b4a3eda389c62ff9cee8f71f01cafb9e0f4e3e7eb70c14
WORKDIR /app
ENV PYTHONDONTWRITEBYTECODE=1 PYTHONUNBUFFERED=1 PIP_NO_CACHE_DIR=1
COPY backend/requirements-prod.txt /tmp/requirements.txt
RUN pip install --no-cache-dir -r /tmp/requirements.txt
COPY pyproject.toml ./pyproject.toml
COPY backend ./backend
COPY alembic.ini ./alembic.ini
COPY alembic ./alembic
RUN pip install --no-deps . && mkdir -p /app/data && chown -R 10001:10001 /app
USER 10001:10001
EXPOSE 5172
HEALTHCHECK --interval=20s --timeout=5s --start-period=30s --retries=3 \
  CMD python -c "import urllib.request; urllib.request.urlopen('http://127.0.0.1:5172/api/health', timeout=3)"
CMD ["sh", "-c", "python -m backend.app.migrations && exec uvicorn backend.app.main:app --host 0.0.0.0 --port 5172 --proxy-headers"]
