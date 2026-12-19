"""Bonus FR-23 through AdminGradeController. NFR-03 (students get 403, visitors must log in) is also
covered for every /admin/grades route by the sweep tests in test_admin_routes.py."""
from decimal import Decimal

from src.app.extensions import db
from src.app.repositories import GradeRepository


def grade(label):
    db.session.expire_all()
    return GradeRepository.find(label)


def test_admin_sees_the_scale_and_the_sidebar_link(admin_client):
    page = admin_client.get("/admin/grades").data.decode()
    assert "Grading Scale" in page and 'href="/admin/grades"' in page
    assert 'value="B+"' in page and 'value="3.30"' in page


def test_add_a_grade(admin_client):
    response = admin_client.post("/admin/grades", data={"grade_label": "A+", "grade_points": "4.00"},
                                 follow_redirects=True)
    assert b"Grade A+ added." in response.data
    assert grade("A+").grade_points == Decimal("4.00")


def test_invalid_grade_is_refused_with_every_reason(admin_client):
    response = admin_client.post("/admin/grades", data={"grade_label": "B+", "grade_points": "5"})
    assert response.status_code == 400
    assert b"Grade label already exists." in response.data and b"Points must be between 0.00 and 4.00." in response.data


def test_edit_points(admin_client):
    g = grade("C+")
    response = admin_client.post(f"/admin/grades/{g.id}/edit",
                                 data={"grade_label": "C+", "grade_points": "2.40"}, follow_redirects=True)
    assert b"Grade C+ updated." in response.data
    assert grade("C+").grade_points == Decimal("2.40")


def test_f_cannot_be_removed(admin_client):
    response = admin_client.post(f"/admin/grades/{grade('F').id}/delete", follow_redirects=True)
    assert b"F can&#39;t be removed" in response.data
    assert grade("F") is not None


def test_remove_an_unused_grade(admin_client):
    response = admin_client.post(f"/admin/grades/{grade('D+').id}/delete", follow_redirects=True)
    assert b"Grade D+ removed." in response.data and grade("D+") is None


def test_unknown_grade_returns_404(admin_client):
    assert admin_client.post("/admin/grades/9999/delete").status_code == 404


def test_student_has_no_grading_scale_link(student_client):
    assert b"/admin/grades" not in student_client.get("/courses/").data
