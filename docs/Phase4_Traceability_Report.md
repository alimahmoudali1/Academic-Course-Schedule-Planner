# Phase 4 – Traceability Report

Academic Course & Schedule Planner · CSAI 203 · Fall 2026

Each row links an implemented feature to its SRS functional requirement and to the MVC files
that implement it. Unit tests are in `tests/unit/` (`test_course_search.py`, `test_user.py`); integration tests are in
`tests/integration/` (`test_catalog_routes.py`, `test_auth_routes.py`). Each member fills in their own rows before opening their pull request.

## Implemented in Phase 4

| FR | Requirement (SRS 3.1) | Model | Controller | View | Tests | Owner | Status | PR |
|---|---|---|---|---|---|---|---|---|
| FR-01 | Browse Available Courses | `src/app/models/course.py` (`Course.search`), `src/app/models/academic_term.py` (`AcademicTerm.get_active`) | `src/app/controllers/catalog_controller.py` → `list_courses` | `catalog/list.html`, `catalog/unavailable.html` | integration: `test_catalog_lists_courses`, `test_catalog_shows_empty_message`, `test_catalog_is_paginated` | Ahmed Osama (AI) | Completed | #… |
| FR-02 | Search and Filter Courses | `src/app/models/course.py` (`Course.search`, `departments`, `credit_values`) | `catalog_controller.py` → `list_courses` (q, department, credits) | `catalog/list.html` (search form) | unit: `test_search_by_code_without_space`, `test_search_by_title`, `test_filter_by_department_and_credits`, `test_empty_search_returns_full_catalog`; integration: `test_search_no_matches_message`, `test_invalid_credit_filter_is_rejected` | Ahmed Osama (AI) | Completed | #… |
| FR-03 | View Course Details | `src/app/models/course.py` (`prerequisites`, `sections_in`), `src/app/models/course_section.py` (`CourseSection`), `src/app/models/schedule_session.py` (`ScheduleSession`) | `catalog_controller.py` → `view_course` | `catalog/detail.html` | integration: `test_course_details_show_prerequisites_and_sections`, `test_course_with_no_prerequisites`, `test_missing_course_redirects_with_error` | Ahmed Osama (AI) | Completed | #… |
| UC-21 / NFR-03 | Log In, log out, role checks | `src/app/models/user.py` (`User.set_password`, `check_password`, `find_by_email`, `is_admin`; `Student`, `Administrator`) | `src/app/controllers/auth_controller.py` → `login`, `logout`, `login_required`, `require_role` | `auth/login.html`, `errors/403.html`, account area in `base.html` | unit: `test_password_is_stored_as_bcrypt_hash`, `test_check_password_accepts_only_the_right_one`, `test_seeded_users_have_roles_and_no_plaintext`; integration: `test_login_page_loads`, `test_catalog_requires_login`, `test_wrong_password_and_unknown_email_get_the_same_error`, `test_student_login_opens_courses`, `test_login_returns_to_the_requested_page`, `test_login_ignores_external_next`, `test_logout_ends_the_session`, `test_admin_only_route_returns_403_for_student`, `test_login_form_needs_csrf_token` | Ahmed Osama (AI) | Completed | #… |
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

### Log in (UC-21, NFR-03)

| Main scenario | Alternative scenarios and security checks |
|---|---|
| User enters email and password; the password is checked against the bcrypt hash; the session gets `user_id` and `role`; a student opens Courses (an administrator opens Manage Courses once that page exists). A protected page sends the user to log in and then back to that page. | Wrong email or wrong password → one generic error (HTTP 401). Student on an admin route → 403. Login form without a CSRF token → 400. Links to other sites in `next` are ignored. Logout is a POST form and clears the session. Session cookie is HTTP-only. |

To protect a new page: `@login_required` for students, `@require_role(ADMIN)` for admin pages
(both from `src.app.controllers.auth_controller`). The logged-in user is `g.user`.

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
- Login for every user (UC-21, NFR-03): `User` / `Student` / `Administrator` model with bcrypt, `AuthController` with `login_required` and `require_role`, CSRF protection on all forms, two demo accounts in `src/app/seed_data/users.csv`.
- Base layout with navigation, flash messages, 404/500 pages and responsive CSS (NFR-05).
- Seed data (`flask --app run seed`), loaded from CSV files in `src/app/seed_data/`:
  - All 76 courses of the Data Science and AI (DSAI) program from the Zewail City CSAI Course Catalog (2026-2027): codes, titles, credit hours and prerequisites.
  - 30 sample Fall 2026 sections. Their timetable is made up for testing; see `src/app/seed_data/README.md`.
