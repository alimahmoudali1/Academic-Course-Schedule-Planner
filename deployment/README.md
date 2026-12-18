# Deployment

The app runs in Docker with PostgreSQL (Phase 5). For local development without
Docker, see the root `README.md`.

## Files

| File | Purpose |
|---|---|
| `Dockerfile` (repo root) | Production image: Python 3.11, gunicorn on port 8000, non-root user, `HEALTHCHECK` on `/health` |
| `.dockerignore` (repo root) | Sends only `requirements.txt`, `run.py` and `src/` to the build |
| `deployment/docker-compose.yml` | The app + PostgreSQL 16, both `restart: unless-stopped` |

## Environment variables

Copy `.env.example` to `.env` in the repo root and fill in your own values. Never commit `.env`.

| Variable | Purpose | Default |
|---|---|---|
| `APP_ENV` | `development`, `testing` or `production` (the image sets `production`) | `development` |
| `SECRET_KEY` | Flask session signing key (required by docker compose) | dev-only value |
| `DATABASE_URL` | SQLAlchemy database URL (docker compose builds it for you) | local SQLite `planner.db` |
| `POSTGRES_PASSWORD` | Password of the PostgreSQL container (docker compose only) | none, required |

## Run with Docker

Run every command from the repository root.

```bash
# 1. Build and start the app and the database (in the background)
docker compose -f deployment/docker-compose.yml --env-file .env up -d --build

# 2. First time only: load the sample data and demo accounts.
#    Warning: seeding deletes all existing data first.
docker compose -f deployment/docker-compose.yml --env-file .env exec app flask --app run seed

# 3. Check it is up
curl http://localhost:8000/health        # {"status": "ok"}
```

Open http://localhost:8000 and log in with a demo account from the root `README.md`.
(The production config marks the session cookie as secure; browsers accept it on
`localhost`. On a real server, put HTTPS in front of the app.)

```bash
# Logs
docker compose -f deployment/docker-compose.yml --env-file .env logs -f app

# Stop (the data stays in the pgdata volume)
docker compose -f deployment/docker-compose.yml --env-file .env down

# Stop and delete the data too
docker compose -f deployment/docker-compose.yml --env-file .env down -v
```

The image alone can also be built with `docker build -t academic-course-planner .`.
GitHub Actions builds it on every push (the `docker` job in `.github/workflows/ci.yml`).

## Health check

`GET /health` returns `{"status": "ok"}` with 200 when the app and its database answer,
and `{"status": "unavailable"}` with 503 when the database is down. No login is needed.
Docker's `HEALTHCHECK` uses it to mark the container healthy or unhealthy.
