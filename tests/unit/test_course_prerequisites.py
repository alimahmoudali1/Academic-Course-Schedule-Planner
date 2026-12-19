"""FR-19 Manage course prerequisites: Course rules, on an in-memory database with the seeded catalog."""
from sqlalchemy.exc import SQLAlchemyError

from src.app.extensions import db
from src.app.models import Course
from src.app.models.course import SAVE_FAILED


def course(code):
    return Course.find_by_code(code)


def make(code, title="Test course"):
    assert Course.create(code, title, "TEST", "3").ok
    return course(code)


def codes(c):
    db.session.expire_all()  # read the rules back from the database
    return sorted(p.code for p in course(c.code).prerequisites)


# ----- add -----------------------------------------------------------------------

def test_add_prerequisite(app):
    a, b = make("TST 101"), make("TST 102")
    result = b.add_prerequisite(a)
    assert result.ok and result.errors == []
    assert codes(b) == ["TST 101"]


def test_prerequisite_cycle_rejected(app):
    """T11: A requires B, then B requires A, is refused and the rules stay as they were."""
    a, b = make("TST 101"), make("TST 102")
    assert a.add_prerequisite(b).ok
    result = b.add_prerequisite(a)
    assert not result.ok
    assert result.errors == [
        "TST 101 can't be a prerequisite of TST 102: it would create a cycle "
        "(TST 102 -> TST 101 -> TST 102)."
    ]
    assert codes(a) == ["TST 102"] and codes(b) == []


def test_indirect_cycle_is_rejected(app):
    a, b, c = make("TST 101"), make("TST 102"), make("TST 103")
    assert b.add_prerequisite(a).ok   # B requires A
    assert c.add_prerequisite(b).ok   # C requires B
    result = a.add_prerequisite(c)    # A requires C would close A -> C -> B -> A
    assert not result.ok
    assert "TST 101 -> TST 103 -> TST 102 -> TST 101" in result.errors[0]
    assert codes(a) == []


def test_a_course_cannot_require_itself(app):
    a = make("TST 101")
    assert a.add_prerequisite(a).errors == ["TST 101 can't require itself."]


def test_same_pair_cannot_be_added_twice(app):
    a, b = make("TST 101"), make("TST 102")
    assert b.add_prerequisite(a).ok
    assert b.add_prerequisite(a).errors == ["TST 101 is already a prerequisite of TST 102."]
    assert codes(b) == ["TST 101"]


def test_missing_course_is_refused(app):
    b = make("TST 102")
    assert b.add_prerequisite(None).errors == ["Please choose an existing course as the prerequisite."]


def test_shared_prerequisite_is_not_a_cycle(app):
    """Two courses may require the same course (a diamond is fine, only loops are refused)."""
    a, b, c, d = make("TST 101"), make("TST 102"), make("TST 103"), make("TST 104")
    assert b.add_prerequisite(a).ok and c.add_prerequisite(a).ok
    assert d.add_prerequisite(b).ok and d.add_prerequisite(c).ok
    assert codes(d) == ["TST 102", "TST 103"]


def test_seeded_rule_cycle_is_refused(app):
    """ENGL 157 requires ENGL 156 in the seed data, so the reverse rule is refused."""
    result = course("ENGL 156").add_prerequisite(course("ENGL 157"))
    assert not result.ok and "cycle" in result.errors[0]


# ----- remove --------------------------------------------------------------------

def test_remove_prerequisite(app):
    a, b = make("TST 101"), make("TST 102")
    assert b.add_prerequisite(a).ok
    assert b.remove_prerequisite(a).ok
    assert codes(b) == []


def test_removing_a_rule_that_does_not_exist_is_refused(app):
    a, b = make("TST 101"), make("TST 102")
    assert b.remove_prerequisite(a).errors == ["TST 101 is not a prerequisite of TST 102."]


def test_prerequisite_choices_skip_the_course_and_its_rules(app):
    a, b = make("TST 101"), make("TST 102")
    assert b.add_prerequisite(a).ok
    choices = {c.code for c in b.prerequisite_choices()}
    assert "TST 102" not in choices and "TST 101" not in choices and "ENGL 156" in choices


# ----- save failure (SRS FR-19: a save failure keeps the old rules) ----------------

def test_save_failure_keeps_the_old_rules(app, monkeypatch):
    a, b = make("TST 101"), make("TST 102")

    def broken_commit():
        raise SQLAlchemyError("database is down")

    monkeypatch.setattr(db.session, "commit", broken_commit)
    result = b.add_prerequisite(a)
    monkeypatch.undo()
    assert result.errors == [SAVE_FAILED]
    assert codes(b) == []
