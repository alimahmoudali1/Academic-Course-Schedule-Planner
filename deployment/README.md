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

## NFR-04 evidence (availability)

**Uptime run.** `deployment/monitor_health.py` requests `/health` every 60 s and appends
`timestamp,status,latency_ms` to `docs/testing/nfr04_health.csv` (`status` is the HTTP code,
or `error` when the server did not answer). Run it from the repository root:

```bash
python deployment/monitor_health.py                                    # local server, port 5000
python deployment/monitor_health.py --url http://localhost:8000/health # the Docker container
python deployment/monitor_health.py --summary                          # uptime %, gaps, mean latency
```

`--summary` reports the time covered, the checks that ran against the number expected,
the uptime % of the checks that ran, and the monitoring gaps (two checks more than
2 minutes apart, e.g. the laptop was asleep) with the total missing time.

Limits of our run, stated honestly:
- It ran against the **local server** (`python run.py` style, Flask's built-in server with
  SQLite), not the Docker container: Docker was not available on the machine we used.
  The container itself is built and checked on every push by the `docker` CI job,
  which starts it and waits for `/health` to answer 200.
- It is **much shorter than the 7 days** in the SRS (it started on 18 Dec 2026 and
  ends at the deadline). Gaps are monitoring gaps, not downtime, and are listed by `--summary`.

**Forced-error tests.** `tests/integration/test_nfr04_forced_errors.py` makes the database
commit fail during add section (FR-05) and the admin section create and edit (FR-17),
sends the real request, and checks that the user sees the model's "Save failed" message
and the stored data is exactly as before. Change section (FR-12) gets the same test once
that route is on `main`.
