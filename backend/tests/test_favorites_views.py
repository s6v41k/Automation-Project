from datetime import date, timedelta

from app.lessons import ensure_lessons
from app.models import Course, CourseStatus, CourseView, Favorite


def _course(db_session, title="Webhooks", status=CourseStatus.live):
    course = Course(title=title, level="beginner", num_videos=3, total_duration=30, status=status)
    db_session.add(course)
    db_session.commit()
    ensure_lessons(db_session)
    db_session.refresh(course)
    return course


# --- favourites -------------------------------------------------------------


def test_save_list_and_unsave(client, db_session, logged_in_user):
    _, headers = logged_in_user()
    first, second = _course(db_session, "A"), _course(db_session, "B")
    assert client.get("/me/favorites", headers=headers).json() == []
    assert client.put(f"/courses/{first.id}/favorite", headers=headers).status_code == 204
    assert client.put(f"/courses/{second.id}/favorite", headers=headers).status_code == 204
    assert client.put(f"/courses/{second.id}/favorite", headers=headers).status_code == 204  # again: still one
    assert client.get("/me/favorites", headers=headers).json() == [second.id, first.id]  # newest first
    assert client.delete(f"/courses/{first.id}/favorite", headers=headers).status_code == 204
    assert client.delete(f"/courses/{first.id}/favorite", headers=headers).status_code == 204  # idempotent
    assert client.get("/me/favorites", headers=headers).json() == [second.id]


def test_favourites_need_login_and_a_live_course(client, db_session, logged_in_user):
    live = _course(db_session)
    draft = _course(db_session, "Draft", CourseStatus.draft)
    assert client.get("/me/favorites").status_code in (401, 403)
    assert client.put(f"/courses/{live.id}/favorite").status_code in (401, 403)
    _, headers = logged_in_user()
    assert client.put(f"/courses/{draft.id}/favorite", headers=headers).status_code == 404
    assert client.put("/courses/9999/favorite", headers=headers).status_code == 404


def test_favourites_are_private_and_a_retired_course_drops_out(client, db_session, logged_in_user):
    course = _course(db_session)
    _, mine = logged_in_user(email="me@example.com")
    _, other = logged_in_user(email="other@example.com")
    client.put(f"/courses/{course.id}/favorite", headers=mine)
    assert client.get("/me/favorites", headers=other).json() == []
    course.status = CourseStatus.draft
    db_session.commit()
    assert client.get("/me/favorites", headers=mine).json() == []


def test_favourites_are_exported_and_erased_with_the_account(client, db_session, logged_in_user):
    course = _course(db_session)
    _, headers = logged_in_user()
    client.put(f"/courses/{course.id}/favorite", headers=headers)
    assert client.get("/me/export", headers=headers).json()["saved_courses"][0]["course_id"] == course.id
    assert client.post("/me/delete", json={"password": "correct-password"}, headers=headers).status_code == 200
    db_session.expire_all()
    assert db_session.query(Favorite).count() == 0


# --- views ------------------------------------------------------------------


def test_views_are_counted_per_day_and_shown_on_the_course(client, db_session):
    course = _course(db_session)
    for _ in range(3):
        assert client.post(f"/courses/{course.id}/view").status_code == 204
    db_session.expire_all()
    row = db_session.query(CourseView).one()
    assert (row.day, row.views) == (date.today(), 3)
    assert client.get(f"/courses/{course.id}").json()["view_count"] == 3
    assert {c["id"]: c["view_count"] for c in client.get("/courses").json()}[course.id] == 3


def test_totals_add_up_across_days_and_a_new_day_starts_a_new_row(client, db_session):
    course = _course(db_session)
    db_session.add(CourseView(course_id=course.id, day=date.today() - timedelta(days=3), views=10))
    db_session.commit()
    client.post(f"/courses/{course.id}/view")
    assert client.get(f"/courses/{course.id}").json()["view_count"] == 11
    assert db_session.query(CourseView).count() == 2


def test_unlisted_courses_dont_count(client, db_session):
    draft = _course(db_session, status=CourseStatus.draft)
    assert client.post(f"/courses/{draft.id}/view").status_code == 404
    assert db_session.query(CourseView).count() == 0


def test_a_flood_from_one_address_stops_counting_but_never_errors(client, db_session, monkeypatch):
    monkeypatch.setattr("app.routers.favorites.RATE_LIMIT_VIEWS", (2, 600))
    course = _course(db_session)
    assert [client.post(f"/courses/{course.id}/view").status_code for _ in range(4)] == [204] * 4
    assert client.get(f"/courses/{course.id}").json()["view_count"] == 2


def test_staff_see_views_in_the_catalogue(client, db_session, internal_headers):
    course = _course(db_session)
    db_session.add(CourseView(course_id=course.id, day=date.today() - timedelta(days=30), views=100))
    db_session.commit()
    client.post(f"/courses/{course.id}/view")
    row = next(c for c in client.get("/internal/courses", headers=internal_headers).json() if c["id"] == course.id)
    assert (row["views_total"], row["views_7d"]) == (101, 1)
