from app.lessons import ensure_lessons
from app.models import Certificate, Course, CourseStatus, Lesson


def _course(db_session, videos=3, title="Webhooks from zero"):
    course = Course(title=title, level="beginner", num_videos=videos, total_duration=45, status=CourseStatus.live)
    db_session.add(course)
    db_session.commit()
    ensure_lessons(db_session)
    db_session.refresh(course)
    return course


def _finish(client, db_session, headers, course, how_many=None):
    lessons = db_session.query(Lesson).filter(Lesson.course_id == course.id).order_by(Lesson.position).all()
    for lesson in lessons[:how_many]:
        resp = client.put(
            f"/lessons/{lesson.id}/progress", json={"position_seconds": 5, "completed": True}, headers=headers
        )
        assert resp.status_code == 200


def _claim(client, headers, course, name="Anna de Vries"):
    return client.post(f"/courses/{course.id}/certificate", json={"name": name}, headers=headers)


def test_cannot_claim_before_finishing(client, db_session, logged_in_user):
    course = _course(db_session, videos=3)
    _user, headers = logged_in_user()
    _finish(client, db_session, headers, course, how_many=2)

    resp = _claim(client, headers, course)

    assert resp.status_code == 409
    assert "2 of 3" in resp.json()["detail"]
    assert db_session.query(Certificate).count() == 0


def test_claim_after_finishing_issues_a_certificate(client, db_session, logged_in_user):
    course = _course(db_session)
    _user, headers = logged_in_user()
    _finish(client, db_session, headers, course)

    resp = _claim(client, headers, course, name="  Anna   de Vries ")

    assert resp.status_code == 201
    body = resp.json()
    assert body["name"] == "Anna de Vries"  # whitespace tidied
    assert body["course_title"] == "Webhooks from zero"
    assert len(body["code"]) == 19 and body["code"].count("-") == 3
    assert body["url"].endswith(f"/certificates/{body['code']}")


def test_claiming_twice_returns_the_same_certificate(client, db_session, logged_in_user):
    course = _course(db_session)
    _user, headers = logged_in_user()
    _finish(client, db_session, headers, course)

    first = _claim(client, headers, course, name="Anna de Vries")
    second = _claim(client, headers, course, name="Someone Else")

    assert second.status_code == 200
    assert second.json()["code"] == first.json()["code"]
    assert second.json()["name"] == "Anna de Vries"
    assert db_session.query(Certificate).count() == 1


def test_name_is_validated(client, db_session, logged_in_user):
    course = _course(db_session)
    _user, headers = logged_in_user()
    _finish(client, db_session, headers, course)
    for bad in ("", "A", "x" * 81, "Anna\x00 Bad", "   "):
        assert _claim(client, headers, course, name=bad).status_code == 422, repr(bad)
    assert db_session.query(Certificate).count() == 0


def test_claim_needs_login_and_a_live_course(client, db_session, logged_in_user):
    course = _course(db_session)
    assert client.post(f"/courses/{course.id}/certificate", json={"name": "Anna"}).status_code == 401
    draft = _course(db_session, title="Draft")
    draft.status = CourseStatus.draft
    db_session.commit()
    _user, headers = logged_in_user()
    assert _claim(client, headers, draft).status_code == 404


def test_other_peoples_progress_does_not_count(client, db_session, logged_in_user):
    course = _course(db_session)
    _a, headers_a = logged_in_user()
    _finish(client, db_session, headers_a, course)
    _b, headers_b = logged_in_user()
    assert _claim(client, headers_b, course).status_code == 409


def test_list_my_certificates(client, db_session, logged_in_user):
    course = _course(db_session)
    _user, headers = logged_in_user()
    assert client.get("/me/certificates", headers=headers).json() == []
    _finish(client, db_session, headers, course)
    code = _claim(client, headers, course).json()["code"]
    (item,) = client.get("/me/certificates", headers=headers).json()
    assert item["code"] == code


def test_owner_downloads_the_pdf_with_the_details(client, db_session, logged_in_user):
    course = _course(db_session, videos=3, title="Webhooks from zero")
    _user, headers = logged_in_user()
    _finish(client, db_session, headers, course)
    cert = _claim(client, headers, course, name="Anna de Vries").json()

    resp = client.get(f"/me/certificates/{cert['code']}/pdf", headers=headers)

    assert resp.status_code == 200
    assert resp.headers["content-type"] == "application/pdf"
    assert resp.headers["content-disposition"] == f'attachment; filename="certificate-{cert["code"]}.pdf"'
    assert resp.content.startswith(b"%PDF") and resp.content.rstrip().endswith(b"%%EOF")
    for expected in ("Anna de Vries", "Webhooks from zero", cert["code"], "3 lessons"):
        assert expected.encode() in resp.content, expected


def test_pdf_is_owner_only(client, db_session, logged_in_user):
    course = _course(db_session)
    _owner, owner_headers = logged_in_user()
    _finish(client, db_session, owner_headers, course)
    code = _claim(client, owner_headers, course).json()["code"]
    _other, other_headers = logged_in_user()
    assert client.get(f"/me/certificates/{code}/pdf", headers=other_headers).status_code == 404
    assert client.get(f"/me/certificates/{code}/pdf").status_code == 401


def test_unusual_characters_dont_break_the_pdf(client, db_session, logged_in_user):
    course = _course(db_session, title="Zażółć gęślą jaźń \u682a\u5f0f\u4f1a\u793e" * 3)
    _user, headers = logged_in_user()
    _finish(client, db_session, headers, course)
    code = _claim(client, headers, course, name="Zażółć Ünïcode \u682a\u5f0f").json()["code"]
    resp = client.get(f"/me/certificates/{code}/pdf", headers=headers)
    assert resp.status_code == 200 and resp.content.startswith(b"%PDF")


def test_anyone_with_the_code_can_verify_it(client, db_session, logged_in_user):
    course = _course(db_session)
    _user, headers = logged_in_user()
    _finish(client, db_session, headers, course)
    code = _claim(client, headers, course, name="Anna de Vries").json()["code"]

    resp = client.get(f"/certificates/{code}")  # no login
    assert resp.status_code == 200
    body = resp.json()
    assert body["name"] == "Anna de Vries" and body["course_title"] == "Webhooks from zero"
    assert set(body) == {"name", "course_title", "issued_at"}  # nothing about the account
    assert client.get(f"/certificates/{code.lower()}").status_code == 200  # codes are typed by hand


def test_unknown_code_is_404_and_lookups_are_rate_limited(client):
    assert client.get("/certificates/0000-0000-0000-0000").status_code == 404
    codes = [client.get("/certificates/AAAA-BBBB-CCCC-DDDD").status_code for _ in range(70)]
    assert 429 in codes


def test_certificates_are_exported_and_erased_with_the_account(client, db_session, logged_in_user):
    course = _course(db_session)
    _user, headers = logged_in_user()
    _finish(client, db_session, headers, course)
    code = _claim(client, headers, course, name="Anna de Vries").json()["code"]

    export = client.get("/me/export", headers=headers).json()
    assert export["certificates"][0]["code"] == code
    assert export["certificates"][0]["name_on_certificate"] == "Anna de Vries"

    assert client.post("/me/delete", json={"password": "correct-password"}, headers=headers).status_code == 200
    db_session.expire_all()
    assert db_session.query(Certificate).count() == 0
    assert client.get(f"/certificates/{code}").status_code == 404
