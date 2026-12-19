from app.models import Course, CourseStatus, Lesson, LessonProgress


def _new_course(client, internal_headers, **over):
    body = {"title": "Error handling in n8n", "level": "intermediate", "price": 49.5} | over
    res = client.post("/internal/courses", json=body, headers=internal_headers)
    assert res.status_code == 201, res.text
    return res.json()


def _add_lesson(client, internal_headers, course_id, title="Intro", seconds=300, **over):
    body = {"title": title, "duration_seconds": seconds} | over
    res = client.post(f"/internal/courses/{course_id}/lessons", json=body, headers=internal_headers)
    assert res.status_code == 201, res.text
    return res.json()


def test_needs_the_internal_key_or_a_staff_login(client):
    assert client.get("/internal/courses").status_code == 401
    assert client.post("/internal/courses", json={}, headers={"x-internal-key": "nope"}).status_code == 403


def test_new_course_is_a_draft_and_hidden(client, internal_headers):
    course = _new_course(client, internal_headers)
    assert course["status"] == "draft"
    assert course["lesson_count"] == 0
    assert client.get(f"/courses/{course['id']}").status_code == 404
    assert course["id"] in [c["id"] for c in client.get("/internal/courses", headers=internal_headers).json()]
    assert course["id"] not in [c["id"] for c in client.get("/courses").json()]


def test_course_validation(client, internal_headers):
    for bad in (
        {"title": "x"},
        {"level": "expert"},
        {"price": -1},
        {"price": 10000},
        {"price": 1.234},
    ):
        body = {"title": "Valid title", "level": "beginner", "price": 10} | bad
        assert client.post("/internal/courses", json=body, headers=internal_headers).status_code == 422, bad


def test_cannot_publish_without_lessons_then_can(client, internal_headers):
    course = _new_course(client, internal_headers)
    url = f"/internal/courses/{course['id']}"
    res = client.patch(url, json={"status": "live"}, headers=internal_headers)
    assert res.status_code == 409
    _add_lesson(client, internal_headers, course["id"])
    res = client.patch(url, json={"status": "live", "title": "  Error   handling "}, headers=internal_headers)
    assert res.status_code == 200
    assert res.json()["status"] == "live"
    assert res.json()["title"] == "Error handling"
    assert client.get(f"/courses/{course['id']}").status_code == 200


def test_patch_rejects_nulls_and_unknown_course(client, internal_headers):
    course = _new_course(client, internal_headers)
    url = f"/internal/courses/{course['id']}"
    assert client.patch(url, json={"title": None}, headers=internal_headers).status_code == 422
    assert client.patch(url, json={"price": None}, headers=internal_headers).status_code == 422
    assert client.patch("/internal/courses/99999", json={"title": "Whatever"}, headers=internal_headers).status_code == 404


def test_lessons_append_and_totals_follow(client, internal_headers):
    course = _new_course(client, internal_headers)
    first = _add_lesson(client, internal_headers, course["id"], "One", 600)
    second = _add_lesson(client, internal_headers, course["id"], "Two", 1500)
    assert (first["position"], second["position"]) == (1, 2)
    listed = client.get("/internal/courses", headers=internal_headers).json()
    row = next(c for c in listed if c["id"] == course["id"])
    assert (row["num_videos"], row["total_duration"], row["lesson_count"]) == (2, 35, 2)

    res = client.patch(f"/internal/lessons/{second['id']}", json={"duration_seconds": 3000}, headers=internal_headers)
    assert res.status_code == 200
    row = next(c for c in client.get("/internal/courses", headers=internal_headers).json() if c["id"] == course["id"])
    assert row["total_duration"] == 60


def test_video_url_must_be_http_or_in_the_media_folder(client, internal_headers):
    course = _new_course(client, internal_headers)
    bad_urls = (
        "javascript:alert(1)",
        "//evil.example/x.mp4",
        "ftp://x/y",
        "https://a b/c.mp4",
        "data:video/mp4;base64,AAA",
        "/demo/lesson.webm",
        "/media/../secrets.txt",
    )
    for bad in bad_urls:
        res = client.post(
            f"/internal/courses/{course['id']}/lessons",
            json={"title": "T", "duration_seconds": 60, "video_url": bad},
            headers=internal_headers,
        )
        assert res.status_code == 422, bad
    ok = _add_lesson(client, internal_headers, course["id"], video_url="https://cdn.example/v/1.mp4")
    assert ok["video_url"] == "https://cdn.example/v/1.mp4"
    rel = _add_lesson(client, internal_headers, course["id"], video_url="/media/demo-lesson.webm")
    assert rel["video_url"] == "/media/demo-lesson.webm"
    cleared = client.patch(f"/internal/lessons/{ok['id']}", json={"video_url": "  "}, headers=internal_headers)
    assert cleared.json()["video_url"] is None


