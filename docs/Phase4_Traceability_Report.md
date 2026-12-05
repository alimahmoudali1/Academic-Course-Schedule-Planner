# Phase 4 – Traceability Report

Academic Course & Schedule Planner · CSAI 203 · Fall 2026

Each row links an implemented feature to its SRS functional requirement and to the MVC files
that implement it. Unit tests are in `tests/unit/` (`test_course_search.py`, `test_user.py`); integration tests are in
`tests/integration/` (`test_catalog_routes.py`, `test_auth_routes.py`). Each member fills in their own rows before opening their pull request.

## Implemented in Phase 4

| FR | Requirement (SRS 3.1) | Model | Controller | View | Tests | Owner | Status | PR |
|---|---|---|---|---|---|---|---|---|
| FR-01 | Browse Available Courses | `src/app/models/course.py` (`Course.search`), `src/app/models/academic_term.py` (`AcademicTerm.get_active`) | `src/app/controllers/catalog_controller.py` → `list_courses` | `catalog/list.html`, `catalog/unavailable.html` | integration: `test_catalog_lists_courses`, `test_catalog_shows_empty_message`, `test_catalog_is_paginated` | Ahmed Osama (AI) | Completed | #1 |
| FR-02 | Search and Filter Courses | `src/app/models/course.py` (`Course.search`, `departments`, `credit_values`) | `catalog_controller.py` → `list_courses` (q, department, credits) | `catalog/list.html` (search form) | unit: `test_search_by_code_without_space`, `test_search_by_title`, `test_search_filters_by_department_and_credits`, `test_empty_search_returns_full_catalog`; integration: `test_search_no_matches_message`, `test_invalid_credit_filter_is_rejected`, `test_unknown_department_and_credits_are_ignored` | Ahmed Osama (AI) | Completed | #1 |
| FR-03 | View Course Details | `src/app/models/course.py` (`prerequisites`, `sections_in`), `src/app/models/course_section.py` (`CourseSection`), `src/app/models/schedule_session.py` (`ScheduleSession`) | `catalog_controller.py` → `view_course` | `catalog/detail.html` | integration: `test_course_details_show_prerequisites_and_sections`, `test_course_with_no_prerequisites`, `test_missing_course_redirects_with_error` | Ahmed Osama (AI) | Completed | #1 |
| UC-21 / NFR-03 | Log In, log out, role checks | `src/app/models/user.py` (`User.set_password`, `check_password`, `find_by_email`, `is_admin`; `Student`, `Administrator`) | `src/app/controllers/auth_controller.py` → `login`, `logout`, `login_required`, `require_role` | `auth/login.html`, `errors/403.html`, account area in `base.html` | unit: `test_password_is_hashed`, `test_check_password_accepts_only_the_right_one`, `test_seeded_users_have_roles_and_no_plaintext`; integration: `test_login_page_loads`, `test_catalog_requires_login`, `test_wrong_password_and_unknown_email_get_the_same_error`, `test_student_login_opens_courses`, `test_login_returns_to_the_requested_page`, `test_login_ignores_external_next`, `test_logout_ends_the_session`, `test_student_gets_403_on_admin_route`, `test_login_form_needs_csrf_token` | Ahmed Osama (AI) | Completed | #4 |
| FR-04 | Create a Semester Plan | `src/app/models/semester_plan.py` (`SemesterPlan.create`, `find_for`, `list_for_student`, `terms_for_form`, `term_is_open`, `is_editable`) | `src/app/controllers/plan_controller.py` → `new_plan`, `create_plan`, `view_plan` (`require_role(STUDENT)`) | `plans/new.html`, `plans/detail.html` | unit: `test_create_plan_for_active_term`, `test_one_plan_per_student_per_term`, `test_plan_for_a_future_term_is_allowed`, `test_create_plan_for_past_term_is_refused`, `test_create_plan_needs_an_existing_term`, `test_terms_for_form_hide_past_terms`, `test_past_term_plan_is_read_only`; integration: `test_plans_require_login`, `test_admin_gets_403`, `test_navbar_links_to_my_plan`, `test_another_students_plan_returns_403`, `test_create_plan_and_open_it`, `test_second_create_opens_the_existing_plan`, `test_past_term_is_refused`, `test_add_from_catalog_without_a_plan_asks_to_create_one` | Ahmed Osama (SW) | Completed | #… |
| FR-05 | Add a Course to a Semester Plan | `semester_plan.py` (`SemesterPlan.add_section`, `has_course`, `find_conflicts`, `find_all_conflicts`, `available_sections`); calls `PrerequisiteChecker.check` (FR-06) and `conflicts.find_conflicts` (FR-07) | `plan_controller.py` → `add_section`, `add_from_catalog` (uses `CompletedCourseRecord.list_for_student`) | `plans/detail.html` (add form), `plans/_add_to_plan_form.html` (Add to plan on `catalog/detail.html`) | unit: `test_add_valid_section`, `test_add_section_rejects_duplicate_course`, `test_add_section_blocks_time_conflict`, `test_touching_sections_do_not_conflict`, `test_section_from_another_term_is_refused`, `test_no_records_blocks_a_course_with_prerequisites`, `test_missing_prerequisite_blocks_the_add`, `test_met_prerequisite_allows_the_add`, `test_every_reason_is_reported_in_order`, `test_save_failure_keeps_the_plan_unchanged`, `test_find_all_conflicts_after_a_time_change`, `test_total_credits`; integration: `test_add_and_remove_a_section`, `test_refused_add_shows_the_reason`, `test_conflict_is_refused_through_the_route`, `test_course_page_has_add_to_plan_for_students_only`, `test_add_from_catalog_without_a_plan_asks_to_create_one`, `test_add_from_catalog_adds_to_the_term_plan` | Ahmed Osama (SW) | Completed | #… |
| FR-11 | Remove a Course from Semester Plan | `semester_plan.py` (`SemesterPlan.remove_section`, `is_editable`) | `plan_controller.py` → `remove_section` | `plans/detail.html` (Remove with confirmation) | unit: `test_remove_section`, `test_remove_section_not_in_plan_is_refused`, `test_past_term_plan_is_read_only`; integration: `test_add_and_remove_a_section` | Ahmed Osama (SW) | Completed | #… |
| FR-06 | Validate Course Prerequisites | `src/app/models/prerequisite_checker.py` (`PrerequisiteChecker.check`, `grade_counts_as_completed`), `src/app/models/results.py` (`PrereqResult`, `NONE_REQUIRED`, `SATISFIED`, `MISSING`, `UNDETERMINED`) | none of its own: called by `SemesterPlan.add_section` (FR-05) | none of its own: the result is shown by the planner (FR-05) | unit (`test_prerequisite_checker.py`): `test_prerequisite_status_values` (T4), `test_no_prerequisites_ignores_records`, `test_record_without_grade_counts`, `test_missing_lists_exactly_the_unmet_courses`, `test_grade_f_does_not_count`, `test_only_failed_records_is_missing_not_undetermined`, `test_retake_after_f_counts`, `test_grade_scale_objects_are_read_by_label`, `test_allows_add_only_when_none_required_or_satisfied`; (`test_grade_scale.py`): `test_prerequisite_checker_reads_real_grade_objects` | Ali Mahmoud Ali | Completed | #3 |
| FR-07 | Detect Timetable Conflicts | `src/app/models/conflicts.py` (`sessions_overlap`, `find_conflicts`, `find_all_conflicts`), `src/app/models/results.py` (`Conflict`) | none of its own: called by `SemesterPlan.find_conflicts` / `find_all_conflicts` (FR-05, FR-12) | none of its own: conflicts are shown by the planner (FR-05) | unit (`test_conflicts.py`): `test_same_day_overlap_conflicts`, `test_touching_times_do_not_conflict`, `test_different_days_do_not_conflict`, `test_session_inside_another_conflicts`, `test_find_conflicts_reports_day_and_overlap_window`, `test_find_conflicts_empty_plan`, `test_find_conflicts_no_overlap_returns_empty_list`, `test_find_conflicts_one_per_overlapping_session_pair`, `test_excluding_ignores_the_replaced_section`, `test_candidate_already_in_plan_is_skipped`, `test_find_all_conflicts_reports_each_pair_once`, `test_find_all_conflicts_empty_or_clean_plan` | Ali Mahmoud Ali | Completed | #3 |
| FR-13 | Manage Completed Course Records | `src/app/models/completed_course_record.py` (`CompletedCourseRecord.create`, `update`, `delete`, `list_for_student`, `find_for_student`, `exists`, `counts_as_completed`, `terms_for_form`), `src/app/models/grade_scale.py` (`GradeScale.find`, `GradeScale.all`, `seed_grading_scale`) | `src/app/controllers/record_controller.py` → `list_records`, `add_record`, `edit_record`, `delete_record` (`require_role(STUDENT)`) | `records/list.html` | unit (`test_completed_course_record.py`): `test_create_valid_record`, `test_create_without_grade_is_allowed`, `test_course_code_is_normalised`, `test_same_course_in_another_term_is_allowed`, `test_duplicate_course_and_term_is_refused`, `test_unknown_grade_is_refused`, `test_term_not_started_is_refused`, `test_every_reason_is_reported`, `test_missing_course_and_term_are_refused`, `test_f_is_stored_but_does_not_count`, `test_update_changes_term_and_grade`, `test_update_refused_keeps_old_values`, `test_delete_removes_only_that_record`, `test_save_failure_rolls_back_and_keeps_records`, `test_list_for_student_only_own_records_newest_term_first`, `test_find_for_student_hides_other_students_records`, `test_exists`, `test_real_records_feed_the_prerequisite_checker`; (`test_grade_scale.py`): `test_seed_matches_appendix_a`, `test_seed_can_run_twice`, `test_find_ignores_case_and_spaces`, `test_find_unknown_or_empty_returns_none`, `test_all_lists_best_first_and_pass_fail_last`, `test_pass_fail_grade`, `test_grade_label_is_unique`; integration (`test_record_routes.py`): `test_records_require_login`, `test_admin_gets_403`, `test_another_students_record_returns_403`, `test_empty_state_and_form`, `test_navbar_links_to_records`, `test_add_record_shows_it_in_the_table`, `test_add_without_grade_shows_dash`, `test_add_refused_shows_every_reason_and_keeps_input`, `test_add_duplicate_refused`, `test_edit_record`, `test_edit_refused_flashes_reason_and_keeps_record`, `test_delete_record` | Ali Mahmoud Ali | Completed | #5, #6 |
| FR-16 | Manage Course Catalog | | | | | Ziad Massad | | |
| FR-17 | Manage Course Offerings and Sections | | | | | Ziad Massad | | |
| FR-18 | Configure Section Capacities | | | | | Ziad Massad | | |

### SRS scenarios covered for FR-01 to FR-03

| FR | Main scenario | Alternative scenarios handled |
|---|---|---|
| FR-01 | Catalog lists code, title, department, credits and number of sections in the active term (paginated, 12 per page). | Empty catalog → "No courses yet". Database unavailable → error page with a Retry button (HTTP 503). |
| FR-02 | Keyword matches course code (with or without the space, e.g. `csai203`) or title, case-insensitive; filters for department and credit hours. | No matches → "No courses match your search" with a Clear filters button. Empty search → full catalog. Invalid credit filter, unknown department or unknown credit value → warning, that filter is ignored and the list stays unfiltered on that field. |
| FR-03 | Shows code, title, description, credits, prerequisites (linked) and the active term's sections with instructor, capacity and meeting times. | Unknown course → "Course not found" and return to the catalog. No prerequisites → "None required". Not offered → "Not offered this term". |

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
