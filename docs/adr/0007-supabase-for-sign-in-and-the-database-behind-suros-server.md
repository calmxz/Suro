---
status: accepted
---

# Use Supabase's free plan for sign-in and the database, behind Suro's server

Suro uses one Supabase project in Singapore, on the free plan, for sign-in and for its Postgres database. A learner signs in with a code by email, or with Google, and stays signed in until the learner signs out. The browser uses Supabase for sign-in only. Suro's server makes every read and write of data, and Supabase's Data API is off. We chose Supabase because the owner wants a sign-in longer than 7 days at no cost, with the typed code. Clerk's free plan fixes the sign-in at 7 days, and a longer one costs $20 to $25 a month.

The owner decided this on 2026-12-07 in [Which sign-in and which database does Suro use, and what does each choice cost?](https://github.com/calmxz/Suro/issues/51). That ticket holds the figures, the sources, and the points that are not verified. It replaces the choice of Clerk in [How do sign-in, the adults-only gate, and per-learner spending limits work?](https://github.com/calmxz/Suro/issues/15).

## Considered options

- **Clerk's free plan.** It was the choice on record, and it needs the least work. We rejected it because a learner signs in again every 7 days. Its Pro plan removes the limit with no code change, for $240 to $300 a year.
- **Sign-in built in FastAPI.** It gives any sign-in lifetime for $0. We rejected it because Suro then builds and secures about eight parts that are not AI engineering.
- **Firebase Authentication.** It has no fixed end to a sign-in. We rejected it because its pages show an email link, and no typed code. Google sign-in does not work in an in-app browser, so the email method must work there.
- **Neon's managed sign-in.** We rejected it because Neon does not support a frontend and a backend that are deployed apart.
- **Neon's free database.** It wakes by itself, and it was the choice next to Clerk. It fell away because Supabase Auth keeps its accounts in the Supabase project's own Postgres.
- **Firestore.** It costs $0 and has no idle state. We rejected it because Suro's records are lists and ledgers, and a later move to Postgres rewrites every query.
- **Cloud SQL.** We rejected it because the smallest instance in Singapore costs about $13 a month. That is more than the monthly credit, and no spending cap covers it.
- **Direct access to the tables from the browser.** Supabase offers it, with access rules in SQL. We rejected it because plain code in the server decides and records: see ADR 0004.

## Consequences

- Supabase pauses a free project after about 7 days of low database activity. A pause stops Suro until the owner clicks "Resume project". One scheduled request each day makes Suro run a small database query. Supabase's warning email is the backup. Since 2026-12-27, the request comes every 6 hours, because Supabase says that a few requests each day are typically enough: see ADR 0030.
- The Pro plan, from $25 a month, never pauses. The owner has not decided whether Suro takes it, or when.
- "Last use" means the last day on which the signed-in learner made any request to Suro's server. It was a working meaning, and the owner confirmed it on 2026-12-08.
- The free plan cannot set an end to a sign-in. So a rule that counts from the last sign-in does not work. Suro's database records the date of each learner's last use.
- Suro deletes a learner's materials and records 6 months after the last use. A waitlist entry stays 3 months. The owner shortened both from 12 months on the same day, as a trial.
- The place rules relied on three Clerk settings against duplicate emails. A Supabase hook that runs before an account is created replaces two of them. It refuses a disposable domain, and an address whose base form is already in use. Cloudflare Turnstile on the sign-in form replaces the bot checks.
- Supabase's own email sender reaches only the project's team. Resend's free plan sends the code, on the owner's domain. The domain is no longer for Clerk.
- The free plan makes no backup. Since 2026-12-27, a job at Google makes one every night: see ADR 0030. Before each change to the structure, `migrate.py apply online` also writes a dump.
- The materials stay in a private bucket on Google Cloud, in Singapore: see ADR 0001. The bucket bills outside the Cloud Run spending cap: see ADR 0002.
- Suro's server verifies the token of each request. A learner with no place gets nothing, whatever the token says.
- A later move to another Postgres host is an export and an import. A later change of the sign-in service changes the token check, the sign-in screens, and the mapping of the account IDs.
- Nothing was deployed or tested before this choice. The build tests the scheduled request, the hook on a Google sign-up, the bot check on the free plan, and the sign-in in Safari.
- Since 2026-12-08, v1 signs in with the code by email only, as a trial. Sign-in with Google waits, so the test of the hook on a Google sign-up waits with it. A learner now signs in once for each device, and the first testers open Suro in the Facebook app's browser, where Google refuses a sign-in. In an app's own browser, Suro shows "Open in your browser", because a sign-in lives in one browser.
- Since 2026-12-08, Suro deletes the whole account 6 months after the last use, and not only the materials and the records. The daily scheduled request runs the same steps as "Delete account". A warning by email comes 14 days before. The owner sends it by hand, and Suro's server sends it through Resend if the owner has not sent it by the end of that day. Suro's server also sends the owner three reminders, 21, 15, and 14 days before the deletion. Suro deletes only when a warning went out 14 days or more before, and a signed-in request after the warning stops the deletion. So Suro's server needs its own key for Resend. [The review before the spec](https://github.com/calmxz/Suro/issues/1#issuecomment-7513991563) has both decisions.
- On 2026-12-14, the owner confirmed that the privacy notice names Supabase and Resend. The agent recorded that line in the resolution of [Which sign-in and which database does Suro use, and what does each choice cost?](https://github.com/calmxz/Suro/issues/51), and the owner had not approved it by itself. Supabase holds the sign-in and the database. Resend sends the sign-in code, and it keeps a log of the addresses for 30 days. The notice already names Anthropic, Google Cloud, and each search service. The owner asked whether this is the standard. The agent's answer came from the findings of [What does an adults-only app that stores uploaded files owe its users?](https://github.com/calmxz/Suro/issues/7): a privacy notice gives the recipients of the data. No session checked those findings against their sources. The alternative was a notice that does not name the two services.
