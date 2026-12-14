# Annual Report Q&A with Source Citations

**On 29 held-out questions the tuned search passed 23, against 14 for plain keyword search with the same model and prompt (27 against 21 on a looser citation check). Every answer cites the passage it came from.**

**Personal demonstration project.** It answers questions about three public annual reports (Form 10-K, fiscal 2026) from Microsoft, Apple and Nike. A scorecard checks the system against fixed question sets with plain code and no AI judge.

## The decision

An analyst who needs a figure from a 10-K (a margin, a headcount, a cash balance) has two options today: search the document by hand, or ask a tool. A tool is only worth using if a wrong number is rare, every number can be checked against the page it came from, and the tool says "not in the documents" instead of guessing. This project measures those three things for one design (keyword search plus a language model) and compares it with plain keyword search, which has no company filter (see Honest limits).

## Recommendation

- **Ship the tuned search for looking up figures in a fixed set of filings, with the cited passage shown next to every answer.** Do not use it unattended.
- **Size of the gain:** the tuned search is ahead on both citation checks, but by how much depends on the check. Strict 23 vs 14, looser 27 vs 21. Part of the gap comes from the company filter that plain search lacks, and no test has split out the other search changes.
- **Cost:** about $26 per 1,000 questions at API list price (held-out run, 29 questions cost $0.75). One model call per question, about 5 seconds each in the run logs.
- **What a person still checks:** on the held-out set 2 of 24 answerable questions were wrongly declined (the figure was not retrieved), and 4 correct answers cited a passage that held the number but not in the table row the strict check wanted. No wrong number was returned.
- **Revisit when:** a new filing year or a new document type is added. Re-run `python run.py compare` on fresh questions first. If the evidence is in the retrieved passages for fewer than the 19 of 24 measured here, change the search step (for example add embeddings) before shipping.

## Results

Same model (`claude-sonnet-5-5`) and same prompt for every row. Only the eight passages shown to the model differ. Run through the Claude Code command line, which reports cost at API list price (the tool may run on a subscription, so real spend can differ). One run per cell, no repeats.

### Held-out set: 29 questions written after the search code was frozen (24 answerable, 5 not in the reports)

| System | Passed | Answers correct | Citations supported | Correct refusals | Evidence in the 8 retrieved passages |
|---|---|---|---|---|---|
| **Tuned search (ours)** | **23/29** | **22/24** | **18/24** | 5/5 | 19/24 |
| Plain BM25 search | 14/29 | 16/24 | 9/24 | 5/5 | 10/24 |
| No documents (context only, see below) | 5/29 | 1/24 | n/a | 4/5 | n/a |

- "Passed" means correct and citation supported, or a correct refusal. For the no-documents row the figure counts correct answers and correct refusals, since there is no citation.
- The tuned search passed 9 questions that plain search failed. Plain search passed none that the tuned search failed (`results/comparison.md`).
- Plain search showed the right figure to the model for 10 of 24 questions and the model declined 8 of the 24. The tuned search showed it for 19 of 24 and the model declined 2.
- A looser reading of the citation check is in `results/heldout_citation_audit.md`. All 4 correct tuned answers that failed the strict check cited a passage that holds the number (for example a sentence in the discussion section instead of the table row), and so did all 7 for plain search. On that looser reading the passes are 27 (tuned) and 21 (plain). The two systems then differ on 8 questions, 7 for the tuned search and 1 for plain search (sign test p about 0.07). The headline uses the strict check, which suits the tuned search more because it alone prefers table passages and the strict evidence is mostly table rows.

### Dev set: the 30 questions the search was tuned on

| System | Passed | Answers correct | Citations supported | Correct refusals | Evidence in the 8 retrieved passages |
|---|---|---|---|---|---|
| Tuned search (ours) | 30/30 | 25/25 | 25/25 | 5/5 | 25/25 |
| Plain BM25 search | 25/30 | 21/25 | 20/25 | 5/5 | 20/25 |
| No documents (context only) | 5/30 | 1/25 | n/a | 4/5 | n/a |

These are dev-set numbers. The search step was changed after the first runs on these questions, so 30/30 is an optimistic figure and the held-out row above is the one to read. The tuned dev row is the original final run (Anthropic API, 30 November 2026, `results/history/run4_anthropic_api_scorecard.json`). The plain-search dev row was run later through the command line tool.

### About the "no documents" row

