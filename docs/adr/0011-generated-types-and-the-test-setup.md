---
status: accepted
---

# Generate the learner app's types, and attach the tests at three places

The learner app gets its TypeScript types from the OpenAPI schema that the server publishes. `openapi-typesafe` makes them, the generated file is in git, and a check fails when it is out of date. Tests attach at the server's API, at the learner app in a real browser, and at one replaceable boundary for outside services. We chose this so that a change on one side cannot break the other side without a failed check.

The owner chose the three places on 2026-12-14, in [Spec: Suro v1](https://github.com/calmxz/Suro/issues/53). The owner approved the tools on 2026-12-15, at the start of the work on [Build a walking skeleton with the three test seams](https://github.com/calmxz/Suro/issues/54).

## The decision

1. **The types.** Suro uses the types only, and not the client library of the same project. A small function in the learner app sends each request.
2. **The behavior tests** use pytest. They send requests to the server's API, and read the replies and the saved records.
3. **The browser tests** use Playwright with Chromium. The learner app and the server run at two addresses, as in production, so a test also covers the rule for requests between them. Since 2026-12-27, the two have one address online, because a forwarder at Cloudflare passes each request on: see ADR 0030. A test of its own checks the forwarder.
4. **The boundary** is the folder `server/suro/outside/`. It holds the AI calls and the clock, and each later outside service joins it. A test replaces it with a scripted stand-in. Since 2026-12-15, a lint rule refuses the AI library, an HTTP client, and the system clock in every other file of the server, and the tests remove every API key from their environment. On 2026-12-18, [issue #58](https://github.com/calmxz/Suro/issues/58) split the file `outside.py` into this folder, with one file for each service.
5. **One command,** `uv run check.py`, runs every check and every test but the random orders of clicks and answers and those of requests, on a computer and on each pull request. Since 2026-12-25, CI runs this command in parts at the same time, and all of them must pass: see ADR 0018. The random orders came on 2026-12-30, and run in CI as two parts of their own, or by hand. Since 2027-01-01, CI runs only the parts that a change can affect.

## Considered options

- **`openapi-typescript`.** It is the older and better-known generator. We rejected it because it needs the compiler interface of TypeScript 5, and TypeScript 7 does not have it.
- **TypeScript 5.9 with `openapi-typescript`.** It works. We rejected it because the project starts new, and it would start on an old compiler.

## Consequences

- `openapi-typesafe` was a release candidate on 2026-12-15, about six weeks old, with one maintainer on npm. It runs in development only, and its output is in git, where a review sees each change. It keeps the commands and the output of `openapi-typescript`, so a later move back is small.
- The types describe what the server promises. The learner app does not check a reply again when it arrives.
- The tests need Docker, except the fast ones: see ADR 0018.
- A normal start also used the scripted AI, until the first ticket that calls a model. Since 2026-12-16, a normal start calls the real AI and costs money. The tests still use the scripted one.
