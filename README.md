# Academic Course & Schedule Planner

CSAI 203 – Introduction to Software Engineering, Fall 2026
School of Computational Sciences and Artificial Intelligence, Zewail City of Science, Technology and Innovation

A web application that helps students build a conflict-free semester plan before registration. Students browse and search courses, add sections to one plan per term, and get prerequisite and timetable-conflict checks. They also see a weekly timetable, credit hours, a plan summary and their GPA. Administrators maintain courses, sections, meeting sessions, capacities and prerequisite rules.

## Team

| Name | Student ID |
| --- | --- |
| Ahmed Osama | 202400923 |
| Ahmed Osama | 202402401 |
| Ali Mahmoud Ali | 202400666 |
| Ziad Massad | 202401628 |

## Technology stack

- Backend: Python, Flask (blueprints), Flask-SQLAlchemy
- Database: PostgreSQL
- Frontend: Jinja2 templates, HTML, CSS, plain JavaScript (no frontend framework)
- Security: bcrypt password hashing, CSRF protection (Flask-WTF)
- Testing: pytest, pytest-cov
- Delivery (Phase 5): Docker, GitHub Actions

## Repository structure

```
.
├── .github/
│   ├── pull_request_template.md   Checklist shown on every pull request
│   └── workflows/ci.yml           CI: tests and coverage on every push and pull request
├── docs/
│   ├── submitted/                 Graded Phase 2 SRS and Phase 3 Design (v1.0)
│   ├── baseline/                  SRS v1.1 and Design v1.1: the team's working reference
│   ├── design/                    UI design v2 (Figma export): screens, states, design system
│   └── diagrams/                  UML and ER diagram sources and images
├── deployment/                    Docker and server configuration (Phase 5)
├── src/
│   ├── app/
│   │   ├── __init__.py            create_app(config_name): the application factory
│   │   ├── models/                Model: entities and business rules
│   │   ├── repositories/          Data access: every query and save (BaseRepository + one per feature)
│   │   ├── adapters/              Wrappers around third-party libraries (e.g. bcrypt)
│   │   ├── controllers/           Controller: Flask blueprints, grouped by domain
│   │   │   ├── main_controller.py   shared (home page)
│   │   │   ├── auth/                log in, log out, login_required, require_role
│   │   │   ├── student/             catalog, plans, records
│   │   │   └── admin/               admin courses, sections
│   │   ├── views/templates/       View: Jinja2 HTML templates
│   │   └── static/                CSS, JavaScript and images
│   └── database/                  schema.sql and seed.sql
├── tests/
│   ├── unit/                      Unit tests for models and rules
│   └── integration/               Tests that go through routes and the database
├── .env.example                   Environment variables to copy into .env
├── .gitignore
└── requirements.txt
```

The design these folders follow is in `docs/baseline/CSAI203_Design_v1.1.pdf`. Class names, method names and routes in the code must match it.

## Getting started

Requirements: Python 3.11 or newer, PostgreSQL 15 or newer, Git.

```bash
git clone https://github.com/alimahmoudali1/Academic-Course-Schedule-Planner.git
cd Academic-Course-Schedule-Planner
python -m venv .venv
# Windows: .venv\Scripts\activate    macOS/Linux: source .venv/bin/activate
pip install -r requirements.txt
cp .env.example .env              # then edit .env with your local values
```

Create the database, load the Zewail City course data and run the app:

```bash
flask --app run seed              # creates planner.db with courses and Fall 2026 sections
python run.py                     # http://127.0.0.1:5000
```

Without `DATABASE_URL` in `.env` the app uses a local SQLite file (`planner.db`), so PostgreSQL is optional during development.

Log in with a demo account created by the seed (local testing only):

| Role | Email | Password |
|---|---|---|
| Student | student@zewailcity.edu.eg | Student@2026 |
| Admin | admin@zewailcity.edu.eg | Admin@2026 |

Run the tests (the same command CI runs, with the coverage report):

```bash
pytest -q --cov=src/app --cov-report=term-missing
```

