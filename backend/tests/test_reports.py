from datetime import date, datetime, timedelta

from app.models import (
    AuditEntry,
    Course,
    CourseStatus,
    CourseView,
    Invoice,
    InvoiceStatus,
    Order,
    SupportTicket,
)


def _paid(db_session, number, days_ago, net=100.0, vat=21.0, product="monthly", refunded=None, refund_amount=None):
    day = date.today() - timedelta(days=days_ago)
    order = Order(customer_name="Someone Private", email=f"{number}@example.com", product=product, price=net, order_date=day)
    db_session.add(order)
    db_session.flush()
    invoice = Invoice(
        invoice_number=number,
        order_id=order.id,
        invoice_date=day,
        amount=net,
        vat_amount=vat,
        status=InvoiceStatus.paid,
        refunded_at=refunded,
        refund_amount=refund_amount,
    )
    db_session.add(invoice)
    db_session.commit()
    return invoice


def test_the_week_adds_up_and_leaves_old_and_unpaid_invoices_out(client, db_session, internal_headers):
    _paid(db_session, "LC-0001", 2)
    _paid(db_session, "LC-0002", 3, net=50.0, vat=10.5, product="yearly")
    _paid(db_session, "LC-0003", 20)  # too old
    unpaid = _paid(db_session, "LC-0004", 1)
    unpaid.status = InvoiceStatus.unpaid
    db_session.commit()

    data = client.get("/internal/reports/weekly", headers=internal_headers).json()

    assert data["revenue"] == {"invoices": 2, "net": 150.0, "vat": 31.5, "total": 181.5}
    assert data["new_paid_plans"] == {"monthly": 1, "yearly": 1}
    assert data["refunds"] == {"count": 0, "total": 0.0}
    assert data["net_after_refunds"] == 181.5
    assert data["period_end"] == (date.today() - timedelta(days=1)).isoformat()


def test_refunds_in_the_week_are_taken_off(client, db_session, internal_headers):
    _paid(db_session, "LC-0010", 2)
    _paid(db_session, "LC-0011", 5, refunded=datetime.now() - timedelta(days=1), refund_amount=60.5)

    data = client.get("/internal/reports/weekly", headers=internal_headers).json()

    assert data["refunds"] == {"count": 1, "total": 60.5}
    assert data["net_after_refunds"] == round(121 + 121 - 60.5, 2)


def test_top_courses_come_from_views_and_the_report_holds_no_personal_data(client, db_session, internal_headers, make_user):
    popular = Course(title="Webhooks from zero", level="beginner", num_videos=1, total_duration=5, status=CourseStatus.live)
    quiet = Course(title="Quiet course", level="beginner", num_videos=1, total_duration=5, status=CourseStatus.live)
    db_session.add_all([popular, quiet])
    db_session.commit()
    db_session.add_all(
        [
            CourseView(course_id=popular.id, day=date.today() - timedelta(days=1), views=9),
            CourseView(course_id=quiet.id, day=date.today() - timedelta(days=2), views=2),
            CourseView(course_id=quiet.id, day=date.today() - timedelta(days=40), views=500),  # outside the week
        ]
    )
    db_session.add(SupportTicket(email="private@example.com", subject="Help", message="x", created_at=datetime.now() - timedelta(days=1)))
    make_user(email="signup@example.com", terms_accepted_at=datetime.now() - timedelta(days=2))
    db_session.commit()
    _paid(db_session, "LC-0020", 1)

    response = client.get("/internal/reports/weekly", headers=internal_headers)
    data = response.json()

    assert [c["title"] for c in data["top_courses"]] == ["Webhooks from zero", "Quiet course"]
    assert data["top_courses"][0]["views"] == 9
    assert data["top_courses"][1]["views"] == 2
    assert data["new_signups"] == 1
    assert data["support_tickets"] == 1
    for private in ("private@example.com", "signup@example.com", "Someone Private", "LC-0020@example.com"):
        assert private not in response.text


def test_asking_for_the_report_is_written_to_the_audit_log(client, db_session, internal_headers):
    client.get("/internal/reports/weekly", params={"days": 30}, headers=internal_headers)
    db_session.expire_all()
    assert db_session.query(AuditEntry).filter(AuditEntry.action == "report.weekly").count() == 1


def test_only_an_admin_may_read_it(client, logged_in_user, internal_headers):
    assert client.get("/internal/reports/weekly").status_code in (401, 403)
    _, support = logged_in_user(is_staff=True, staff_role="support")
    assert client.get("/internal/reports/weekly", headers=support).status_code == 403
    _, admin = logged_in_user(is_staff=True, staff_role="admin")
    assert client.get("/internal/reports/weekly", headers=admin).status_code == 200
    assert client.get("/internal/reports/weekly", params={"days": 0}, headers=internal_headers).status_code == 422
