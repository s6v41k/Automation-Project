# Launch-readiness checklist: what's done, and what still needs a person

Status as of 2026-12-15. "Done" means it's in the code and was tested; the last section lists what code
**can't** do for us.

## The checklist

| Item | Status | Where / how |
|---|---|---|
| Privacy Policy | Done | `/privacy`. Written from what the app actually stores and sends (data table with legal basis and retention, the Google Gemini disclosure, rights, the payment-matching automation, security measures). |
| Terms of Service | Done | `/terms`. |
| Refund Policy | Done | `/refunds`: 14-day withdrawal for consumers, proportional refund once access has started, mistaken payments refunded in full. |
| Cookie Policy | Done | `/cookies`. We set **no cookies**; it lists the three browser-storage keys we use. |
| Cookie consent banner | Done, as an **information notice** | `ConsentBanner.vue`. Everything we store is strictly necessary, so no consent is legally required and a fake "accept/reject" choice would be theatre. It says what we use, links the policy, and remembers it was seen. If analytics are ever added, they must stay off until the user opts in. |
| Trackers before consent | Fixed | There was exactly one: Google Fonts, loaded on every page view (visitor IP to Google before any consent). Replaced by the self-hosted Inter font. Served HTML now makes zero third-party requests. |
| Tick box to accept the TOS | Done | Signup: required, **unticked by default**, links open the documents. Enforced **server-side** (`accept_terms` is a required field), and the accepted version + timestamp are stored on the user. Checkout has its own consent box, stored on the order. |
| Check form consents | Done | No pre-ticked boxes. No marketing opt-in is collected because we send no marketing. Checkout consent also covers the "start access immediately" request that the 14-day withdrawal rules need. |
| Collect only needed data | Done | Signup asks for email + password only — no name, phone or address. |
| User data export | Done | Account page → "Download my data" (`GET /me/export`): account, consent records, learning progress, certificates, support messages, every order/invoice/payment tied to the email, including historical orders. |
| Help assistant and support | Done | The assistant (`/help`, floating chat) answers **only** from the FAQ, can't see or change any account, and hands over to a person for anything specific to an order/account. The chat panel says it is an AI, that it can be wrong, that Google processes the text and not to share passwords. Support messages are kept 12 months (auto-purged), exported and erased with the account. Prompt-injection tested (system-prompt request refused). |
| Invoices | Done, **needs the seller's details** | Every order has a PDF invoice (account → Purchase history → PDF, and attached to the order email): number, date, customer, net + VAT rate + total, status, bank details and payment reference. Seller name, address, VAT and company numbers come from `COMPANY_*` in `.env`; lines left empty are left off, nothing is invented. Orders placed through the site only know the buyer's email (no name/address/VAT number is collected at checkout yet), so that is what the invoice shows. |
| User data deletion | Done | Account page → "Delete my account" (`POST /me/delete`, password required). Erases the account, its security tokens, its learning progress, its certificates and its support messages, signs it out, emails a confirmation. An admin can erase an account the same way from the dashboard (a signed-in admin only, never staff accounts, logged by user id without the address). **Invoices/orders are kept, detached from the account** — accounting law requires it and the Privacy Policy says so. |
| Disclose auto-renewal | Done — there isn't any | Plans don't renew; nothing is ever charged automatically. Stated in the Terms (§5), on every plan card, in the order review, the order email and the reminder email. |
| Inline user cancellation | Done | Unpaid orders can be cancelled in "Purchase history" (invoice → `cancelled`, never a payment-match candidate). There's no subscription to cancel; deleting the account is inline too, not hidden. |
| Add "Unsubscribe" to emails | Done | The renewal-reminder email carries a one-click link (a POST on a confirm page, so mail scanners can't unsubscribe anyone); also a switch in the account page. Login codes, invoices and security notices are transactional and deliberately always sent. |
| Publish subprocessors | Done | `/subprocessors` (data-driven from `frontend/src/config/company.js`). |
| DPA for business users | Done (draft) | `/dpa`, incorporated into the Terms for team licences. |
| Cap liability in the TOS | Done | Terms §10: capped at fees paid in the prior 12 months; no cap where the law forbids one (intent, fraud, death/injury, consumer rights). |
| Real uptime SLA | Deliberately **none** | Terms §9 promises best effort only. An SLA has to be one we can measure and honour; we have no production deployment to measure. If you want one: add an external uptime probe, then commit to the number it supports. |
| Do not claim false SOC 2 | Done | No such claim anywhere; Privacy §8 says outright that we hold no SOC 2/ISO 27001. |
| No unsupported claims | Fixed | Removed "taught by people who build this stuff for a living" (unverifiable) from the home page. No certifications, customer counts, awards or performance claims exist. |
| No fake reviews | Done | None exist. |
| Do not use customer logos without permission | N/A | No logos of anyone appear in the app. |
| Remove dark patterns / No hidden fees | Fixed | See below. |
| Unlicensed images and fonts | Done | No images at all; fonts are Inter, Space Grotesk and JetBrains Mono under the SIL OFL, all self-hosted; favicon drawn for the project. |
| Check package licences / audit third-party SDKs | Done | `docs/THIRD_PARTY_LICENSES.md`. The frontend has no third-party SDKs. The only outside party that receives personal data is Google (Gemini, server-side), disclosed. Found and fixed real CVEs in the process; CI now audits dependencies. |
| Alt text | Done (no raster images) | Decorative icons are `aria-hidden`; the favicon is labelled. Every form control has a real label (several had placeholders only). Also added: skip-to-content link, per-page `<title>`s, named landmarks, `role="alert"/"status"` on messages. |
| Fix colour contrast | Done, measured | WCAG ratios computed from the actual palette of the dark "blueprint" theme (design tokens in `frontend/src/style.css`). All text pairs are above 4.5:1 (body text on the sheet and panels 8-15:1, muted text on the lightest panel 5.76:1, status colours on their tinted notice backgrounds 6.3-8.2:1). The weakest non-text pair is the strong border on a panel at 4.31:1 (3:1 required). Earlier fixes (light-theme greys, input borders) were superseded by the retheme and re-measured. The **light theme** (header toggle; system setting by default) uses the same tokens with darker accents: text pairs 5.2-6.5:1 (accent, amber, danger, success and muted text on the sheet and panels), strong control borders 3.4-4.0:1, and axe-core reports 0 violations on 10 pages in it. |
| Motion and animation | Done | Every animation (page transitions, tilt, confetti, count-up, shimmer, skeleton) is disabled or reduced under `prefers-reduced-motion` (CSS block plus JS gating). Nothing flashes more than 3 times a second. Toasts are in an `aria-live` region and pause on hover/focus; after each route change focus moves to `#main`. Animated text keeps a plain-text `aria-label`. |

### Dark patterns and hidden fees: what changed

- **Prices:** plan cards and the order review now show net + VAT = total, the same numbers that end
  up on the invoice (before, "€15" turned into €18.15 later).
- **Course pages showed a price (€39–49) that nobody could pay** — courses can only be had through a
  plan. Replaced with "In every plan".
- "Subscribe to unlock" → "Choose a plan" (nothing is a subscription). The order button says what it
  is: "Order with obligation to pay". No pre-ticked boxes, no countdowns, no upsell.
- Delete and cancel are as easy to find as buy.

## Login, registration and verification — hardened

These had gaps that would hurt in production; all fixed and covered by tests (94 total):

- **Password policy was client-side only.** Now enforced by the server (8–72 bytes; bcrypt silently
  ignores everything past 72), plus a small deny-list of the worst passwords.
- **Registration leaked which emails have accounts** (409 "already registered"). Now identical either
  way; the real owner is emailed instead.
- **Unknown-email logins were faster than wrong-password ones** (a timing oracle). Equalised.
- **Rate limits locked out legitimate users and missed the attacker.** They now count only failures and
  reset on success; there's an extra per-IP limit and a cap on login-code emails.
- **A stolen session survived a password reset.** Every token now carries a version that's bumped on
  password change/reset, so old sessions die immediately. (Changing your password keeps *this* session.)
- **Lapsed accounts couldn't log in** — so a customer whose plan ended could never log in to renew. They
  can now (`active` only gates content).
- Only the newest verification link / reset link / login code works; resetting a password also verifies
  the address; emails are case-normalised; the long-lived unsubscribe token can't be used as a login token;
  an SMTP outage no longer becomes a 500; the API refuses to start with a weak `JWT_SECRET` /
  `INTERNAL_API_KEY`; CORS comes from config instead of a hardcoded localhost; the frontend now sends an
  expired session back to the login page instead of showing raw errors.

## What code can't do — needs a person before launch

1. **A lawyer must review all six legal documents.** They're careful drafts written to match the app,
   not legal advice. The jurisdiction (Belgian law, Ghent courts), 16+ age limit, 14-day refund mechanics,
   the 48-hour breach-notice promise in the DPA and the 12-month liability cap are my assumptions.
2. **Fill in the company details** in `frontend/src/config/company.js` (address, enterprise number, VAT
   number). They're deliberately empty — I won't invent registration numbers — and the pages simply
   omit them until set. Also the real support/privacy mailboxes (`*.example` today).
3. **Replace the example IBAN** (`PAYMENT_IBAN` in `.env`) with the company's real account.
4. **The legal text makes promises the production deployment must keep:** HTTPS everywhere (DPA §5);
   server logs kept ≤ 30 days (Privacy §2); a real SMTP provider (Mailpit is a dev catcher); hosting and
   email providers added to `/subprocessors`.
5. **Google Gemini:** as I understand Google's terms, content sent through the *free* Gemini API tier may be
   used to improve Google's products. Payment data (payer names!) shouldn't go through that. Use a paid
   tier or Vertex AI with a data-processing agreement — **verify the current terms** — before real
   customer data flows. The help assistant sends visitors' typed questions to the same API, so the same
   applies; it is disclosed in the chat panel itself, in the Privacy Policy and on `/subprocessors`.
6. **n8n's licence** (Sustainable Use, not open source) needs a yes from the client; see
   `THIRD_PARTY_LICENSES.md`.
7. **Existing customers from the historical export never accepted these terms** (`terms_accepted_at` is
   empty for them). Notify them, or add a re-acceptance step.
8. Production hardening. Done in `docker-compose.prod.yml` (README: Production-style run): Grafana
   anonymous access and the default password, `/metrics` and `/docs` not public, trusted-proxy headers for
   rate limiting, security headers, internal ports closed. The rate limiter now keeps its counters in Redis (two API workers share them; if Redis is down it falls back to per-process memory). The MCP server
   needs a key from every caller and passes it on to the API: `MCP_API_KEY` is a support-level key (no money, catalogue or export), the
   full `INTERNAL_API_KEY` stays admin. Backups: see item 12. The ops dashboard now needs a staff
   login and writes an audit log (staff emails and customer ids, kept as long as the database; mention it in
   the privacy policy if real staff are hired). Staff are `admin` or `support` (support can't touch money or the catalogue).
9. **Accessibility is checked by tools, not by people.** axe-core now runs in CI (`accessibility` job): 11 pages in the dark and light theme, at desktop and phone width, the main ones also in Dutch and French, with a build failing on any violation. It already caught a real one (the Dutch "choose plan" button's accessible name didn't contain its visible text). Still not done and not automatable: a pass with a real screen reader (NVDA/VoiceOver), a keyboard-only walk through checkout, and a look at the animations by eye. A tool finds only part of the problems.
10. **Invoices:** set `COMPANY_ADDRESS`, `COMPANY_VAT_NUMBER` and `COMPANY_REG_NUMBER`: a valid Belgian invoice
   needs the seller's name, address and VAT number, and the checkout should collect the buyer's name, address and
   (for businesses) VAT number. Confirm with an accountant: VAT rate/reverse charge for EU businesses, invoice
   wording, and that invoice numbers must be gapless (cancelled orders keep their number).
11. **Certificates:** they only certify completing the in-platform lessons (no accreditation is claimed). The
   public verification page shows name, course and date to anyone with the code; the code is random (64 bits) and
   the endpoint is rate-limited, but tell users that sharing a link shares their name.
12. **Backups:** dumps in `./backups` contain every table, including personal data, for 14 days (Privacy §8). The `offsite` service (README: Backups) copies them and the lesson videos to an S3-compatible bucket, encrypted on this machine before upload (rclone crypt), mirrors the 14-day retention, and restores the newest dump after each upload to prove it works. What is still on you: choose the real bucket (and a provider with an EU region, listed on `/subprocessors`), keep a copy of `BACKUP_ENCRYPTION_PASSPHRASE` somewhere else (lose it and the copies are unreadable), and encrypt the server's own disk (MySQL volume, videos): that is a host or hosting-provider setting, not code. After restoring a backup, re-run the account deletions requested since it was taken.
13. **Card payments (Stripe):** off until the keys are set. Stripe is listed as a subprocessor and in Privacy §4
   (that is why the legal version was bumped to 2026-12-19). Before going live: create the Stripe account in
   the company's name, register the webhook endpoint, test with Stripe's test cards, and check Stripe's
   Data Processing Agreement and the refund process (a refund made in Stripe's dashboard does reverse the plan here, via the `charge.refunded` webhook; test it with Stripe's test mode).
14. **Team licences:** invitations send the colleague's email address a message on the buyer's behalf and store it
   until accepted, cancelled or 14 days (Privacy §2). The DPA (`/dpa`) is what covers the buyer's company as
   a business customer. Colleagues who join accept no separate terms of their own yet: consider making the
   join page show the Terms checkbox if a lawyer says so.
15. **Course reviews:** a review is published to every visitor under the name the author types (not their email,
    which the API refuses). It is personal data the author controls: they can edit or remove it, and it is erased
    with the account and included in the export (Privacy §2). Staff remove abusive ones from the dashboard; the
    removal is in the audit log. There is no pre-moderation, so a real launch may want a report button.
16. **"Carry on with your course" emails:** their own opt-in switch (`users.email_course_nudges`, off by default), separate from renewal reminders (`email_reminders`); every email has the one-click unsubscribe (Privacy §6), at most one per 21 days. Accounts that existed before this change are opted out until they switch it on.
17. **Refunds:** every refund gets a credit note numbered after its invoice (`CN-<invoice number>`), as Belgian
    VAT rules want, but the numbering is not a gapless sequence of its own: check with your accountant. The
    proportional refund counts used days from the order date; the Refund Policy says "from when access started", which is
    the same unless payment was matched late. A refund takes the paid days back immediately. Review reports are kept
    until staff handle them or the reporter's account is deleted (Privacy §2).
18. **Uploaded videos** are stored unencrypted on the API's disk or volume and are not in the database backups.
19. **New-course emails** are opt-in (consent, `users.email_new_courses`, default off) and separate from the reminder switch; the unsubscribe link switches off both. Privacy §2 and §6 mention them.
20. **Invite-a-friend programme:** the inviter's reward (30 days) is taken back when the friend is refunded in full (a proportional refund keeps it, the friend did use the plan). The Terms describe the programme (§3). The code is personal data of the owner (Privacy §2) and is erased with the account.
21. **Languages:** the interface is in English, Dutch and French and every email contains all three at once, and the help articles (`/faq?lang=`) and the server messages a customer can run into (wrong password, expired code, team and review errors; `frontend/src/i18n/serverErrors.js`) are translated too, while the legal documents are English only (the legal pages say so; a server message not in that list still appears in English). The AI assistant answers from the English FAQ. In Belgium, consumer terms are normally expected in the language of the customer; have a lawyer decide what must be translated and then translate it properly. All translations were written by an AI assistant: have a native speaker read them before launch.
