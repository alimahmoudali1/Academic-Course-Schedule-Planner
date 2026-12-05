"""Unit tests for FR-02: Course.search, called directly without HTTP requests."""
from src.app.models import Course


def test_search_by_code_without_space(app):
    codes = [c.code for c in Course.search(keyword="csai203")]
    assert codes == ["CSAI 203"]


def test_search_by_title(app):
    codes = [c.code for c in Course.search(keyword="calculus")]
    assert codes == ["MATH 103"]


def test_search_filters_by_department_and_credits(app):
    assert {c.code for c in Course.search(department="DSAI", credits=3)} >= {"DSAI 308", "DSAI 353"}
    assert {c.code for c in Course.search(department="MATH")} == {
        "MATH 103", "MATH 104", "MATH 105", "MATH 110", "MATH 303", "MATH 307", "MATH 309"
    }
    assert {c.code for c in Course.search(credits=4)} == {"CSAI 398"}
    assert {c.code for c in Course.search(department="ENGL", credits=2)} == {"ENGL 156", "ENGL 157"}


def test_empty_search_returns_full_catalog(app):
    assert Course.search(keyword="   ").count() == Course.query.count()
