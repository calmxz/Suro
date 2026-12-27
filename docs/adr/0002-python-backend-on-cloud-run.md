---
status: accepted
---

# Build the backend in Python with FastAPI, and host it on Google Cloud Run under a spending cap

Suro's backend is Python with FastAPI. It runs on Google Cloud Run in Singapore, and the owner's monthly Google Cloud credits pay for it. A spending cap of $20 a month is set before any stranger gets the address. The React frontend is a static build on Cloudflare Pages. We chose Python because the portfolio must show AI engineering first. We chose Cloud Run because it accepts a 25 MB material, the credits pay for it, and its cost can be capped. Its wake-up time is not documented, so the first build issue measures it.

The decision was made on 2026-11-29 in [Which backend does Suro use?](https://github.com/calmxz/Suro/issues/13). That ticket holds the figures and the points that are not verified. Cloud Run was first on a shortlist, and a hosting test was to confirm it.

On 2026-12-04, the owner chose Cloud Run without that test, in [Do the shortlisted hosting options pass real tests?](https://github.com/calmxz/Suro/issues/17). The first build issue makes the checks that the ticket lists, on the first real deployment. If Cloud Run fails a check, the next hosts are Railway Hobby and then Render Starter.

## Considered options

- **TypeScript on a Node server.** This gives one language across the frontend and the backend. We rejected it because Python is the language that AI engineering work expects. FastAPI publishes an OpenAPI schema, so the frontend still gets generated types.
- **Vercel or Netlify functions.** We rejected them because they cap a request near 4.5 MB, and a material can be 25 MB. Vercel Hobby is also for non-commercial use only.
- **Cloudflare Workers Free.** We rejected it because it allows 10 ms of CPU per request. Counting the pages of a 25 MB PDF is unlikely to fit.
- **Render Free.** It needs no payment card and stops at $0. We rejected it because it sleeps after 15 idle minutes and wakes in about one minute. The owner met this delay, and the page needed a refresh.
- **Fly.io.** We rejected it because it has no spending stop.

## Consequences

- Cloud Run needs a billing account with a payment card. The project otherwise prefers free plans with no card. The spending cap and the credits are what make this acceptable.
- The cap counts the cost before credits and the free tier. At the cap, Suro is offline until the first day of the next month, unless the owner lifts the cap.
- The cap is not instant, and Google bills any overage. The service also runs at most one copy at a time, to bound the cost.
- The cap covers Cloud Run only. Google offers a spending cap for four services, and a database or a bucket is not among them. This was read on 2026-12-07.
- The bucket for the materials is in Singapore, and it bills outside the cap, at about $0.02 to $0.20 a month. A budget alert at $10 on the billing account is the guard. It sends an email and stops nothing.
- The database is not on Google Cloud: see ADR 0007.
- The server sleeps when idle. The frontend must show a waiting message and retry by itself, so that a learner never needs a refresh. Since 2026-12-27, a skeleton takes the place of the message. A screen reader hears that Suro loads the sessions or opens the session.
- One always-warm copy of the server goes on only if the measured wait is too long. The resolution of the backend ticket holds the rule, and the first build issue measures the wait.
- Since 2026-12-27, the service uses instance-based billing, so one always-warm copy costs more than the cap. If the wait is too long, the next step is another host: see ADR 0030.
- Slides and Word files are left out of v1 for now. If the owner wants them, a Gotenberg test on Cloud Run comes first. Gotenberg then runs as a second, private Cloud Run service in the same project, and the same cap covers both services.
- No test ran before the choice of 2026-12-04. Four points are not verified: a stream of several minutes, a 25 MB upload, the wake-up time, and the effect of the cap on an always-warm copy.
- The owner learns Python and TypeScript at the same time.
- Since 2026-12-11, the cap of this ADR has the name "Cloud Run cap", and "AI spending cap" names the most that Suro can spend on AI in one month. The owner chose both terms, so that one term has one meaning. The title and the text above keep the old words, "spending cap". `GLOSSARY.md` has both terms.
