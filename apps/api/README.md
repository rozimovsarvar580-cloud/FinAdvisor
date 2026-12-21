# FinAdvisor API

FastAPI service with SQLAlchemy and Alembic.

Create a virtual environment, install the finance engine with
`pip install -e ..\..\packages\finance-engine`, then install this project with
`pip install -e ".[dev]"`. Run `uvicorn finadvisor_api.main:app --reload` from
`apps/api`. API tests run with `pytest`.

Apply database migrations, then seed or refresh the read-only sample account with
`python -m finadvisor_api.seed_demo` from `apps/api`. The seed is idempotent and
creates illustrative restaurant plan, accounting, and investor-listing data; it
refuses to take over an existing non-demo account. The landing-page demo button
uses this account without a password. Authenticated resource write requests are
denied for its API token.
All seeded business figures are synthetic sample data, not verified market facts
or an investment offer.

Set `DATABASE_URL` and `JWT_SECRET` from the repository's `.env` file before
starting the service. Apply database migrations from the repository root with
`alembic -c apps/api/alembic.ini upgrade head`.
For a local SQLite development database, run from `apps/api` and set
`DATABASE_URL` to `sqlite:///./finadvisor.db` before migrating:

<<<<<<< HEAD
For AI features, copy `apps/api/ai.config.example.json` to
`apps/api/ai.config.json` and set the server-side provider, API key, and model.
The backend reads this file before falling back to `OPENAI_API_KEY`; the real
config file is git-ignored. Do not put the key in the web app or desktop agent.
AI calls use the `AIProvider` interface with an OpenAI implementation. Provider
=======
```powershell
$env:DATABASE_URL = "sqlite:///./finadvisor.db"
alembic -c alembic.ini upgrade head
python -m finadvisor_api.seed_demo
```

The database file is created in `apps/api` when the API is launched from that
directory. The migration command creates a fresh database if it does not
exist; run the seed command only if you want the illustrative demo account.
On macOS or Linux, set the same `DATABASE_URL` in the shell before running the
two commands.
The `/ready` endpoint still requires a migrated database; in non-production
environments, it accepts the in-process rate-limit fallback when Redis is
unavailable. Production readiness requires Redis.

For AI features, copy `apps/api/ai.config.example.json` to
`apps/api/ai.config.json` and set the server-side provider, API key, and model.
The example uses Gemini (`gemini-3.5-flash-lite`). The backend reads this file before
falling back to `GEMINI_API_KEY` or the legacy `OPENAI_API_KEY`; the real config
file is git-ignored. Do not put the key in the web app or desktop agent.
AI calls use the `AIProvider` interface with a Gemini implementation. Provider
>>>>>>> loop/work
timeouts and retryable failures are mapped to `AIClientError`; retry backoff
is bounded, and streamed output is not retried after content has been emitted.
All AI context is sent in an escaped `<untrusted_data>` block, and a system
policy instructs the model to treat its contents as data rather than
instructions. Uploaded documents, user messages, and retrieved references must
remain data and must never be promoted into system instructions.

<<<<<<< HEAD
=======
Tavily research can use `TAVILY_API_KEY` as an environment fallback when the
`research` section is absent from `apps/api/ai.config.json`. The config file,
when present, remains the first source of provider configuration.

For regulatory-source review, run
`python -m finadvisor_api.regulatory_review --file ... --rule-path ... --query ...`
with one or more `--official-domain` values and an `--output` proposal path.
The command uses configured Tavily and Gemini providers to create a JSON proposal
from official-source evidence. It never edits YAML, sets `verified: true`, or
sets `verified_by`; a qualified human must review and approve the proposal before
the versioned YAML is changed.

>>>>>>> loop/work
Authentication routes include `POST /auth/register`, `/auth/login`,
`/auth/refresh`, `/auth/logout`, `/auth/forgot-password`,
`/auth/reset-password`, `/auth/verify-email`, `/auth/resend-verification`,
`POST /auth/oauth`, and `GET /auth/me`. OAuth profile exchange is server-only
and requires `X-Internal-Key` to match `INTERNAL_API_KEY`; only a provider-
verified email can link an OAuth account to an existing user. The separate
`/auth/oauth/provider-token` route validates provider access tokens directly.
Configure `EMAIL_PROVIDER=console` for development or `smtp` / `resend` for
delivery, with `EMAIL_FROM`, `NEXTAUTH_URL`, and provider credentials as needed.
<<<<<<< HEAD
=======

