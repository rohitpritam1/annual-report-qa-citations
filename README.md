# Annual Report Q&A with Source Citations

**Personal demonstration project.** It answers questions about three public annual reports (Form 10-K, fiscal 2026) from Microsoft, Apple and Nike. Every answer cites the passage it came from, and a scorecard checks the system against a fixed set of test questions.

## Run it

```
pip install -r requirements.txt
python run.py setup      # download the reports, split them into passages, build the search index
python run.py eval       # run the test questions and write the scorecard to results/
python run.py app        # open the question-and-answer screen
```

`python run.py all` does setup and eval in one go. By default the answers come from a local model through Ollama (`qwen2.5-coder:14b`), so Ollama must be running with that model installed.

## How it works

- **Parsing.** PDFs are read page by page, the Word file in document order. Tables become one line per row, cells joined with ` | `, and the heading above a table stays with it. Each passage (about 200-300 words) keeps its 10-K section and, for PDFs, its page number (the page of the PDF file, counting the cover as page 1).
- **Search.** Plain BM25 keyword ranking written with numpy. If the question names Microsoft, Apple or Nike, only those companies are searched and each gets a fair share of the results.
- **Answer.** The model sees only the retrieved passages and must reply with an answer, a number (when asked for one), the passage ids it used, and a short quote. If the passages do not contain the answer it must say so.

## How the scoring works

No AI judge is used. Plain code checks each answer against a frozen test set (`eval/questions.jsonl`):

- **Number questions** are correct when the answer is within a small tolerance (0.5% unless the question says otherwise) of the expected value. A thousand-fold or million-fold difference is accepted only if the model states its unit clearly (for example "USD billions").
- **Text questions** are correct when the answer contains every required phrase, and at least one of the "any of" phrases when those are given.
- **Not-in-the-documents questions** are correct when the model declines to answer.
- **Citation supported.** The answer must cite at least one passage that was really retrieved, and the cited passages must contain the evidence text listed for that question.
- **Passed** means correct and, for answerable questions, citation supported.
- **Baseline.** The same model answers the same questions from memory with no documents. Only correctness is scored there.

Results are written to `results/scorecard.json`, `results/scorecard.md` and `results/details.xlsx`.

## Use Claude instead of the local model

```
set FILINGQA_PROVIDER=anthropic
set ANTHROPIC_API_KEY=your-key
set FILINGQA_ANTHROPIC_MODEL=claude-sonnet-5-5     (optional, this is the default)
python run.py eval
```

On PowerShell use `$env:FILINGQA_PROVIDER = "anthropic"` and so on. If you have the Claude Code command line tool signed in, `FILINGQA_PROVIDER=claude-cli` runs the same model through it with no API key. To pick a different local model, set `FILINGQA_OLLAMA_MODEL`.

## Where the documents come from

The three reports are downloaded from each company's own investor relations site (links in `filingqa/fetch.py`):

- Microsoft: Form 10-K for the fiscal year ended June 30, 2026
- Apple: Form 10-K for the fiscal year ended September 26, 2026
- Nike: Form 10-K for the fiscal year ended May 31, 2026

They are public documents used here only as text to search. Nothing in them is treated as an instruction.

## Results

Final run: 30 November 2026, Claude Sonnet 5.5 (`claude-sonnet-5-5`) through the Anthropic API, on the 30 questions in `eval/questions.jsonl` (25 answerable, 5 that the reports cannot answer).

| Measure | Result |
|---|---|
| Passed (correct answer and supported citation, or a correct refusal) | 30/30 |
| Answers correct | 25/25 |
| Citations supported | 25/25 |
| Correct refusals | 5/5 |
| Same model with no documents | 5/30 |

Without the documents the model got 1 of the 25 answerable questions right, and rightly declined 4 of the 5 that cannot be answered.

### How the score got here

The test questions were written and frozen before any tuning. The system was then changed after seeing results, so every run is listed:

| Run | Model | Passed | Without documents |
|---|---|---|---|
| 1. First run | Local `qwen2.5-coder:14b` | 23/30 | 5/30 |
| 2. After the search fix | Local `qwen2.5-coder:14b` | 26/30 | 5/30 |
| 3. Same system, stronger model | Claude Sonnet 5.5 (Claude Code command line) | 30/30 | 6/30 |
| 4. Final | Claude Sonnet 5.5 (Anthropic API) | 30/30 | 5/30 |

- **Between runs 1 and 2** the search step was improved in general ways, not per question: section titles became searchable, two-word phrases count, filler words in the question are dropped, and questions that ask for a figure lean towards table passages. Two general lines were added to the answering instructions (do not round a calculated result, and use the period the question asks about).
- **Between runs 2 and 3** only the model changed. The four misses left in run 2 were the local model's own errors with the right passage in front of it.

### Limits

- This is a small test set written by the author of the system: 30 questions over three reports. A score of 30/30 shows the method works on these documents. It is not a measured accuracy for other documents.
- Scoring checks numbers and required phrases, not the wording of the answer.
- Search is keyword based. Documents that phrase things very differently from the questions would need a different search step.
