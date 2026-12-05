-- Academic Course & Schedule Planner - database schema (Phase 4)
-- Generated from the SQLAlchemy models in src/app/models/ (SQLite dialect).

CREATE TABLE academic_terms (
	id INTEGER NOT NULL, 
	name VARCHAR(30) NOT NULL, 
	start_date DATE NOT NULL, 
	end_date DATE NOT NULL, 
	is_active BOOLEAN NOT NULL, 
	PRIMARY KEY (id), 
	UNIQUE (name)
);

-- grading_scale (Ali Mahmoud Ali, FR-13 / FR-10): SRS v1.1 Appendix A values are
-- inserted by seed_grading_scale() in src/app/models/grade_scale.py.
CREATE TABLE grading_scale (
	id INTEGER NOT NULL,
	grade_label VARCHAR(5) NOT NULL,
	grade_points NUMERIC(3, 2) NOT NULL,
	is_pass_fail BOOLEAN DEFAULT false NOT NULL,
	PRIMARY KEY (id),
	UNIQUE (grade_label)
);

CREATE TABLE courses (
	id INTEGER NOT NULL, 
	code VARCHAR(20) NOT NULL, 
	title VARCHAR(120) NOT NULL, 
	description TEXT, 
	credits INTEGER NOT NULL, 
	department VARCHAR(10) NOT NULL, 
	PRIMARY KEY (id)
);

CREATE UNIQUE INDEX ix_courses_code ON courses (code);

CREATE INDEX ix_courses_department ON courses (department);

CREATE TABLE users (
	id INTEGER NOT NULL, 
	university_id VARCHAR(20) NOT NULL, 
	full_name VARCHAR(150) NOT NULL, 
	email VARCHAR(255) NOT NULL, 
	password_hash VARCHAR(255) NOT NULL, 
	role VARCHAR(10) NOT NULL, 
	major VARCHAR(100), 
	created_at DATETIME NOT NULL, 
	PRIMARY KEY (id), 
	CONSTRAINT ck_users_role CHECK (role IN ('STUDENT', 'ADMIN')), 
	UNIQUE (university_id)
);

CREATE UNIQUE INDEX ix_users_email ON users (email);

-- completed_courses (Ali Mahmoud Ali, FR-13): a student's completed-course records.
-- Rules (course and term exist, term has started, no duplicate, known grade) are
-- checked in CompletedCourseRecord before saving.
CREATE TABLE completed_courses (
	id INTEGER NOT NULL,
	student_id INTEGER NOT NULL,
	course_id INTEGER NOT NULL,
	term_id INTEGER NOT NULL,
	grade_id INTEGER,
	created_at TIMESTAMP WITH TIME ZONE NOT NULL,
	PRIMARY KEY (id),
	CONSTRAINT uq_completed_student_course_term UNIQUE (student_id, course_id, term_id),
	FOREIGN KEY(student_id) REFERENCES users (id) ON DELETE CASCADE,
	FOREIGN KEY(course_id) REFERENCES courses (id) ON DELETE RESTRICT,
	FOREIGN KEY(term_id) REFERENCES academic_terms (id) ON DELETE RESTRICT,
	FOREIGN KEY(grade_id) REFERENCES grading_scale (id) ON DELETE SET NULL
);

CREATE INDEX ix_completed_courses_student_id ON completed_courses (student_id);

CREATE TABLE course_prerequisites (
	course_id INTEGER NOT NULL, 
	prerequisite_id INTEGER NOT NULL, 
	PRIMARY KEY (course_id, prerequisite_id), 
	FOREIGN KEY(course_id) REFERENCES courses (id), 
	FOREIGN KEY(prerequisite_id) REFERENCES courses (id)
);

CREATE TABLE course_sections (
	id INTEGER NOT NULL, 
	course_id INTEGER NOT NULL, 
	term_id INTEGER NOT NULL, 
	section_code VARCHAR(10) NOT NULL, 
	instructor VARCHAR(80), 
	capacity INTEGER NOT NULL, 
	PRIMARY KEY (id), 
	CONSTRAINT uq_course_section UNIQUE (course_id, term_id, section_code), 
	FOREIGN KEY(course_id) REFERENCES courses (id), 
	FOREIGN KEY(term_id) REFERENCES academic_terms (id)
);

CREATE TABLE schedule_sessions (
	id INTEGER NOT NULL, 
	section_id INTEGER NOT NULL, 
	session_type VARCHAR(15), 
	day_of_week VARCHAR(3) NOT NULL, 
	start_time TIME NOT NULL, 
	end_time TIME NOT NULL, 
	room VARCHAR(20), 
	PRIMARY KEY (id), 
	FOREIGN KEY(section_id) REFERENCES course_sections (id)
);

-- semester_plans and planned_sections (Ahmed Osama SW, FR-04, FR-05, FR-11).
-- One plan per student per term. Same term, one section per course, prerequisites
-- and time conflicts are checked in SemesterPlan before saving.
CREATE TABLE semester_plans (
	id INTEGER NOT NULL,
	student_id INTEGER NOT NULL,
	term_id INTEGER NOT NULL,
	created_at TIMESTAMP WITH TIME ZONE NOT NULL,
	updated_at TIMESTAMP WITH TIME ZONE NOT NULL,
	PRIMARY KEY (id),
	CONSTRAINT uq_plan_student_term UNIQUE (student_id, term_id),
	FOREIGN KEY(student_id) REFERENCES users (id) ON DELETE CASCADE,
	FOREIGN KEY(term_id) REFERENCES academic_terms (id) ON DELETE RESTRICT
);

CREATE INDEX ix_semester_plans_student_id ON semester_plans (student_id);

CREATE TABLE planned_sections (
	plan_id INTEGER NOT NULL,
	section_id INTEGER NOT NULL,
	added_at TIMESTAMP WITH TIME ZONE DEFAULT CURRENT_TIMESTAMP NOT NULL,
	PRIMARY KEY (plan_id, section_id),
	FOREIGN KEY(plan_id) REFERENCES semester_plans (id) ON DELETE CASCADE,
	FOREIGN KEY(section_id) REFERENCES course_sections (id) ON DELETE RESTRICT
);
