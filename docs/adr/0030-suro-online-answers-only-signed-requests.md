---
status: accepted
---

# Suro online answers only signed requests, and runs with instance-based billing

Suro's server on Cloud Run refuses each request that does not carry a valid signed token. Until learners can sign in, the token comes from Cloudflare Access, which lets in only the owner. The service uses the instance-based billing of Cloud Run. We chose this because the address of the server is public, no request had a sign-in yet, and Suro works on after it answered a request.

The owner decided points 1, 3, 4, 7, and 9 on 2026-12-27, the first four at the start of the work on [Deploy Suro and make the hosting checks](https://github.com/calmxz/Suro/issues/55). That ticket has the sources and the measurements. Points 2, 5, 6, and 8 are the agent's part.

## The decision

1. **Cloudflare Access is in front of the learner app** until [Sign in with a code by email](https://github.com/calmxz/Suro/issues/81). The owner signs in with a one-time PIN.
2. **A forwarder carries the token.** The code in `web/functions/` runs at Cloudflare, under the address of the learner app. It passes each request under `/api` on to the server, with the token in the header `Cf-Access-Jwt-Assertion`. The forwarder decides nothing. The server verifies the signature, the team, the application, and the end of the token.
3. **Instance-based billing.** With the default billing, Cloud Run gives the processor only during a request, and the split of a material runs after one: see ADR 0012.
4. **A scheduled job reads the database several times a day,** so that Supabase does not pause the project.
5. **The job has a token of its own.** Google signs it, and the server accepts only the service account of the job, on one path. A valid signature of Google is not enough, because Google signs a token for every customer.
6. **One command changes the database online:** `uv run migrate.py apply online`. It writes a dump of Suro's tables to this computer first, as ADR 0023 wants for `suro`.
7. **The server online has no Anthropic key.** Google signs who the server is, and Anthropic gives it a pass that lasts minutes. The owner's computer keeps its key.
8. **The libraries for the AI, for PDFs, and for the bucket do not load at the start.** They are most of the files that a start would read, and Cloud Run reads them slowly. A thread loads the AI library when the server already answers, and the other two load at their first use. On 2026-12-27, this took the wake-up from 28.7 to 7.2 seconds.
9. **A job copies the database to a second private bucket every night,** at 3:00 in Singapore. Google deletes each copy after 30 days. The free plan of Supabase makes no backup, and a bucket at Google survives a fault at Supabase. The job is in `server/backup-job.yaml`, and runs the public image of Postgres. Its account can add and read copies, and cannot change or delete one.

A start on Cloud Run fails when a setting that Suro needs online is not set: see `docs/development.md`. So a forgotten setting cannot open Suro to everybody, and a wrong deployment does not take the place of the one that works.

## Considered options

- **A temporary password that the server checks.** It is less to build. We rejected it because a shared password can leak, and the admin page needs the check of Cloudflare Access anyway: see ADR 0009.
- **Cloudflare Access with no check on the server.** We rejected it because a request can go straight to the address on Cloud Run.
- **An open path for the scheduled job.** We rejected it because each exception from the check weakens it, and the later daily deletion of old accounts needs a safe path too.
- **An Anthropic key in the secret store of Google.** We rejected it because a key can leak, and somebody must replace it by hand.
- **Backups on the owner's computer.** We rejected them because the owner does not want them there, and the computer must be on.
- **Supabase Pro, with daily backups.** We rejected it because it costs $25 a month, and the copies stay at the company of the database.

## Consequences

- The first visit after about 15 idle minutes waits about 8 seconds for the sessions, which is over the limit of 3 seconds. The owner accepted this on 2026-12-27 while only the owner uses Suro, and decides again before the first testers.
- An AI call in the first seconds after a wake-up waits until the AI library has loaded. Other requests do not wait.
- Suro online checks the owner's AI budget against its own database only. It does not see the spending on the owner's computer, so the two together can pass the budget. Only a limit in the Claude Console covers both.
- One always-warm copy costs more than $50 a month with this billing, which is above the Cloud Run cap. If the wake-up is too slow, the next step is another host, first Railway Hobby and then Render Starter, and not an always-warm copy. This replaces that part of ADR 0002.
- An idle copy of the server also costs money, until Cloud Run stops it at most 15 minutes after the last request.
- Each request makes one more stop, at Cloudflare. Its free plan has 100,000 requests a day.
- When the sign-in at Cloudflare ends, Cloudflare answers a request with a redirect to its sign-in. The learner app then asks for a reload, which shows the sign-in. A reload deletes typed text, so the message also says how to keep it: sign in again in a new tab first.
- When the keys of Cloudflare or Google do not arrive, the server answers with 503, and the learner app asks again. It never lets the request pass.
- An old and a new copy of the server can run at the same time during a deployment, also with one instance at most. The log of 2026-12-27 shows two copies side by side for almost 4 minutes. So the reason of ADR 0019 against a mark of lost answers at the start of the server holds.
- [Open the admin page with learners and places](https://github.com/calmxz/Suro/issues/87) can use the same check for the admin path.
- A loss of the database can cost the work of one day. The nightly copy holds no file of a material: those are in the bucket for materials.
- A deleted session stays in the copies for up to 30 days. The owner decides before the first testers whether that is too long: see [Open Suro to the first testers and review real sessions](https://github.com/calmxz/Suro/issues/107).
- Google sends the owner an email when the nightly copy fails, or when its schedule cannot start it. When the schedule is paused or deleted, nobody gets a message.
