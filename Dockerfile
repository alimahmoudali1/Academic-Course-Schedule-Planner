# Academic Course & Schedule Planner: production image (Phase 5).
#   Build:  docker build -t academic-course-planner .
#   Run:    with PostgreSQL through deployment/docker-compose.yml (see deployment/README.md)
FROM python:3.11-slim

ENV PYTHONDONTWRITEBYTECODE=1 \
    PYTHONUNBUFFERED=1 \
    PIP_NO_CACHE_DIR=1 \
    APP_ENV=production

WORKDIR /app

# Dependencies first, so this layer is reused when only the code changes.
COPY requirements.txt .
RUN pip install -r requirements.txt gunicorn==23.0.0

COPY run.py .
COPY src ./src

# Never run the app as root inside the container.
RUN useradd --create-home --uid 1000 planner && chown -R planner:planner /app
USER planner

EXPOSE 8000

# NFR-04: Docker marks the container unhealthy if /health stops answering 200.
HEALTHCHECK --interval=30s --timeout=5s --start-period=20s --retries=3 \
    CMD python -c "import urllib.request; urllib.request.urlopen('http://127.0.0.1:8000/health', timeout=4)"

# --preload builds the app once (create_all runs once), then forks the workers.
CMD ["gunicorn", "--bind", "0.0.0.0:8000", "--workers", "2", "--preload", "--access-logfile", "-", "run:app"]
