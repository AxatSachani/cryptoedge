FROM python:3.15.2-slim@sha256:08a4c22c92b79ec821a7ad49768480039ee5b7accac3955228e75366e30abc8e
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