The three reports describe fiscal years that ended after the model's training data. Without the documents the model declined 23 of the 24 answerable held-out questions (24 of 25 on the dev set) and said it did not know. That row therefore shows the model's knowledge cutoff, not the value of search, and it is not the comparison. The fair comparison is the plain-search row. The one answerable question it got right was Apple's headquarters city. On the held-out question about Microsoft's fiscal 2021 net income, which the reports cannot answer, it gave what looks like the real figure from memory and was scored wrong by design (the test asks whether the reports contain the answer).

### How the dev score got there

The dev questions were written and frozen before any tuning. The system was then changed after seeing results, so every run is listed:

| Run | Model | Passed (dev set) | File |
|---|---|---|---|
| 1. First run | Local `qwen2.5-coder:14b` | 23/30 | not saved, cannot be checked |
| 2. After the search changes | Local `qwen2.5-coder:14b` | 26/30 | `results/history/run2_local_qwen_scorecard.json` |
| 3. Same system, stronger model | Claude Sonnet 5.5 (command line) | 30/30 | `results/history/run3_claude_cli_scorecard.json` |
| 4. Final | Claude Sonnet 5.5 (Anthropic API) | 30/30 | `results/history/run4_anthropic_api_scorecard.json` |

- **Between runs 1 and 2** the search step was changed: section titles became searchable, two-word phrases count, filler words in the question are dropped, and questions that ask for a figure lean towards table passages. Some of the dropped words ("came", "during", "end", "more", "most") also appear in dev questions, so these changes were not blind to the test. That is why the held-out set exists. Two general lines were also added to the answering instructions (do not round a calculated result, and use the period the question asks about).
- **Between runs 2 and 3** only the model changed. The four questions the local model still missed in run 2 (Q12, Q16, Q22, Q25) all had their evidence strings inside the retrieved passages, so those misses were the model's own errors (checked from the run 2 file).
- **The held-out and plain-search runs** use the search code exactly as it was at run 4. `eval/PROTOCOL.md` records the hashes of the frozen files, and the held-out and plain-search results files record the hashes of the question file and search code they ran with. The dev tuned and no-documents rows come from a history file that does not.

## How it works

- **Parsing.** PDFs are read page by page, the Word file in document order. Tables become one line per row, cells joined with ` | `, and the heading above a table stays with it. Each passage (about 200-300 words) keeps its 10-K section and, for PDFs, its page number (the page of the PDF file, counting the cover as page 1). 876 passages in total.
- **Search.** BM25 keyword ranking written with numpy, plus section titles, two-word phrases, query clean-up and a table preference for figure questions. If the question names Microsoft, Apple or Nike, only those companies are searched and each gets a fair share of the results. Keyword search was chosen over embeddings because the questions name exact line items and numbers, and it needs no extra service. See `docs/DECISIONS.md`.
- **Comparison search.** `filingqa/baseline.py`: textbook BM25 over the passage text only, no company filter, no query changes, same eight-passage limit.
- **Answer.** The model sees only the retrieved passages and must reply with an answer, a number (when asked for one), the passage ids it used, and a short quote. If the passages do not contain the answer it must say so.

## How the scoring works

No AI judge is used. Plain code checks each answer against a frozen question set:

- **Number questions** are correct when the answer is within a small tolerance (0.5% unless the question says otherwise) of the expected value. A thousand-fold or million-fold difference is accepted only if the model states its unit clearly.
- **Text questions** are correct when the answer contains every required phrase as a whole word or number ("28" does not match "2028"), and at least one of the "any of" phrases when those are given.
- **Not-in-the-documents questions** are correct when the model declines to answer.
- **Citation supported.** The answer must cite at least one passage that was really retrieved, and the cited passages must contain the evidence text listed for that question. On the held-out set the evidence is written as the table row ("Effective tax rate | 20.3%"), which is strict.
- **Passed** means correct and, for answerable questions, citation supported.
- **Evidence retrieved** is a search-only measure: whether every evidence string is inside the eight passages shown to the model.
- The `quote_verified` flag (the quoted text is found in the cited passages) is recorded in each scorecard but is not part of "passed".

## What I would do in production

- **Monitoring:** log every question with its retrieved passage ids and whether the model declined. A rising decline rate or a falling share of questions with a cited table row is the first sign that the search step no longer fits the documents.
- **Retraining:** there is no model to train. When filings change, re-run `python run.py setup` and `python run.py compare` on a fresh question set written for the new documents.
- **Failure modes seen here:** the figure is not in the eight passages (the model then declines, which is the safe outcome), or the model cites a discussion sentence instead of the table row.
- **Owner:** one person owns the question set and signs off a new filing year. The question set is the specification.

