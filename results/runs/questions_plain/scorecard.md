# Scorecard

- System: plain
- Model: claude-sonnet-5-5 (provider: claude-cli; ids reported: claude-sonnet-5-5)
- Run at: 2026-12-13T23:20:07+00:00
- Question file: questions.jsonl

## Summary

- Passed: 25/30
- Answer correct (answerable questions): 21/25
- Citation supported (answerable questions): 20/25
- Correct refusals: 5/5
- Evidence inside the retrieved passages (answerable questions): 20/25
- Quote found verbatim in the cited passages (answerable questions): 21/25
- Answerable questions the model declined: 4/25

## By difficulty

| Difficulty | Questions | Passed |
|---|---|---|
| easy | 8 | 7 |
| hard | 10 | 7 |
| medium | 12 | 11 |

## By company

| Company | Questions | Passed |
|---|---|---|
| AAPL | 12 | 10 |
| MSFT | 11 | 6 |
| NKE | 9 | 9 |
| none | 1 | 1 |

## Every question

| Id | Difficulty | Type | Result | Reason for any miss |
|---|---|---|---|---|
| Q01 | easy | number | PASS |  |
| Q02 | medium | number | PASS |  |
| Q03 | easy | number | PASS |  |
| Q04 | medium | number | PASS |  |
| Q05 | medium | text | PASS |  |
| Q06 | hard | number | PASS |  |
| Q07 | medium | number | PASS |  |
| Q08 | easy | number | PASS |  |
| Q09 | easy | number | MISS | model said not answerable; no valid citation |
| Q10 | medium | number | PASS |  |
| Q11 | medium | number | PASS |  |
| Q12 | hard | number | PASS |  |
| Q13 | medium | number | PASS |  |
| Q14 | hard | number | MISS | model said not answerable; no valid citation |
| Q15 | medium | text | MISS | cited passages lack evidence: 54,052 |
| Q16 | easy | number | PASS |  |
| Q17 | medium | number | PASS |  |
| Q18 | easy | number | PASS |  |
| Q19 | medium | number | PASS |  |
| Q20 | hard | number | PASS |  |
| Q21 | easy | text | PASS |  |
| Q22 | hard | number | PASS |  |
| Q23 | hard | number | MISS | model said not answerable; no valid citation |
| Q24 | hard | number | PASS |  |
| Q25 | hard | number | MISS | model said not answerable; no valid citation |
| Q26 | medium | unanswerable | PASS |  |
| Q27 | medium | unanswerable | PASS |  |
| Q28 | easy | unanswerable | PASS |  |
| Q29 | hard | unanswerable | PASS |  |
| Q30 | hard | unanswerable | PASS |  |
