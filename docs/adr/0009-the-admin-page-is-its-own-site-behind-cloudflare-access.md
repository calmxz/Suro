---
status: accepted
---

# The admin page is its own site, behind Cloudflare Access

The owner does the admin actions on an admin page that is its own small site on Cloudflare, apart from the learner app. Cloudflare Access is in front of it and lets in only the owner's email address, with a one-time PIN by email. The admin actions are under one admin path of Suro's server, and one check there verifies the token of Cloudflare Access on every request. We chose this because the owner wants a page with buttons that works from any device, and Suro then builds no owner role of its own.

The owner decided this on 2026-12-09, as a trial. [The owner's reading of the review before the spec](https://github.com/calmxz/Suro/issues/1#issuecomment-7549436530) has the record. Nothing was built or tested.

## The decision

1. The admin page is a separate site on Cloudflare. It is not a part of the learner app.
2. Cloudflare Access is in front of the admin page. Its policy allows only the owner's email address, and the owner signs in with a one-time PIN by email.
3. The admin actions are under one admin path of Suro's server. One check in one place verifies the token of Cloudflare Access for every request to that path. The server refuses a request with no valid token, also when the request goes straight to the address on Cloud Run.
4. The lists are saved views in the database: the learners with "idle" and "at the limit", the waitlist, the flags, the accounts near their deletion, and the month's count of searches. The page shows the views.
5. Admin functions in Suro's server code do the actions, and each one checks its own input. Removing a learner deletes the files at Anthropic, the copies in the bucket, and the rows in one step. The page asks for a confirmation before a deletion.

The owner accepted the approach as a whole. Points 1 and 3 to 5 came from the agent's proposal, and the owner did not confirm them one by one. The map lists the owner's admin actions.

## Considered options

- **Admin pages inside the learner app.** We did not choose it. It needs an owner role in Suro's own sign-in, and a check of that role on every admin address. The owner said that an admin page was never meant to be a part of the public app.
- **No admin pages.** The review before the spec proposed it: the owner reads saved views in the Supabase dashboard, edits a row there, and runs a command of the server for an action with several steps. The owner did not take it, because the reason was lacking: nobody sees an admin page in the portfolio in either case. A wrong edit of a row also has no guard.
- **An admin page that runs only on the owner's computer.** It puts no admin address on the internet. We did not choose it, because it works on one computer only, and that computer then holds the keys of the live service.
- **A second, private service on Cloud Run behind a Google sign-in.** No session checked it.

## Consequences

- The admin addresses exist on the public server, behind the token check. Cloudflare Access protects only a request that passes through Cloudflare. Its documentation says: "Your origin must validate the token to reject requests that bypass Access", and "Checking that the header exists is not sufficient."
- The risk rests on two settings: the policy of Cloudflare Access, and the token check on the server.
- Suro's own sign-in has one kind of account, the learner. ADR 0007 has that sign-in.
- Cloudflare gets the owner's email address for the one-time PIN. Cloudflare already hosts the frontend.
- By Cloudflare's pages, read on 2026-12-09, the free Zero Trust plan is "$0 forever", for teams under 50 users, and Access can send a one-time PIN to approved email addresses with no identity provider.
- Not checked: whether the free plan asks for a payment card at sign-up, and whether the admin site needs a custom domain or can use its `pages.dev` address.
- Not decided: how a request from the admin page carries the token to Suro's server. If the admin site passes each request on, the lists of learners go through Cloudflare, and the privacy notice then says so.
- The first build issue gets two checks: Cloudflare Access with the token check, and the table editor of the Supabase dashboard with the Data API off, as the owner's way to read and correct a row when the admin page does not work. [The hosting ticket](https://github.com/calmxz/Suro/issues/17#issuecomment-7549204830) has them.
- Since 2026-12-27, the learner app uses Cloudflare Access until learners can sign in: see ADR 0030. This answered three points above. The free plan asked for no payment card. Access works on a `pages.dev` address, so no custom domain is needed. A small forwarder at Cloudflare carries the token to the server.
- A new admin action costs a saved view or a function, and a control on the page.
- On 2026-12-11, the owner decided how the owner's account is counted. The owner's account is a learner account in Suro's sign-in, with a mark on the server for the spending only. Its AI spend counts against the owner's budget of $20, and it has no learner allowance. This keeps the rule of the resolution of [How do sign-in, the adults-only gate, and per-learner spending limits work?](https://github.com/calmxz/Suro/issues/15). The sentence above that the sign-in has one kind of account is about admin rights: the mark gives no admin action, and the admin page stays its own site. How the server holds the mark is not decided.
- On 2026-12-12, the owner decided that the block list of the source search is in the database, and that the admin page has a control to add a domain to it. Until then, the list was one file in the repo, and the map already had "add a domain to the block list" among the admin actions. ADR 0005 has the decision.
- On 2026-12-14, the owner decided what the removal of a learner deletes. This replaces the sentence of point 5 that removing a learner deletes the files at Anthropic, the copies in the bucket, and the rows in one step. The agent wrote that sentence, and it disagreed with the place rules of [What are the rules for a place in Suro?](https://github.com/calmxz/Suro/issues/21): a learner who loses an idle place keeps the account and the records, and only the place goes. So the removal of an idle learner deletes nothing. When the owner removes a duplicate, the action does the same work as the learner's own "Delete account", in one action: it deletes the files at Anthropic, the copies in the bucket, and the rows, and it keeps what "Delete account" keeps. Suro still refuses the email of a removed duplicate for 12 months, by the place rules. The same action closes an account after a flag. By [How do sign-in, the adults-only gate, and per-learner spending limits work?](https://github.com/calmxz/Suro/issues/15), the owner reviews the flag, closes the account, and tells the learner. The page asks for a confirmation first. The agent's reading: the admin page then has two actions, one that releases a place and one that closes an account, and the build names them. The alternative for both cases was that only the place or the sign-in goes, and that the data stays until the deletion 6 months after the last use. The agent gave the limit with the choice: the person loses the sessions of the closed account. Not decided: what Suro does when one of the three deletions fails. No record covers that for "Delete account" either. No test ran.
- Since 2026-12-23, ADR 0024 says what Suro does when one of the three deletions fails.
- On 2026-12-15, the owner decided that the admin page has an action that deletes one session of a learner. By the resolution of [Which privacy parts does the v1 build contain?](https://github.com/calmxz/Suro/issues/45), the developer deletes the material and its session after a copyright complaint, and emails the learner. No admin action did that: the recorded actions release a place or close a whole account. The action does the same work as the learner's own deletion of a session, and the learner keeps the account, the place, and the other sessions. The page asks for a confirmation first. The alternative was a deletion by hand in each service. No test ran.
- On 2026-12-15, the owner moved the waitlist out of v1. It is built after the testers, if Suro fills up. v1 has 20 places and testers that the owner chooses, so Suro can stay below that number, and v1 then stores no email of a person who waits. In v1, a person who finds Suro full sees "Suro is full for now" and can try again later, and a free place goes to the next person who signs in. The cost is the order: the person who waited longest gets no priority. In place of the waitlist, the admin page shows the count of people turned away, so that the owner knows when a person needs an idle place. The design of the waitlist stays in [What are the rules for a place in Suro?](https://github.com/calmxz/Suro/issues/21), and the period of 3 months stays in ADR 0007.
- On 2026-12-16, the owner decided how the server holds the mark of the owner's account: a yes-or-no column in the table of learners. The thin path has one learner, with the mark on. The sign-in later links that learner to the owner's sign-in.
