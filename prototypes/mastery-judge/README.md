# PROTOTYPE: can a model judge mastery?

This folder is a throwaway prototype. It is not part of Suro, and it stays on the branch `prototype/mastery-judge`.

It answers one question: does a model give the same verdict as the owner on a learner's written explanation?

## What is here

| File | What it holds |
|------|---------------|
| `materials/short.pdf` | A 6-page material: section 3.1 of the textbook. |
| `materials/long.pdf` | A 31-page material: chapter 3 of the textbook. |
| `concepts.json` | The three verdicts, 8 concepts, and a checklist for each concept. |
| `cases.json` | 40 written explanations, 5 for each concept. |
| `key.json` | The verdict that each explanation was written to get. |
| `blind.md` | 10 explanations that the owner labels with no intended verdict in view. |
| `review.md` | 30 explanations that the owner reviews next to the intended verdict. |
| `second-opinion-prompt.txt` | A prompt to paste into a model from another company. |
| `judge.py` | Asks a model for a verdict on each explanation, several times. |
| `score.py` | Compares the model's verdicts with the owner's verdicts. |

## The three verdicts

- **Move on**: the learner reached mastery.
- **Probe**: the learner is on the way. Suro asks one follow-up question.
- **Reteach**: the answer has an important error, or it shows almost nothing.

## How to run it

1. Fill in `blind.md`.
2. Fill in `review.md`.
3. Paste `second-opinion-prompt.txt` into another model, and save its reply as `second-opinion-reply.txt`.
4. Run `python score.py` to check that every explanation has a verdict.
5. Run `python judge.py --count` to see the token counts and a cost estimate. This step is free.
6. Run `python judge.py --go` to make the paid calls.
7. Run `python score.py results/<file>.jsonl` to see the comparison.

To test a second model, add `--model claude-haiku-5-5` in steps 5 and 6.

## Limits of this test

- 40 explanations is a small sample. A pass means "no obvious problem", not proof.
- The explanations are written by an AI model, not by real learners.
- One subject and one textbook are tested.
- The headline result is the run without `--checklist`, because Suro has no hand-written checklist for a real material. Some checklist lines describe the test answers closely, so a `--checklist` run and the second opinion are easier than real use.
- Refusal fallback is off, so no second model judges in place of the tested one.
- The explanations and the answer key come from a Claude model, and the judge is a Claude model. The owner's review and the second opinion are the outside checks.

## Attribution

The two materials are pages from *Principles of Economics 2e* by OpenStax, licensed under [CC BY 4.0](https://creativecommons.org/licenses/by/4.0/). Download for free at https://openstax.org/details/books/principles-economics-2e. The pages are unchanged.
