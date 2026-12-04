# Academic Course & Schedule Planner

CSAI 203 – Introduction to Software Engineering · Fall 2026 · Zewail City

A Flask web app where students browse the course catalog, check prerequisites, and build a
conflict-free semester plan, while administrators manage courses, sections, capacities and
prerequisites. **Planning only:** it does not do official registration.

## Team

| Member | ID | Phase 4 features | Branch |
|---|---|---|---|
| Ahmed Osama (AI) | 202402401 | FR-01, FR-02, FR-03, project skeleton | `feature/catalog` |
| Ahmed Osama (SW) | 202400923 | FR-04, FR-05, FR-11 | `feature/planner` |
| Ali Mahmoud Ali | 202400666 | FR-06, FR-07, FR-13 | `feature/validation` |
| Ziad Massad | 202401628 | FR-16, FR-17, FR-18 | `feature/admin` |

## Setup and run

Requires Python 3.10+.

```powershell
python -m venv .venv
.\.venv\Scripts\Activate.ps1
pip install -r requirements.txt
flask --app run seed        # creates planner.db with the Zewail City course data
python run.py               # http://127.0.0.1:5000
```

Run the tests:

```powershell
pytest
```

Settings are read from environment variables (see `.env.example`). By default the app uses a
local SQLite file; set `DATABASE_URL` to use PostgreSQL.

## Project structure (MVC)

```
src/
  __init__.py            create_app(): builds the app and registers blueprints
  config.py              Development / Testing / Production settings
  extensions.py          shared SQLAlchemy object
  seed.py                loads the CSV files in seed_data/
  seed_data/             real Zewail City CSAI courses + sample Fall 2026 sections
  models/                MODEL  - SQLAlchemy classes and data queries
  controllers/           CONTROLLER - one Flask Blueprint per feature area
  views/templates/       VIEW   - Jinja2 templates
  views/static/          VIEW   - CSS
tests/                   pytest tests
docs/                    SRS, Design document, Phase reports, database schema
deployment/              deployment notes and configuration
```

### Adding your feature (for teammates)

1. Put your models in `src/models/` and import them in `src/models/__init__.py`.
2. Create your blueprint in `src/controllers/<area>_controller.py`.
3. Register it in `_register_blueprints()` in `src/__init__.py`.
4. Put templates in `src/views/templates/<area>/` and extend `base.html`.
5. The navbar shows your link automatically when one of these endpoints exists:
   `planner.index`, `academic.completed_courses`, `admin.dashboard`.

## Documents

- [SRS](docs/) · [Design Document](docs/) · [Phase 4 Traceability Report](docs/Phase4_Traceability_Report.md)
- [Database schema](docs/database_schema.sql)
