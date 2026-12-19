from app.lessons import ensure_lessons
from app.models import Course, CourseStatus, Lesson, LessonProgress, Review, ReviewReport


def _course(db_session, title="Webhooks", status=CourseStatus.live):
    course = Course(title=title, level="beginner", num_videos=3, total_duration=30, status=status)
    db_session.add(course)
    db_session.commit()
    ensure_lessons(db_session)
    db_session.refresh(course)
    return course


def _start(db_session, user, course):
    lesson = db_session.query(Lesson).filter(Lesson.course_id == course.id).first()
    db_session.add(LessonProgress(user_id=user.id, lesson_id=lesson.id, position_seconds=5))
    db_session.commit()


def _review(client, headers, course, rating=5, author="Sam", text="Clear and practical"):
    return client.put(f"/courses/{course.id}/review", json={"rating": rating, "author": author, "text": text}, headers=headers)


# --- writing ----------------------------------------------------------------


def test_someone_who_started_the_course_can_review_it(client, db_session, logged_in_user):
    user, headers = logged_in_user()
    course = _course(db_session)
    _start(db_session, user, course)
    response = _review(client, headers, course)
    assert response.status_code == 200
    assert response.json()["author"] == "Sam"
    assert client.get(f"/me/courses/{course.id}/review", headers=headers).json()["review"]["rating"] == 5


def test_you_must_have_watched_something_first(client, db_session, logged_in_user):
    _, headers = logged_in_user()
    course = _course(db_session)
    assert client.get(f"/me/courses/{course.id}/review", headers=headers).json() == {"can_review": False, "review": None}
    assert _review(client, headers, course).status_code == 403
    assert db_session.query(Review).count() == 0


def test_writing_needs_login(client, db_session):
    course = _course(db_session)
    assert client.put(f"/courses/{course.id}/review", json={"rating": 5, "author": "Sam"}).status_code in (401, 403)


def test_a_second_write_replaces_the_first(client, db_session, logged_in_user):
    user, headers = logged_in_user()
    course = _course(db_session)
    _start(db_session, user, course)
    _review(client, headers, course, rating=2, text="Too fast")
    _review(client, headers, course, rating=4, text="Better on second viewing")
    db_session.expire_all()
    rows = db_session.query(Review).all()
    assert len(rows) == 1 and rows[0].rating == 4 and rows[0].text == "Better on second viewing"


def test_the_review_stays_editable_after_the_plan_lapses(client, db_session, logged_in_user):
    user, headers = logged_in_user()
    course = _course(db_session)
    _start(db_session, user, course)
    _review(client, headers, course)
    user.active = False
    db_session.commit()
    assert _review(client, headers, course, rating=3).status_code == 200


def test_input_is_checked(client, db_session, logged_in_user):
    user, headers = logged_in_user()
    course = _course(db_session)
    _start(db_session, user, course)
    for body in (
        {"rating": 0, "author": "Sam"},
        {"rating": 6, "author": "Sam"},
        {"rating": 5, "author": "S"},
        {"rating": 5, "author": "sam@example.com"},
        {"rating": 5, "author": "Sam", "text": "x" * 1001},
    ):
        assert client.put(f"/courses/{course.id}/review", json=body, headers=headers).status_code == 422, body
    assert db_session.query(Review).count() == 0


def test_blank_text_is_stored_as_nothing_and_names_are_tidied(client, db_session, logged_in_user):
    user, headers = logged_in_user()
    course = _course(db_session)
    _start(db_session, user, course)
    body = _review(client, headers, course, author="  Sam   Q  ", text="   ").json()
    assert body["author"] == "Sam Q" and body["text"] is None


def test_unlisted_courses_cannot_be_reviewed_or_read(client, db_session, logged_in_user):
    _user, headers = logged_in_user()
    draft = _course(db_session, status=CourseStatus.draft)
    assert client.get(f"/courses/{draft.id}/reviews").status_code == 404
    assert _review(client, headers, draft).status_code == 404


def test_writing_is_rate_limited(client, db_session, logged_in_user, monkeypatch):
    monkeypatch.setattr("app.routers.reviews.RATE_LIMIT_REVIEW", (2, 3600))
    user, headers = logged_in_user()
    course = _course(db_session)
    _start(db_session, user, course)
    assert _review(client, headers, course).status_code == 200
    assert _review(client, headers, course).status_code == 200
    assert _review(client, headers, course).status_code == 429


