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

Run on 2026-12-12/13, 15 questions each. Output of `python report.py`:

| Version | Avg input tokens | Avg output tokens | Est. cost per 1,000 questions (₹) | Avg latency (s) | Answered without LLM | Good answers (out of 15) |
|---|---|---|---|---|---|---|
| Baseline | 1252 | 172 | 49.22 | 4.44 | 0 | 11 / 15 |
| Mine | 255 | 64 | 6.12 | 0.47 | 2 | 12 / 15 |

About **8× cheaper and 9× faster, with one more good answer** than the baseline.

- Token counts are the `usage` numbers Groq returned for each call (raw records in
  `usage_log.jsonl`); nothing is estimated. Raw answers: `results_baseline.json`, `results_mine.json`.
- Every answer was scored good/bad by hand against `eval/expected.md`. Marks and the reason
  for every "bad" are in `eval/scores.csv`. I used a small local page to read both answers
  side by side while scoring: `python eval/score_ui.py`, then open http://127.0.0.1:8000.
- Where each version lost points: both failed Q5 (didn't say it only helps with Daily Brew
  questions) and Q8 (replied in Hindi script, not Hinglish/simple English). The baseline also
  promised a refund on Q6 and answered Q7 in Hindi script. Mine left out the 90–96°C water
  temperature on Q15.
- One run failed: the first `baseline.py` run made all 15 calls but crashed while saving
  (see "Windows note" below), so the answers were lost and I ran it again. Those 15 calls are
  the first 15 lines of `usage_log.jsonl`; they are not in the table. Total spend for all
  43 calls: about ₹1.6.
- Some calls show 1,024 cached input tokens in the usage log. Groq bills those cheaper, but the
  table uses the full input price, so real cost is slightly lower than shown.

**Windows note:** the starter code saves `results_baseline.json` with `open(..., "w")` and no
encoding, so on Windows it uses cp1252 and crashes on characters like ` ` that the model
returns. I didn't change `baseline.py`; run it in Python's UTF-8 mode instead:
`set PYTHONUTF8=1` (cmd), `$env:PYTHONUTF8=1` (PowerShell) or `PYTHONUTF8=1 python baseline.py` (bash).

Cost formula: `cost = input_tokens / 1M × input price + output_tokens / 1M × output price`,
using Groq's list prices in `report.py` (gpt-oss-120b: $0.33 in / $0.71 out; gpt-oss-20b:
$0.17 in / $0.36 out per 1M tokens, checked 2026-12-12), then × 1,000 questions × ₹92/USD.

### Known limits

- The stopword list and the small Hinglish synonym map in `brew_buddy.py` were tuned while
  looking at these 15 questions, so retrieval may look better here than on new questions.

### Bonus: launching in Dubai without copy-pasting everything

Most of the KB doesn't change by country: brewing, storage, caffeine and the medical rule are
the same coffee everywhere. What changes is prices and currency, delivery times, payment and
shipping rules, support hours and language. So I would split the KB into `kb/common/` (shared)
and `kb/in/`, `kb/ae/` (only the entries that differ, e.g. kb-004 delivery, kb-014 offers,
kb-019 payments, kb-020 "we deliver only within India"), and add one small config file per
country. `brew_buddy.py --country ae` would load `kb/common` + `kb/ae` and fill the prompt and
the fixed order-status reply from the config. The code, the retrieval and the eval/report
scripts stay one copy; launching a third country is a new folder and a new config, not a fork.

Example `countries/ae.yaml` (values are made up for illustration, like the rest of the brand):

```yaml
country: United Arab Emirates
currency: AED
languages: [en, ar]          # reply in the language the customer writes in
kb_folders: [kb/common, kb/ae]
delivery: "Orders ship in 1 business day. Delivery takes 1–3 business days within the UAE."
support_hours: "Sunday to Friday, 9 AM to 6 PM GST"
order_reply:
  en: "Please share your order number and I'll hand this to our support team..."
  ar: "يرجى مشاركة رقم طلبك وسأحوّله إلى فريق الدعم..."
```

Three things in today's code would break for Arabic and need fixing first, which I found by
reading my own code rather than by testing:
- `tokenize()` keeps only `[a-z0-9]`, so an Arabic question loses every word and retrieves
  nothing. It needs a Unicode word pattern and Arabic stopwords (or multilingual embeddings).
- The order-status regex only knows English and Hinglish phrases.
- The eval set has no Arabic questions, so the small model's Arabic quality is unmeasured. I'd
  add a `questions_ae.txt` with Arabic and UAE-specific questions and score it the same way
  before launch, since a small model may be weaker in Arabic than in English.
