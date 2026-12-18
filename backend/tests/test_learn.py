from app.lessons import _durations, _titles, ensure_lessons
from app.models import Course, CourseStatus, Lesson, LessonProgress


def _course(db_session, videos=4, minutes=40, status=CourseStatus.live):
    course = Course(title="Webhooks", level="beginner", num_videos=videos, total_duration=minutes, status=status)
    db_session.add(course)
    db_session.commit()
    ensure_lessons(db_session)
    db_session.refresh(course)
    return course


def _lessons(db_session, course):
    return db_session.query(Lesson).filter(Lesson.course_id == course.id).order_by(Lesson.position).all()


# --- lesson generation -------------------------------------------------------


def test_generated_lessons_match_the_course_numbers(db_session):
    course = _course(db_session, videos=12, minutes=95)
    lessons = _lessons(db_session, course)
    assert len(lessons) == 12
    assert [lesson.position for lesson in lessons] == list(range(1, 13))
    assert sum(lesson.duration_seconds for lesson in lessons) == 95 * 60
    assert lessons[-1].title == "Recap and next steps"


def test_ensure_lessons_is_idempotent_and_skips_drafts(db_session):
    live = _course(db_session)
    draft = _course(db_session, status=CourseStatus.draft)
    assert ensure_lessons(db_session) == 0
    assert len(_lessons(db_session, live)) == 4
    assert _lessons(db_session, draft) == []


def test_titles_cover_any_count():
    for n in range(1, 30):
        assert len(_titles(n)) == n
        assert len(_durations(1, n, 60)) == n


# --- outline and the lesson page --------------------------------------------


def test_outline_is_public_but_hides_video_urls(client, db_session):
    course = _course(db_session)
    resp = client.get(f"/courses/{course.id}/lessons")
    assert resp.status_code == 200
    assert len(resp.json()) == 4
    assert "video_url" not in resp.json()[0]


def test_outline_of_unlisted_course_is_404(client, db_session):
    course = _course(db_session, status=CourseStatus.draft)
    assert client.get(f"/courses/{course.id}/lessons").status_code == 404


def test_lesson_needs_login(client, db_session):
    course = _course(db_session)
    lesson = _lessons(db_session, course)[0]
    assert client.get(f"/courses/{course.id}/lessons/{lesson.id}").status_code in (401, 403)


def test_lesson_needs_an_active_plan(client, db_session, logged_in_user):
    course = _course(db_session)
    lesson = _lessons(db_session, course)[0]
    _, headers = logged_in_user(active=False)
    resp = client.get(f"/courses/{course.id}/lessons/{lesson.id}", headers=headers)
    assert resp.status_code == 403


def test_active_customer_gets_the_video_and_their_place(client, db_session, logged_in_user):
    course = _course(db_session)
    lesson = _lessons(db_session, course)[0]
    _, headers = logged_in_user()
    resp = client.get(f"/courses/{course.id}/lessons/{lesson.id}", headers=headers)
    assert resp.status_code == 200
    body = resp.json()
    assert body["video_url"]
    assert body["position_seconds"] == 0
    assert body["completed"] is False


def test_lesson_from_another_course_is_404(client, db_session, logged_in_user):
    a = _course(db_session)
    b = _course(db_session)
    lesson_of_b = _lessons(db_session, b)[0]
    _, headers = logged_in_user()
    assert client.get(f"/courses/{a.id}/lessons/{lesson_of_b.id}", headers=headers).status_code == 404


# --- saving progress --------------------------------------------------------


def test_progress_is_saved_and_resumed(client, db_session, logged_in_user):
    course = _course(db_session)
    lesson = _lessons(db_session, course)[0]
    _, headers = logged_in_user()

    resp = client.put(f"/lessons/{lesson.id}/progress", json={"position_seconds": 42}, headers=headers)
    assert resp.status_code == 200
    assert resp.json() == {"lesson_id": lesson.id, "position_seconds": 42, "completed": False}

    resp = client.put(f"/lessons/{lesson.id}/progress", json={"position_seconds": 90}, headers=headers)
    assert resp.status_code == 200
    assert db_session.query(LessonProgress).count() == 1  # updated, not duplicated

    page = client.get(f"/courses/{course.id}/lessons/{lesson.id}", headers=headers).json()
    assert page["position_seconds"] == 90


def test_completion_can_be_set_and_cleared(client, db_session, logged_in_user):
    course = _course(db_session)
    lesson = _lessons(db_session, course)[0]
    _, headers = logged_in_user()
    url = f"/lessons/{lesson.id}/progress"

    assert client.put(url, json={"position_seconds": 5, "completed": True}, headers=headers).json()["completed"]
    # a later save that doesn't mention completion must not undo it
    assert client.put(url, json={"position_seconds": 6}, headers=headers).json()["completed"]
    assert not client.put(url, json={"position_seconds": 6, "completed": False}, headers=headers).json()["completed"]


