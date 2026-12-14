# Comparison of systems

Same model and prompt in every row. Only the passages shown to the model differ.

## Held-out set (written after the search code was frozen)

| System | Passed | Answers correct | Citations supported | Correct refusals | Evidence in retrieved passages |
|---|---|---|---|---|---|
| Tuned search (ours) | 23/29 | 22/24 | 18/24 | 5/5 | 19/24 |
| Plain BM25 search | 14/29 | 16/24 | 9/24 | 5/5 | 10/24 |
| No documents (context only) | 5/29 | 1/24 | n/a | 4/5 | n/a |

Passed by tuned search only: 9 (H01, H03, H04, H06, H08, H13, H14, H21, H24). Passed by plain search only: 0 (none).

## Dev set (the search was tuned on these)

| System | Passed | Answers correct | Citations supported | Correct refusals | Evidence in retrieved passages |
|---|---|---|---|---|---|
| Tuned search (ours) | 30/30 | 25/25 | 25/25 | 5/5 | 25/25 |
| Plain BM25 search | 25/30 | 21/25 | 20/25 | 5/5 | 20/25 |
| No documents (context only) | 5/30 | 1/25 | n/a | 4/5 | n/a |

Passed by tuned search only: 5 (Q09, Q14, Q15, Q23, Q25). Passed by plain search only: 0 (none).
