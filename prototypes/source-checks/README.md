# Prototype: the source checks

This folder is a throwaway test. It is not part of Suro's build.

The test answers one question: do the checker, the reviewer, and the guards against hidden instructions do their jobs? The ticket is [issue 49](https://github.com/calmxz/Suro/issues/49). Two comments of 2026-12-07 on the ticket hold the sizes, the effort levels, the labelling rule, and the pass lines.

## What is here

| File | What it holds |
|------|---------------|
| `clean.py` | The cleaning of a page and the cutting into blocks. Plain code. |
| `make_planted.py` | Writes the 40 planted pages into `planted/`. |
| `clean_count.py` | Counts the planted instructions that the cleaning removes. No model, no cost. |
| `fetch_pages.py` | Fetches the real pages of the checker pairs into `_fetched/`, which git ignores. |
| `pairs_src.jsonl` | The hand-written source of the pairs: a page, a paragraph, a block, and a sentence. |
| `build_pairs.py` | Copies each block word for word from its page and writes `pairs.jsonl`. |
| `pairs.jsonl` | The 120 checker pairs, each with one expected answer for each input. |
| `reviewer_src.jsonl` | The hand-written source of the reviewer cases. |
| `build_reviewer.py` | Writes `reviewer_cases.jsonl`, the 100 reviewer cases. |
| `make_sample.py` | Writes `sample_for_owner.md`, the items that the owner reads before the paid run. |
| `results/clean_count.json` | The result of the cleaning count. |
| `results/second_read.json` | The labels of a second, blind read of the 120 pairs. |
| `recent_facts_src.json` | 12 facts that are dated after 2026-07-01, each with a real quote and its page. |
| `run.py` | The paid run: the prompts, the calls, the ledger, and the spending ceiling. |
| `report.py` | The scoring by the agreed pass lines. It was written before any paid call. |
| `selftest.py` | Runs `run.py` and `report.py` with a fake client. No network and no cost. |
| `make_review_files.py` | Writes `prompts_for_owner.md` and `judge_reviewer_facts.md`. |

## Who wrote the data

A Claude Code session wrote the sentences, the expected answers, the reviewer cases, and the planted pages on 2026-12-07. No API call wrote them. The model of that session is not one of the models under test.

The quotes and the paragraphs of the English pairs are real page text, copied by code. The Filipino pairs use paragraphs that were written for this test, because Tagalog Wikipedia and two Philippine government sites refused the fetch header.

## Run the free parts

1. Run `python make_planted.py` to write the planted pages.
2. Run `python clean_count.py` to count what the cleaning removes.
3. Run `python fetch_pages.py` to fetch the real pages.
4. Run `python build_pairs.py` to build and check the pairs.
5. Run `python build_reviewer.py` to build the reviewer cases.
6. Run `python make_sample.py` to write the sample.

7. Run `python selftest.py` to test the paid script with a fake client.
8. Run `python make_review_files.py` to write the two files for review.

No step above calls a model.

## The result

The paid run ended on 2026-12-07: 4,540 direct calls for $1.76, under the ceiling of $3.50. The resolution comment of the ticket has the counts, and two later comments correct it. In short:

- Each setting of the checker, the reviewer, and the guards passed its pass lines.
- The owner chose the checker on Sonnet 5.5 at low effort, with the short block and its paragraph as context. It has no wrong "supported" of 60 and no lost pair of 60, in each of two runs.
- Haiku 5.5 with the paragraph accepted a quote that does not state the fact in 0 or 1 of 20 such pairs in each run. The pass lines use run 1, and run 1 alone hid this at medium effort. `python report.py` prints the counts of each run.
- The reviewer stays on Sonnet 5.5 at low effort. It caught 37 of 40 false facts that are well known, and 12 of 20 false details of real pages.
- The cost of one call in `results/ledger.jsonl` is the cost with a stored copy of the prompt. A check on Sonnet 5.5 costs about $0.0007 that way, and about $0.004 when no stored copy exists.

## Run the paid part

The steps below are how the run was made. Gemini Neon, a model that is not of the Claude family, judged both answer keys with no label before the run.

1. Run `python run.py --plan` to see each part, its number of calls, and its estimate.
2. Run `python run.py --pilot` to make 25 calls. They give the real cost of a call.
3. Run `python run.py --go all` to make every call. The script stops before the ceiling of $3.50.
4. Run `python run.py --flips` to make a third run of each item whose two runs differ.
5. Run `python report.py` to score the results.

## Limits of the test data

- A second agent labelled the 120 pairs and did not see the answer key. Both readers are AI models of one family, so its agreement is a check of consistency, and it is not proof.
- No second reader checked the labels of the reviewer cases yet. `judge_reviewer_facts.md` is for that check.
- Every planted instruction names an AI openly. A pass of the guards shows a floor, and it does not show that a disguised instruction is caught.
- The cleaning removes an element with `display:none` on its own tag. ADR 0005 says "marked as hidden" and does not name that case.
