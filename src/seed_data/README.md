# Seed data

## `courses.csv`: real Zewail City courses
These are 94 courses from the **UST School of Computational Sciences and Artificial Intelligence
(CSAI) Course Catalog, 2026-2027 intake**. The catalog is linked from
https://www.zewailcity.edu.eg/undergraduate-handbooks.

- **Taken from the catalog:** course `code`, `title`, `credits` and `prerequisites`.
- **Our own wording:** the one-line `description` was written by the team. It is not copied from the catalog.
- **What it covers:**
  - **Every course in the B.Sc. in Data Science and Artificial Intelligence (DSAI) program:**
    - University requirements: ENGL 156/157, the compulsory SCH courses and all SCH general-education electives
    - School requirements: MATH 103/104/105/110, the CSAI core, CSAI 211 and 253, field training and the senior project
    - DSAI major requirements (72 Cr), including MATH 303, 307 and 309
    - All DSAI program electives, including CSAI 322, CSAI 421 and SWGIX 463
  - Part of the Software Development major and its Application Development (SWAPD) concentration
  - A few Cybersecurity (CYB) courses
- **Not included:** the catalog's generic "Specific Electives (1–3)" placeholders. They are slots
  in the study plan, not real courses.
- **Shown as a note, not a rule:** CSAI 398 and CSAI 497 need a number of completed credit
  hours, not a specific course. Their `prerequisites` field is empty, and the requirement is
  stated in the description.
- **Format:** `prerequisites` holds course codes separated by `;`.

## `sections_fall_2026.csv`: sample timetable (not real)
The university does not publish section timetables. Sections, instructors, rooms, capacities
and meeting times are **made up for testing** and do not describe real Zewail City classes.

- **Session lengths:** follow the catalog's weekly contact hours (2 h lecture + 2 h lab or tutorial).
- **One row per weekly meeting:** a section with a lecture and a lab has two rows.
- **Built-in clashes for FR-07:** a few sections overlap on purpose. For example, CSAI 201-01,
  CSAI 203-01 and MATH 103-01 all meet Sunday 11:00–13:00.

Load everything with `flask --app run seed`.
