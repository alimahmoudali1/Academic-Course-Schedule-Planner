# Deployment

Phase 4 runs locally (see the root `README.md`).

Environment variables (see `.env.example`):

| Variable | Purpose | Default |
|---|---|---|
| `APP_ENV` | `development`, `testing` or `production` | `development` |
| `SECRET_KEY` | Flask session signing key | dev-only value |
| `DATABASE_URL` | SQLAlchemy database URL | local SQLite `planner.db` |

The Dockerfile and GitHub Actions workflow are added in Phase 5.
