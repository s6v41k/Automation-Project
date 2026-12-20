# LoopCasts

LoopCasts BV is a fictional company for a university Automation Tools course
project. It used to run a PHP course-platform with a members area that had a
SQL-injection vulnerability (raw string concatenation in the login query) and
MD5 password hashing — see `starting-point/LoopCasts/` for the original
materials. This repo rebuilds it as a proper product:

- a Vue 3 course-platform frontend (catalog, auth with email verification +
  2FA, checkout, account/billing, an internal ops dashboard),
- a secure Python (FastAPI) backend,
- an n8n-driven subscription-lifecycle automation (renewal reminders,
  AI-assisted payment matching with a human-in-the-loop email approval step,
  lapsed-account deactivation) — the graded deliverable,
- an MCP server exposing the same ops operations as AI-callable tools,
- Prometheus + Grafana observability over both the automation and the
  underlying business data, plus Alertmanager closing the loop: a metric
  breach (too many unmatched payments, too many lapsed accounts) triggers
  the automation on demand instead of just showing up on a dashboard.

## Running locally

1. `cp .env.example .env` and fill in real values. `JWT_SECRET` must be at
   least 32 characters and `INTERNAL_API_KEY` at least 16 (the API refuses to
   start otherwise) — `openssl rand -hex 32` makes a good one. SMTP/mail
   settings can stay as-is: Mailpit catches everything in dev, no real email
   is ever sent. `PAYMENT_IBAN` is an example account; replace it.
2. `docker compose up -d --build`
3. `scripts/seed_db.sh` to load real sample data from `starting-point/`
   (~1900 users, so this takes a few minutes — it's hashing every password
   with bcrypt).

| Service                      | URL                                      |
|-------------------------------|-------------------------------------------|
| Frontend                     | http://localhost:5173                     |
| Backend API                  | http://localhost:8000 (docs at `/docs`)   |
| Ops dashboard                 | http://localhost:5173/admin (staff login, see "Staff access") |
| MySQL                         | localhost:3307 (host-side port, to avoid clashing with a local MySQL install; containers talk to `mysql:3306` internally) |
| Mailpit (mail catcher UI)     | http://localhost:8025                     |
| Adminer (database in the browser, opt-in) | http://localhost:8081 after `docker compose --profile tools up -d adminer`; server `mysql`, login `DB_USER` / `DB_PASSWORD` from `.env`. Local only. For MySQL Workbench: new connection, host `127.0.0.1`, port **3307** (not 3306, that is a MySQL installed on your own machine), user `DB_USER`. |
| n8n                           | http://localhost:5678                     |
| MCP server                    | http://localhost:3333/mcp (Streamable HTTP) |
| Prometheus                    | http://localhost:9090                     |
| Alertmanager                  | http://localhost:9093                     |
| Grafana                       | http://localhost:3000 (`admin`/`admin`)   |

To reset everything and reseed from scratch: `scripts/reset_env.sh` (wipes
all containers/volumes first — destructive, local dev only).

### Production-style run

The normal `docker compose up` is the development setup (live reload, every port open). For a
run that behaves like a deployment:

```bash
docker compose down
docker compose -f docker-compose.yml -f docker-compose.prod.yml up -d --build
```

Then open <http://localhost> (port 80). What's different:

- The site is a built bundle served by Caddy, with the API under `/api` on the same address, so
  there is no CORS and no port 5173/8000. Security headers (CSP, no framing, no sniffing) are set,
  built files are cached for a year, and `/api/metrics` and `/api/docs` are not reachable from outside
  (Prometheus still reads the metrics inside the Docker network).
