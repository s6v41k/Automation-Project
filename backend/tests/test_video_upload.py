import pytest

from app.models import AuditEntry, Course, Lesson

MP4 = b"\x00\x00\x00\x18ftypmp42" + b"\x00" * 64
WEBM = b"\x1a\x45\xdf\xa3" + b"\x00" * 64


@pytest.fixture()
def video_dir(tmp_path, monkeypatch):
    monkeypatch.setattr("app.routers.catalog_admin.VIDEO_DIR", tmp_path)
    monkeypatch.setattr("app.routers.learn.VIDEO_DIR", tmp_path)
    return tmp_path


@pytest.fixture()
def lesson(client, db_session, internal_headers):
    course = client.post("/internal/courses", json={"title": "Uploads 101", "level": "beginner", "price": 10}, headers=internal_headers).json()
    return client.post(
        f"/internal/courses/{course['id']}/lessons", json={"title": "Intro", "duration_seconds": 60}, headers=internal_headers
    ).json()


def _upload(client, headers, lesson, content=MP4, name="clip.mp4", **data):
    return client.post(f"/internal/lessons/{lesson['id']}/video", files={"file": (name, content, "video/mp4")}, data=data, headers=headers)


def test_staff_can_upload_an_mp4_and_the_lesson_points_at_it(client, internal_headers, lesson, video_dir):
    body = _upload(client, internal_headers, lesson).json()
    assert body["video_url"].startswith(f"/media/lesson-{lesson['id']}-") and body["video_url"].endswith(".mp4")
    assert (video_dir / body["video_url"].removeprefix("/media/")).read_bytes() == MP4
    assert not list(video_dir.glob("*.part"))


def test_webm_works_and_the_name_of_the_file_does_not_matter(client, internal_headers, lesson, video_dir):
    body = _upload(client, internal_headers, lesson, WEBM, name="../../etc/passwd").json()
    assert body["video_url"].endswith(".webm")
    assert [p.parent for p in video_dir.iterdir()] == [video_dir]


def test_what_the_file_contains_decides_not_its_name(client, internal_headers, lesson, video_dir):
    assert _upload(client, internal_headers, lesson, b"<html>not a video</html>", name="clip.mp4").status_code == 422
    assert _upload(client, internal_headers, lesson, b"", name="empty.mp4").status_code == 422
    assert list(video_dir.iterdir()) == []


def test_the_browser_can_send_the_length(client, db_session, internal_headers, lesson, video_dir):
    body = _upload(client, internal_headers, lesson, duration_seconds="754").json()
    assert body["duration_seconds"] == 754
    db_session.commit()
    course = db_session.get(Course, db_session.get(Lesson, lesson["id"]).course_id)
    assert course.total_duration == round(754 / 60)  # the catalogue total follows
    assert _upload(client, internal_headers, lesson, duration_seconds="0").status_code == 422


def test_too_big_is_refused_and_leaves_nothing_behind(client, internal_headers, lesson, video_dir, monkeypatch):
    monkeypatch.setattr("app.routers.catalog_admin.MAX_VIDEO_MB", 0)  # any file is too big
    assert _upload(client, internal_headers, lesson).status_code == 413
    assert list(video_dir.iterdir()) == []


def test_a_new_upload_replaces_and_removes_the_old_file(client, internal_headers, lesson, video_dir):
    first = _upload(client, internal_headers, lesson).json()["video_url"]
    second = _upload(client, internal_headers, lesson, WEBM).json()["video_url"]
    assert first != second
    assert [p.name for p in video_dir.iterdir()] == [second.removeprefix("/media/")]


def test_switching_to_an_external_url_or_deleting_the_lesson_cleans_up(client, internal_headers, lesson, video_dir):
    _upload(client, internal_headers, lesson)
    client.patch(f"/internal/lessons/{lesson['id']}", json={"video_url": "https://cdn.example/v.mp4"}, headers=internal_headers)
    assert list(video_dir.iterdir()) == []
    _upload(client, internal_headers, lesson)
    other = client.post(
        f"/internal/courses/{db_course(client, internal_headers, lesson)}/lessons",
        json={"title": "Second", "duration_seconds": 30},
        headers=internal_headers,
    )
    assert other.status_code == 201
    client.delete(f"/internal/lessons/{lesson['id']}", headers=internal_headers)
    assert list(video_dir.iterdir()) == []


def db_course(client, headers, lesson):
    courses = client.get("/internal/courses", headers=headers).json()
    return courses[-1]["id"]


def test_files_that_were_not_uploaded_here_are_never_deleted(client, internal_headers, lesson, video_dir):
    (video_dir / "demo-lesson.webm").write_bytes(b"demo")
    client.patch(f"/internal/lessons/{lesson['id']}", json={"video_url": "/media/demo-lesson.webm"}, headers=internal_headers)
    client.patch(f"/internal/lessons/{lesson['id']}", json={"video_url": None}, headers=internal_headers)
    assert (video_dir / "demo-lesson.webm").exists()


def test_a_customer_can_watch_an_uploaded_video(client, db_session, internal_headers, lesson, video_dir, logged_in_user):
    from app.models import CourseStatus

    url = _upload(client, internal_headers, lesson).json()["video_url"]
    db_session.get(Course, db_session.get(Lesson, lesson["id"]).course_id).status = CourseStatus.live
    db_session.commit()
    _, headers = logged_in_user()
    course_id = db_session.get(Lesson, lesson["id"]).course_id
    link = client.get(f"/courses/{course_id}/lessons/{lesson['id']}", headers=headers).json()["video_url"]
    response = client.get(link)
    assert response.status_code == 200 and response.content == MP4
    assert url not in link


def test_uploads_are_audited_and_closed_to_customers(client, db_session, internal_headers, lesson, video_dir, logged_in_user):
    _upload(client, internal_headers, lesson)
    assert db_session.query(AuditEntry).filter(AuditEntry.action == "lesson.video").count() == 1
    _, headers = logged_in_user()
    assert _upload(client, {}, lesson).status_code == 401
    assert _upload(client, headers, lesson).status_code == 403
