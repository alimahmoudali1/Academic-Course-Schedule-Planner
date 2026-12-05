"""Unit tests for FR-02: Course.search, called directly without HTTP requests."""
from src.app.models import Course


def test_search_by_code_without_space(app):
    codes = [c.code for c in Course.search(keyword="csai203")]
    assert codes == ["CSAI 203"]


def test_search_by_title(app):
    codes = [c.code for c in Course.search(keyword="calculus")]
    assert codes == ["MATH 103"]


def test_filter_by_department_and_credits(app):
    assert {c.code for c in Course.search(department="PHYS")} == {"PHYS 103", "PHYS 104"}
    assert {c.code for c in Course.search(credits=4)} == {"CSAI 398"}
    assert {c.code for c in Course.search(department="ENGL", credits=2)} == {"ENGL 156", "ENGL 157"}


def test_empty_search_returns_full_catalog(app):
    assert Course.search(keyword="   ").count() == Course.query.count()
