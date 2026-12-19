"""FR-19 Manage course prerequisites through the admin routes (UC-20). NFR-03: the new routes are
also covered by test_every_admin_route_returns_403_for_a_student in test_admin_routes.py."""
from src.app.extensions import db
from src.app.models import Course


def ids(*codes):
    return [Course.find_by_code(code).id for code in codes]


def add(admin_client, course_id, prerequisite_id):
    return admin_client.post(f"/admin/courses/{course_id}/prerequisites",
                             data={"prerequisite_id": prerequisite_id}, follow_redirects=True)


def prereq_codes(code):
    db.session.expire_all()
    return sorted(p.code for p in Course.find_by_code(code).prerequisites)


def test_edit_page_shows_the_prerequisite_panel(admin_client):
    engl157, = ids("ENGL 157")
    page = admin_client.get(f"/admin/courses/{engl157}/edit").data
    assert b'id="prerequisites"' in page and b"ENGL 156" in page and b"Add prerequisite" in page


def test_admin_adds_a_prerequisite(admin_client):
    sch201, engl156 = ids("SCH 201", "ENGL 156")
    response = add(admin_client, sch201, engl156)
    assert response.status_code == 200
    assert b"ENGL 156 is now a prerequisite of SCH 201." in response.data
    assert prereq_codes("SCH 201") == ["ENGL 156"]


def test_cycle_is_refused_with_the_courses_named(admin_client):
    engl156, engl157 = ids("ENGL 156", "ENGL 157")
    response = add(admin_client, engl156, engl157)
    assert b"would create a cycle (ENGL 156 -&gt; ENGL 157 -&gt; ENGL 156)" in response.data
    assert prereq_codes("ENGL 156") == []


def test_self_and_unknown_course_are_refused(admin_client):
    sch201, = ids("SCH 201")
    assert b"SCH 201 can&#39;t require itself." in add(admin_client, sch201, sch201).data
    assert b"Please choose an existing course" in add(admin_client, sch201, 999999).data


def test_admin_removes_a_prerequisite(admin_client):
    engl157, engl156 = ids("ENGL 157", "ENGL 156")
    response = admin_client.post(f"/admin/courses/{engl157}/prerequisites/{engl156}/delete",
                                 follow_redirects=True)
    assert b"ENGL 156 is no longer a prerequisite of ENGL 157." in response.data
    assert prereq_codes("ENGL 157") == []


def test_unknown_course_returns_404(admin_client):
    assert admin_client.post("/admin/courses/999999/prerequisites", data={"prerequisite_id": 1}).status_code == 404
