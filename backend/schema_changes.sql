-- FROZEN. Schema changes are now Alembic migrations (backend/migrations/versions); the API applies
-- them on startup and adopts an older database as the "0001" baseline automatically.
--
-- This file is only the history of what was applied by hand BEFORE that, kept so you can see how an
-- old database got to the baseline. Don't add to it: after changing app/models.py run
--   docker compose exec api alembic revision --autogenerate -m "what changed"
-- review the generated file, and commit it.
--
-- 2026-12-02: email verification (new accounts start unverified; everything
-- already in the table came from a trusted export, so it defaults to verified).
-- The auth_tokens table itself is created automatically by create_all.
ALTER TABLE users ADD COLUMN email_verified TINYINT(1) NOT NULL DEFAULT 1;

-- 2026-12-02: checkout — orders bought live are tied to a user; historical
-- imported orders stay NULL.
ALTER TABLE orders
  ADD COLUMN user_id INT NULL,
  ADD INDEX ix_orders_user_id (user_id),
  ADD CONSTRAINT fk_orders_user FOREIGN KEY (user_id) REFERENCES users(id);

-- 2026-12-15: compliance + auth hardening
--   token_version     bumped on password change/reset to log out old sessions
--   terms_*           which Terms/Privacy version was accepted at signup, and when
--   email_reminders   opt-out for renewal reminder emails
--   orders.consent_at when the customer ticked the checkout consent box
--   invoices.status   gains 'cancelled' (customer cancelled an unpaid order)
ALTER TABLE users
  ADD COLUMN token_version INT NOT NULL DEFAULT 0,
  ADD COLUMN terms_accepted_at DATETIME NULL,
  ADD COLUMN terms_version VARCHAR(20) NULL,
  ADD COLUMN email_reminders TINYINT(1) NOT NULL DEFAULT 1;
ALTER TABLE orders ADD COLUMN consent_at DATETIME NULL;
ALTER TABLE invoices MODIFY COLUMN status ENUM('unpaid','paid','mismatched','cancelled') NOT NULL;

-- 2026-12-18: lessons and learning progress. The tables are created automatically on API start
-- (create_all); to fill lessons for an existing database run: docker compose exec api python -m app.lessons
-- lessons(id, course_id -> courses, position, title, summary, duration_seconds, video_url)
-- lesson_progress(id, user_id -> users, lesson_id -> lessons, position_seconds, completed_at, updated_at)

-- 2026-12-18: help — support_tickets(id, user_id -> users NULL, email, subject, message, source, created_at)
-- is created automatically on API start (create_all). Tickets older than 365 days are purged on each new ticket.

-- 2026-12-18: certificates(id, user_id -> users, course_id -> courses, code UNIQUE, name, issued_at,
-- UNIQUE(user_id, course_id)) is created automatically on API start (create_all). Deleted with the account.