def test_position_is_clamped_to_the_lesson_length(client, db_session, logged_in_user):
    course = _course(db_session)
    lesson = _lessons(db_session, course)[0]
    _, headers = logged_in_user()
    resp = client.put(f"/lessons/{lesson.id}/progress", json={"position_seconds": 86000}, headers=headers)
    assert resp.json()["position_seconds"] == lesson.duration_seconds


def test_progress_rejects_nonsense(client, db_session, logged_in_user):
    course = _course(db_session)
    lesson = _lessons(db_session, course)[0]
    _, headers = logged_in_user()
    url = f"/lessons/{lesson.id}/progress"
    assert client.put(url, json={"position_seconds": -1}, headers=headers).status_code == 422
    assert client.put(url, json={"position_seconds": 10**9}, headers=headers).status_code == 422


def test_lapsed_plan_cannot_save_progress(client, db_session, logged_in_user):
    course = _course(db_session)
    lesson = _lessons(db_session, course)[0]
    _, headers = logged_in_user(active=False)
    resp = client.put(f"/lessons/{lesson.id}/progress", json={"position_seconds": 1}, headers=headers)
    assert resp.status_code == 403


def test_progress_is_per_user(client, db_session, logged_in_user):
    course = _course(db_session)
    lesson = _lessons(db_session, course)[0]
    _, first = logged_in_user()
    client.put(f"/lessons/{lesson.id}/progress", json={"position_seconds": 30, "completed": True}, headers=first)
    _, second = logged_in_user()
    page = client.get(f"/courses/{course.id}/lessons/{lesson.id}", headers=second).json()
    assert page["position_seconds"] == 0
    assert page["completed"] is False


def test_course_progress_lists_only_that_course_for_that_user(client, db_session, logged_in_user):
    a = _course(db_session)
    b = _course(db_session)
    la, lb = _lessons(db_session, a)[0], _lessons(db_session, b)[0]
    _, headers = logged_in_user()
    client.put(f"/lessons/{la.id}/progress", json={"position_seconds": 3}, headers=headers)
    client.put(f"/lessons/{lb.id}/progress", json={"position_seconds": 4}, headers=headers)
    rows = client.get(f"/me/courses/{a.id}/progress", headers=headers).json()
    assert [r["lesson_id"] for r in rows] == [la.id]


# --- "continue learning" ----------------------------------------------------


def test_learning_summary_points_at_the_next_unfinished_lesson(client, db_session, logged_in_user):
    course = _course(db_session)
    lessons = _lessons(db_session, course)
    _, headers = logged_in_user()
    assert client.get("/me/learning", headers=headers).json() == []

    client.put(f"/lessons/{lessons[0].id}/progress", json={"position_seconds": 9, "completed": True}, headers=headers)
    client.put(f"/lessons/{lessons[1].id}/progress", json={"position_seconds": 9, "completed": True}, headers=headers)

    (item,) = client.get("/me/learning", headers=headers).json()
    assert item["course_id"] == course.id
    assert (item["completed"], item["total"]) == (2, 4)
    assert item["continue_lesson_id"] == lessons[2].id


def test_finished_course_continues_from_the_start(client, db_session, logged_in_user):
    course = _course(db_session, videos=2, minutes=10)
    lessons = _lessons(db_session, course)
    _, headers = logged_in_user()
    for lesson in lessons:
        client.put(f"/lessons/{lesson.id}/progress", json={"position_seconds": 1, "completed": True}, headers=headers)
    (item,) = client.get("/me/learning", headers=headers).json()
    assert item["completed"] == item["total"] == 2
    assert item["continue_lesson_id"] == lessons[0].id


# --- personal data ----------------------------------------------------------


def test_progress_is_in_the_data_export(client, db_session, logged_in_user):
    course = _course(db_session)
    lesson = _lessons(db_session, course)[0]
    _, headers = logged_in_user()
    client.put(f"/lessons/{lesson.id}/progress", json={"position_seconds": 12, "completed": True}, headers=headers)
    export = client.get("/me/export", headers=headers).json()
    (row,) = export["learning_progress"]
    assert row["lesson"] == lesson.title
    assert row["position_seconds"] == 12
    assert row["completed_at"]


def test_progress_is_erased_with_the_account(client, db_session, logged_in_user):
    course = _course(db_session)
    lesson = _lessons(db_session, course)[0]
    _, headers = logged_in_user()
    client.put(f"/lessons/{lesson.id}/progress", json={"position_seconds": 12}, headers=headers)
    resp = client.post("/me/delete", json={"password": "correct-password"}, headers=headers)
    assert resp.status_code == 200
    db_session.expire_all()
    assert db_session.query(LessonProgress).count() == 0
