from unittest.mock import patch

from app import email as mail


def _sent(fn, *args, **kwargs):
    with patch("app.email.send_email") as send:
        fn(*args, **kwargs)
    return send.call_args


def test_every_email_carries_english_dutch_and_french_in_one_message():
    call = _sent(mail.send_login_otp_email, "a@example.com", "123456")
    to, subject, body = call.args
    assert to == "a@example.com"
    assert subject.count(" / ") == 2 and "login code" in subject and "inlogcode" in subject and "code de connexion" in subject
    for heading in ("===== English =====", "===== Nederlands =====", "===== Français ====="):
        assert heading in body
    assert body.count("123456") == 3  # the code is in each language's section, so nobody has to scroll


def test_links_and_attachments_survive_the_three_languages():
    call = _sent(mail.send_order_confirmation_email, "a@example.com", "2026-0001", "monthly", 15.0, 3.15, b"%PDF")
    body = call.args[2]
    assert body.count("2026-0001") >= 6
    assert "maandelijks" in body and "mensuel" in body and "monthly" in body
    assert call.kwargs["attachments"][0][0] == "invoice-2026-0001.pdf"
    assert "attached" in body and "bijlage" in body and "jointe" in body


def test_no_attachment_means_no_attachment_sentence_in_any_language():
    call = _sent(mail.send_order_confirmation_email, "a@example.com", "2026-0002", "yearly", 149.0, 31.29, None)
    body = call.args[2]
    assert call.kwargs["attachments"] is None
    assert "attached" not in body and "bijlage" not in body and "jointe" not in body


def test_unsubscribe_link_is_repeated_per_language():
    call = _sent(mail.send_new_course_email, "a@example.com", "Flows 101", "beginner", 95, "http://x/c/1", "http://x/unsub?token=t")
    body = call.args[2]
    assert body.count("http://x/unsub?token=t") == 3 and body.count("http://x/c/1") == 3
    assert "beginners" in body and "débutant" in body
