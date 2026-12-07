# Sign-in and database options for Suro, and what each one costs

Research for issue 51. All pages were read on 2026-12-07 unless a row says otherwise.

## Short answer

- **Clerk.** The free Hobby plan still fixes the sign-in lifetime at 7 days. A longer lifetime needs the Pro plan: $25 a month, or $20 a month billed yearly. Clerk sells no add-on for the lifetime alone.
- **Sign-in built in FastAPI.** The sign-in lifetime is any value that Suro codes, and the service cost is $0. Suro must build and maintain about eight parts. Six email services have a free plan that covers 20 learners. Most of them need the owner's own domain with DNS records.
- **Bundled services.** Supabase Auth and Firebase Authentication both keep a learner signed in with no fixed end, on their free plans. Both work with FastAPI. Neon's managed sign-in documents a Python check, but Neon says that a separate frontend and backend is "not yet supported".
- **Idle behavior.** Supabase pauses a Free project after about 7 days of low activity, and only a manual action in the dashboard restores it. Neon suspends the compute after 5 idle minutes and wakes it by itself in "a few hundred milliseconds". Firestore has no idle state.
- **Database on Google Cloud.** The smallest always-on Cloud SQL for PostgreSQL instance in Singapore costs about $13.11 a month with 10 GiB of storage. The page also lists an IPv4 charge of $10.22 a month "while idle", and does not define "idle". If that charge applies, the floor is $23.33.
- Firestore in Singapore costs $0 inside its free quota, and the quota applies on a billed project.
- **Outside the Cloud Run spending cap.** The spending cap of $20 covers Cloud Run only. Cloud SQL, Firestore, and Cloud Storage bill outside it. Only the $10 monthly credit offsets them.
- **File storage.** Cloud Storage in Singapore costs about $0.02 to $0.20 a month for the materials of 20 learners. The Always Free storage quota applies only to three United States regions.
- **Safari.** WebKit caps some browser storage and some cookies at 7 days. This can shorten a sign-in in Safari, whatever the service allows. Nothing was tested.

## How to read this file

- The glossary uses "session" for a tutoring session. In this file, a provider's "session" is called a sign-in, except inside a quote.
- "Sign-in lifetime" means the time before a learner must sign in again.
- "Not verified" means the pages read do not state the fact. It is not a finding that the fact is false.
- Nothing was deployed, signed up for, or tested. All facts come from the providers' own pages.
- Google Cloud prices come from the Singapore (`asia-southeast1`) table of each pricing page. Google counts one month as 730 hours.
- Each cost is a list price in US dollars before credits, unless a row says otherwise.

## Facts on record that the prices use

- **Region.** Cloud Run runs in Singapore. This is in ADR 0002 and in the resolution of issue 13, not in issue 6.
- **Credits.** The resolution of issue 13 records a Google Developer Program credit of $10 a month. It also records that the owner confirmed that the credits cover all of Google Cloud.
- **Spending cap.** The Cloud Run spending cap is $20 a month. The cap counts the cost before credits and before the free tier.

What the Google pages say today:

