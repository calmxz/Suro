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
4. **The tutor follows the learner's messages.** Before the learner writes, it uses the language of the material. A conversation keeps the instruction of its start: see ADR 0014. Each objective has its own conversation, so the first message of a later one quotes the start of the learner's four latest messages, to show their language. A handoff after a pause does not quote them: it has the last messages of its own conversation. The agent added this on 2026-12-23, after a review showed that the tutor would go back to the language of the material.
5. **The rules of points 1 and 2 name English as an example.** "The language of the request" alone was the instruction that gave the reason in German.

## Considered options

- **Name the languages of v1: English, Filipino, or both mixed.** The agent built this first, and 66 of 66 reasons were in the right language. We rejected it because it does not say what happens to a request in another language.
- **English for every other language.** We rejected it because a learner who writes in Chinese then gets a reply in a language that they did not choose.
- **Code checks the language of each text.** We rejected it because a short text, or one that mixes English and Filipino, is hard to tell apart, and the harm of a wrong language is small.

## Consequences

- A paid run on 2026-12-22 showed each rule on a few texts: 22 reasons, 14 hints, one split in Filipino, one in English, and one change. Every text was in the right language. The learner's texts were in English, Filipino, both mixed, Chinese, Japanese, Spanish, and German. In a second run, the tutor started in the language of the material, and then followed a learner who wrote in Chinese, in Filipino, in both mixed, and in English.
- An answer can be in another language than its question and its criterion. The judge gave a move on to six of six correct answers of that kind.
- We do not know the cause of the reason in German. A rule makes a wrong language less likely, and it cannot rule it out. No test covers it, because the tests script the model.
- The prompt of the split is no longer word for word the one of the test of 2026-12-03.
- A learner who writes in Filipino about an English material gets quiz questions in English, and hints in Filipino.
- The fixed sentences of Suro, such as the one in place of an empty hint, stay in English.
- The guard of the hidden words knows only the English words. A text in another language can hold a word that means "criterion".
- v1 still accepts a material in English, in Filipino, or in both mixed. Code does not check it.
