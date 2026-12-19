from app.models import Course, CourseStatus, Favorite


def _course(db_session, title, level="beginner", status=CourseStatus.live):
    course = Course(title=title, level=level, num_videos=3, total_duration=30, status=status)
    db_session.add(course)
    db_session.commit()
    return course


def test_related_prefers_shared_topic_words_and_the_same_level(client, db_session):
    base = _course(db_session, "n8n error handling", "intermediate")
    close = _course(db_session, "n8n sub-workflows", "intermediate")  # same level + "n8n"
    topic = _course(db_session, "Advanced n8n agents", "advanced")  # shares "n8n"
    level_only = _course(db_session, "Cron jobs", "intermediate")  # same level
    _course(db_session, "Unrelated cooking", "advanced")
    ids = [c["id"] for c in client.get(f"/courses/{base.id}/related").json()]
    assert ids[0] == close.id
    assert set(ids) == {close.id, topic.id, level_only.id}
    assert base.id not in ids


def test_unlisted_courses_never_show_and_the_course_itself_must_be_live(client, db_session):
    base = _course(db_session, "Webhooks")
    _course(db_session, "Webhooks draft", status=CourseStatus.draft)
    assert client.get(f"/courses/{base.id}/related").json() == []
    draft = _course(db_session, "Hidden", status=CourseStatus.draft)
    assert client.get(f"/courses/{draft.id}/related").status_code == 404


def test_what_people_saved_together_lifts_a_course(client, db_session, make_user):
    base = _course(db_session, "Alpha", "advanced")
    plain = _course(db_session, "Bravo", "beginner")
    liked = _course(db_session, "Charlie", "beginner")
    _course(db_session, "Delta", "beginner")
    for index in range(3):
        user = make_user(email=f"fan{index}@example.com")
        db_session.add_all([Favorite(user_id=user.id, course_id=base.id), Favorite(user_id=user.id, course_id=liked.id)])
    db_session.commit()
    ids = [c["id"] for c in client.get(f"/courses/{base.id}/related").json()]
    assert ids[0] == liked.id and plain.id in ids


def test_related_carries_ratings_and_views_like_the_catalogue(client, db_session):
    base = _course(db_session, "One")
    other = _course(db_session, "Two")
    row = client.get(f"/courses/{base.id}/related").json()[0]
    assert row["id"] == other.id and row["rating_count"] == 0 and row["view_count"] == 0
