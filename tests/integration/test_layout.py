"""Integration tests for the shared layout (NFR-05): base.html sidebar by role."""

STUDENT_LINKS = [
    b"Course Catalog", b"My Plans", b"Weekly Timetable",
    b"Planning History", b"Completed Courses", b"GPA Calculator",
]


def sidebar(response):
    """Only the <aside class="sidebar"> part of a page, so page content can't make a test pass."""
    page = response.data
    start = page.index(b'<aside class="sidebar">')
    return page[start:page.index(b"</aside>", start)]


def test_student_sidebar_shows_catalog_and_admin_sidebar_has_no_student_links(student_client, admin_client):
    student_nav = sidebar(student_client.get("/courses/"))
    assert b"Course Catalog" in student_nav
    assert b'href="/courses/"' in student_nav

    admin_nav = sidebar(admin_client.get("/admin/courses"))
    assert b"Manage Courses" in admin_nav and b"Manage Sections" in admin_nav
    for label in STUDENT_LINKS:
        assert label not in admin_nav
    assert b'href="/plans/new"' not in admin_nav
    assert b'href="/records"' not in admin_nav
