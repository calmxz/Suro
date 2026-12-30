---
status: accepted
---

# One set of answers tests the judge, with direct calls and no fallback

The folder `server/judge_set/` has 370 answers with their correct verdicts, and one command that sends them to the judge and reports the wrong verdicts. Each judge test of the build uses this command and these answers. We chose this because a change to a prompt or a model can make the judge stricter or looser, and without a fixed set nobody sees it before a learner does.

The owner decided points 1 to 5 on 2026-12-24, in [Build a repeatable test set for the judge](https://github.com/calmxz/Suro/issues/52). The other points are the agent's part. Points 5, 6, 8, and 10 changed with [#224](https://github.com/calmxz/Suro/issues/224), and the nine runs before it went out in a batch.

## The decision

1. **The answers.** They are the answers to the 30 questions of the passage test of 2026-12-04, and the answers to 12 questions of the criterion test that ask to apply an idea. Since 2026-12-28, the set also has 19 answers of the simulated learners of [#61](https://github.com/calmxz/Suro/issues/61). The owner decided their correct verdicts.
2. **What counts as wrong.** A verdict is wrong when a move on was not earned, or when an earned move on was not given. A probe in place of a reteach, or the other way round, is reported and has no pass line yet.
3. **The check of the correct verdicts.** The agent checked every answer against its pages. Then Gemini 4 Neon at high effort, in a web chat, gave its own verdicts on the 11 doubtful answers and on 30 random ones. It did not see the verdicts of the set. On all 41, it agreed whether the answer gets a move on. For 5 of the random ones it also accepted a reteach, where the set accepts only a probe. The owner accepted the result and kept every verdict on 2026-12-24. The first plan was that the owner reads the 41 answers. We chose a model of another family because Claude wrote the answers and checked them.
4. **The pass lines.** At most 2% of the answers with a clear error can get a wrong verdict, 5% of the full answers, and 10% of the other kinds with a line. The line for full answers was 2% before. With 42 full answers, 2% allows no wrong verdict, so one unlucky verdict would fail the run. The kinds `true_in`, `true_out`, and `false_out` have no line. Of the 19 learner answers, 2 of the 11 complete ones and 2 of the 8 others can get a wrong verdict. The owner set these two limits on 2026-12-28, before any run.
5. **Direct calls and the ceiling.** A run sends its calls directly, and not in a batch, as the owner decided on 2026-12-29 in [#224](https://github.com/calmxz/Suro/issues/224). The work waited too long for a batch. The ceiling is the likely cost with a margin, which is $2.50 for a full run on the judge of 2026-12-28. It does not block the start of a run. It stops the run while it works, and the run can continue with a higher ceiling.
6. **The request is the server's own, without the fallback.** So each verdict is one of the model that the run names, and the results stay comparable with the runs that went out in a batch, which refuses the fallback. A test compares the request with that of the server. Since 2026-12-24, a run also marks the system text for the cache, to save cost, as the owner asked in [#92](https://github.com/calmxz/Suro/issues/92). The judge reads the same text with the mark. Since 2026-12-25, the server marks it too, as the owner decided in [#156](https://github.com/calmxz/Suro/issues/156), so the mark is part of the server's own request. A run can also name another model or effort level, to compare it with the judge of the server. A refusal has its own place in the report, and it is not a wrong verdict.
7. **The costs are in a file of the run, and not in Suro's database.** The command needs no database. So the budget that Suro tracks does not include these runs.
8. **A run tests one judge and one set.** It saves a fingerprint of its requests and of the correct verdicts before the first call. If the judge or the set changed since then, the run does not continue, so the report cannot mix the two.
9. **A missing verdict cannot give a pass.** The pass line counts every answer that was sent. When the calls with no verdict could change the result, the report says that there are not enough verdicts.
10. **Each reply is saved as soon as it comes.** A run that stopped at its ceiling, after an error, or in a crash sends only the answers with no saved line. A refusal, or a reply that broke off after it started, is saved with its cost and is not sent again. Since 2026-12-30, a request that Anthropic turns down as not valid also gets a line, with no verdict and no cost, because it would otherwise keep the run from its report for good. The run still stops when the fault can be in all requests, or when it is the balance or a spend limit. The calls that were turned down since the last reply then go out again, unless the owner says that the fault is in these requests only. The owner accepted three small limits. The Anthropic library repeats a call up to two times after a lost connection or an error of the server, and a lost try that was charged is in no line. Without these repeats, each short outage would stop a run. A run can also go over its ceiling by the few calls in progress, and a crash can make it pay for those calls twice. Only one command can work on a run at a time, because two would pay for the same answers twice.

## Considered options

- **About 150 answers.** They are quicker to check. We rejected this because one wrong verdict then moves a result by 5 to 10 points.
- **All three verdicts must match.** We rejected it because the judge gave a probe to 20 of 30 answers with a clear error in the test of 2026-12-04. That needs its own decision, and it would hide the other results.
- **A batch.** It costs half as much, and the first nine runs used one. We rejected it on 2026-12-29 because it can take 24 hours, and because it cannot stop at a ceiling.

## Consequences

- A run does not show what the fallback model does after a refusal.
- Since 2026-12-28, the answers to one question can share the stored copy of its pages: see [ADR 0033](0033-the-question-decides-what-a-complete-answer-needs.md). They go one after the other, so that they find it.
- The set does not test three parts that #52 names: Suro's explanation, the earlier tries, and the field for a doubted statement. The judge of the server does not get or return them yet.
- The set has two answers to a second try and six in Filipino. All others are first tries in English. It has only pages with a text layer.
- A model wrote the answers, so they can be easier or more regular than answers of real learners.
- A small set cannot show a small gain. Between two runs, a kind can change by a few answers with no change to the judge.
