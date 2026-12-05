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
│   └── pull_request_template.md   Checklist shown on every pull request
├── docs/
│   ├── submitted/                 Graded Phase 2 SRS and Phase 3 Design (v1.0)
│   ├── baseline/                  SRS v1.1 and Design v1.1: the team's working reference
│   └── diagrams/                  UML and ER diagram sources and images
├── deployment/                    Docker and server configuration (Phase 5)
├── src/
│   ├── app/
│   │   ├── models/                Model: entities and business rules
│   │   ├── controllers/           Controller: Flask blueprints and routes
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

Run the tests:

```bash
pytest
```

On Windows, if `flask` or `pip` is blocked, run them through Python: `python -m flask --app run seed`, `python -m pip install -r requirements.txt`.

## How we work with Git

- `main` is protected. Nobody pushes to it directly; every change arrives through a pull request.
- Create one branch per feature from an up-to-date `main`:
  ```bash
  git checkout main
  git pull
  git checkout -b feature/<name>-<area>      # e.g. feature/ziad-admin-sections
  ```
- Commit small and often, with the requirement ID in the message, for example `FR-05: block adding a section that conflicts`.
- Before opening a pull request, merge the latest `main` into your branch and make sure the tests pass.
- Fill in the pull request template: requirements covered, what changed, how it was tested.
- Never delete a branch after it is merged.
- Never commit `.env`, passwords or keys.

## Documents

| Document | File |
| --- | --- |
| SRS (submitted, Phase 2) | `docs/submitted/CSAI203_SRS_Final_1.pdf` |
| Design Document (submitted, Phase 3) | `docs/submitted/Phase3_Design_Document.pdf` |
| SRS v1.1 (working baseline) | `docs/baseline/CSAI203_SRS_v1.1.pdf` |
| Design v1.1 (working baseline) | `docs/baseline/CSAI203_Design_v1.1.pdf` |