On Windows, if `flask` or `pip` is blocked, run them through Python: `python -m flask --app run seed`, `python -m pip install -r requirements.txt`.

## How we work with Git

- `main` is protected. Nobody pushes to it directly; every change arrives through a pull request.
- Create one branch per feature from an up-to-date `main`:
  ```bash
  git checkout main
  git pull
  git checkout -b feature/<name>-<owner>     # e.g. feature/gpa-ali
  ```
- Branch names are lowercase: `feature/<name>-<owner>` or `fix/<name>-<owner>` for Phase 5 work,
  `bonus/<topic>-<owner>` for bonus work (e.g. `bonus/repository-records-ali`). The owner is the
  member's first name.
- Commit small and often, with the requirement ID at the start of the message, for example
  `FR-05: block adding a section that conflicts` (bonus work: `Bonus 1C: ...`).
- Before opening a pull request, merge the latest `main` into your branch and make sure the tests pass.
- Fill in the pull request template: requirements covered, what changed, how it was tested.
- Never delete a branch after it is merged.
- Never commit `.env`, passwords or keys.
- CI (`.github/workflows/ci.yml`) must be green before a pull request is merged.

## Team rules (Phase 5 and bonus)

**Code**

- **Rules in models.** Every business rule (validation, prerequisites, conflicts, GPA) lives in
  `src/app/models/`. Controllers read the request, call models and repositories, and render a view.
  Templates contain no rules.
- **No queries outside repositories.** Every SQLAlchemy query lives in `src/app/repositories/`.
  Controllers call repositories for reads and models for changes.
- **BaseRepository for every save.** Every add, update and delete goes through
  `BaseRepository.add` / `save` / `delete`, which commit, or roll back and return
  `ValidationResult(False, [message])`. Each model passes its own failure message, so the text
  the user sees does not change.
- **Repository migration per owner.** Each member moves the queries of the models they own into a
  repository in their own pull request (`RecordRepository` and `GradeRepository` are the
  example). Until then, a query left in a model is marked with a
  `Repository migration per owner` comment.
- **Blueprints by domain.** New controllers go in `controllers/auth/`, `controllers/student/` or
  `controllers/admin/`. Blueprint names and URLs never change, so `url_for` keeps working.
  Protect routes with `login_required` / `require_role` from `src.app.controllers.auth.auth_controller`.
- **Adapters** for third-party libraries go in `src/app/adapters/`.
- Coverage target: at least 80% across controllers and repositories.

**UI**

- Every Phase 5 page follows `docs/design/UI_Screens.pdf`, by screen title:
  FR-10 follows the "GPA Calculator" screen; FR-14 follows the "Course Catalog" and
  "Course Details" screens. Flash messages and empty states follow `docs/design/UI_States.pdf`.
- The shared design system (`base.html` and `style.css`) is built by Ahmed Osama (AI) from
  `docs/design/UI_DesignSystem.pdf`; other pages reuse its classes instead of adding their own styles.
- The UI is written by hand from the PDFs. No design-to-code or other code-generation tools
  (course rule 19).

**Documents**

- Bonus documents (bonus report, SRS v2, Design v2) never go on `main`: they live on the
  branch `bonus/docs`, because they are submitted separately from Phase 5.

## Documents

| Document | File |
| --- | --- |
| SRS (submitted, Phase 2) | `docs/submitted/CSAI203_SRS_Final_1.pdf` |
| Design Document (submitted, Phase 3) | `docs/submitted/Phase3_Design_Document.pdf` |
| SRS v1.1 (working baseline) | `docs/baseline/CSAI203_SRS_v1.1.pdf` |
| Design v1.1 (working baseline) | `docs/baseline/CSAI203_Design_v1.1.pdf` |
| UI design v2: screens | `docs/design/UI_Screens.pdf` |
| UI design v2: states (errors, flash messages, empty states) | `docs/design/UI_States.pdf` |
| UI design v2: design system (components, colors, type, spacing) | `docs/design/UI_DesignSystem.pdf` |
