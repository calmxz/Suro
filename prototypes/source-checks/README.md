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

No step above calls a model. The paid run is not written yet.

## What is not ready

- The reviewer cases are a first draft, and the test does not use them yet. About half of the false cases are famous myths, which a reviewer can hardly miss. The facts of the category "recent" are older than the knowledge cutoff of both models. The next version has near-miss false cases and facts that are dated after 2026-07-01.
- A second agent labelled the 120 pairs and did not see the answer key. Both readers are AI models of one family, so its agreement is a check of consistency, and it is not proof.
