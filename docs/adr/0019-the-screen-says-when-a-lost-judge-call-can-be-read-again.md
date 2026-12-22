---
status: accepted
---

# The screen says when a lost judge call can be read again, and the wait stays

A judge call that a stopped server lost leaves its answer with no verdict and no failure. Point 4 of ADR 0015 counts such an answer as being read for 25 minutes after the start of its call. During that time, the concept of the answer gets no new try, and Suro does not offer "Read again". We keep that wait, and the screen now tells the learner about it: while Suro reads, it says from what time the learner can ask Suro to read again.

The owner chose this on 2026-12-21, as option 3 of [Shorten the wait for a new try after a lost judge call](https://github.com/calmxz/Suro/issues/126). The ticket set points 1 and 2. Points 3 and 4 came from the build, and the owner accepted them on the same day.

## The decision

1. **The wait stays at 25 minutes.** `STUCK_AFTER` and the rule "one judge call for one answer" do not change.
2. **The server gives the time.** The quiz view has `read_again_at`. While Suro reads at least one answer, it is the latest time from which an answer that Suro reads now counts as lost: the start of its judge call plus `STUCK_AFTER`. When Suro reads no answer, it is `None`. The screen does not compute the time.
3. **The latest time, not the earliest.** At the latest time, Suro reads no answer any more, so every screen offers "Read again". At an earlier time, two screens can still show no button: the results that wait for the quiz answers, and the open question of a new try while Suro reads its answer. The results that already show can offer "Read again" for a broken answer while Suro reads another one. The time then applies to the answer that Suro reads.
4. **Each screen that says that Suro reads also says the time.** That is the results that wait for the quiz answers, the results while Suro reads the answer of a new try, and the open question of a new try. The sentence is "If Suro is not done by 14:25, you can ask it to read again then.", in the learner's own time. The results said "Suro is reading an answer again." while Suro read the answer of a new try. That was wrong for its first read, so they now say "Suro is reading one of your answers."

## Why the learner still waits up to 25 minutes

The wait must be longer than the limit of one AI call, `CALL_TIME_LIMIT`, which is 20 minutes. Before that limit, Suro cannot tell a lost call from a slow one that still runs. A read again on a call that still runs pays for a second call on the same answer. So a shorter wait gains 5 minutes at most.

## Considered options

- **A shorter `STUCK_AFTER`.** We rejected it because it must stay longer than `CALL_TIME_LIMIT`, so it gains 5 minutes at most.
- **A mark of lost answers at the start of the server.** The server marks each answer with no verdict and no failure as lost when it starts. This rests on the rule that no judge call of an earlier server process still runs. On Cloud Run, an old and a new process can run together, for example during a deploy. The mark would then allow a second paid call on an answer whose first call still runs. We rejected it while the hosting is not settled. It can come back after [#55](https://github.com/calmxz/Suro/issues/55).

## Consequences

- The sentence also shows during a normal judge call, which takes a few seconds. The learner then reads a time that is 25 minutes away, and the results come before it.
- The screen asks the server for a new view for 10 minutes at most. After a wait of 25 minutes, the learner reloads the page to see "Read again".
- A read again starts a new judge call, so a new time shows.