def test_you_can_withdraw_your_review(client, db_session, logged_in_user):
    user, headers = logged_in_user()
    course = _course(db_session)
    _start(db_session, user, course)
    _review(client, headers, course)
    assert client.delete(f"/courses/{course.id}/review", headers=headers).status_code == 204
    assert client.delete(f"/courses/{course.id}/review", headers=headers).status_code == 404
    assert db_session.query(Review).count() == 0


# --- reading ----------------------------------------------------------------


def test_reviews_are_public_with_average_and_histogram(client, db_session, make_user):
    course = _course(db_session)
    for index, rating in enumerate((5, 5, 4, 1)):
        user = make_user(email=f"r{index}@example.com")
        db_session.add(Review(user_id=user.id, course_id=course.id, rating=rating, author=f"Person {index}"))
    db_session.commit()
    body = client.get(f"/courses/{course.id}/reviews").json()
    assert body["count"] == 4 and body["average"] == 3.8
    assert body["histogram"] == {"5": 2, "4": 1, "3": 0, "2": 0, "1": 1}
    assert len(body["items"]) == 4
    assert "user_id" not in body["items"][0] and "email" not in str(body)
    assert len(client.get(f"/courses/{course.id}/reviews?limit=2&offset=3").json()["items"]) == 1


def test_a_course_without_reviews_has_no_average(client, db_session):
    course = _course(db_session)
    body = client.get(f"/courses/{course.id}/reviews").json()
    assert body["average"] is None and body["count"] == 0 and body["items"] == []


def test_the_catalogue_carries_the_ratings(client, db_session, make_user):
    rated = _course(db_session, "Rated")
    plain = _course(db_session, "Plain")
    for index, rating in enumerate((4, 5)):
        user = make_user(email=f"c{index}@example.com")
        db_session.add(Review(user_id=user.id, course_id=rated.id, rating=rating, author="Someone"))
    db_session.commit()
    by_title = {c["title"]: c for c in client.get("/courses").json()}
    assert (by_title["Rated"]["rating_average"], by_title["Rated"]["rating_count"]) == (4.5, 2)
    assert (by_title["Plain"]["rating_average"], by_title["Plain"]["rating_count"]) == (None, 0)
    assert client.get(f"/courses/{rated.id}").json()["rating_count"] == 2
    assert client.get(f"/courses/{plain.id}").json()["rating_average"] is None


# --- privacy ----------------------------------------------------------------


def test_reviews_are_in_the_export_and_erased_with_the_account(client, db_session, logged_in_user):
    user, headers = logged_in_user()
    course = _course(db_session)
    _start(db_session, user, course)
    _review(client, headers, course)
    export = client.get("/me/export", headers=headers).json()
    assert export["reviews"][0]["name_shown"] == "Sam" and export["reviews"][0]["rating"] == 5
    assert client.post("/me/delete", json={"password": "correct-password"}, headers=headers).status_code == 200
    db_session.expire_all()
    assert db_session.query(Review).count() == 0


# --- moderation -------------------------------------------------------------


def test_staff_can_list_and_remove_reviews_and_it_is_audited(client, db_session, make_user, internal_headers):
    from app.models import AuditEntry

    course = _course(db_session)
    user = make_user(email="spam@example.com")
    review = Review(user_id=user.id, course_id=course.id, rating=1, author="Spammer", text="buy now")
    db_session.add(review)
    db_session.commit()
    page = client.get("/internal/reviews", headers=internal_headers).json()
    assert page["total"] == 1 and page["items"][0]["course_title"] == "Webhooks"
    assert client.delete(f"/internal/reviews/{review.id}", headers=internal_headers).status_code == 204
    assert client.delete(f"/internal/reviews/{review.id}", headers=internal_headers).status_code == 404
    assert db_session.query(Review).count() == 0
    assert db_session.query(AuditEntry).filter(AuditEntry.action == "review.remove").count() == 1


def test_moderation_is_closed_to_the_public_and_to_customers(client, logged_in_user):
    _, headers = logged_in_user()
    assert client.get("/internal/reviews").status_code == 401
    assert client.get("/internal/reviews", headers=headers).status_code == 403


# --- reports ----------------------------------------------------------------


def _someone_elses_review(db_session, make_user, course, email="other@example.com"):
    author = make_user(email=email)
    review = Review(user_id=author.id, course_id=course.id, rating=1, author="Other", text="rubbish")
    db_session.add(review)
    db_session.commit()
    return author, review