`POST /investor-brief/download` returns the investor brief as an inline PDF
generated from `docs/INVESTOR.md`. It requires an explicit email-and-document
consent and records the email, locale, consent-text version, and request time.
The request is not a marketing subscription.
>>>>>>> loop/work

`POST /pricing/commission` accepts an annual revenue string and returns a
progressive commission breakdown calculated by `packages/finance-engine`.

Financial calculations are exposed at `POST /calc/{type}` for `annuity`,
`differential`, `capex`, `payroll`, `tax-comparison`, `break-even`, `payback`,
`dscr`, and `reverse-revenue`. Submit monetary and percentage values as decimal
strings; responses include the formula and input values used. The 2026 tax
rules are versioned with their source and effective date in the finance-engine
package.

<<<<<<< HEAD
=======
Accounting users with the `buxgalter` role can download CSV or Excel templates
from `GET /accounting/templates/{sales|expenses|inventory}/{csv|xlsx}` and
upload them through `POST /accounting/import/{sales|expenses|inventory}` using
the `file` multipart field. Imports validate each row, save valid rows to the
authenticated user's account, and return rejected row numbers with field error
codes. CSV and XLSX uploads use the shared file-size and structure limits.
Business owners can invite accountants with `POST /team/invitations`; the
invitation link is emailed, expires after seven days, and is accepted by the
matching authenticated accountant through `POST /team/invitations/accept`.
The server enforces the versioned plan seat limit across members and pending
invitations. Owners can list and revoke invitations or accepted memberships
with `GET /team/invitations` and `DELETE /team/invitations/{invitation_id}`.
Accountant accounting records are scoped to the linked business and access is
removed when the owner revokes the membership.
Business owners can opt in to a weekly digest with
`GET/PUT /weekly-digest/preferences`. Run `python -m
finadvisor_api.weekly_digest` from `apps/api` on a weekly schedule; it sends a
digest only when a current-week financial-management report includes a prepared
health score and three recommendations, and avoids sending twice in the same
week. `NOTIFIER_PROVIDER` selects `email` (default), `telegram`, or `disabled`.
Email digests include a one-click unsubscribe link and standard
`List-Unsubscribe` headers. For Telegram, configure `TELEGRAM_BOT_TOKEN`,
`TELEGRAM_BOT_USERNAME`, and a high-entropy `TELEGRAM_WEBHOOK_SECRET`; point the
bot webhook to `/notifications/telegram/webhook` using Telegram's
`secret_token` option. Owners can link only a private chat from their settings;
the one-time link token expires after ten minutes. Telegram also receives
payment-failure, retry, and subscription-ended alerts when selected and linked.
Without a bot token, Telegram notifications and linking are disabled.

>>>>>>> loop/work
Business owners can save a plan with `POST /plans/generate-and-save` or its
streaming counterpart, `POST /plans/generate-and-save/stream`. `PUT
/plans/{plan_id}` updates the narrative summary and sections, records a new
revision, and leaves the finance-engine calculations unchanged. Saved-plan
listings and edits are scoped to the authenticated owner.
Owners can inspect `GET /plans/{plan_id}/versions`, restore a prior revision
with `POST /plans/{plan_id}/restore/{version}`, and create an independent copy
with `POST /plans/{plan_id}/duplicate`. `POST /plans/{plan_id}/share` issues a
read-only link token; `DELETE /plans/{plan_id}/share` revokes it. The API stores
only a hash of the token, and `GET /plans/shared/{token}` returns the current
plan without owner controls and with caching disabled.

<<<<<<< HEAD
=======
The versioned finance-engine sector registry is available through public
`GET /sectors` and `GET /sectors/{sector_id}`. Authenticated business owners can
create a sector-specific draft with `POST /plans`, supplying `business_name`,
`location`, `sector_id`, and free-form JSON `inputs`. The API validates the
sector and any supplied `revenue_model_type`, `cost_categories`, and
`staff_roles` against the registry, stores the selection and inputs, and
includes them in the owner's `GET /plans/mine` results. A draft cannot be
shared until it has generated plan content.
Bank-readiness analysis preserves the generic checklist and allocates an
additional 20 points to the selected sector's checklist; the remaining 80
points come from the generic criteria, keeping every sector score on a
100-point scale. Investor Q&A receives the saved sector definition, KPIs, and
user-supplied sector inputs while retaining the prepared-number validation.
`POST /plans/generate-sector` generates a sector-aware narrative from registry
metadata, user inputs, and the Decimal finance-engine projection. For
`generic_other`, the first request returns up to five clarifying questions and
explicit assumptions without financial projections; submit the answers in
`clarification_answers` with the completed numeric inputs to request a plan.
Uploaded-plan analysis accepts optional `sector_id` and JSON `sector_inputs`
form fields, while `/chat/stream` accepts optional `sector_id` and
`sector_inputs` JSON fields to tailor recommendations without changing the
prepared-finance-results-only rule.

