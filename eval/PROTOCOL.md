# Evaluation protocol

Written 2026-12-13T23:08:14Z (UTC), before any run on the held-out questions. The timestamp is the one in this
file. The public git history starts at publication, so git does not prove the order. The file hashes below let anyone
check that the files used in the runs are the files described here.

## Two question sets

| Set | File | Questions | Role |
|---|---|---|---|
| Dev set | `eval/questions.jsonl` | 30 (25 answerable, 5 not in the reports) | Written before the first run. The search step was then changed after seeing the first results, so it is a dev set. |
| Held-out set | `eval/heldout_questions.jsonl` | 29 (24 answerable, 5 not in the reports) | Written after the search code was frozen. Run once per system. Not used for any change. |

Held-out questions were written by the author of the system, not by a third party. Each gold answer and each evidence
string was read off the report text by hand and checked against the parsed passages in `data/index/chunks.jsonl`
(the check is `tests/test_gold.py`). The search was not run on any held-out question before the runs below.

## Systems compared (same model, same prompt, same eight passages shown)

- **Tuned search (ours):** `filingqa/retrieve.py`. BM25 with section titles, two-word phrases, query clean-up, a
  table preference on figure questions, and a fair share of passages per named company.
- **Plain BM25 search (comparison):** `filingqa/baseline.py`. Textbook BM25 over the passage text only, the first thing
  a team would try. No company filter, no query changes.
- **No documents (context only):** the model alone, from memory. The reports are dated after the model's training
  data, so this row measures the model's knowledge cutoff more than the value of search. It is shown for context and
  is not the comparison.

Model for every run: `claude-sonnet-5-5` through the Claude Code command line (`FILINGQA_PROVIDER=claude-cli`). Cost is
what the tool reports, which is the API list price.

## Scoring (unchanged idea, code only, no AI judge)

Number within tolerance (0.5% unless stated), required phrases for text questions, a refusal for questions the reports
cannot answer, and a citation check (cited passages must have been retrieved and must contain the evidence strings).
Passed = correct and citation supported, or a correct refusal. An evidence item written as `a || b` accepts either text.

## What is reported

Held-out numbers lead. Dev-set numbers are labelled as dev-set numbers. For each set and system: passed, answers
correct, citations supported, correct refusals, and how often the evidence strings were inside the eight retrieved
passages.

## Frozen files (SHA-256)

- `eval/heldout_questions.jsonl` f46bb97b2dd5ef1b696bb17e5c3369290c1b3a3ab5f8db6ceffdc4a333bccd51
- `eval/questions.jsonl` f9f3064e717b8e5d39c318d922155c45b752d659a303c25bcb341ef3e3eb4acb
- `filingqa/retrieve.py` 06fd9c5e8d11d41b3386c55571d0d863f3a44f772c3e12fad926277b97e643c5
- `filingqa/baseline.py` 86e354916c2b09f22f0e3662bff26e2fb79e9a27a0dcf50a3bdb4ca9b2b76524
- `filingqa/parse.py` 70190a8a59216ac6b09bf0319bd6617aeffd8df074841a6409af8aed2bee4904
- `data/index/chunks.jsonl` (built from the three downloads) 9d41d87f35e4177168429ae598c40fb428adfc8a94d5f70ee1d235453f08b670

Each results file records the hashes of the question file and of `retrieve.py` at run time.