def _report(client, headers, review, reason="spam"):
    return client.post(f"/reviews/{review.id}/report", json={"reason": reason}, headers=headers)


def test_a_customer_can_report_a_review_once(client, db_session, logged_in_user, make_user):
    course = _course(db_session)
    _, review = _someone_elses_review(db_session, make_user, course)
    _, headers = logged_in_user()
    assert _report(client, headers, review).status_code == 204
    assert _report(client, headers, review, "abuse").status_code == 204  # again: harmless, not counted twice
    assert db_session.query(ReviewReport).count() == 1


def test_reporting_needs_login_a_real_review_and_a_known_reason(client, db_session, logged_in_user, make_user):
    course = _course(db_session)
    _, review = _someone_elses_review(db_session, make_user, course)
    _, headers = logged_in_user()
    assert client.post(f"/reviews/{review.id}/report", json={"reason": "spam"}).status_code in (401, 403)
    assert client.post("/reviews/9999/report", json={"reason": "spam"}, headers=headers).status_code == 404
    assert _report(client, headers, review, "because").status_code == 422
    assert db_session.query(ReviewReport).count() == 0


def test_you_cannot_report_your_own_review(client, db_session, logged_in_user):
    user, headers = logged_in_user()
    course = _course(db_session)
    _start(db_session, user, course)
    mine = client.put(f"/courses/{course.id}/review", json={"rating": 5, "author": "Sam"}, headers=headers).json()
    assert client.post(f"/reviews/{mine['id']}/report", json={"reason": "spam"}, headers=headers).status_code == 400


def test_staff_see_reports_and_can_filter_dismiss_or_remove(client, db_session, make_user, logged_in_user, internal_headers):
    from app.models import AuditEntry

    course = _course(db_session)
    _, flagged = _someone_elses_review(db_session, make_user, course, "a@example.com")
    _someone_elses_review(db_session, make_user, course, "b@example.com")
    for index, reason in enumerate(("spam", "abuse")):
        _, headers = logged_in_user(email=f"reporter{index}@example.com")
        _report(client, headers, flagged, reason)
    page = client.get("/internal/reviews", headers=internal_headers).json()
    assert page["total"] == 2 and page["reported"] == 1
    only = client.get("/internal/reviews?reported_only=true", headers=internal_headers).json()
    assert only["total"] == 1 and only["items"][0]["reports"] == 2 and only["items"][0]["reasons"] == ["abuse", "spam"]

    assert client.post(f"/internal/reviews/{flagged.id}/dismiss-reports", headers=internal_headers).status_code == 204
    assert client.get("/internal/reviews", headers=internal_headers).json()["reported"] == 0
    assert db_session.query(Review).count() == 2  # still there
    assert db_session.query(AuditEntry).filter(AuditEntry.action == "review.dismiss_reports").count() == 1

    _, headers = logged_in_user(email="late@example.com")
    _report(client, headers, flagged)
    assert client.delete(f"/internal/reviews/{flagged.id}", headers=internal_headers).status_code == 204
    assert db_session.query(ReviewReport).count() == 0  # went with the review
    assert client.post("/internal/reviews/9999/dismiss-reports", headers=internal_headers).status_code == 404


def test_deleting_accounts_cleans_up_reports(client, db_session, logged_in_user, make_user):
    course = _course(db_session)
    _, other_review = _someone_elses_review(db_session, make_user, course)
    _reporter, reporter_headers = logged_in_user(email="reporter@example.com")
    _report(client, reporter_headers, other_review)
    # the person who reported leaves: their report goes, the review stays
    assert client.post("/me/delete", json={"password": "correct-password"}, headers=reporter_headers).status_code == 200
    assert db_session.query(ReviewReport).count() == 0 and db_session.query(Review).count() == 1

    # an author leaves: their review and the reports about it go
    author, author_headers = logged_in_user(email="author@example.com")
    _start(db_session, author, course)
    mine = client.put(f"/courses/{course.id}/review", json={"rating": 2, "author": "Au"}, headers=author_headers).json()
    _, flagger_headers = logged_in_user(email="flagger@example.com")
    client.post(f"/reviews/{mine['id']}/report", json={"reason": "spam"}, headers=flagger_headers)
    db_session.commit()
    assert db_session.query(ReviewReport).count() == 1
    assert client.post("/me/delete", json={"password": "correct-password"}, headers=author_headers).status_code == 200
    db_session.expire_all()
    assert db_session.query(ReviewReport).count() == 0 and db_session.query(Review).count() == 1