def test_lesson_patch_rejects_blank_title(client, internal_headers):
    course = _new_course(client, internal_headers)
    lesson = _add_lesson(client, internal_headers, course["id"])
    res = client.patch(f"/internal/lessons/{lesson['id']}", json={"title": "   "}, headers=internal_headers)
    assert res.status_code == 422
    assert client.patch("/internal/lessons/99999", json={"title": "x"}, headers=internal_headers).status_code == 404


def test_move_swaps_neighbours(client, internal_headers):
    course = _new_course(client, internal_headers)
    a, b, c = (_add_lesson(client, internal_headers, course["id"], t) for t in ("A", "B", "C"))
    res = client.post(f"/internal/lessons/{c['id']}/move?direction=up", headers=internal_headers)
    assert [x["title"] for x in res.json()] == ["A", "C", "B"]
    res = client.post(f"/internal/lessons/{a['id']}/move?direction=up", headers=internal_headers)  # already first
    assert [x["title"] for x in res.json()] == ["A", "C", "B"]
    res = client.post(f"/internal/lessons/{a['id']}/move?direction=down", headers=internal_headers)
    assert [x["title"] for x in res.json()] == ["C", "A", "B"]
    assert [x["position"] for x in res.json()] == [1, 2, 3]
    assert client.post(f"/internal/lessons/{b['id']}/move?direction=sideways", headers=internal_headers).status_code == 422


def test_delete_closes_the_gap_and_drops_progress(client, internal_headers, db_session, make_user):
    course = _new_course(client, internal_headers)
    a, b, c = (_add_lesson(client, internal_headers, course["id"], t, 600) for t in ("A", "B", "C"))
    user = make_user()
    db_session.add(LessonProgress(user_id=user.id, lesson_id=b["id"], position_seconds=5))
    db_session.commit()

    res = client.delete(f"/internal/lessons/{b['id']}", headers=internal_headers)
    assert res.status_code == 200
    assert [(x["title"], x["position"]) for x in res.json()] == [("A", 1), ("C", 2)]
    db_session.expire_all()
    assert db_session.query(LessonProgress).filter_by(lesson_id=b["id"]).count() == 0
    row = next(x for x in client.get("/internal/courses", headers=internal_headers).json() if x["id"] == course["id"])
    assert (row["num_videos"], row["total_duration"]) == (2, 20)
    assert a["id"] and c["id"]


def test_cannot_delete_the_last_lesson_of_a_live_course(client, internal_headers):
    course = _new_course(client, internal_headers)
    lesson = _add_lesson(client, internal_headers, course["id"])
    client.patch(f"/internal/courses/{course['id']}", json={"status": "live"}, headers=internal_headers)
    assert client.delete(f"/internal/lessons/{lesson['id']}", headers=internal_headers).status_code == 409
    client.patch(f"/internal/courses/{course['id']}", json={"status": "retired"}, headers=internal_headers)
    assert client.delete(f"/internal/lessons/{lesson['id']}", headers=internal_headers).status_code == 200


def test_retired_courses_leave_the_catalogue_but_keep_data(client, internal_headers, db_session):
    course = _new_course(client, internal_headers)
    _add_lesson(client, internal_headers, course["id"])
    client.patch(f"/internal/courses/{course['id']}", json={"status": "live"}, headers=internal_headers)
    assert course["id"] in [c["id"] for c in client.get("/courses").json()]
    client.patch(f"/internal/courses/{course['id']}", json={"status": "retired"}, headers=internal_headers)
    assert course["id"] not in [c["id"] for c in client.get("/courses").json()]
    assert db_session.query(Course).filter_by(id=course["id"], status=CourseStatus.retired).count() == 1
    assert db_session.query(Lesson).filter_by(course_id=course["id"]).count() == 1