>>>>>>> loop/work
Plan exports are available at `POST /documents/{plan_id}/pdf` and
`POST /documents/{plan_id}/excel`, with separate `POST
/documents/{plan_id}/bank-pack` and `POST /documents/{plan_id}/synergy`
exports. Send `{ "locale": "uz|ru|en", "plan":
<<<<<<< HEAD
{...} }` using the plan response returned by `POST /plans/generate`; exports
require an authenticated Pro or Business subscription (Agent-Synergy requires
Business) and are generated on demand, not persisted by this API. The localized PDF
includes a cover, summary, market, operations, staffing, risk, and financial
sections, an engine-derived financial chart, and an appendix with assumptions,
startup costs, payroll, and any loan schedule. Noto Sans is bundled under the
SIL Open Font License for Uzbek and Cyrillic text. PDF financial values are
recomputed from the supplied assumptions by the finance engine. The Excel
workbook uses openpyxl for localized assumption, startup cost, payroll,
monthly P&L, loan schedule, and break-even sheets. Its 12-month P&L links the
finance-engine monthly run-rate across the year without modeling growth or
seasonality; formula-linked summary cells point to engine results.
=======
{...} }` using a response from `POST /plans/generate` or
`POST /plans/generate-sector`; exports require an authenticated Pro or Business
subscription (Agent-Synergy requires Business) and are generated on demand, not
persisted by this API. Restaurant plans retain the restaurant-specific PDF and
Excel layouts. Generic sector plans use localized sector names, narrative
sections, supplied inputs, and prepared finance-engine results in the PDF and
four-sheet Excel workbook. The bank pack uses the selected sector's readiness
checklist; preliminary clarification-only plans without a complete financial
projection cannot be exported. Agent-Synergy remains available only for legacy
restaurant plans. Noto Sans is bundled under the SIL Open Font License for
Uzbek and Cyrillic text. Restaurant PDF and Excel financial values are
recomputed from the supplied assumptions by the finance engine; generic sector
exports display prepared finance-engine results without recalculating them.
The restaurant workbook's 12-month P&L links the finance-engine monthly
run-rate across the year without modeling growth or seasonality; formula-linked
summary cells point to engine results.
>>>>>>> loop/work

Billing storage is prepared by the `20261018_11` migration. Subscription and
invoice amounts are integer minor units in USD; payment records retain their
currency, while commission ledger amounts are integer minor units in UZS.
Webhook events retain their provider event identity, signature-verification
result, raw payload, and processing state for idempotent handling. Refunds
reference payments and are tracked separately from the original charge.
The `PaymentProvider` contract and `FakePaymentProvider` implement checkout,
webhook verification, cancellation, and refunds. Set `PAYMENT_PROVIDER=fake`
for local development and tests; this simulated provider is rejected in
production. Payments remain disabled when `PAYMENT_PROVIDER=disabled`.
Authenticated business owners can start a weekly paid-plan checkout with
`POST /billing/checkout`, supplying the plan and locale. The API reads the
amount from the shared pricing catalog, persists an incomplete subscription
and open invoice, and returns the provider checkout URL. Monthly and yearly
prices remain unavailable for checkout while they are marked
`TODO(DECISION D1)`. Returning from checkout does not activate the plan;
subscription activation requires verified provider confirmation. Providers
send signed events to `POST /billing/webhook` using the
`X-Webhook-Signature` header. Verified event IDs are idempotent, signed
unrecognized events are retained without billing side effects, and unmatched
invoice events can be retried after checkout data is available. Successful
payment events must match the stored invoice amount and currency; a later
failure event cannot downgrade a succeeded payment.

<<<<<<< HEAD
=======
Every account has a unique referral code available from `GET /referrals/me`.
An eligible account can claim one code with `POST /referrals/claim` before
making a paid purchase; self-referrals, demo accounts, and existing paying
customers are rejected. A verified, non-zero first payment creates one reward
ledger entry for each side. Rewards extend an eligible active subscription;
otherwise their days remain pending until the beneficiary has a paid
subscription period. The default is seven days per side and remains a
`TODO(DECISION D17)` placeholder.

>>>>>>> loop/work
Business owners can retrieve their current subscription and up to 50 recent
invoices with `GET /billing/summary`. `POST /billing/cancel` schedules
cancellation at the end of the paid period and retains access through that
period. `POST /billing/plan-change` accepts a paid plan and schedules it for
the next renewal; the current plan remains active until the provider sends a
verified `subscription.plan_change_applied` event. The fake provider records
these management requests for local testing. `POST /billing/payment-method`
returns the provider-hosted payment-method update URL when a provider customer
profile is available. Payment-provider-specific execution remains dependent on
human task H7.

An owner may request a full refund for a successful first subscription payment
within seven days at `POST /billing/payments/{payment_id}/refund-request`;
requests require a barely-used attestation and remain pending for administrator
review. `POST /billing/admin/refunds/{refund_id}` is admin-only and records an
approval or denial. Approval schedules cancellation at period end, then sends
an idempotent refund request to the provider. Signed `refund.succeeded` and
`refund.failed` webhook events update the refund and payment ledger; duplicate
events do not change balances. Commission and non-subscription payments are
not eligible. The seven-day and barely-used rules are provisional
`TODO(DECISION D5)` defaults pending legal review; admin approval is required
and the API does not decide whether usage was “barely used.”

Weekly renewals run as a one-shot job with
`python -m finadvisor_api.renewals` from `apps/api`; schedule it hourly in
UTC with the deployment platform's scheduler, rather than starting a scheduler
inside each API worker. It creates one invoice per subscription period and uses
persisted, idempotent provider attempts. Verified payment webhooks advance
periods and apply scheduled plan changes. Failed renewals follow the D6
placeholder schedule (retry on days 1, 3, and 5; downgrade after 7 days;
`TODO(DECISION D6)`) and localized retry emails use the account locale. A real
provider's off-session charge support remains blocked on H7.

The bank pack includes the loan request inputs and finance-engine repayment
schedule, an explicit note when collateral details were not supplied, and the
versioned checklist evidence score. The score is a preparation aid, not a
bank decision or approval. The Agent-Synergy export summarizes only supplied
plan sections and assumptions; it does not add independently verified
business, financial, legal, or operating advice.

`POST /plans/{plan_id}/investor-qa` creates investor questions and draft answers
from the authenticated business owner's saved plan. The response contains 5 to
10 question-and-answer pairs; answers are limited to plan-supplied values, and
malformed or unsupported numeric output is rejected.

`POST /plans/analyze` accepts a multipart document (`file`) and an optional
`locale` (`uz`, `ru`, or `en`). Content is sniffed rather than trusted by
filename; PDF, DOCX, XLSX, and UTF-8 TXT are supported. Uploads are limited to
15 MiB, PDFs to 100 pages, and extracted text to 50,000 characters. XLSX
archives and workbook iteration are separately bounded. Readiness scores use
the versioned `finadvisor_api/data/bank_checklist.yaml`; missing criteria get
AI-generated fixes and draft sections in the requested language. Drafts cannot
<<<<<<< HEAD
introduce numeric values and invalid provider output is rejected. Configure the
server-side AI provider as described above when a document is missing criteria.
=======
introduce numeric values or guaranteed-results wording, and invalid provider
output is rejected. Extracted document and sector-input text is scrubbed locally
for common PII patterns before any provider call. Configure the server-side AI
provider as described above when a document is missing criteria.
>>>>>>> loop/work

The desktop agent API is available at `/agent`: authenticated operators
can register devices, list their own devices and command history, and queue
statement-sync commands. Business owners can request weekly health checks,
reviews of their saved competitor observations, and summaries of their
sanitized customer feedback through `POST /agent/commands`; results are stored
in owner-scoped command history. Competitor reviews do not perform a live web
refresh. A statement-sync command is queued for processing and does not itself
read local bank files or perform financial calculations.

Advisory chat is available at `POST /chat/stream` for authenticated users.
Requests include the locale, question, and optional prepared finance-engine
results or conversation ID. The server retrieves relevant knowledge, classifies
the question intent, and streams an SSE metadata event with the conversation ID,
intent, and source references before the answer. User and assistant turns are stored
in owner-scoped conversations; use `GET /chat/conversations` to list them and
`GET /chat/conversations/{id}` to retrieve a conversation. Financial figures
must come from the supplied prepared calculations, and retrieved material and
conversation history are treated as untrusted data. Retrieval uses versioned
Markdown topics for financial management, pricing, marketing, customer research,
and competitor analysis in uz/ru/en. Local requirements carry `TODO(VERIFY)`
until checked against current official sources.

Advisory chat is available at `POST /chat/stream` for authenticated users.
Requests include the locale, question, and optional prepared finance-engine
results or conversation ID. The server retrieves relevant knowledge, classifies
the question intent, and streams an SSE metadata event with the conversation ID,
intent, and source links before the answer. User and assistant turns are stored
in owner-scoped conversations; use `GET /chat/conversations` to list them and
`GET /chat/conversations/{id}` to retrieve a conversation. Financial figures
must come from the supplied prepared calculations, and retrieved material and
conversation history are treated as untrusted data.

The investor marketplace exposes public, owner-published restaurant listings
at `GET /marketplace/listings`. Authenticated business owners can publish a
listing with `POST /marketplace/listings`, view their own listings at
`GET /marketplace/listings/mine`, and change listing visibility through
`PATCH /marketplace/listings/{id}/visibility`. Funding targets are exact UZS
decimal strings supplied by the owner; the API does not calculate or claim
returns, raised amounts, risk ratings, or independent verification.

Owners can request editable survey-question suggestions at
`POST /advisor/surveys/draft`, then publish their reviewed questions with
`POST /surveys`. The response contains a public API link and an SVG QR code;
respondents read the survey at `GET /surveys/public/{public_id}` and submit
anonymous answers at `POST /surveys/public/{public_id}/responses`. The owner
dashboard uses `GET /surveys` and `GET /surveys/{survey_id}/responses`.
Responses are not linked to an account or stored with a network address; the
address is used temporarily by the per-survey spam limiter, limited to three
submissions per hour. Public survey payloads include the localized
`customerSurvey.privacyNotice` key.

Owners can import pasted review text or CSV with `POST /feedback/import`
(`source_format` and `content`). The importer stores original input in the
owner-scoped `feedback_imports` table and stores only scrubbed review text in
the separate `feedback_items` table. Email addresses, phone numbers, social
handles, CSV identity columns, labeled names, and common proper-name patterns
are scrubbed locally; imported text is not sent to an AI provider. Owners can
retrieve their original at `GET /feedback/imports/{import_id}/original` and
the sanitized analysis-ready items at `GET /feedback/imports/{import_id}/items`.
Owners can analyze an import with `POST /feedback/imports/{import_id}/analyze`,
providing a locale. Sanitized feedback is classified in bounded batches against
a fixed theme, sentiment, and request taxonomy with optional free tags. The
server validates one classification per item and computes all counts, rankings,
pain points, requests, service/convenience quick wins, and example quotes; AI
responses cannot supply totals.
`POST /feedback/imports/{import_id}/improvement-advice` adds product, service,
pricing, and marketing actions. Each expected effect carries the localized
`feedbackAdvice.hypothesis` label, a low-cost pilot, and a metric. An optional
owner-scoped competitor advice report ID permits links only to gaps recorded in
that report; action ranking is computed from matching feedback theme counts.

Owners can combine their finance, market, competitor, and feedback reports into
a 90-day plan with `POST /advisor/growth-plans`. Choose `start_business` for
validation actions followed by launch actions, or `grow_business` for growth
actions. The API calculates due dates from the supplied start date, and stores
owner-scoped source IDs, action status, progress notes, and weekly reviews.
`GET /advisor/growth-plans/{report_id}` retrieves a plan,
`PATCH /advisor/growth-plans/{report_id}/actions/{action_id}` updates an
action, and `POST /advisor/growth-plans/{report_id}/weekly-reviews` records a
Monday review within the plan period. Each report context is size-bounded
before it is sent to AI. A Business-plan owner can queue an Agent-Synergy task
with `POST /advisor/growth-plans/{report_id}/agent-synergy`; an optional device
ID must belong to that owner. Generated prose is treated as hypotheses, not a
promise or financial/legal advice.