- The credit is tied to a Google One AI plan: "Google AI Pro : $10 USD per month in GenAI and Google Cloud developer credits" ([Developer Program benefits](https://developers.google.com/profile/help/benefits)).
- The same page says that the standalone Premium subscription "has been deprecated".
- "You can apply the Google Cloud credit to usage of Google Cloud and Google Maps Platform products, including the Gemini API, Google AI Studio, Firebase, Gemini Enterprise Agent Platform, and the Google Maps API" ([Developer Program benefits](https://developers.google.com/profile/help/benefits)).
- "Cloud credits may be spent on any eligible Google Cloud or Google Maps Platform product. See Discount Exclusions" ([Developer Program benefits](https://developers.google.com/profile/help/benefits)).
- "Monthly Google Cloud credits expire one year after the date they are granted" ([Developer Program benefits](https://developers.google.com/profile/help/benefits)).
- The exclusions list names "Database Backups", "Archival, Coldline, and BigQuery physical storage", and "Pre-general availability offerings". It does not name Cloud SQL instances, Firestore, or Standard-class Cloud Storage ([Discount Exclusions](https://cloud.google.com/skus/exclusions)).
- "Spend caps are available for the following API-based services": Gemini API, Gemini Enterprise Agent Platform, Cloud Run, and Cloud Run functions ([spend cap budgets](https://docs.cloud.google.com/billing/docs/how-to/budgets-spend-caps)).
- A spend cap is "scoped to a single Google Cloud project and a single eligible service" ([spend cap budgets](https://docs.cloud.google.com/billing/docs/how-to/budgets-spend-caps)).

Result: Cloud SQL, Firestore, and Cloud Storage cannot be put under a spend cap. The credit applies to them by the general wording of the benefits page. No page names these three services one by one.

## Sign-in options side by side

| Option | Sign-in lifetime by default | Can you change it | Code by email | Google sign-in | Cost at 20 learners |
| --- | --- | --- | --- | --- | --- |
| Clerk Hobby | 7 days, fixed | No | Yes, Clerk sends the email | Yes | $0 |
| Clerk Pro | 7 days | Yes, 5 minutes to 10 years | Yes | Yes | $25 a month, or $20 billed yearly |
| Built in FastAPI | Any value that Suro codes | Yes | Yes, through an email service | Yes | $0 |
| Supabase Auth, Free | No fixed end | A limit needs the Pro plan | Yes, a six-digit code. Needs custom SMTP | Yes | $0 |
| Firebase Authentication, or Identity Platform | No fixed end | Optional cookie of 5 minutes to 2 weeks | No page read shows one. Email link only | Yes | $0 |
| Neon Managed Better Auth, Free | Not verified | Not verified | Yes. Needs custom SMTP for production | Yes | $0 |

Sources are in the section of each option.

| Option | How FastAPI checks the sign-in | Source |
| --- | --- | --- |
| Clerk | Official Python SDK, `authenticate_request`. Or a JWKS check with a JWT library | [Clerk Python SDK](https://github.com/clerk/clerk-sdk-python/blob/main/README.md), [manual JWT verification](https://clerk.com/docs/guides/sessions/manual-jwt-verification) |
| Built in FastAPI | Suro's own cookie or token. Google ID token through `google-auth` | [google-auth `id_token`](https://googleapis.dev/python/google-auth/latest/reference/google.oauth2.id_token.html) |
| Supabase Auth | Official Python library, `get_claims`. Or a JWKS check. Or a call to the Auth server | [Supabase Python reference](https://supabase.com/docs/reference/python/auth-getclaims), [Supabase JWTs](https://supabase.com/docs/guides/auth/jwts) |
| Firebase Authentication | Official Admin SDK, `auth.verify_id_token(id_token)`. Or a JWT library | [verify ID tokens](https://firebase.google.com/docs/auth/admin/verify-id-tokens) |
| Neon Managed Better Auth | JWKS check with PyJWT. Neon gives a Python example. No Python SDK | [Neon JWT plugin](https://neon.com/docs/auth/guides/plugins/jwt) |

## Clerk

### The free plan today

- Hobby is "Free" with "No credit card required" ([Clerk pricing](https://clerk.com/pricing)).
- "50,000 MRU limit per app". "A user counts as retained when they return at least 24 hours after signing up" ([Clerk pricing](https://clerk.com/pricing)).
- "Up to 3 dashboard seats" and "Custom domain" ([Clerk pricing](https://clerk.com/pricing)).
- Social connections: "Up to 3" ([Clerk pricing](https://clerk.com/pricing)).
- Email codes are included: "Authenticate with a six-digit code sent to the user's email." Email links are included too ([Clerk pricing](https://clerk.com/pricing)).
- Waitlist mode is included. Suro does not need it, because Suro's own server counts the places ([Clerk pricing](https://clerk.com/pricing)).
- Not included on Hobby: removal of the Clerk branding, custom email templates, multi-factor authentication, passkeys, user bans, and the blocklist ([Clerk pricing](https://clerk.com/pricing)).

### The sign-in lifetime

- Hobby has a "Fixed, 7 day session lifetime". The feature table says "Fixed to 7 days" ([Clerk pricing](https://clerk.com/pricing)).
- "Maximum lifetime is the duration after which a session expires regardless of the user's activity on your site" ([session options](https://clerk.com/docs/guides/secure/session-options)).
- "This setting defaults to 7 days on newly created instances. Setting a custom maximum lifetime requires a paid plan for production use" ([session options](https://clerk.com/docs/guides/secure/session-options)).
- Result on Hobby: a learner signs in again 7 days after each sign-in, even if the learner uses Suro every day.
- The inactivity timeout also "requires a paid plan for production use". It is off by default ([session options](https://clerk.com/docs/guides/secure/session-options)).

### What a longer sign-in costs

- Pro costs "$25/mo, $20/mo billed annually". Business costs "$300/mo, $250/mo billed annually" ([Clerk pricing](https://clerk.com/pricing)).
- Pro includes "Custom session lifetime": "Set a maximum session duration, from 5 minutes to 10 years" ([Clerk pricing](https://clerk.com/pricing)).
- The add-on list has no item for the sign-in lifetime. The cheapest price for a longer sign-in is the Pro plan ([Clerk pricing](https://clerk.com/pricing)).
- Yearly billing means $240 for one year.
- "Changes to session lifetime settings only affect new sessions" ([session options](https://clerk.com/docs/guides/secure/session-options)).
- Chrome limits the lifetime: users "will be signed out within 400 days, even if the session lifetime is set to a longer duration" ([session options](https://clerk.com/docs/guides/secure/session-options)).

### Production needs

- "You will need to have a domain you own." "You will need to be able to add DNS records on your domain" ([deploy to production](https://clerk.com/docs/guides/development/deployment/production)).
- For social sign-in in production, the shared credentials "are not secure and you will need to provide your own" ([deploy to production](https://clerk.com/docs/guides/development/deployment/production)).
- "Google OAuth 2.0 does not allow apps to use WebViews for authentication" ([Clerk Google guide](https://clerk.com/docs/guides/configure/auth-strategies/social-connections/google)).

### The check in FastAPI

- The package is `clerk-backend-api`. Version 7.2.0 was released on 2026-11-30 ([PyPI](https://pypi.org/pypi/clerk-backend-api/json)).
- `authenticate_request` authenticates "a request from your app's frontend ... to a Python backend (Django, Flask, and other Python web frameworks)" ([Clerk Python SDK](https://github.com/clerk/clerk-sdk-python/blob/main/README.md)).
- The README example takes an `httpx.Request` and returns `request_state.is_signed_in`. The README does not name FastAPI ([Clerk Python SDK](https://github.com/clerk/clerk-sdk-python/blob/main/README.md)).
- Without the SDK, the server reads the token "from the `Authorization` header for cross-origin requests" ([manual JWT verification](https://clerk.com/docs/guides/sessions/manual-jwt-verification)).
- The public keys are at "your Frontend API URL followed by `/.well-known/jwks.json`" ([manual JWT verification](https://clerk.com/docs/guides/sessions/manual-jwt-verification)).

### Account deletion

- `deleteUser()` "Deletes the given User" ([deleteUser](https://clerk.com/docs/reference/backend/user/delete-user)).
- "Bulk deletion of users cannot currently be done through the Clerk Dashboard or programmatically" ([manage users](https://clerk.com/docs/guides/users/managing)).

## Sign-in built in FastAPI

### What Suro must build and keep working

| Part | What Suro builds | Library or service that covers it | Source |
| --- | --- | --- | --- |
| Code generation | A random six-digit code for each request | Python `secrets`, which is "for generating cryptographically strong random numbers suitable for ... account authentication" | [Python `secrets`](https://docs.python.org/3/library/secrets.html) |
| Code storage and expiry | A table with the code hash, the expiry time, and the count of wrong tries | No library read covers this. `secrets.compare_digest` gives a "constant-time compare" | [Python `secrets`](https://docs.python.org/3/library/secrets.html) |
| Rate limits | A limit on codes for each email address and each IP address | No library read covers this in full | See "Not verified" |
| Email sending | A call to an email service, and the handling of a failed send | One service from the table below | See the table below |
| Sign-in state | A server-side record or a signed cookie, with the lifetime that Suro sets | Starlette `SessionMiddleware`: "signed cookie-based HTTP sessions", `max_age` "Defaults to 2 weeks" | [Starlette middleware docs](https://github.com/Kludex/starlette/blob/main/docs/middleware.md) |
| Two origins | A cookie or a bearer token that works from the Cloudflare Pages origin to the Cloud Run origin | FastAPI `CORSMiddleware`, with `allow_credentials` and explicit origins | [FastAPI CORS](https://fastapi.tiangolo.com/tutorial/cors/) |
| Google sign-in | A check of the Google ID token, and a link from the Google account to the Suro account | `google-auth`: `id_token.verify_oauth2_token(token, request, client_id)`. Or Authlib for the redirect flow | [google-auth `id_token`](https://googleapis.dev/python/google-auth/latest/reference/google.oauth2.id_token.html), [Authlib FastAPI](https://docs.authlib.org/en/latest/oauth2/client/web/fastapi.html) |
| Account deletion | Deletion of Suro's own rows. No outside account exists | None needed | Not applicable |

Notes on the parts:

- **Two origins.** `pages.dev` and `run.app` are different sites. A cookie with `SameSite=Lax` is sent "only for requests originating from the same site that set the cookie", plus some top-level navigations ([MDN `Set-Cookie`](https://developer.mozilla.org/en-US/docs/Web/HTTP/Reference/Headers/Set-Cookie)).
- A cookie with `SameSite=None` is sent "with both cross-site and same-site requests", and "The Secure attribute must also be set" ([MDN `Set-Cookie`](https://developer.mozilla.org/en-US/docs/Web/HTTP/Reference/Headers/Set-Cookie)).
- Safari blocks that cross-site cookie: "Cookies for cross-site resources are now blocked by default across the board" ([WebKit, 2020](https://webkit.org/blog/10218/full-third-party-cookie-blocking-and-more/)).
- Result: a cookie sign-in needs the frontend and the backend on one site, such as two subdomains of the domain that the owner buys.
- With `allow_credentials`, "None of `allow_origins`, `allow_methods` and `allow_headers` can be set to `['*']`" ([FastAPI CORS](https://fastapi.tiangolo.com/tutorial/cors/)).
- **A custom domain for Cloud Run.** Google lists three ways: "a global external Application Load Balancer (Recommended)", "Cloud Run domain mapping (Limited availability and Preview)", and Firebase Hosting ([Cloud Run custom domains](https://docs.cloud.google.com/run/docs/mapping-custom-domains)).
- Domain mapping is available in `asia-southeast1`. But domain mappings "are not production-ready" because of "latency issues" ([Cloud Run custom domains](https://docs.cloud.google.com/run/docs/mapping-custom-domains)).
- A proxy on the Cloudflare side that forwards the API path to Cloud Run puts both on one host. This is a design option, not a provider claim.
- **Google sign-in.** The Google library "does not maintain signed-in status or session state for your web app" ([Google Identity Services migration](https://developers.google.com/identity/gsi/web/guides/migration)).
- The server must check that `aud` is Suro's client ID, that `iss` is Google, and that `exp` has not passed ([verify the Google ID token](https://developers.google.com/identity/gsi/web/guides/verify-google-id-token)).
- "Only use the Google ID token's sub field as the unique identifier for the user" ([verify the Google ID token](https://developers.google.com/identity/gsi/web/guides/verify-google-id-token)).
- Google also asks for a check of the CSRF token "using the double-submit-cookie pattern" ([verify the Google ID token](https://developers.google.com/identity/gsi/web/guides/verify-google-id-token)).
- "Android and iOS webviews are not supported for user sign-in" ([supported browsers](https://developers.google.com/identity/gsi/web/guides/supported-browsers)).
- With Authlib, FastAPI needs `SessionMiddleware` "to save temporary code & state in session" ([Authlib FastAPI](https://docs.authlib.org/en/latest/oauth2/client/web/fastapi.html)).

### The libraries and their maintenance status

Release dates come from the PyPI record of each package.

| Library | Latest release | Covers | Status from its own source |
| --- | --- | --- | --- |
| Authlib | 1.9.11 on 2026-12-02 | The Google redirect flow (OAuth 2.0 and OpenID Connect client) | Three releases in November 2026 ([PyPI](https://pypi.org/pypi/Authlib/json)) |
| google-auth | 2.63.3 on 2026-12-04 | The check of a Google ID token | Two releases in the last 7 days ([PyPI](https://pypi.org/pypi/google-auth/json)) |
| PyJWT | 2.15.1 on 2026-09-28 | Signed tokens, and `PyJWKClient` for a JWKS endpoint | Four releases from May to September 2026 ([PyPI](https://pypi.org/pypi/PyJWT/json), [PyJWT usage](https://pyjwt.readthedocs.io/en/stable/usage.html)) |
| fastapi-users | 15.0.5 on 2026-03-27 | Register, password login, password reset, email verification, social OAuth2, cookie or header transport | "This project is now in maintenance mode." "No new features will be added" ([README](https://github.com/fastapi-users/fastapi-users/blob/master/README.md)) |
| itsdangerous | 2.2.0 on 2024-04-16 | The signing behind a signed cookie | No release since April 2024 ([PyPI](https://pypi.org/pypi/itsdangerous/json)) |

- The fastapi-users feature list has no sign-in with a code by email ([README](https://github.com/fastapi-users/fastapi-users/blob/master/README.md)).
- No library read covers the code by email from end to end. Suro writes that part.

### Email services for the code

| Service | Free plan today | Daily cap | Needs the owner's domain with DNS records | Source |
| --- | --- | --- | --- | --- |
| Resend | 3,000 emails a month, 3 domains | 100 a day | Yes. Without one, it sends only "to the email address associated with your Resend account" | [Resend pricing](https://resend.com/pricing), [Resend 403 error](https://resend.com/docs/knowledge-base/403-error-resend-dev-domain) |
| Brevo | "Free forever, no credit card needed" | 300 a day, after Brevo approves the account | Not verified. Domains "from free email services ... cannot be authenticated" | [Brevo pricing](https://www.brevo.com/pricing/), [Brevo domain help](https://help.brevo.com/hc/en-us/articles/12163873383186) |
| Mailjet | 6,000 emails a month | 200 a day | A sender address or a domain must be validated | [Mailjet pricing](https://www.mailjet.com/pricing/), [Mailjet senders](https://dev.mailjet.com/email/guides/senders-and-domains/) |
| Mailtrap | 4,000 emails a month, 1 domain | 150 a day | Yes, with DNS records | [Mailtrap pricing](https://mailtrap.io/pricing/), [Mailtrap domains](https://help.mailtrap.io/article/69-sending-domain-setup) |
| Mailgun | 100 emails a day, 1 custom domain | 100 a day | Yes, and a payment card. Without a card, it sends only to "Authorized Recipients" | [Mailgun pricing](https://www.mailgun.com/pricing/), [Mailgun authorized recipients](https://help.mailgun.com/hc/en-us/articles/217531258-Authorized-Recipients) |
| Postmark | 100 emails a month. "It never expires" | None stated | Yes. Before approval, it sends only "to email addresses on any domains you own" | [Postmark pricing](https://postmarkapp.com/pricing), [Postmark approval](https://postmarkapp.com/support/article/1084-how-does-the-account-approval-process-work) |
| Amazon SES | No lasting free plan on the page. $0.16 for each 1,000 emails on the Essentials plan | 200 a day in the sandbox | Yes. The sandbox sends only "to verified email addresses and domains" | [SES pricing](https://aws.amazon.com/ses/pricing/), [SES sandbox](https://docs.aws.amazon.com/ses/latest/dg/request-production-access.html) |
| SendGrid | Not verified. The page shows "Free trial" and says that the email products moved to Twilio | Not verified | Not verified | [SendGrid pricing](https://sendgrid.com/en-us/pricing) |

- Volume at 20 learners: with a sign-in of 30 days or more, 20 learners need about 20 to 40 codes a month. With a sign-in each week, they need about 90.
- Every free plan in the table covers that volume. Postmark's 100 a month leaves little room.
- An email service keeps a log of the addresses that it sent to. Resend Free keeps "30-day data retention", and Mailtrap Free keeps "3 days of email logs" ([Resend pricing](https://resend.com/pricing), [Mailtrap pricing](https://mailtrap.io/pricing/)).

## A bundled service for sign-in and the database

### Supabase (Auth and Postgres)

- Free costs $0 a month, with a "Limit of 2 active projects" ([Supabase pricing](https://supabase.com/pricing)).
- Free includes "50,000 monthly active users", "500 MB database size", "Shared CPU" with "500 MB RAM", "5 GB egress", and "1 GB file storage" ([Supabase pricing](https://supabase.com/pricing)).
- Free has no automatic backups ([Supabase pricing](https://supabase.com/pricing)).
- Pro costs "From $25 / month". On Pro, pausing is "Never" ([Supabase pricing](https://supabase.com/pricing)).
- **Sign-in lifetime.** "A session is created when a user signs in. By default, it lasts indefinitely" ([Supabase sessions](https://supabase.com/docs/guides/auth/sessions)).
- A limit on the lifetime "is only available on Pro Plans and up" ([Supabase sessions](https://supabase.com/docs/guides/auth/sessions)).
- **Code by email.** "Users enter a six-digit code sent to their email address." The email template must include the `{{ .Token }}` variable ([Supabase passwordless email](https://supabase.com/docs/guides/auth/auth-email-passwordless)).
- "A user can request an OTP only once every 60 seconds, and each OTP expires after 1 hour" ([Supabase passwordless email](https://supabase.com/docs/guides/auth/auth-email-passwordless)).
- **Built-in email.** The built-in server "is not meant for production use". It refuses "to deliver messages to addresses that are not part of the project's team" ([Supabase SMTP](https://supabase.com/docs/guides/auth/auth-smtp)).
- Its limit is "2 messages per hour" ([Supabase SMTP](https://supabase.com/docs/guides/auth/auth-smtp)).
- Result: strangers can sign in by email only after the owner sets custom SMTP. Custom SMTP is "Included in free" ([Supabase pricing](https://supabase.com/pricing)).
- With custom SMTP, the first limit is "30 messages per hour", and the owner can raise it ([Supabase SMTP](https://supabase.com/docs/guides/auth/auth-smtp)).
- **Google sign-in.** Social OAuth providers are "Included in free" ([Supabase pricing](https://supabase.com/pricing), [Supabase Google guide](https://supabase.com/docs/guides/auth/social-login/auth-google)).
- **The check in FastAPI.** `get_claims` verifies "the JWT against the server's JSON Web Key Set endpoint" ([Supabase Python reference](https://supabase.com/docs/reference/python/auth-getclaims)).
- The JWKS endpoint "does not return any keys if you are not using asymmetric JWT signing keys" ([Supabase JWTs](https://supabase.com/docs/guides/auth/jwts)).
- The `supabase` package is at version 2.34.1, released on 2026-11-06 ([PyPI](https://pypi.org/pypi/supabase/json)).
- **Account deletion.** `supabase.auth.admin.delete_user(id)` "Requires a `secret` key" ([Supabase Python reference](https://supabase.com/docs/reference/python/auth-admin-deleteuser)).
- **Connection from Cloud Run.** "Direct connections are on IPv6, or on IPv4 if the project has the IPv4 add-on." "The shared pooler is IPv4-only on every plan" ([Supabase connections](https://supabase.com/docs/guides/database/connecting-to-postgres)).
- **Region.** "Southeast Asia (Singapore), `ap-southeast-1`" ([Supabase regions](https://supabase.com/docs/guides/platform/regions)).
- Idle behavior is in "What a free plan does to an idle database" below.

### Firebase Authentication and Firestore (and Identity Platform)

- The Spark plan needs "No payment method". Authentication includes "50K MAUs" ([Firebase pricing](https://firebase.google.com/pricing)).
- Identity Platform "serves as the backend for Firebase Authentication with Identity Platform and offers identical features" ([product comparison](https://docs.cloud.google.com/identity-platform/docs/product-comparison)).
- Identity Platform prices email and social sign-in at "$0.00 (Free)" for 0 to 50,000 monthly active users ([Identity Platform pricing](https://cloud.google.com/identity-platform/pricing)).
- **Sign-in lifetime.** "Firebase ID tokens are short lived and last for an hour; the refresh token can be used to retrieve new ID tokens" ([manage sessions](https://firebase.google.com/docs/auth/admin/manage-sessions)).
- "Refresh tokens expire only when one of the following occurs": the user is deleted, the user is disabled, or "a major account change is detected" ([manage sessions](https://firebase.google.com/docs/auth/admin/manage-sessions)).
- An optional server cookie has "custom expiration times ranging from 5 minutes to 2 weeks" ([session cookies](https://firebase.google.com/docs/auth/admin/manage-cookies)).
- **Code by email.** Firebase signs in a user "by sending them an email containing a link". The page describes no typed code ([email link sign-in](https://firebase.google.com/docs/auth/web/email-link-auth)).
- **Built-in email.** "Email link sign-in emails": "5 emails/day" on Spark and "25,000 emails/day" on Blaze ([Firebase Authentication limits](https://firebase.google.com/docs/auth/limits)).
- "Please add a billing instrument to go beyond 5 email link sign-in emails" ([Firebase Authentication limits](https://firebase.google.com/docs/auth/limits)).
- Result: strangers can sign in by email link only on the Blaze plan, which needs a billing account. Custom SMTP is not needed for the volume.
- **The check in FastAPI.** `decoded_token = auth.verify_id_token(id_token)` in the Admin SDK for Python ([verify ID tokens](https://firebase.google.com/docs/auth/admin/verify-id-tokens)).
- The `firebase-admin` package is at version 7.8.0, released on 2026-11-12 ([PyPI](https://pypi.org/pypi/firebase-admin/json)).
- **Account deletion.** `auth.delete_users([...])` in the Admin SDK for Python. The limit is "10 accounts/second" ([manage users](https://firebase.google.com/docs/auth/admin/manage-users), [Firebase Authentication limits](https://firebase.google.com/docs/auth/limits)).
- Firestore facts are in "The database" below. Firestore has no pause and no idle state on the pages read.

### Neon (Postgres and Managed Better Auth)

- "The Free plan is permanent (not a trial); no credit card required" ([Neon pricing](https://neon.com/pricing)).
- Free includes sign-in for "Up to 60,000 MAU per project" ([Neon auth, about](https://neon.com/docs/auth/about)).
- Managed Better Auth is "available for AWS regions only" ([Neon auth, about](https://neon.com/docs/auth/about)).
- **Does it work with a Python backend?** Neon documents a Python check of its token with `PyJWT`, against the JWKS endpoint ([Neon JWT plugin](https://neon.com/docs/auth/guides/plugins/jwt)).
- The tokens "expire in 15 minutes". The plugin "is not a substitute for session management in browser-based apps" ([Neon JWT plugin](https://neon.com/docs/auth/guides/plugins/jwt)).
- But the roadmap lists "Standalone frontend + backend" as "Coming soon" ([Neon auth roadmap](https://neon.com/docs/auth/roadmap)).
- "Architectures where frontend and backend are separate deployments ... are not yet supported" ([Neon auth roadmap](https://neon.com/docs/auth/roadmap)).
- Suro's frontend on Cloudflare Pages and backend on Cloud Run is that architecture.
- The supported frameworks are Next.js, Vite with React, React Router, and TanStack Router. The SDK is TypeScript ([Neon auth roadmap](https://neon.com/docs/auth/roadmap)).
- **Code by email.** Email OTP is supported. "OTP generation and delivery are handled automatically" ([Neon email OTP](https://neon.com/docs/auth/guides/plugins/email-otp)).
- **Built-in email.** The shared sender "is rate-limited and does not support verification links. A custom SMTP provider is required for both" ([Neon production checklist](https://neon.com/docs/auth/production-checklist)).
- **Google sign-in.** "Google sign-in uses Neon's shared Google client by default. It's for development only" ([Neon auth overview](https://neon.com/docs/auth/overview)).
- **Sign-in lifetime.** Not verified. The pages read state the 15-minute token, but no lifetime for the sign-in.
- **Account deletion.** Not verified. The pages read show no call that deletes a user.

### Other bundled options

No other first-party service that bundles sign-in and a database was read. Auth0 was read for issue 15 on 2026-11-29 and was not read again.

## The database

### What Suro stores, and the shape

- The list in issue 51 has relations between its items: a learner has sessions, and a session has objectives, concepts, quiz questions, judged answers, and a conversation.
- The size is small. An estimate: 20 learners x 50 sessions x 200 KB of text is about 200 MB. This is an assumption, not a measured figure.
- Both a relational database and a document database can hold this data. The choice changes the query code and a later change, not the cost.

### On Google Cloud

#### Cloud SQL for PostgreSQL in Singapore

| Item | Price in Singapore | Source |
| --- | --- | --- |
| `db-f1-micro`, shared core, 0.6 GiB RAM | $0.0147 an hour, $10.731 a month | [Cloud SQL pricing](https://cloud.google.com/sql/pricing) |
| `db-g1-small`, shared core, 1.7 GiB RAM | $0.049 an hour, $35.77 a month | [Cloud SQL pricing](https://cloud.google.com/sql/pricing) |
| One dedicated vCPU, before memory | $42.194 a month | [Cloud SQL pricing](https://cloud.google.com/sql/pricing) |
| Dedicated memory | $7.154 for each GiB a month | [Cloud SQL pricing](https://cloud.google.com/sql/pricing) |
| SSD storage | $0.238 for each GiB a month | [Cloud SQL pricing](https://cloud.google.com/sql/pricing) |
| HDD storage | $0.126 for each GiB a month | [Cloud SQL pricing](https://cloud.google.com/sql/pricing) |
| Backups (used) | $0.112 for each GiB a month | [Cloud SQL pricing](https://cloud.google.com/sql/pricing) |
| IPv4 address while idle | $0.014 an hour, $10.22 a month | [Cloud SQL pricing](https://cloud.google.com/sql/pricing) |

- The page has one price list for MySQL and PostgreSQL.
- The settings page gives "minimum 10 GB" for the storage size of an instance, in its text on the storage increase limit ([Cloud SQL instance settings](https://docs.cloud.google.com/sql/docs/postgres/instance-settings)).
- **The floor price.** $10.731 for `db-f1-micro` + 10 GiB x $0.238 for SSD storage = $13.11 a month. With HDD storage, it is $10.731 + $1.26 = $11.99 a month.
- HDD is for the "Cloud SQL Enterprise edition only". The shared-core series is in that edition ([Cloud SQL instance settings](https://docs.cloud.google.com/sql/docs/postgres/instance-settings)).
- Backups add $0.112 for each GiB used.
- **The IPv4 charge.** The page lists "IPv4 addresses while idle" and does not define "idle". A new instance gets a public IP address by default ([connect from Cloud Run](https://docs.cloud.google.com/sql/docs/postgres/connect-run)).
- If the charge applies to a running instance, the floor is $13.11 + $10.22 = $23.33 a month. This is Not verified.
- "Instance pricing is charged for every second that the instance is running" ([Cloud SQL pricing](https://cloud.google.com/sql/pricing)). There is no scale to zero.
- The shared-core types are "designed to provide low-cost test and development instances only. Don't use them for production instances" ([Cloud SQL instance settings](https://docs.cloud.google.com/sql/docs/postgres/instance-settings)).
- They "are not covered by the Cloud SQL SLA" ([Cloud SQL pricing](https://cloud.google.com/sql/pricing)).
- **Against the $20 cap.** Cloud SQL is not a service that a spend cap can cover. The $13.11 is outside the Cloud Run spending cap.
- **Against the credits.** $13.11 is more than the $10 monthly credit. Cloud Run already draws on the same credit.
- **Do the credits pay for it?** The benefits page covers "any eligible Google Cloud ... product". The exclusions list names "Database Backups", so the backup storage may not be covered.
- Data moves free between Cloud SQL and Google products inside one continent ([Cloud SQL pricing](https://cloud.google.com/sql/pricing)).

#### Firestore in Singapore

- Free quota: "Stored data 1 GiB", "Document reads 50,000 per day", "Document writes 20,000 per day", "Document deletes 20,000 per day", and "Outbound data transfer 10 GiB per month" ([Firestore pricing](https://cloud.google.com/firestore/pricing)).
- The Singapore price table shows the same free quota. The prices "reflect the price beyond the free quota" ([Firestore pricing](https://cloud.google.com/firestore/pricing)).
- Result: the free quota applies on a billed project and in Singapore.
- "Firestore allows exactly one free database per project" ([Firestore pricing](https://cloud.google.com/firestore/pricing)).
- "Quotas are applied daily and reset around midnight Pacific time" ([Firestore pricing](https://cloud.google.com/firestore/pricing)).
- The pages read state no mode condition and no region condition for the free quota. The page is for the Standard edition.
- The Enterprise edition has its own free quota ([Firebase pricing](https://firebase.google.com/pricing)).
- Two pages differ on which database is free. One says that named databases "do not qualify for the free quota" ([Firestore pricing](https://cloud.google.com/firestore/pricing)).
- The other says that "The first database you create (regardless of its ID) qualifies" ([Firebase Firestore pricing](https://firebase.google.com/docs/firestore/pricing)). The default database is free on both readings.
- Prices in Singapore past the quota: reads $0.0369, writes $0.1107, and deletes $0.0123 for each 100,000 documents. Storage costs $0.1846 for each GiB a month ([Firestore pricing](https://cloud.google.com/firestore/pricing)).
- Singapore (`asia-southeast1`) is a Firestore location. "Once you provision a database instance, you cannot change its location setting" ([Firestore locations](https://firebase.google.com/docs/firestore/locations)).
- An estimate of use: 20 learners x 200 writes a day = 4,000 writes a day. 20 learners x 1,000 reads a day = 20,000 reads a day. Both are inside the quota. These are assumptions.
- Firestore is a document database, not a SQL database.
- **Do the credits pay for it?** The benefits page names Firebase. Firestore is not on the exclusions list. Firestore is outside the Cloud Run spending cap.

#### Other Google Cloud options

- **A virtual machine with PostgreSQL.** The Always Free `e2-micro` instance is only "in one of the following US regions": `us-west1`, `us-central1`, `us-east1` ([Google Cloud free features](https://docs.cloud.google.com/free/docs/free-cloud-features)). The Singapore price was not read.
- **SQLite on a Cloud Storage volume.** "Cloud Storage FUSE does not provide concurrency control for multiple writes (file locking) to the same file." "The last write wins and all previous writes are lost" ([Cloud Storage volume mounts](https://docs.cloud.google.com/run/docs/configuring/services/cloud-storage-volume-mounts)).
- AlloyDB, Spanner, and Bigtable were not read. They are built for larger loads.

### Outside Google Cloud

#### Neon Free (Postgres)

- 100 projects, "100 CU-hours/project", "1 GB of Postgres storage per project", and 5 GB of egress for each project ([Neon pricing](https://neon.com/pricing), [Neon plans](https://neon.com/docs/introduction/plans)).
- 100 CU-hours is "enough to run a 0.25 CU compute in a project for 400 hours/month" ([Neon plans](https://neon.com/docs/introduction/plans)).
- Past the limit, "your compute is suspended until the next billing period or until you upgrade". "None of these limits delete your data" ([Neon plans](https://neon.com/docs/introduction/plans)).
- The history for a restore is "Up to 6 hours" on Free ([Neon plans](https://neon.com/docs/introduction/plans)).
- Singapore is a region: "AWS Asia Pacific (Singapore): `aws-ap-southeast-1`" ([Neon regions](https://neon.com/docs/introduction/regions)).
- Paid step: Launch has "no monthly minimum". Compute costs $0.106 for each CU-hour, and storage costs $0.35 for each GB a month ([Neon pricing](https://neon.com/pricing)).
- An always-on 0.25 CU compute on Launch costs 0.25 x 730 x $0.106 = $19.35 a month, plus storage.
- Neon is not a Google Cloud product, so the Google credits do not apply.

#### Supabase Free (Postgres)

- The limits are in the bundled section above: 500 MB database, no automatic backups, and a pause after low activity.
- Supabase is not a Google Cloud product, so the Google credits do not apply.

#### Other options that were read briefly

| Option | Free plan today | Type | Idle behavior | Source |
| --- | --- | --- | --- | --- |
| Turso | $0, 100 databases, 5 GB, 500 million rows read a month | SQLite-compatible, not Postgres | "Idle databases cost only storage" | [Turso pricing](https://turso.tech/pricing) |
| Cloudflare D1 | 5 million rows read a day, 100,000 rows written a day, 5 GB | SQLite-based, not Postgres | "Scale-to-zero: You are not billed for hours" | [D1 pricing](https://developers.cloudflare.com/d1/platform/pricing/) |
| MongoDB Atlas Free | Not read | Document database | "Atlas automatically pauses Free clusters after 30 days of inactivity where there are zero connections" | [Atlas Free limits](https://www.mongodb.com/docs/atlas/reference/free-shared-limitations/) |

How a Python server on Cloud Run connects to Turso or D1 was not read.

### What a free plan does to an idle database

| Service | What "idle" means | What happens | After how long | How it wakes | Wake-up delay | Is data deleted |
| --- | --- | --- | --- | --- | --- | --- |
| Supabase Free | The whole project has too few database queries | The project is paused | "Low activity over a 7-day period" | A person clicks "Resume project" in the dashboard | Not verified | Not while paused. One-click restore lasts "up to 1 year". After that, the owner can download a backup |
| Neon Free | The compute has no queries | The compute scales to zero | 5 minutes. "Cannot be turned off" on Free | By itself, on the next query | "A few hundred milliseconds" | No page read says so |
| Firestore | Not applicable | Nothing on the pages read | Not applicable | Not applicable | None | No page read says so |
| Cloud SQL | Not applicable. It is always on | It bills each second | Not applicable | Not applicable | None | No page read says so |
| MongoDB Atlas Free | Zero connections to the cluster | The cluster is paused | 30 days | A person resumes it | Not verified | Not verified |

Supabase details:

- "A Free plan project is considered inactive if it does not receive sufficient user database activity over the past week" ([Supabase project pausing](https://supabase.com/docs/guides/platform/free-project-pausing)).
- "Typically a few user requests to the database each day over the previous week is enough to keep the project from being paused" ([Supabase project pausing](https://supabase.com/docs/guides/platform/free-project-pausing)).
- Supabase sends "A warning email roughly one week before the pause takes effect" ([Supabase project pausing](https://supabase.com/docs/guides/platform/free-project-pausing)).
- "You can restore a paused project for up to 1 year after it was paused." "The project will return to its previous state, including data and configurations" ([Supabase project pausing](https://supabase.com/docs/guides/platform/free-project-pausing)).
- "After the restore window, you can download your project's backup file, and Storage objects from the project dashboard" ([Supabase upgrading](https://supabase.com/docs/guides/platform/upgrading)).
- The trigger is the activity of the whole project, not of one learner. One learner who is idle for months does not pause the project while others use Suro.
- Supabase Auth is part of the project. So a pause probably stops sign-in too. No page read states this, so it is Not verified.

Neon details:

- "When your database is inactive, it automatically scales to zero after 5 minutes." "No manual intervention is required" ([Neon scale to zero](https://neon.com/docs/introduction/scale-to-zero)).
- "Once you query the database again, it reactivates automatically within a few hundred milliseconds" ([Neon scale to zero](https://neon.com/docs/introduction/scale-to-zero)).
- That figure does not count "the physical distance between your application and database" ([Neon connection latency](https://neon.com/docs/connect/connection-latency)).
- No page read says that Neon pauses or deletes a Free project that is idle for weeks or months.

## The file storage on Google Cloud

### Prices in Singapore

| Item | Price | Source |
| --- | --- | --- |
| Standard storage, single region | $0.020 for each GiB a month | [Cloud Storage pricing](https://cloud.google.com/storage/pricing) |
| Class A operations, such as an upload or a list | $0.005 for each 1,000 | [Cloud Storage pricing](https://cloud.google.com/storage/pricing) |
| Class B operations, such as a read | $0.0004 for each 1,000 | [Cloud Storage pricing](https://cloud.google.com/storage/pricing) |
| Delete of an object | Free | [Cloud Storage pricing](https://cloud.google.com/storage/pricing) |
| Data in | Free | [Cloud Storage pricing](https://cloud.google.com/storage/pricing) |
| Data out to a Google Cloud service in the same location | Free | [Cloud Storage pricing](https://cloud.google.com/storage/pricing) |
| Data out to the internet in Asia | $0.12 for each GiB | [Cloud Storage pricing](https://cloud.google.com/storage/pricing) |

### The cost for 20 learners

ADR 0002 says that a material can be 25 MB.

- **Expected volume.** 20 learners x 10 materials x 5 MB = 1,000 MB, about 0.98 GiB. 0.98 x $0.020 = $0.02 a month.
- **Upper volume.** 20 learners x 20 materials x 25 MB = 10,000 MB, about 9.77 GiB. 9.77 x $0.020 = $0.20 a month.
- **Operations.** 400 uploads x $0.005 / 1,000 = $0.002. 4,000 reads x $0.0004 / 1,000 = $0.0016. Both round to $0.00.
- **Data out.** Cloud Run in Singapore reads the bucket in Singapore at no charge. A learner's browser that downloads 1 GiB from the bucket costs $0.12.
- The volumes are assumptions. No learner has used Suro yet.
- The price of data that Cloud Run sends to Anthropic is a Cloud Run network price. It was not read.

### The Always Free quota

- "5 GB-months of regional storage (US regions only) per month", "5,000 Class A Operations per month", and "50,000 Class B Operations per month" ([Google Cloud free features](https://docs.cloud.google.com/free/docs/free-cloud-features)).
- "The Free Tier benefits for Cloud Storage apply only to usage in the `us-east1`, `us-west1`, and `us-central1` regions" ([Google Cloud free features](https://docs.cloud.google.com/free/docs/free-cloud-features)).
- Result: a bucket in Singapore gets no Always Free storage.
- A bucket in a United States region is free up to 5 GB. Each read from Cloud Run in Singapore then crosses regions. The price of that transfer was not read.

### Do the credits pay for it?

- Cloud Storage is a Google Cloud product, so the general wording of the benefits page covers it.
- The exclusions list names "Archival, Coldline" storage. It does not name Standard storage ([Discount Exclusions](https://cloud.google.com/skus/exclusions)).
- Cloud Storage is outside the Cloud Run spending cap.

### Deleting a material

- A delete is a free operation. The minimum storage duration of Standard storage is "None" ([Cloud Storage pricing](https://cloud.google.com/storage/pricing)).
- Suro's server deletes each object when it deletes a learner. No provider does this for Suro.

## A later change

A design option, not a provider claim: Suro's own tables use Suro's own learner ID, and one column holds the ID from the sign-in service. Then a change of the sign-in service changes one column.

| From | What Suro must rebuild | Export path | Do learners enrol again |
| --- | --- | --- | --- |
| Clerk | The token check on the server, the sign-in screens, and the mapping from Clerk user IDs | The Clerk CLI exports users ([migration overview](https://clerk.com/docs/guides/development/migrating/overview)) | No password exists. A learner signs in at the new service with the same email address or Google account |
| Built in FastAPI | Nothing outside Suro. Suro owns the tables | Suro's own database | No, while the email address and the Google `sub` stay in Suro's table |
| Supabase Auth | The token check, the sign-in screens, and the mapping from the Supabase user UUIDs | The `auth` schema is in the project's Postgres. A SQL export covers it ([Supabase auth migration](https://supabase.com/docs/guides/troubleshooting/migrating-auth-users-between-projects)) | Same as Clerk |
| Firebase Authentication | The token check, the sign-in screens, and the mapping from the Firebase UIDs | "The `firebase auth:export` command exports user accounts to JSON and CSV files" ([Firebase CLI auth](https://firebase.google.com/docs/cli/auth)) | Same as Clerk |
| Neon Managed Better Auth | The token check and the sign-in screens | Users are "in your database under the `neon_auth` schema" ([Neon auth overview](https://neon.com/docs/auth/overview)) | Same as Clerk |

- A Google sign-in at a new service needs the new service's redirect address in the owner's Google OAuth client. With the same OAuth client, Google gives the same `sub`. This last point is Not verified.
- Clerk can import from other services. "Better Auth, Firebase, and Supabase exports keep password hashes" ([migration overview](https://clerk.com/docs/guides/development/migrating/overview)). Suro has no passwords, so this does not matter.

Database changes:

| From, to | What Suro must rebuild | Export path and format |
| --- | --- | --- |
| Postgres to Postgres (Neon, Supabase, Cloud SQL) | The connection settings only | `pg_dump` and `pg_restore` ([Neon `pg_dump`](https://neon.com/docs/import/migrate-from-postgres), [Cloud SQL export](https://docs.cloud.google.com/sql/docs/postgres/import-export/import-export-sql), [Supabase backups](https://supabase.com/docs/guides/platform/backups)) |
| Firestore to Postgres | The schema, every query, and a script that turns documents into rows | The managed export writes to a Cloud Storage bucket. It needs billing. The export can be "imported into another Cloud Firestore database" or loaded into BigQuery ([Firestore export](https://firebase.google.com/docs/firestore/manage-data/export-import)) |
| Postgres to Firestore | The schema, every query, and a script that turns rows into documents | A SQL export, then Suro's own script |
| SQLite-based (Turso, D1) to Postgres | The SQL dialect differences and the driver | Not read |

- A Firestore database cannot move to another location. A change of region means a new database and a copy ([Firestore locations](https://firebase.google.com/docs/firestore/locations)).
- Supabase Free has no automatic backups, so the owner makes each export by hand or by script.

Storage changes:

- The database holds the place of each file. A move to another bucket or provider means a copy of each object and an update of each row.

## Cost at 20 learners

Each figure is for one month, at list price, before credits.

| Option | Cost a month | Note |
| --- | --- | --- |
| Clerk Hobby | $0 | Sign-in lifetime fixed at 7 days |
| Clerk Pro | $25, or $20 billed yearly | Sign-in lifetime of the owner's choice |
| Sign-in built in FastAPI | $0 | With a free email plan. The cost is the build and the upkeep |
| Supabase Free, sign-in and database | $0 | The project pauses after about 7 days of low activity |
| Supabase Pro, sign-in and database | $25 | Never pauses |
| Firebase Authentication on Spark | $0 | 5 email-link emails a day |
| Firebase Authentication on Blaze | $0 | Under 50,000 monthly active users. Needs a billing account |
| Neon Managed Better Auth | $0 | Separate frontend and backend "not yet supported" |
| Neon Free database | $0 | Wakes by itself |
| Neon Launch database, always on | $19.35 plus storage | Less if scale to zero stays on |
| Cloud SQL `db-f1-micro` with 10 GiB SSD | $13.11 | Outside the Cloud Run spending cap. More than the $10 credit. $23.33 if the IPv4 charge applies |
| Firestore | $0 | Inside the free quota, by the estimate above |
| Cloud Storage in Singapore | $0.02 to $0.20 | Outside the Cloud Run spending cap |
| Email service for the code | $0 | Six free plans cover the volume |

The domain that the owner buys is needed for Clerk production, and for most email services. Its price was not read.

## What the facts mean for each option

- **Clerk Hobby.** It meets every need on record except the sign-in lifetime.
- **Clerk Pro.** It gives the longer sign-in for $240 to $300 a year. It changes no code.
- **Sign-in built in FastAPI.** It gives any lifetime for $0. Suro owns about eight parts, including the rate limits and the two-origin handling. The custom domain work for Cloud Run comes with it, if the sign-in uses a cookie.
- **Supabase.** One service gives a sign-in with no fixed end and a Postgres database for $0. The pause is the main fact against it: a pause stops Suro until a person acts in a dashboard. It also needs custom SMTP.
- **Firebase.** It gives a sign-in with no fixed end and a document database for $0. It has no typed code by email, only a link. That differs from the method on record.
- **Neon.** The database fits: free, in Singapore, and it wakes by itself. The managed sign-in does not fit today, by Neon's own roadmap.
- **Cloud SQL.** It is the only PostgreSQL option on Google Cloud in this file. It costs more than the monthly credit, and no spend cap can cover it.
- **Firestore.** It is the only Google Cloud database in this file that costs $0 in Singapore. It is a document database.
- **Links between the two choices.** Supabase Auth lives in the Supabase project. Neon's sign-in keeps its users in the Neon database. Clerk, Firebase Authentication, and a self-built sign-in do not need a specific database.

## Safari limits that can shorten a sign-in

These are WebKit facts. Their effect on each option was not tested and is Not verified.

- In WebKit's table, a cookie from the page's own host with "No cloaking" has "No cap" ([WebKit tracking prevention](https://webkit.org/tracking-prevention/)).

- Safari "deletes all cookies created in JavaScript and all other script-writeable storage after 7 days of no user interaction with the website". The storage forms include `LocalStorage` and `IndexedDB` ([WebKit tracking prevention](https://webkit.org/tracking-prevention/)).
- Safari "caps the expiry of any cookies set in the HTTP response to 7 days" when the response comes from a subdomain that resolves through a third-party CNAME ([WebKit tracking prevention](https://webkit.org/tracking-prevention/)).
- A third-party CNAME is one "that differs from the first-party domain and differs from the top frame host's CNAME" ([WebKit tracking prevention](https://webkit.org/tracking-prevention/)).
- What this can mean: a sign-in token that JavaScript keeps in the browser can be lost after 7 days with no visit, in Safari.
- What this can mean: a cookie from an API subdomain can be capped at 7 days in Safari, if that subdomain and the page point to different hosts.
- Clerk keeps its long-lived token "as a cookie on the FAPI domain" ([how Clerk works](https://clerk.com/docs/guides/how-clerk-works/overview)). Whether Safari caps that cookie was not read.
- Chrome caps every cookie: "Cookies can no longer set an expiration date more than 400 days in the future" ([Chrome cookie expiry](https://developer.chrome.com/blog/cookie-max-age-expires)).

## Changed since the earlier research

Compared with `docs/research/free-hosting.md` (read 2026-11-26) and the comments of issue 15 (read 2026-11-29):

- **Clerk.** No change in the limits: 50,000 retained users, 3 social connections, and a sign-in "Fixed to 7 days". Recorded today for the first time: the Pro price of $25 a month or $20 billed yearly, and the limit of 3 dashboard seats.
- **Supabase restore window.** Recorded today for the first time: a paused project can be restored "for up to 1 year". The earlier findings give no restore window.
- **Supabase pause trigger.** The pricing page still says "paused after 1 week of inactivity". The pausing page says "low activity over a 7-day period", with a warning email about a week before the pause.
- **Supabase check in Python.** The earlier file says "SDK not checked". Today: the Python library has `get_claims`, and the project has a JWKS endpoint.
- **Firebase check in Python.** The earlier file says "Not verified". Today: the Admin SDK for Python has `auth.verify_id_token`.
- **Neon check in Python.** The earlier file says "Not verified". Today: Neon documents a Python check, but lists a separate frontend and backend as "not yet supported".
- **Neon wake-up delay.** The earlier file says "Not verified". Today: "a few hundred milliseconds".
- **Neon limits.** No change: 100 projects, 100 CU-hours, 1 GB of storage, 60,000 monthly active users for sign-in.
- **Firebase email link limit.** No change: 5 a day on Spark.
- **Credits.** Issue 13 records a $10 monthly Developer Program credit. The page today ties that credit to a Google AI Pro plan, and says that the standalone Premium subscription "has been deprecated". The amount is the same.
- **Region and credits source.** They are in ADR 0002 and issue 13, not in the comments of issue 6.

## Not verified

- Whether the Developer Program credit pays for Cloud SQL, Firestore, and Cloud Storage. The benefits page gives general wording and an exclusions list. It names none of the three. The owner's confirmation is on record in issue 13.
- Which Google One AI plan the owner has, and so the credit amount today. Issue 13 records $10.
- Whether the credit pays for Cloud SQL backups. The exclusions list names "Database Backups".
- What "IPv4 addresses while idle" means for a running Cloud SQL instance. The floor is $13.11 without the charge and $23.33 with it.
- The price of a global external Application Load Balancer, and the price of an `e2-micro` instance in Singapore.
- The price of data transfer between a United States bucket and Cloud Run in Singapore, and of data that Cloud Run sends to the internet.
- Clerk's limits on the emails that it sends.
- The name of the delete method in the Clerk Python SDK. The docs show `deleteUser()` for the JavaScript SDK and a Backend API.
- Whether `authenticate_request` accepts a FastAPI request as it is. The README example uses an `httpx.Request`.
- The sign-in lifetime of Neon Managed Better Auth, the limit of its shared email sender, and a call that deletes a user.
- Whether Neon pauses or deletes a Free project that is idle for weeks or months. No page read says so.
- Whether Firebase or Identity Platform has a typed code by email. The email link page shows only a link.
- How long a Supabase restore takes, and whether a scheduled query is an allowed way to prevent the pause.
- Whether Cloud Run can reach a Supabase direct connection over IPv6. The shared pooler works over IPv4.
- Where each frontend SDK keeps its token in the browser, and so the effect of the Safari caps on Clerk, Supabase, and Firebase.
- Whether Safari caps a cookie from an API subdomain on Cloud Run when the page is on Cloudflare Pages. Nothing was tested.
- Whether Google gives the same `sub` for a learner after a change of sign-in service.
- Brevo's rule on a sender domain for transactional email, and Mailjet's rule on a sender with no domain.
- SendGrid's free offer. The pricing page shows "Free trial" with no limits in the text that was read.
- Amazon SES price outside the Essentials plan.
- A library for rate limits. `slowapi` has a release from 2026-06-13 on PyPI, but its docs were not read.
- How a Python server connects to Turso or Cloudflare D1, and the MongoDB Atlas free limits.
- The size of Suro's data. The 200 MB figure and the storage volumes are assumptions.
- The domain price, and the cost of the owner's time for the build.
- Auth0, WorkOS, and other sign-in services. They were not read today.