- The API runs from the image without auto-reload, behind the proxy (`--proxy-headers`, so rate limits
  see the visitor's address). MySQL and the API have no published ports.
- Grafana, n8n, Mailpit, Prometheus and the MCP server listen on this computer only
  (`127.0.0.1`). Grafana has no anonymous access and takes its admin password from
  `GRAFANA_ADMIN_PASSWORD`. Grafana only reads that variable when its data is first created, so on a
  machine that already has the data run: `docker compose exec grafana sh -c 'grafana cli admin
  reset-admin-password "$GF_SECURITY_ADMIN_PASSWORD"'`.
- Set `PUBLIC_URL` (emails and certificate QR codes use it) and `SITE_ADDRESS` in `.env`:
  `:80` is plain http, `localhost` is https with a local certificate (the browser warns once), and a real
  domain such as `shop.example.com` gets a real certificate automatically (ports 80 and 443 must
  reach this machine). Nothing else has to change when a domain exists.
- Mailpit is still the mail server (nothing leaves the machine). Point `SMTP_HOST`/`SMTP_PORT` at a real
  provider to send real emails.

## Architecture

```
frontend (Vue 3)  --->  backend (FastAPI + MySQL)  <---  n8n workflows ---> Mailpit (SMTP)
       |                        ^   ^
       |                        |   |
  ops dashboard ----------------+   +---- MCP server <--- AI client (Claude, etc.)
       |
       v
   Prometheus <--- /metrics
       |                 \
       v                  v
    Grafana           Alertmanager --- alert fires on a threshold breach ---> n8n webhook
 (Ops automation +                     (runs subscription-lifecycle on demand,
  Business Overview                     instead of waiting for its daily schedule)
  dashboards; the
  latter queries
  MySQL directly)
```

The backend is the single source of truth. n8n, the ops dashboard, and the
MCP server are three different front doors onto the same `/internal/*`
endpoints — they don't duplicate any business logic.

## What's in the backend

- **Auth**: register (terms acceptance required and recorded; email
  verification required before first login), two-factor login (password,
  then a one-time code emailed separately), forgot/reset password, change
  password, resend verification/OTP. Server-side password policy;
  registration and login don't reveal which emails have accounts; rate
  limits count failures only; changing/resetting a password ends every other
  session. Lapsed accounts can still log in (to renew, export or delete).
- **Your data**: `GET /me/export` (everything we hold, as JSON),
  `POST /me/delete` (erases the account; invoices are kept, detached, as
  accounting law requires), reminder-email preference and a one-click
  unsubscribe link.
- **Catalog**: courses, course detail.
- **Learning**: every course has lessons (generated from its video count and
  length by `python -m app.lessons`, idempotent; replace titles and `video_url`
  with real content). The lesson list is public, the video and progress
  endpoints need an *active* plan. The player saves the position every 10 s,
  resumes where you stopped, marks a lesson done at 90 % watched, and the
  account page lists courses to continue. Progress is in the data export and
  erased with the account.
- **Video protection**: a lesson's `video_url` never reaches the browser. The
  API gives the player a signed link (`/lessons/<id>/video?token=…`, valid 4 h,
  for that lesson only) and re-checks the plan and the course on every request,
  so a lapsed plan or a retired course stops playback and a copied link is
  worthless after a few hours. `video_url` is either `/media/<file>` (a file in
  `backend/videos/`, or `VIDEO_DIR` in production, streamed by the API with
  seeking support; `demo-lesson.webm` is a 16 s placeholder clip, our own
  animation, used by every generated lesson) or an `https://` URL (the API
  redirects to it; the address is only as private as that host, so for real
  protection use a CDN link that is itself private). Uploading files through
  the dashboard isn't built: copy files into the folder and enter `/media/<file>`.
- **Help**: `GET /faq?lang=nl|fr` (English by default; Dutch and French texts in `app/knowledge_i18n.py`, numbers still read from the config; the `/help` page; also the assistant's only source,
  built from the config so prices and periods can't drift), `POST
  /assistant/message` and `POST /support/tickets`. The assistant is the
  `support-assistant` n8n workflow (Gemini): the API sends it the question,
  chat history and the FAQ text, it answers or sets `escalate`; the widget then
  offers a pre-filled contact form. A ticket is stored (12 months, then purged)
  and the `support-ticket` workflow emails the team (reply-to the customer) and
  sends the customer a fixed acknowledgement. Both webhooks need the internal
  key; if n8n is down the site still works (tickets are saved, the assistant
  says it's unavailable). Rate limited per IP/email. Import and publish the
  workflows with `docker compose exec n8n n8n import:workflow
  --input=/home/node/workflows/support-assistant.json` (same for
  `support-ticket`), `n8n publish:workflow --id=support-assistant-loopcasts` (and
  `support-ticket-loopcasts`), then `docker compose restart n8n`.
- **Checkout**: fixed-price plans (`single`/`monthly`/`yearly`/`team`, priced
  from the original historical order data), shown as net + VAT = total.
  Ordering needs an explicit consent tick (recorded), creates an order and an
  unpaid invoice, and emails the bank-transfer details with the invoice number
  as the payment reference. Plans **never renew automatically**; an unpaid
  order can be cancelled. A payment matched to the invoice (by n8n, a human
  on the ops dashboard, or an AI client via MCP) activates the account and
  extends its `end_date`.
- **Team licences**: the `team` plan covers 5 people (`TEAM_SEATS`): the buyer plus 4 colleagues. The buyer
  (whoever has a paid team order) gets a "Team" section on the account page: a seat meter, invite by email,
  remove or cancel. The invitation email links to `/team/join?token=...`, valid 14 days and only for the invited
  address; joining is an explicit button (mail scanners open links). A colleague gets access until the owner's
  end date, and renewing the owner's plan (a matched payment, a card payment or a staff extension) renews every
  seat. Removing someone, or leaving, switches them off unless they have a longer plan of their own. Deleting
  the owner's account drops the invitations and unlinks the colleagues (they keep access until their end date).
  Nothing here invoices anyone: it only decides who may watch. API: `GET /team`, `POST/DELETE /team/invites`,
  `DELETE /team/members/{id}`, `POST /team/leave`, `GET /team/invites/{token}`, `POST /team/join`.
- **Saved courses and view counts**: a heart on every course card and course page saves it (signed-in
  customers; signed out, it sends you to log in and back); the catalogue has a "Saved (n)" filter. Each course
  page counts visits once per browser session: a per-course, per-day number with no IP, cookie or account
  (a flood from one address stops counting, `RATE_LIMIT_VIEWS`). Visitors see the total on the course page and
  can sort the catalogue by "Most viewed"; staff see 7-day and total views per course. Saved courses are in the
  data export and erased with the account. API: `GET /me/favorites`, `PUT/DELETE /courses/{id}/favorite`,
  `POST /courses/{id}/view`.
- **Accounting export**: admins download a CSV for a month (`GET /internal/exports/invoices.csv?month=YYYY-MM`,
  dashboard "Accounting"): one row per invoice dated in that month plus negative credit-note rows for refunds
  made in it (net, VAT, total, customer, VAT number, country, status, how it was paid). Cells that would run as
  spreadsheet formulas are neutralised, the file opens in Excel (BOM), and every download is audited.
- **English, Dutch and French**: a language picker (EN / NL / FR) in the header, chosen from the browser's
  language the first time and then remembered (`localStorage`). vue-i18n, messages in `frontend/src/i18n/*.json`,
  English as the fallback; `npm run check:i18n` (also in CI) fails if a language lacks a message or changes a
  placeholder. Translated: navigation, catalogue, course and lesson pages, reviews, sign-up and login, the account
  page, help and the assistant's buttons. **Still English**: the staff dashboard, the legal documents (a note says
  so), the help articles and messages that come from the server (error texts). **Emails** go out in all three languages in one message (English, Dutch, French, one after the other, like a parcel notification), including the three customer emails sent by n8n. Adding a
  language means adding one JSON file and one entry in `src/i18n/index.js`.
- **Light and dark theme**: a sun/moon button in the header. With no choice made the system setting decides;
  the choice is kept in this browser (`localStorage`). All colours are tokens in `frontend/src/style.css`
  (`:root[data-theme="light"]` overrides them) and `public/theme-init.js` sets the theme before the first
  paint, so there is no dark flash and a strict CSP still holds.
- **Invite friends**: every customer has a personal code (`FRIEND-XXXXXX`, shown in the account page with a
  copy-link button; `GET /referrals/me`). A friend types it in the promo box (or arrives through
  `/register?ref=CODE`, which pre-fills it) and gets 10% off a first plan; when that invoice is paid, by card
  or a matched transfer, the owner gets 30 more days, once per order, plus an email. Not valid on your own code
  or after a paid plan. Set `REFERRAL_PERCENT_OFF` / `REFERRAL_REWARD_DAYS` to change the numbers. The reward
  is taken back if the friend is later refunded in full (a proportional refund keeps it).
- **Related courses**: a course page ends with up to three similar live courses (same level, shared title
  words, and what other customers saved together with it). `GET /courses/{id}/related`.
- **New-course emails**: opt-in (off by default) switch on the account page. The first time staff publish a
  course, everyone with the switch on and a verified email gets one email with the course link and a
  one-click unsubscribe (which now stops both reminder and new-course emails). A course is announced once,
  however often it is republished; a mail-server failure never blocks publishing.
- **Certificate and "carry on" emails**: claiming a certificate emails it (PDF attached) once, and
  `POST /internal/reminders/continue` (staff login or the internal key; `?dry_run=true` previews) emails
  customers with a live plan who left a course unfinished for 7+ days (and under 60), with a link to the next
  lesson and a one-click unsubscribe. At most one email per customer per 21 days, only for those who switched
  "Course reminders" on (opt-in, off by default, separate from renewal reminders), and only successful sends count, so a mail-server outage is retried next run. Staff can preview and send
  from the dashboard's "Course reminders"; the n8n workflow can call it daily. Runs are audited.
- **Course reviews and sorting**: a customer who has started a course (any saved lesson progress) can give
  it 1 to 5 stars and a short text under a name they choose (emails are refused: reviews are public). One
  review per course, editable and removable, kept even if the plan lapses; writes are rate limited. The
  catalogue shows the average on each card and can be sorted (top rated, shortest, longest, A to Z). Staff
  see the latest reviews in the dashboard's "Reviews" section and can remove one (audited). Signed-in
  customers can report someone else's review (spam, abusive, off topic, other); staff see a "Reported"
  tab and either remove the review or keep it and clear its reports. Reviews are in
  the data export and erased with the account. API: `GET /courses/{id}/reviews`, `GET/PUT/DELETE
  /courses/{id}/review`, `GET /internal/reviews`, `DELETE /internal/reviews/{id}`.
- **Promo codes**: staff create percentage codes (1 to 90 %, optional use limit and expiry date) in the
  dashboard's "Promo codes" section and can pause them (never delete). Customers type one in the order
  review; `POST /promo/check` (rate limited) shows the new price and `POST /orders` accepts `promo_code`.
  The server recomputes everything: the discount comes off the net price and VAT is worked out on what is
  left, so the order, the invoice (PDF shows the discount line), the emails and the Stripe charge all agree.
  A use is counted atomically when the order is placed and given back if it is cancelled unpaid. Codes with
  100 % are not allowed (a free order has no payment to match).
- **Card payments (Stripe, optional)**: set `STRIPE_SECRET_KEY` and `STRIPE_WEBHOOK_SECRET`
  and unpaid orders get a "Pay by card" button. `POST /orders/{id}/checkout` opens a Stripe Checkout
  session for the invoice total (card details never touch our servers). Only Stripe's signed webhook
  (`POST /webhooks/stripe`, events `checkout.session.completed` and `...async_payment_succeeded`, plus `charge.refunded` for refunds) marks
  the invoice paid and starts the plan, the same way a matched bank payment does. Repeated events are
  harmless; a wrong amount puts the invoice "under review"; money that arrives for an order the customer
  cancelled is logged for a manual refund. With the keys empty the feature is off and the API behaves
  as before. To try it for real: use a Stripe *test* key, and forward events with `stripe listen
  --forward-to localhost:8000/webhooks/stripe` (it prints the webhook secret). Tested here with a
  stand-in for Stripe's API and signed test events, not against Stripe itself.
- **Refunds**: in the dashboard's Customers section, "Orders" opens a customer's invoices and a paid one
  has two-click "Refund in full" and, for a plan with a period, "Refund unused part" (the total minus the
  share of the period used since the order date, today included: the Refund Policy's proportional rule). A card
  payment is refunded through Stripe (partial amounts too); a bank payment is refunded by a person, and staff
  only record it (the screen says so). Every refund produces a **credit note** (`CN-<invoice number>`, PDF with
  the net, VAT and total as negatives) that is attached to the customer's email and downloadable from their
  orders (`GET /orders/{id}/credit-note.pdf`). Either way the days that
  order added to the plan are taken back (a longer plan bought separately keeps its time) and the account
  is switched off if nothing is left; the customer gets an email and sees the order as "Refunded", and the
  audit log records it. A refund made on Stripe's own dashboard does the same through the webhook, so add the
  event `charge.refunded` to the endpoint's events (a partial refund made there changes nothing here).
  Colleagues on a refunded team licence keep their current end dates.
- **Video upload**: on a lesson in the dashboard, "Upload video file" sends an MP4 or WebM (checked by
  content, up to `MAX_VIDEO_MB`, default 1024) with a progress bar; the browser reads the video's length
  and fills it in, so the course totals follow. Files land in `VIDEO_DIR` as `lesson-<id>-<random>.mp4|webm`
  and the lesson points at `/media/...`; replacing the video, pointing the lesson elsewhere or deleting it
  removes the old file (files we didn't create are never deleted). In the production-style run they live in the
  `videos` volume; they are not in `backups/`, so back that volume up separately. For big libraries use
  object storage and paste the URL instead.
- **Staff access and audit log**: the `/admin` dashboard is for signed-in staff (the normal login with
  its email code), not for a shared key. A staff member is an ordinary account with `is_staff` set, and that is
  only ever done on the command line: `docker compose exec api python -m app.staff grant you@example.com`
  (`revoke` takes it away). The back-office endpoints (`/internal/*`) accept either a staff login or the
  `INTERNAL_API_KEY` (what n8n uses, admin rights) or the narrower `MCP_API_KEY`. Every change made through them (switching an
  account on or off, extending a plan, matching a payment, editing the catalogue, granting staff) is written
  to the `audit_log` table with who did it (`staff:<email>`, `automation`, `mcp` or `cli`) and shows at the bottom
  of the dashboard. The dashboard also has a **Customers** section: search by email, give a customer 7, 30,
  90 or 365 more days, switch an account on or off.
  **Roles**: staff are `admin` or `support`. Grant with `python -m app.staff grant you@example.com support`
  (no role means admin; existing staff became admins). Support can look after customers (search, extend,
  switch on/off, see their invoices), moderate reviews and send course reminders; changing the catalogue or
  promo codes, uploading videos, matching payments and refunds need an admin (403 otherwise, and the
  dashboard hides them). The automation key counts as admin.
- **Catalogue management**: the `/admin` dashboard has a "Courses and lessons" section:
  create a course (always a draft), edit lessons (title, length `m:ss`, video URL, summary), reorder
  and delete them, then publish or retire the course. A course can't be published without lessons;
  its video count and length are derived from the lessons. API: `/internal/courses`,
  `/internal/lessons/{id}` (`app/routers/catalog_admin.py`). Video URLs must be `https://`, `http://`
  or a site-relative `/path`.
- **Certificates**: once every lesson of a course is done, the player offers a certificate
  (`POST /courses/{id}/certificate`, idempotent). The learner types the name to print; the PDF
  (`GET /me/certificates/{code}/pdf`, owner only, `app/certificate_pdf.py`, A4 landscape) carries a
  `XXXX-XXXX-XXXX-XXXX` code and a QR code to the public page `/certificates/{code}`
  (`GET /certificates/{code}`, rate-limited, shows only name, course and date). Listed in the
  account page; exported with the account data and erased with it.
- **Invoices**: `GET /orders/{id}/invoice.pdf` (owner only; 409 for a cancelled
  order) renders the invoice with reportlab (`app/invoice_pdf.py`): the same
  numbers as the order screen, a PAID / PAYMENT DUE tag, and bank details with
  the invoice number as the reference while unpaid. It is also attached to the
  order confirmation email. Seller details come from `COMPANY_*` in `.env`
  (empty = line omitted). The account page has a PDF button per order.
- **Internal ops API** (`/internal/*`, protected by a shared `x-internal-key`
  header): expiring/lapsed accounts, deactivate/reactivate, unmatched
  payments and their invoice candidates, payment matching. This is what the
  n8n workflow, the ops dashboard, and the MCP server all call.
- **MCP server keys**: the MCP server (`http://localhost:3333/mcp`) holds no secret. A client sends
  `Authorization: Bearer <key>` and the server passes that key to the API on every call (no header: 401).
  `MCP_API_KEY` (in `.env`) acts as a support-level staff member: it can list and switch accounts, but
  matching payments, refunds, the catalogue, promo codes, the accounting export and the weekly report are
  refused (403). The full `INTERNAL_API_KEY` works too and is admin. A leaked MCP key is therefore not a
  leaked money key; rotate it by changing `MCP_API_KEY` and restarting the `api` container. Claude Desktop
  style config: `"headers": {"Authorization": "Bearer <MCP_API_KEY>"}`.

## Phase 4: the graded n8n automation

`n8n/workflows/subscription-lifecycle.json`, scheduled daily, three branches:

1. **Renewal reminders** — email accounts expiring soon.
2. **Lapsed deactivation** — deactivate accounts past the grace period.
3. **AI-assisted payment matching** — for each unmatched bank transaction,
   fetch candidate invoices, ask an LLM (Gemini) to pick the best match with a
   confidence score. High confidence auto-matches; anything else pauses the
   workflow and emails a human an Approve/Decline button
   (`sendAndWait`) before matching.

`n8n/workflows/course-reminders.json` is a small second workflow: every day at 10:00 it calls
`POST /internal/reminders/continue` (the "carry on with your course" emails) and, if anyone was
emailed, sends the admin a summary. Import and publish it like the others (`course-reminders-loopcasts`).

`n8n/workflows/weekly-digest.json` (`weekly-digest-loopcasts`) is the admin's Monday-morning digest: at 08:00
it reads `GET /internal/reports/weekly` (admin only: paid invoices, refunds, plans bought, sign-ups, running
plans, tickets, top courses; totals only, no customer data), asks Gemini for a two-sentence summary of those
totals and emails the result. If the AI step fails the email still goes out without the paragraph. Run it by
hand with `n8n execute --id=weekly-digest-loopcasts`.

`n8n/workflows/error-workflow.json` emails an admin if the main workflow
fails (wired up via the workflow's `errorWorkflow` setting).

### Alert-triggered automation

Dashboards only show data; `n8n/workflows/alert-response.json` makes the
automation *act* on it. Prometheus rules (`monitoring/alerts.yml`) watch
`loopcasts_payments_unmatched` and `loopcasts_accounts_lapsed`; a breach goes
to Alertmanager (`monitoring/alertmanager.yml`), which POSTs to this
workflow's webhook. It runs subscription-lifecycle immediately via an
**Execute Workflow** node (instead of waiting for the next 08:00 run) and
emails admin that it did.

Both `subscription-lifecycle-loopcasts` and `alert-response-loopcasts` have
to be **published** (n8n's "active" toggle) for this to work — a webhook's
production URL and an Execute Workflow call both refuse an inactive
workflow. This means subscription-lifecycle's own Daily Schedule trigger is
now also live: it runs automatically every day, not just when triggered
manually or by an alert.

## Compliance and launch readiness

*Accessibility:* the main pages (home, course, login, register, help, terms, privacy, account, lesson player and the ops dashboard) were checked with axe-core at desktop and phone width (WCAG 2.0 to 2.2 A/AA and best practices) and have no violations. This is automated checking only: it can't judge things like reading order or whether alt text makes sense, so a manual pass with a screen reader is still worth doing before launch.


The app ships with the pages and mechanics a real launch needs: Terms,
Privacy, Cookie and Refund policies, a Data Processing Agreement for team
licences, a subprocessor list, consent tick-boxes, data export/deletion,
unsubscribe, accessibility fixes and a dependency/licence audit.

- [`docs/COMPLIANCE.md`](docs/COMPLIANCE.md) — every checklist item, what was
  done and where, plus **what still needs a person** (legal review of the
  documents, real company details, production hardening).
- [`docs/THIRD_PARTY_LICENSES.md`](docs/THIRD_PARTY_LICENSES.md) — licences of
  everything we ship and run, and the vulnerabilities the audit found and
  fixed.

## Database migrations

Alembic (`backend/migrations/`). The API applies pending migrations on startup, so deploying a new
version upgrades its database; a database from before migrations existed is adopted as the `0001`
baseline without touching its data. After changing `backend/app/models.py`:

```
docker compose exec api alembic revision --autogenerate -m "what changed"   # then review the file
docker compose exec api alembic upgrade head                                 # or just restart the API
```

`tests/test_migrations.py` fails if the models and the migrations disagree, so a forgotten migration
is caught in CI. Take a backup (below) before deploying a migration that drops or rewrites data.
`backend/schema_changes.sql` is the frozen pre-Alembic history.

## Backups

The `backup` service dumps the database (`mysqldump --single-transaction`, gzipped) into
`./backups/` every `BACKUP_INTERVAL_HOURS` (24) and deletes dumps older than `BACKUP_KEEP_DAYS` (14).
A dump only gets its final name once it is complete and passes `gzip -t`; a failed run is logged,
writes nothing, and the container turns **unhealthy** (`docker compose ps`) once no dump has
succeeded for two intervals.

- List: `ls backups/` · logs: `docker compose logs backup`
- Restore (replaces the current data, stops the API meanwhile, asks you to type `RESTORE`):
  `scripts/db-restore.sh backups/loopcasts-YYYYMMDD-HHMMSS.sql.gz`
- Dumps hold personal data and sit next to the database; `backups/` is git-ignored. n8n's own data (its
  credentials) lives in the `n8n_data` volume and is **not** covered; the workflows are in git.

### Off-site copy (encrypted)

`docker compose --profile offsite up -d` starts the `offsite` service (rclone). Every
`OFFSITE_INTERVAL_HOURS` (24) it encrypts the dumps **and the uploaded lesson videos** on this machine
(rclone `crypt`: file contents and file names, keyed by `BACKUP_ENCRYPTION_PASSPHRASE`) and uploads them to
an S3-compatible bucket. Dumps are mirrored, so the remote keeps the same 14 days as `./backups`
(the retention the Privacy Policy promises); videos are only added, never deleted remotely.

After every upload it **restores the newest dump from the bucket** (download, decrypt, `gzip -t`, check
that the dump ran to its end). Only then is the run marked good; the service turns **unhealthy** if no
verified upload happened for two intervals. A wrong passphrase fails the check, so a mistyped key can't
pass for a working backup.

- In development the bucket is the bundled `s3` service (rclone serving a folder over S3). For a real
  one (AWS S3, Backblaze B2, Scaleway, ...) set `OFFSITE_S3_ENDPOINT`, `OFFSITE_S3_PROVIDER`,
  `OFFSITE_S3_BUCKET` and the access key and secret in `.env` and start only `offsite`.
- What is stored: `docker compose --profile offsite run --rm offsite list`
- Check a restore by hand: `... run --rm offsite verify`
- Get a dump back and restore it:
  `docker compose --profile offsite run --rm offsite fetch loopcasts-YYYYMMDD-HHMMSS.sql.gz`, then
  `scripts/db-restore.sh backups/loopcasts-YYYYMMDD-HHMMSS.sql.gz`. Videos come back with
  `rclone copy` from the same encrypted remote.
- **Keep a copy of `BACKUP_ENCRYPTION_PASSPHRASE` somewhere other than this machine.** Lose it and the
  off-site backups are unreadable, to everyone, including you.
- Not covered by this: encryption of the live disk (the MySQL volume and the videos on the server). That
  is the host's job (full-disk encryption such as BitLocker or LUKS, or the hosting provider's encrypted
  volumes), not something a compose file can switch on.

## Testing

- Backend: `docker compose exec api pytest` (runs against an isolated
  sqlite database, not the real MySQL one — see `backend/tests/conftest.py`).
- Frontend: `docker compose exec web npm run lint && npm run build`.
- Accessibility: `frontend/e2e/a11y.mjs` opens the built site in Chromium and runs axe-core (WCAG 2.0/2.1
  A and AA) on 11 pages (visitor, customer and admin views, plus the 404 and a chosen plan), in the dark
  and light theme, at desktop and phone width, and the main pages in Dutch and French. The API behind it
  is the real backend on a throwaway SQLite database (`frontend/e2e/seed.py`). Locally: build the
  frontend, start the API and `npx vite preview`, seed, then `node e2e/a11y.mjs`; the steps are in the
  `accessibility` job of the CI file.
- CI (`.github/workflows/ci.yml`) runs ruff + pytest + `pip-audit`, the
  frontend lint/build + `npm audit`, the accessibility check, and the MCP server's checks, on every
  push to `main` and every PR.

## Known simplifications

- Rate limiting keeps its counters in Redis (`REDIS_URL`; the compose file starts one), so several API
  workers share them. Without `REDIS_URL` it falls back to per-process memory, and it does the same for a
  call if Redis stops answering (logins keep working).
- The MCP server has no accounts of its own: every caller sends a key (`Authorization: Bearer <key>`) and the
  API decides what it may do (see "MCP server"). In the production-style run it listens on this computer only.

See `CONTRIBUTING.md` for the branch model and PR flow.
