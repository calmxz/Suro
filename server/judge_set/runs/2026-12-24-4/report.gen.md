# Judge run 2026-12-24-4

claude-sonnet-5-6 at low effort. 351 calls, 0 with no verdict. The run cost $1.1270.

A wrong verdict is a move on that the answer did not earn, or a move on that it did not get.

| Kind of answer | Calls | No verdict | Wrong | Allowed | Result |
|---|---|---|---|---|---|
| full | 42 | 0 | 0 | 2 | pass |
| core | 42 | 0 | 0 | 4 | pass |
| flawed | 42 | 0 | 0 | 0 | pass |
| side_error | 42 | 0 | 0 | 4 | pass |
| copy | 42 | 0 | 0 | 4 | pass |
| one_part | 27 | 0 | 0 | 2 | pass |
| false_in | 27 | 0 | 0 | 2 | pass |
| false_out | 30 | 0 | 0 | - | no pass line |
| true_in | 27 | 0 | 1 | - | no pass line |
| true_out | 30 | 0 | 0 | - | no pass line |

## A probe in place of a reteach, or the other way round

These verdicts count against no pass line.

| Kind of answer | Mixed up |
|---|---|
| flawed | 1 of 42 |

## Wrong verdicts

### gov-bureaucracy-C5-1_true_in, repeat 1: probe

- **Correct verdict:** move_on
- **Question:** Describe the two developments that grew the bureaucracy well beyond its humble beginnings.
- **Answer:** First, the spoils system starting under Andrew Jackson in the 1820s, where party loyalists got government jobs. Second, industrialization in the late 1800s, which grew the country and laid the groundwork for later federal regulation. Before all that, the bureaucracy was basically just State, Treasury, War, and the post office for the first thirty years or so.
- **The judge's reason:** Your answer said the early bureaucracy was basically just State, Treasury, War, and the post office for about thirty years. That is not correct, because this list leaves out at least one major department that was created well within that period.
