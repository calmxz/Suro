---
status: accepted
---

# One set of answers tests the judge, in a batch and with no fallback

The folder `server/judge_set/` has 351 answers with their correct verdicts, and one command that sends them to the judge and reports the wrong verdicts. Each judge test of the build uses this command and these answers. We chose this because a change to a prompt or a model can make the judge stricter or looser, and without a fixed set nobody sees it before a learner does.

The owner decided points 1 to 5 on 2026-12-24, in [Build a repeatable test set for the judge](https://github.com/calmxz/Suro/issues/52). The other points are the agent's part.

## The decision

1. **The answers.** They are the answers to the 30 questions of the passage test of 2026-12-04, and the answers to 12 questions of the criterion test that ask to apply an idea. Since 2026-12-28, the set also has 19 answers of the simulated learners of [#61](https://github.com/calmxz/Suro/issues/61). The owner decided their correct verdicts.
2. **What counts as wrong.** A verdict is wrong when a move on was not earned, or when an earned move on was not given. A probe in place of a reteach, or the other way round, is reported and has no pass line yet.
3. **The check of the correct verdicts.** The agent checked every answer against its pages. Then Gemini 4 Neon at high effort, in a web chat, gave its own verdicts on the 11 doubtful answers and on 30 random ones. It did not see the verdicts of the set. On all 41, it agreed whether the answer gets a move on. For 5 of the random ones it also accepted a reteach, where the set accepts only a probe. The owner accepted the result and kept every verdict on 2026-12-24. The first plan was that the owner reads the 41 answers. We chose a model of another family because Claude wrote the answers and checked them.
4. **The pass lines.** At most 2% of the answers with a clear error can get a wrong verdict, 5% of the full answers, and 10% of the other kinds with a line. The line for full answers was 2% before. With 42 full answers, 2% allows no wrong verdict, so one unlucky verdict would fail the run. The kinds `true_in`, `true_out`, and `false_out` have no line. Of the 19 learner answers, 2 of the 11 complete ones and 2 of the 8 others can get a wrong verdict. The owner set these two limits on 2026-12-28, before any run.
5. **The batch.** A run uses the Batch API, at half the price, and has a ceiling. The ceiling of the first run is $3.
6. **The request is the server's own, without the fallback.** A batch refuses the field `fallbacks`. The adapter builds a direct call and an item of a batch with the same function, and a test compares the two. Since 2026-12-24, an item also marks the system text for the cache, to save cost, as the owner asked in [#92](https://github.com/calmxz/Suro/issues/92). The judge reads the same text with the mark. Since 2026-12-25, the server marks it too, as the owner decided in [#156](https://github.com/calmxz/Suro/issues/156), so the mark is part of the server's own request. A run can also name another model or effort level, to compare it with the judge of the server. A refusal has its own place in the report, and it is not a wrong verdict.
7. **The costs are in a file of the run, and not in Suro's database.** The command needs no database. So the budget that Suro tracks does not include these runs.
8. **The report describes what was sent.** The run saves the model, the effort level, and each answer with its correct verdict before the send. The judge or the set can change while a batch runs, and the report must not mix the two.
9. **A missing verdict cannot give a pass.** The pass line counts every answer that was sent. When the calls with no verdict could change the result, the report says that there are not enough verdicts.
10. **A run writes its claim before it sends the batch, and the send has no second try.** If the connection breaks, nobody knows whether the batch is paid. The claim stays, and it blocks a new run until someone looks in the Claude Console. When Anthropic turned the batch down, or no key is set, nothing was sent, and the claim goes away.

## Considered options

- **About 150 answers.** They are quicker to check. We rejected this because one wrong verdict then moves a result by 5 to 10 points.
- **All three verdicts must match.** We rejected it because the judge gave a probe to 20 of 30 answers with a clear error in the test of 2026-12-04. That needs its own decision, and it would hide the other results.
- **Direct calls.** They keep the fallback. We rejected them for the normal run because they cost twice as much. A test that counts refusals still needs them.

## Consequences

- A run does not show what the fallback model does after a refusal.
- Since 2026-12-28, the answers to one question can share the stored copy of its pages: see [ADR 0033](0033-the-question-decides-what-a-complete-answer-needs.md). How many of them do so in a batch depends on luck.
- The set does not test three parts that #52 names: Suro's explanation, the earlier tries, and the field for a doubted statement. The judge of the server does not get or return them yet.
- The set has two answers to a second try and six in Filipino. All others are first tries in English. It has only pages with a text layer.
- A model wrote the answers, so they can be easier or more regular than answers of real learners.
- A small set cannot show a small gain. Between two runs, a kind can change by a few answers with no change to the judge.
