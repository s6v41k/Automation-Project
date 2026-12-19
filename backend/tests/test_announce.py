from app.models import Course


def _draft(client, internal_headers, title="Brand new course"):
    course = client.post("/internal/courses", json={"title": title, "level": "beginner", "price": 10}, headers=internal_headers).json()
    client.post(f"/internal/courses/{course['id']}/lessons", json={"title": "L", "duration_seconds": 600}, headers=internal_headers)
    return course


def _publish(client, internal_headers, course):
    return client.patch(f"/internal/courses/{course['id']}", json={"status": "live"}, headers=internal_headers)


def test_only_people_who_opted_in_hear_about_a_new_course(client, internal_headers, make_user, no_real_email):
    make_user(email="yes@example.com", email_new_courses=True)
    make_user(email="no@example.com")  # default: off
    make_user(email="unverified@example.com", email_new_courses=True, email_verified=False)
    course = _draft(client, internal_headers)
    response = _publish(client, internal_headers, course)
    assert response.json()["announcing"] is True
    assert [call.args[0] for call in no_real_email.call_args_list] == ["yes@example.com"]
    _to, subject, text = no_real_email.call_args.args[:3]
    assert "Brand new course" in subject and f"/courses/{course['id']}" in text and "/unsubscribe?token=" in text


def test_a_course_is_announced_once_however_often_it_is_republished(client, db_session, internal_headers, make_user, no_real_email):
    make_user(email="yes@example.com", email_new_courses=True)
    course = _draft(client, internal_headers)
    _publish(client, internal_headers, course)
    client.patch(f"/internal/courses/{course['id']}", json={"status": "draft"}, headers=internal_headers)
    again = _publish(client, internal_headers, course)
    assert again.json()["announcing"] is False
    assert no_real_email.call_count == 1
    db_session.expire_all()
    assert db_session.get(Course, course["id"]).announced_at is not None


def test_other_edits_and_drafts_send_nothing(client, internal_headers, make_user, no_real_email):
    make_user(email="yes@example.com", email_new_courses=True)
    course = _draft(client, internal_headers)
    client.patch(f"/internal/courses/{course['id']}", json={"title": "Renamed course"}, headers=internal_headers)
    assert no_real_email.call_count == 0


def test_a_failing_mail_server_does_not_break_publishing(client, internal_headers, make_user, no_real_email):
    import smtplib

    make_user(email="yes@example.com", email_new_courses=True)
    no_real_email.side_effect = smtplib.SMTPException("down")
    course = _draft(client, internal_headers)
    assert _publish(client, internal_headers, course).status_code == 200


def test_the_preference_is_opt_in_and_changes_independently(client, logged_in_user, db_session):
    _user, headers = logged_in_user()
    assert client.get("/me", headers=headers).json()["email_new_courses"] is False
    body = client.patch("/me/preferences", json={"email_new_courses": True}, headers=headers).json()
    assert (body["email_new_courses"], body["email_reminders"]) == (True, True)
    body = client.patch("/me/preferences", json={"email_reminders": False}, headers=headers).json()
    assert (body["email_new_courses"], body["email_reminders"]) == (True, False)
    assert client.get("/me/export", headers=headers).json()["account"]["new_course_emails"] is True


def test_the_unsubscribe_link_stops_both_kinds(client, db_session, make_user):
    from app.security import create_unsubscribe_token

    user = make_user(email="both@example.com", email_new_courses=True, email_course_nudges=True)
    assert client.post("/unsubscribe", json={"token": create_unsubscribe_token(user.id)}).status_code == 200
    db_session.refresh(user)
    assert (user.email_reminders, user.email_new_courses, user.email_course_nudges) == (False, False, False)