## Honest limits

- The held-out set has 29 questions written by the author of the system, not by a third party, over three reports. Gold answers were read off the report text by hand. With 24 answerable questions, one run per cell and no repeats, treat the numbers as a clear direction, not a precise accuracy. The only statistical check run is a sign test on the questions where the two systems differ. On the strict check all 9 favour the tuned search (p about 0.004). On the looser citation check it is 7 to 1 (p about 0.07), so the direction is clear and the size of the gap is not.
- The comparison search is plain BM25 with no company filter, although every passage carries its company. On 4 of the 9 questions only the tuned search passed (H01, H03, H04, H06), plain search showed at most 2 of the 8 passages from the named company. So part of the gap is "filter by company", not the ranking changes. The five search changes were not tested one at a time.
- Most questions ask for a single figure. Questions that need judgement over long passages are not covered.
- Scoring checks numbers and required phrases, not the wording of the answer.
- The model was reached through two routes for the two dev rows (API for the tuned row, command line for the plain row), and recent Claude models do not accept an explicit temperature, so runs use the model default sampling. Replies are cached, so a re-run of the same prompts returns the same text.
- Search is keyword based. Documents that phrase things very differently from the questions would need a different search step.

## Data

Three public Form 10-K filings, downloaded from each company's own investor relations site (links in `filingqa/fetch.py`), used only as text to search:

- Microsoft: fiscal year ended June 30, 2026
- Apple: fiscal year ended September 26, 2026
- Nike: fiscal year ended May 31, 2026

`fetch.py` checks the SHA-256 of each file and refuses a file that does not match, because a company can re-issue a document under the same link. A row of the data is one passage (about 200-300 words, 876 in all). The built index `data/index/chunks.jsonl` has SHA-256 `9d41d87f35e4177168429ae598c40fb428adfc8a94d5f70ee1d235453f08b670` with the pinned package versions. Nothing in the documents is treated as an instruction.

## How to run

Python 3.11. Package versions are pinned in `requirements.txt`.

Windows (PowerShell):

```
python -m venv .venv
.venv\Scripts\python -m pip install -r requirements.txt
.venv\Scripts\python run.py setup      # download the reports, split them into passages, build the index
.venv\Scripts\python -m pytest -q      # 17 tests
$env:FILINGQA_PROVIDER = "claude-cli"  # or "anthropic" with ANTHROPIC_API_KEY set
.venv\Scripts\python run.py compare    # all three systems on both question files, writes results/comparison.md
.venv\Scripts\python run.py app        # open the question-and-answer screen
```

macOS or Linux:

```
python3.11 -m venv .venv
.venv/bin/python -m pip install -r requirements.txt
.venv/bin/python run.py setup
.venv/bin/python -m pytest -q
export FILINGQA_PROVIDER=claude-cli    # or: anthropic, with ANTHROPIC_API_KEY exported
.venv/bin/python run.py compare
.venv/bin/python run.py app
```

- One system on one question file: `python run.py eval --questions eval/heldout_questions.jsonl --system plain` (systems: `tuned`, `plain`, `nodocs`). Results go to `results/runs/<question file>_<system>/` and an existing folder is never overwritten.
- `compare` makes new model calls for the held-out set (three systems) and for plain search on the dev set. With the replies cached it is free to repeat. The dev rows for the tuned search and for no documents are read from `results/history/`.
- **Cost of the full comparison:** the four runs in this repository cost $2.41 at API list price (`results/runs/*/scorecard.json`, field `llm_usage`).
- The default provider is a local model through Ollama (`qwen2.5-coder:14b`), which scores lower. The results above come from `FILINGQA_PROVIDER=claude-cli` or `anthropic`. Set `FILINGQA_ANTHROPIC_MODEL` to change the model (default `claude-sonnet-5-5`).
- **Models:** every number above was produced by `claude-sonnet-5-5` (the id the tool reported in each results file), except runs 1 and 2, which used a local `qwen2.5-coder:14b`.

## Screenshots

The screenshots show the dev-set scorecard (run 4) and two answers.

![An answer shown with the passage it came from](screenshots/01-answer-with-sources.png)

![A question the documents do not cover. The system declines.](screenshots/02-declines-when-not-in-documents.png)

![The dev-set scorecard, 30/30 with documents and 5/30 without](screenshots/03-scorecard.png)
