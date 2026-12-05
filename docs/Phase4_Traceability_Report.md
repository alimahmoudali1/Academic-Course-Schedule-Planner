# Phase 4 – Traceability Report

Academic Course & Schedule Planner · CSAI 203 · Fall 2026

Each row links an implemented feature to its SRS functional requirement and to the MVC files
that implement it. Unit tests are in `tests/unit/test_course_search.py`; integration tests are in
`tests/integration/test_catalog_routes.py`. Each member fills in their own rows before opening their pull request.

## Implemented in Phase 4

| FR | Requirement (SRS 3.1) | Model | Controller | View | Tests | Owner | Status | PR |
|---|---|---|---|---|---|---|---|---|
| FR-01 | Browse Available Courses | `src/app/models/course.py` (`Course.search`), `src/app/models/academic_term.py` (`AcademicTerm.get_active`) | `src/app/controllers/catalog_controller.py` → `list_courses` | `catalog/list.html`, `catalog/unavailable.html` | integration: `test_catalog_lists_courses`, `test_catalog_shows_empty_message`, `test_catalog_is_paginated` | Ahmed Osama (AI) | Completed | #… |
| FR-02 | Search and Filter Courses | `src/app/models/course.py` (`Course.search`, `departments`, `credit_values`) | `catalog_controller.py` → `list_courses` (q, department, credits) | `catalog/list.html` (search form) | unit: `test_search_by_code_without_space`, `test_search_by_title`, `test_filter_by_department_and_credits`, `test_empty_search_returns_full_catalog`; integration: `test_search_no_matches_message`, `test_invalid_credit_filter_is_rejected` | Ahmed Osama (AI) | Completed | #… |
| FR-03 | View Course Details | `src/app/models/course.py` (`prerequisites`, `sections_in`), `src/app/models/course_section.py` (`CourseSection`), `src/app/models/schedule_session.py` (`ScheduleSession`) | `catalog_controller.py` → `view_course` | `catalog/detail.html` | integration: `test_course_details_show_prerequisites_and_sections`, `test_course_with_no_prerequisites`, `test_missing_course_redirects_with_error` | Ahmed Osama (AI) | Completed | #… |
| FR-04 | Create a Semester Plan | | | | | Ahmed Osama (SW) | | |
| FR-05 | Add a Course to a Semester Plan | | | | | Ahmed Osama (SW) | | |
| FR-11 | Remove a Course from Semester Plan | | | | | Ahmed Osama (SW) | | |
| FR-06 | Validate Course Prerequisites | | | | | Ali Mahmoud Ali | | |
| FR-07 | Detect Timetable Conflicts | | | | | Ali Mahmoud Ali | | |
| FR-13 | Manage Completed Course Records | | | | | Ali Mahmoud Ali | | |
| FR-16 | Manage Course Catalog | | | | | Ziad Massad | | |
| FR-17 | Manage Course Offerings and Sections | | | | | Ziad Massad | | |
| FR-18 | Configure Section Capacities | | | | | Ziad Massad | | |

### SRS scenarios covered for FR-01 to FR-03

| FR | Main scenario | Alternative scenarios handled |
|---|---|---|
| FR-01 | Catalog lists code, title, department, credits and number of sections in the active term (paginated, 12 per page). | Empty catalog → message. Database unavailable → error page with a Retry button (HTTP 503). |
| FR-02 | Keyword matches course code (with or without the space, e.g. `csai203`) or title, case-insensitive; filters for department and credit hours. | No matches → message. Empty search → full catalog. Invalid credit filter → warning, filter ignored. |
| FR-03 | Shows code, title, description, credits, prerequisites (linked) and the active term's sections with instructor, capacity and meeting times. | Unknown course → error message and return to the catalog. No prerequisites → "None required". Not offered → message. |

## Scheduled for Phase 5

| FR | Requirement | Owner |
|---|---|---|
| FR-08 | Display Weekly Timetable | Ahmed Osama (AI) |
| FR-20 | Generate Semester Plan Summary | Ahmed Osama (AI) |
| FR-09 | Calculate Semester Credit Hours | Ahmed Osama (SW) |
| FR-12 | Change Selected Course Section | Ahmed Osama (SW) |
| FR-10 | Calculate GPA | Ali Mahmoud Ali |
| FR-14 | View Prerequisite Progress | Ali Mahmoud Ali |
| FR-15 | View Semester Planning History | Ziad Massad |
| FR-19 | Manage Course Prerequisites | Ziad Massad |

## Shared foundation (Ahmed Osama, AI)

- Application factory `create_app(config_name)` with Development / Testing / Production configs.
- MVC folders: `src/app/models`, `src/app/views/templates`, `src/app/controllers`, `src/app/static`; one Blueprint per feature area.
- Shared catalog models used by everyone, named as in Design v1.1: `Course` (with the prerequisite
  link table), `AcademicTerm` (with start and end dates), `CourseSection`, `ScheduleSession`.
- Database schema generated from the models: `src/database/schema.sql`.
- Base layout with navigation, flash messages, 404/500 pages and responsive CSS (NFR-05).
- Seed data (`flask --app run seed`), loaded from CSV files in `src/app/seed_data/`:
  - 94 real courses from the Zewail City CSAI Course Catalog (2026-2027): codes, titles, credit hours and prerequisites. This includes every course in the Data Science and AI (DSAI) program.
  - 30 sample Fall 2026 sections. Their timetable is made up for testing; see `src/app/seed_data/README.md`.
