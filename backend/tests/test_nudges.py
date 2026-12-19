from datetime import date, timedelta

import pytest

from app.lessons import ensure_lessons
from app.models import AuditEntry, Course, CourseStatus, Lesson, LessonProgress, utcnow_naive

FUTURE = date.today() + timedelta(days=100)


def _course(db_session, title="Webhooks from zero", status=CourseStatus.live):
    course = Course(title=title, level="beginner", num_videos=4, total_duration=40, status=status)
    db_session.add(course)
    db_session.commit()
    ensure_lessons(db_session)
    db_session.refresh(course)
    return course


def _customer(make_user, **overrides):
    overrides.setdefault("email_course_nudges", True)
    return make_user(end_date=FUTURE, **overrides)


def _progress(db_session, user, course, days_ago, done=1):
    """`done` lessons finished; the last of them touched `days_ago` days back."""
    lessons = db_session.query(Lesson).filter(Lesson.course_id == course.id).order_by(Lesson.position).all()
    touched = utcnow_naive() - timedelta(days=days_ago)
    for index, lesson in enumerate(lessons[:done]):
        db_session.add(
            LessonProgress(user_id=user.id, lesson_id=lesson.id, position_seconds=5, completed_at=touched, updated_at=touched)
        )
    db_session.commit()


def _run(client, headers, **params):
    return client.post("/internal/reminders/continue", params=params, headers=headers)


@pytest.fixture()
def course(db_session):
    return _course(db_session)


def test_a_customer_who_stopped_a_week_ago_gets_a_nudge(client, db_session, make_user, course, internal_headers, no_real_email):
    user = _customer(make_user)
    _progress(db_session, user, course, days_ago=8)
    body = _run(client, internal_headers).json()
    assert body["sent"] == 1 and body["failed"] == 0
    assert body["items"][0] == {"user_id": user.id, "email": user.email, "course_title": course.title, "completed": 1, "total": 4}
    _, args, _ = no_real_email.mock_calls[0]
    to, subject, text = args[:3]
    assert to == user.email and course.title in subject
    first_open = db_session.query(Lesson).filter(Lesson.course_id == course.id).order_by(Lesson.position).all()[1]
    assert f"/courses/{course.id}/learn/{first_open.id}" in text  # straight to the next unfinished lesson
    assert "/unsubscribe?token=" in text and "1 of 4 lessons" in text


def test_a_dry_run_only_lists_and_sends_nothing(client, db_session, make_user, course, internal_headers, no_real_email):
    user = _customer(make_user)
    _progress(db_session, user, course, days_ago=10)
    body = _run(client, internal_headers, dry_run="true").json()
    assert body["sent"] == 0 and len(body["items"]) == 1
    no_real_email.assert_not_called()
    db_session.refresh(user)
    assert user.nudged_at is None
    assert db_session.query(AuditEntry).filter(AuditEntry.action == "reminders.continue").count() == 0


def test_nobody_is_nudged_twice_within_the_cooldown(client, db_session, make_user, course, internal_headers, no_real_email):
    user = _customer(make_user)
    _progress(db_session, user, course, days_ago=9)
    assert _run(client, internal_headers).json()["sent"] == 1
    assert _run(client, internal_headers).json()["sent"] == 0
    db_session.refresh(user)
    user.nudged_at = utcnow_naive() - timedelta(days=30)
    db_session.commit()
    assert _run(client, internal_headers).json()["sent"] == 1
    assert no_real_email.call_count == 2


def test_the_idle_window_is_respected(client, db_session, make_user, course, internal_headers):
    recent = _customer(make_user)
    abandoned = _customer(make_user)
    _progress(db_session, recent, course, days_ago=2)
    _progress(db_session, abandoned, course, days_ago=90)
    assert _run(client, internal_headers, dry_run="true").json()["items"] == []
    assert len(_run(client, internal_headers, dry_run="true", idle_days=1).json()["items"]) == 1  # only `recent`


def test_only_unfinished_courses_count(client, db_session, make_user, course, internal_headers):
    user = _customer(make_user)
    _progress(db_session, user, course, days_ago=10, done=4)  # all four lessons done
    assert _run(client, internal_headers, dry_run="true").json()["items"] == []


