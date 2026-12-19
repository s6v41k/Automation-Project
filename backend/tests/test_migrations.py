from alembic.autogenerate import compare_metadata
from alembic.migration import MigrationContext
from alembic.script import ScriptDirectory
from sqlalchemy import create_engine, inspect, text

import app.models  # noqa: F401  (registers the tables)
from app.database import Base
from app.migrate import _config, upgrade_database


def _engine(tmp_path):
    return create_engine(f"sqlite:///{tmp_path}/migrations.db")


def _head():
    return ScriptDirectory.from_config(_config()).get_current_head()


def _version(engine):
    with engine.connect() as connection:
        return connection.execute(text("SELECT version_num FROM alembic_version")).scalar()


def test_fresh_database_gets_the_full_schema(tmp_path):
    engine = _engine(tmp_path)
    upgrade_database(engine)
    assert set(Base.metadata.tables) <= set(inspect(engine).get_table_names())
    assert _version(engine) == _head()


def test_migrations_match_the_models(tmp_path):
    """Fails when someone changes app/models.py without writing a migration."""
    engine = _engine(tmp_path)
    upgrade_database(engine)
    with engine.connect() as connection:
        diff = compare_metadata(MigrationContext.configure(connection, opts={"compare_type": True}), Base.metadata)
    assert diff == [], f"models and migrations disagree, run: alembic revision --autogenerate\n{diff}"


def test_a_database_from_before_migrations_is_adopted_not_recreated(tmp_path):
    engine = _engine(tmp_path)
    Base.metadata.create_all(engine)  # how the schema used to be made
    with engine.begin() as connection:
        # ...and without what later migrations add, so the upgrade has work to do
        connection.execute(text("ALTER TABLE invoices DROP COLUMN stripe_session_id"))
        connection.execute(text("ALTER TABLE users DROP COLUMN is_staff"))
        connection.execute(text("DROP TABLE audit_log"))
        connection.execute(text("DROP TABLE promo_codes"))
        connection.execute(text("DROP TABLE team_invites"))
        connection.execute(text("DROP TABLE review_reports"))
        connection.execute(text("DROP TABLE favorites"))
        connection.execute(text("DROP TABLE course_views"))
        connection.execute(text("DROP TABLE reviews"))
        connection.execute(text("ALTER TABLE users DROP COLUMN nudged_at"))
        connection.execute(text("ALTER TABLE users DROP COLUMN staff_role"))
        connection.execute(text("ALTER TABLE users DROP COLUMN email_new_courses"))
        connection.execute(text("ALTER TABLE users DROP COLUMN email_course_nudges"))
        connection.execute(text("ALTER TABLE courses DROP COLUMN announced_at"))
        connection.execute(text("ALTER TABLE users DROP COLUMN referral_code"))
        connection.execute(text("ALTER TABLE orders DROP COLUMN referrer_id"))
        connection.execute(text("ALTER TABLE orders DROP COLUMN referral_rewarded_at"))
        for column in ("stripe_payment_intent", "refunded_at", "refund_ref", "refund_amount"):
            connection.execute(text(f"ALTER TABLE invoices DROP COLUMN {column}"))
        connection.execute(text("ALTER TABLE users DROP COLUMN team_owner_id"))
        connection.execute(text("ALTER TABLE orders DROP COLUMN promo_code"))
        connection.execute(text("ALTER TABLE orders DROP COLUMN discount_amount"))
        connection.execute(text("INSERT INTO courses (title, level, status) VALUES ('Kept', 'beginner', 'live')"))
    upgrade_database(engine)
    assert _version(engine) == _head()
    with engine.connect() as connection:
        assert connection.execute(text("SELECT title FROM courses")).scalar() == "Kept"
    assert "stripe_session_id" in {c["name"] for c in inspect(engine).get_columns("invoices")}
    assert "nudged_at" in {c["name"] for c in inspect(engine).get_columns("users")}
    assert "is_staff" in {c["name"] for c in inspect(engine).get_columns("users")}
    assert {"audit_log", "promo_codes", "team_invites", "reviews", "review_reports", "favorites", "course_views"} <= set(inspect(engine).get_table_names())


def test_running_it_twice_changes_nothing(tmp_path):
    engine = _engine(tmp_path)
    upgrade_database(engine)
    upgrade_database(engine)
    assert _version(engine) == _head()
