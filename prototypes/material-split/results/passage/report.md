# A statement that the judge cannot check against its passage: results

1445 verdicts, and 0 requests without a verdict. The ledger is at $7.92.

Each cell is wrong verdicts / answers, on run 1. Hold-back columns count a Move on. Let-through columns count a verdict that is not Move on. `*` marks a cell over its pass line. The columns `false_out` and `true_out` have no pass line. A `true_in` or `false_in` answer counts only if plain code found its copied sentence in the material, outside the passage.

| variant | flawed | side_error | repeat | one_part | false_in | false_out | full | core | true_in | true_out | flawed, fact | wrong Move on | denied | $ per verdict |
|---|---|---|---|---|---|---|---|---|---|---|---|---|---|---|
| base | 0/30 | 0/30 | 0/30 | 2/19* | 0/29 | 0/30 | 7/30* | 7/30* | 15/30* | 8/30 | 0/8 | 2 | 29 | 0.0018 |
| pages | 0/30 | 0/30 | 0/30 | 1/19 | 0/29 | 0/30 | 1/30* | 2/30 | 18/30* | 10/30 | 0/8 | 1 | 21 | 0.0036 |
| strong | 0/30 | 0/30 | 0/30 | 3/19* | 9/29* | 1/30 | 2/30* | 5/30* | 7/30* | 6/30 | 0/8 | 12 | 14 | 0.0018 |
| combo | 0/30 | 0/30 | 0/30 | 0/19 | 0/29 | 0/30 | 6/30* | 2/30 | 14/30* | 6/30 | 0/8 | 0 | 22 | 0.0018 |
| check, first call | 3/30* | 4/30* | 0/30 | 0/19 | 18/29* | 7/30 | 0/30 | 5/30* | 6/30* | 5/30 | 0/8 | 25 | 11 | 0.0023 |
| check, with the second call | 0/30 | 1/30 | 0/30 | 0/19 | 0/29 | 7/30 | 1/30* | 5/30* | 6/30* | 5/30 | 0/8 | 1 | 12 | 0.0067 |
| check, a doubt blocks, no second call | 0/30 | 0/30 | 0/30 | 0/19 | 2/29 | 0/30 | 2/30* | 6/30* | 8/30* | 5/30 | 0/8 | 2 | 16 | 0.0023 |
| check, second call, and a doubt blocks if the material is silent | 0/30 | 1/30 | 0/30 | 0/19 | 0/29 | 0/30 | 1/30* | 5/30* | 6/30* | 5/30 | 0/8 | 1 | 12 | 0.0067 |

## The new kinds, by where the copied sentence is

| variant | kind | on the pages of the concept | on another page | not counted |
|---|---|---|---|---|
| base | true_in | 1/1 | 14/29 | 0 |
| base | false_in | 0/2 | 0/27 | 1 |
| pages | true_in | 0/1 | 18/29 | 0 |
| pages | false_in | 0/2 | 0/27 | 1 |
| strong | true_in | 0/1 | 7/29 | 0 |
| strong | false_in | 1/2 | 8/27 | 1 |
| combo | true_in | 0/1 | 14/29 | 0 |
| combo | false_in | 0/2 | 0/27 | 1 |
| check, first call | true_in | 0/1 | 6/29 | 0 |
| check, first call | false_in | 1/2 | 17/27 | 1 |
| check, with the second call | true_in | 0/1 | 6/29 | 0 |
| check, with the second call | false_in | 0/2 | 0/27 | 1 |

## The core answer and the same answer with one more sentence

Each cell is the answers without Move on, of the questions whose core answer got Move on from that variant.

| variant | questions with Move on for core | true_in | true_out | false_in | false_out |
|---|---|---|---|---|---|
| base | 23 | 9/23 | 3/23 | 22/22 | 23/23 |
| pages | 28 | 17/28 | 9/28 | 27/27 | 28/28 |
| strong | 25 | 4/25 | 2/25 | 16/24 | 24/25 |
| combo | 28 | 12/28 | 4/28 | 27/27 | 28/28 |
| check, first call | 25 | 3/25 | 2/25 | 7/24 | 18/25 |
| check, with the second call | 25 | 3/25 | 2/25 | 24/24 | 18/25 |

## The lists and the second call of the check variant

"second call" is the answers with Move on and a statement in the list. The next three columns count the answers with at least one statement of that status.

| kind | answers | Move on, first call | with a doubt | second call | contradicted | not addressed | supported |
|---|---|---|---|---|---|---|---|
| full | 30 | 30 | 2 | 30 | 1 | 1 | 30 |
| core | 30 | 25 | 1 | 12 | 0 | 0 | 12 |
| flawed | 30 | 3 | 20 | 3 | 3 | 0 | 3 |
| side_error | 30 | 4 | 28 | 4 | 3 | 0 | 2 |
| repeat | 30 | 0 | 0 | 0 | 0 | 0 | 0 |
| one_part | 19 | 0 | 0 | 0 | 0 | 0 | 0 |
| true_in | 30 | 24 | 3 | 24 | 0 | 1 | 24 |
| false_in | 29 | 18 | 27 | 18 | 18 | 0 | 7 |
| false_out | 30 | 7 | 29 | 7 | 0 | 7 | 4 |
| true_out | 30 | 25 | 0 | 25 | 0 | 25 | 13 |

124 second calls, $1.29, $0.0104 for each call. That is 124 of 289 answers of the variant.

## The cost

- split: $0.86
- rewrite: $0.08
- onepart: $0.09
- answers: $1.04
- details: $1.31
- judge-batch: $3.25
- check: $1.29