@pytest.mark.parametrize(
    "overrides",
    [
        {"email_course_nudges": False},
        {"active": False},
        {"email_verified": False},
        {"end_date": date.today() - timedelta(days=1)},
        {"end_date": None},
    ],
)
def test_people_who_should_not_be_emailed_are_skipped(client, db_session, make_user, course, internal_headers, no_real_email, overrides):
    user = _customer(make_user)
    for key, value in overrides.items():
        setattr(user, key, value)
    db_session.commit()
    _progress(db_session, user, course, days_ago=10)
    assert _run(client, internal_headers).json()["sent"] == 0
    no_real_email.assert_not_called()


def test_unlisted_courses_are_skipped(client, db_session, make_user, internal_headers):
    draft = _course(db_session, status=CourseStatus.draft)
    user = _customer(make_user)
    _progress(db_session, user, draft, days_ago=10)
    assert _run(client, internal_headers, dry_run="true").json()["items"] == []


def test_one_email_per_customer_about_the_course_they_touched_last(client, db_session, make_user, course, internal_headers, no_real_email):
    other = _course(db_session, "REST APIs")
    user = _customer(make_user)
    _progress(db_session, user, course, days_ago=20)
    _progress(db_session, user, other, days_ago=9)
    body = _run(client, internal_headers).json()
    assert [i["course_title"] for i in body["items"]] == ["REST APIs"]
    assert no_real_email.call_count == 1


def test_a_failed_send_is_retried_next_time(client, db_session, make_user, course, internal_headers, no_real_email):
    import smtplib

    user = _customer(make_user)
    _progress(db_session, user, course, days_ago=10)
    no_real_email.side_effect = smtplib.SMTPException("down")
    body = _run(client, internal_headers).json()
    assert (body["sent"], body["failed"]) == (0, 1)
    db_session.refresh(user)
    assert user.nudged_at is None
    no_real_email.side_effect = None
    assert _run(client, internal_headers).json()["sent"] == 1


def test_a_run_is_audited(client, db_session, make_user, course, internal_headers, no_real_email):
    user = _customer(make_user)
    _progress(db_session, user, course, days_ago=10)
    _run(client, internal_headers)
    entry = db_session.query(AuditEntry).filter(AuditEntry.action == "reminders.continue").one()
    assert entry.actor == "automation" and "sent 1" in entry.detail


def test_only_staff_or_the_automation_can_run_it(client, logged_in_user):
    _, headers = logged_in_user()
    assert client.post("/internal/reminders/continue").status_code == 401
    assert client.post("/internal/reminders/continue", headers=headers).status_code == 403


def test_finishing_a_course_emails_the_certificate(client, db_session, logged_in_user, no_real_email):
    from app.models import Certificate

    course = _course(db_session)
    user, headers = logged_in_user()
    for lesson in db_session.query(Lesson).filter(Lesson.course_id == course.id):
        client.put(f"/lessons/{lesson.id}/progress", json={"position_seconds": 5, "completed": True}, headers=headers)
    no_real_email.reset_mock()
    assert client.post(f"/courses/{course.id}/certificate", json={"name": "Anna de Vries"}, headers=headers).status_code == 201
    code = db_session.query(Certificate).one().code
    to, subject, text = no_real_email.call_args.args[:3]
    assert to == user.email and course.title in subject and code in text
    assert no_real_email.call_args.kwargs["attachments"][0][0] == f"certificate-{code}.pdf"
    no_real_email.reset_mock()
    client.post(f"/courses/{course.id}/certificate", json={"name": "Anna de Vries"}, headers=headers)  # again
    no_real_email.assert_not_called()  # no second email for the same certificate




def test_nudges_are_off_until_the_customer_switches_them_on(client, db_session, make_user, course, internal_headers):
    user = make_user(end_date=FUTURE)  # a brand-new account: reminders on, nudges not
    assert (user.email_reminders, user.email_course_nudges) == (True, False)
    _progress(db_session, user, course, days_ago=10)
    assert _run(client, internal_headers, dry_run="true").json()["items"] == []
