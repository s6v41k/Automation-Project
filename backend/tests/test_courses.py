from app.models import Course, CourseStatus


def _make_course(db_session, **overrides):
    defaults = {
        "title": "Intro to Something",
        "level": "beginner",
        "num_videos": 10,
        "total_duration": 120,
        "status": CourseStatus.live,
        "price": 49.0,
    }
    defaults.update(overrides)
    course = Course(**defaults)
    db_session.add(course)
    db_session.commit()
    db_session.refresh(course)
    return course


def test_list_courses_only_returns_live(client, db_session):
    _make_course(db_session, title="Live Course", status=CourseStatus.live)
    _make_course(db_session, title="Draft Course", status=CourseStatus.draft)
    _make_course(db_session, title="Retired Course", status=CourseStatus.retired)

    resp = client.get("/courses")

    assert resp.status_code == 200
    titles = {c["title"] for c in resp.json()}
    assert titles == {"Live Course"}


def test_get_course_live_found(client, db_session):
    course = _make_course(db_session, status=CourseStatus.live)

    resp = client.get(f"/courses/{course.id}")

    assert resp.status_code == 200
    assert resp.json()["id"] == course.id


def test_get_course_draft_not_found(client, db_session):
    course = _make_course(db_session, status=CourseStatus.draft)

    resp = client.get(f"/courses/{course.id}")

    assert resp.status_code == 404


def test_get_course_missing_id_not_found(client):
    resp = client.get("/courses/999999")

    assert resp.status_code == 404
