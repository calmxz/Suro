# PROTOTYPE: can a model judge mastery?

This folder is a throwaway prototype. It is not part of Suro, and it stays on the branch `prototype/mastery-judge`.

It answers one question: does a model give a reliable verdict on a learner's written explanation?

The reference verdicts come from the answer key and a second opinion by a model of another company. The owner settles the answers where those two differ.

## What is here

| File | What it holds |
|------|---------------|
| `materials/short.pdf` | A 6-page material: section 3.1 of the textbook. |
| `materials/long.pdf` | A 46-page material: chapter 3 and the first part of chapter 4 of the textbook. |
| `concepts.json` | The three verdicts, 8 concepts, and a checklist for each concept. |
| `cases.json` | 40 written explanations, 5 for each concept. |
| `key.json` | The verdict that each explanation was written to get. |
| `second-opinion-prompt.txt` | A prompt to paste into a model from another company, with both PDF files. |
| `second-opinion-reply*.txt` | The reply of that model. |
| `tie-breaks.json` | The owner's verdict where the key and the second opinion differ. |
| `judge.py` | Asks a model for a verdict on each explanation, several times. |
| `score.py` | Compares the model's verdicts with the reference verdicts. |

## The three verdicts

- **Move on**: the learner reached mastery.
- **Probe**: the learner is on the way. Suro asks one follow-up question.
- **Reteach**: the answer has an important error, or it shows almost nothing.

## How to run it

1. Open a new chat in the web app of a model from another company.
2. Attach `materials/short.pdf` and `materials/long.pdf`.
3. Paste the text of `second-opinion-prompt.txt`, and send it.
4. Save the reply as `second-opinion-reply.txt` in this folder.
5. Run `python score.py` to see the answers that need a tie-break.
6. Write the owner's tie-breaks in `tie-breaks.json`.
7. Run `python judge.py --count` to see the token counts and a cost estimate. This step is free.
8. Run `python judge.py --go` to make the paid calls.
9. Run `python score.py results/<file>.jsonl` to see the comparison.

Do not give the other model any other file from this folder. `key.json` holds the intended verdicts.

To test a second model, add `--model claude-haiku-5-5` in steps 7 and 8.

## Limits of this test

- Two models can share one bias, for example too generous a verdict. This test cannot show that.
- 40 explanations is a small sample. A pass means "no obvious problem", not proof.
- The explanations are written by an AI model, not by real learners.
- One subject and one textbook are tested.
- The headline result is the run without `--checklist`, because Suro has no hand-written checklist for a real material. Some checklist lines describe the test answers closely, so a `--checklist` run and the second opinion are easier than real use.
- Refusal fallback is off, so no second model judges in place of the tested one.
- The explanations and the answer key come from a Claude model, and the judge is a Claude model. The second opinion is the outside check. The owner judges only the tie-breaks, so no person checked the rest of the key.

## Attribution

The two materials are pages from *Principles of Economics 2e* by OpenStax, licensed under [CC BY 4.0](https://creativecommons.org/licenses/by/4.0/). Download for free at https://openstax.org/details/books/principles-economics-2e. The pages are unchanged.
