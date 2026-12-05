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
	id VARCHAR(36) NOT NULL, 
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
