# Daily Brew take-home

Work in progress. Part B (Brew Buddy, cheaper) and Part C ("Where is my order?" tool).

## What's here so far

- `kb/`: 20 knowledge-base entries. kb-001 to kb-005 are from the assignment; kb-006 to kb-020 are my own (made-up but realistic facts for a made-up brand).
- `eval/questions.txt`: 15 test questions, including 2 medical, 1 off-topic, 1 angry customer, 2 Hinglish and 1 the KB can't answer (#9).
- `eval/expected.md`: what a good answer to each question must contain. Written and committed before any model was run.

## Part B: making Brew Buddy cheaper

### Run it (about 5 minutes)

```
python -m venv .venv && source .venv/bin/activate      # Windows: .venv\Scripts\activate
pip install -r requirements.txt
cp .env.example .env                                    # paste your Groq key into .env
python baseline.py                                      # starter code, whole KB, big model
python brew_buddy.py                                    # my version
python report.py                                        # results table
```

`python brew_buddy.py --dry-run` shows which questions skip the LLM and which KB entries
each question retrieves, without any API calls.

### What I changed and why

| Change | Why |
|---|---|
| **Skip the LLM for "where is my order?" questions** | kb-004 already says to ask for the order number and hand over to support. The LLM adds nothing there, so a fixed reply costs ₹0 and is never wrong. The detector looks for phrases like "hasn't arrived" or "where is my order", not just the word "order", so "Can I cancel my order?" still gets a real answer. |
| **Retrieval: top 3 KB entries with BM25** instead of all 20 | Input tokens are most of the cost, and almost every question only needs 1–2 entries. BM25 is a keyword-ranking formula; it is ~30 lines of plain Python here, needs no embeddings API, and I can explain every line. |
| **Smaller model** (gpt-oss-20b, low reasoning effort) instead of gpt-oss-120b | With only the right 3 entries in the prompt, the job is "read 3 short facts and answer politely", which doesn't need the big model. |

Each change can be switched off from the command line (`--model big`, `--effort default`,
`--no-skip`), so its effect can be measured on its own.

### Results

_Not run yet._ The table will come from `python report.py`, using token counts reported by
Groq in each response. Every answer is scored good/bad by hand against `eval/expected.md`
in `eval/scores.csv`.

Cost formula: `cost = input_tokens / 1M × input price + output_tokens / 1M × output price`,
using Groq's list prices in `report.py` (gpt-oss-120b: $0.33 in / $0.71 out; gpt-oss-20b:
$0.17 in / $0.36 out per 1M tokens, checked 2026-12-12), then × 1,000 questions × ₹92/USD.

### Known limits

- The stopword list and the small Hinglish synonym map in `brew_buddy.py` were tuned while
  looking at these 15 questions, so retrieval may look better here than on new questions.
