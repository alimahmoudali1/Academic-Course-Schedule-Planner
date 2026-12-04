-- Academic Course & Schedule Planner - database schema (Phase 4)
-- Generated from the SQLAlchemy models in src/models/ (SQLite dialect).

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

CREATE TABLE semesters (
	id INTEGER NOT NULL, 
	name VARCHAR(30) NOT NULL, 
	is_current BOOLEAN NOT NULL, 
	PRIMARY KEY (id), 
	UNIQUE (name)
);

CREATE TABLE course_prerequisites (
	course_id INTEGER NOT NULL, 
	prerequisite_id INTEGER NOT NULL, 
	PRIMARY KEY (course_id, prerequisite_id), 
	FOREIGN KEY(course_id) REFERENCES courses (id), 
	FOREIGN KEY(prerequisite_id) REFERENCES courses (id)
);

CREATE TABLE sections (
	id INTEGER NOT NULL, 
	course_id INTEGER NOT NULL, 
	semester_id INTEGER NOT NULL, 
	number VARCHAR(10) NOT NULL, 
	instructor VARCHAR(80), 
	capacity INTEGER NOT NULL, 
	PRIMARY KEY (id), 
	CONSTRAINT uq_section UNIQUE (course_id, semester_id, number), 
	FOREIGN KEY(course_id) REFERENCES courses (id), 
	FOREIGN KEY(semester_id) REFERENCES semesters (id)
);

CREATE TABLE schedule_sessions (
	id INTEGER NOT NULL, 
	section_id INTEGER NOT NULL, 
	session_type VARCHAR(15), 
	day VARCHAR(3) NOT NULL, 
	start_time TIME NOT NULL, 
	end_time TIME NOT NULL, 
	room VARCHAR(20), 
	PRIMARY KEY (id), 
	FOREIGN KEY(section_id) REFERENCES sections (id)
);
