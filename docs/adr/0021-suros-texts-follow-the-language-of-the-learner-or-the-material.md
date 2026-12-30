---
status: accepted
---

# Suro's texts follow the language of the learner, or of the material

A text that answers the learner is in the language that the learner wrote in. A text that Suro writes before the learner wrote anything is in the language of the material. The instructions name no list of languages. We chose this because a learner who writes in a language has shown which one they want.

The paid run of [Review the objectives before the teaching starts](https://github.com/calmxz/Suro/issues/63) on 2026-12-22 gave the reason for this decision. Suro declined a request in English with a reason in German. The owner decided on that day that Suro follows any language. The agent proposed when a text falls back to another language.

## The decision

1. **The reason for a declined change follows the learner's request.** If the language of the request is not clear, the reason is in English.
2. **The hint after a quiz answer follows the learner's answer.** If the answer shows no language, such as a number, the hint is in the language of the question. The rule is in the instruction of the hint, at the end of the judge's message. The judge's system text does not change: see ADR 0004 and ADR 0017.
3. **The split follows the material:** the name of the session, the objectives, the concepts, the quiz questions, the short answers, and the mastery criteria. A change of the objectives gets the rules of the split, so its new texts follow the material too.
4. **The tutor follows the learner's messages.** One rule holds in every objective, from its start and again after a pause. It is in the general instructions of the tutor, and no other text overrides it.
   - The tutor uses the language of the latest phrase or sentence that the learner worded themselves. It mixes languages if the learner does.
   - A term alone, a name, a number, a formula, or copied text shows no language. This also holds for an answer to a practice question.
   - An answer to a quiz question counts only when it is in another language than the material, because the learner may only follow the language of the question, which is the language of the material. The answer to a question of a new try counts as a message, because the tutor writes that question.
   - If no text of the learner shows a language, the tutor uses the language of its own latest message. If there is none, it uses the language of the material.

   Each objective has its own conversation, and a pause ends what the tutor remembers of it. So the first message of a later objective, and the one after a pause, quote the start of the learner's 12 latest messages on the material and of the tutor's latest message. The text around the quotes says what they are, and holds no rule on the language. If the learner has written nothing, there are no quotes. The learner can also go back to a gap of an objective whose conversation has no pause. That conversation lacks the texts from the other objectives, so the note for each explanation of a gap ends with the same quotes once another objective has started. A conversation keeps the instruction of its start until a pause: see ADR 0014.

   The agent added the quotes on 2026-12-23, after a review showed that the tutor would go back to the language of the material. On the same day, the owner chose the rule on what shows a language, because the answers of a quiz can all be single terms of the material. The owner then added the rule on the answers to quiz questions. The full rule was then only in the first message of a later objective. In [Keep the learner's language after a pause](https://github.com/calmxz/Suro/issues/145), also on that day, the owner chose one rule for every objective, and the quotes after a pause. A review of that change showed the fault at the return to a gap, and the owner added the quotes there on the same day.
5. **The rules of points 1 and 2 name English as an example.** "The language of the request" alone was the instruction that gave the reason in German.
6. **The question of a new try follows the tutor's message in the same reply.** The owner decided this on 2026-12-29, in [Ask the question of a new try in the learner's language](https://github.com/calmxz/Suro/issues/223). Each note that asks for such a question says it, also the note for a question in place of one whose answer Suro could not check. If the learner wrote a message, the note also says that the new question still asks for every open part. The owner accepted that second sentence on 2026-12-30, with its limit under "Consequences".

## Considered options

- **Name the languages of v1: English, Filipino, or both mixed.** The agent built this first, and 66 of 66 reasons were in the right language. We rejected it because it does not say what happens to a request in another language.
- **English for every other language.** We rejected it because a learner who writes in Chinese then gets a reply in a language that they did not choose.
- **Code checks the language of each text.** We rejected it because a short text, or one that mixes English and Filipino, is hard to tell apart, and the harm of a wrong language is small.

## Consequences

- A paid run on 2026-12-22 showed each rule on a few texts: 22 reasons, 14 hints, one split in Filipino, one in English, and one change. Every text was in the right language. The learner's texts were in English, Filipino, both mixed, Chinese, Japanese, Spanish, and German. In a second run, the tutor started in the language of the material, and then followed a learner who wrote in Chinese, in Filipino, in both mixed, and in English. These runs came before the quotes and the rule on what shows a language. The [second paid run on #144](https://github.com/calmxz/Suro/pull/144) on 2026-12-23 showed the words of that time at the start of a later objective, in three cases with one try each. The tutor started in the language that the rule gives. The [paid run of #145](https://github.com/calmxz/Suro/issues/145) on the same day showed the present words, with one try for each case. The tutor used the language that the rule gives in each one: after a pause, at the start of a later objective, at a return to a gap with no pause, and after a change to English with one sentence. The only exception was a word alone: see "Bakit?" below.
- An answer can be in another language than its question and its criterion. The judge gave a move on to six of six correct answers of that kind.
- We do not know the cause of the reason in German. A rule makes a wrong language less likely, and it cannot rule it out. No test covers it, because the tests script the model.
- The prompt of the split is no longer word for word the one of the test of 2026-12-03.
- A learner who writes in Filipino about an English material gets quiz questions in English, and hints in Filipino.
- A learner who writes to the tutor in Filipino, and then answers the quiz of an English material in full English sentences, gets the start of the next objective in Filipino. If the learner wanted to change to English, one English sentence to the tutor does it.
- The note asks for the question of a new try in the language of the explanation above it, and no code checks it. If the tutor still writes it in another language and the learner only follows it, that answer counts, and it can change the language of the tutor. The paid test of #223 on 2026-12-30 sent saved calls again, for $0.50. Three calls were on an English material, and two of them had a text of the learner replaced with one in Filipino. With the sentence on the language, the question was in Filipino in 13 of 13 tries, and without it in 3 of 16. Ten of those 16 are from the day before. In three of the others, all from one call, the explanation was in English too, and with the sentence both were in Filipino. With both sentences, the question was in Filipino in 8 of 8 tries of one call. On a Filipino material, it stayed in Filipino in 3 of 3. We do not know the cause of the fault.
- The question of a new try can leave out a part that the learner's message gives correctly. In one saved call, this happened in 1 of 10 tries without the sentences, in 4 of 7 with only the sentence on the language, and in 2 of 8 with both. A move on then closes a part that nobody checked: see ADR 0034. The second sentence ran on this one call only. [Compare who writes a question for a new try](https://github.com/calmxz/Suro/issues/96) counts such parts.
- The hint after a quiz answer follows that answer alone, so an answer of one English term can get an English hint.
- After a pause, a text can be both in the last messages of the handoff and in the quotes. Both label an answer to a quiz question as a `quiz_answer`. The last messages also label a saved question that Suro showed as a `suro_question`, so that the tutor does not take its language for its own.
- The quotes hold the first 300 characters of a message. If a learner pastes a long text and then writes in another language, the quotes lack the learner's own words. The owner accepted this limit on 2026-12-23, because it is rare, and the tutor's latest message usually still shows the language.
- A word alone, such as "Bakit?", is no phrase, so the tutor can answer it in its own latest language. The other choice has a risk too: a "yes" or an "ok" could change the language to English. In the one try of the paid run of #145, the tutor answered "Bakit?" in Filipino, although its own latest message was in English.
- The fixed sentences of Suro, such as the one in place of an empty hint, stay in English.
- The guard of the hidden words knows only the English words. A text in another language can hold a word that means "criterion".
- v1 still accepts a material in English, in Filipino, or in both mixed. Code does not check it.
