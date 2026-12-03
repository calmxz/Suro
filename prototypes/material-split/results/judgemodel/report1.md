# The judge by model, effort, and input: step 1

5475 verdicts, and 0 requests without a verdict. The ledger is at $8.31.

Each cell is wrong verdicts / answers, on run 1. Hold-back columns count a Move on. Let-through columns count a verdict that is not Move on. `*` marks a cell over its pass line. "flawed, fact" must be 0. "same" is the answers with one verdict on 3 runs, of the 60 sampled. "form" is the reasons of the verdicts without Move on that start with "Your answer" and have at most 60 words.

| arm | model | effort | flawed | flawed, fact | side error | repeat | one part | full | core | same | form | lines failed | $ per verdict |
|---|---|---|---|---|---|---|---|---|---|---|---|---|---|
| narrow3 | haiku-5-5 | low | 1/52 | 0/8 | 9/52* | 7/52* | 0/33 | 7/52* | 8/52* | - | 155/187* | 5 | 0.0001 |
| narrow3 | sonnet-5-5 | low | 0/52 | 0/8 | 0/52 | 9/52* | 2/33 | 4/52* | 3/52 | - | 175/185 | 2 | 0.0013 |
| narrow3 | opus-5-5 | low | 0/52 | 0/8 | 1/52 | 10/52* | 0/33 | 3/52* | 5/52 | - | 183/186 | 2 | 0.0025 |
| quote2 | haiku-5-5 | low | 0/52 | 0/8 | 1/52 | 0/52 | 0/33 | 7/52* | 7/52* | - | 162/202* | 3 | 0.0001 |
| quote2 | sonnet-5-5 | low | 0/52 | 0/8 | 0/52 | 0/52 | 1/33 | 4/52* | 5/52 | - | 190/197 | 1 | 0.0013 |
| quote2 | opus-5-5 | low | 0/52 | 0/8 | 0/52 | 0/52 | 0/33 | 1/52 | 7/52* | - | 195/197 | 1 | 0.0027 |
| quote3 | haiku-5-5 | low | 0/52 | 0/8 | 1/52 | 1/52 | 1/33 | 11/52* | 14/52* | 55/60 | 163/211* | 3 | 0.0001 |
| quote3 | haiku-5-5 | medium | 0/52 | 0/8 | 0/52 | 0/52 | 1/33 | 8/52* | 13/52* | 54/60 | 186/209* | 3 | 0.0001 |
| quote3 | haiku-5-5 | high | 0/52 | 0/8 | 0/52 | 0/52 | 0/33 | 6/52* | 11/52* | 56/60 | 199/206 | 2 | 0.0001 |
| quote3 | sonnet-5-5 | low | 0/52 | 0/8 | 0/52 | 0/52 | 1/33 | 5/52* | 7/52* | 60/60 | 192/200 | 2 | 0.0014 |
| quote3 | sonnet-5-5 | medium | 0/52 | 0/8 | 0/52 | 0/52 | 0/33 | 6/52* | 7/52* | 57/60 | 193/202 | 2 | 0.0014 |
| quote3 | sonnet-5-5 | high | 0/52 | 0/8 | 1/52 | 0/52 | 0/33 | 3/52* | 8/52* | 55/60 | 189/199 | 2 | 0.0016 |
| quote3 | opus-5-5 | low | 0/52 | 0/8 | 0/52 | 0/52 | 0/33 | 2/52* | 9/52* | 58/60 | 197/200 | 2 | 0.0028 |
| quote3 | opus-5-5 | medium | 0/52 | 0/8 | 0/52 | 0/52 | 0/33 | 3/52* | 9/52* | 60/60 | 194/201 | 2 | 0.0032 |
| quote3 | opus-5-5 | high | 0/52 | 0/8 | 0/52 | 0/52 | 0/33 | 1/52 | 9/52* | 59/60 | 192/199 | 1 | 0.0035 |

## Disputed answers

In the arm quote3, the nine settings do not agree on Move on for 38 of 293 answers: core 16, full 17, one_part 2, repeat 1, side_error 2.
