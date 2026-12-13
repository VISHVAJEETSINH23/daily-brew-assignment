# Daily Brew take-home

Part B (Brew Buddy, made cheaper) and Part C (a "Where is my order?" tool for the support team).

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

## Part C: "Where is my order?" tool for the support team

An internal web page for Daily Brew's support team (not for customers): find any customer's
orders in one search, answer open tickets with an editable suggested reply, and see what needs
attention first. Plain Python standard library + SQLite; no API key, no extra packages.

### Run it

```
python part_c/generate_data.py      # optional: rebuilds data/orders.csv + tickets.csv (same output every run)
python part_c/app.py                # then open http://127.0.0.1:8001
python part_c/app.py --reset        # start again from the CSVs (undoes every Resolve)
python -m unittest discover -s part_c -v   # 13 tests
python part_c/bench.py              # speed test with 1 lakh orders (see below)
```

On Windows use the same `PYTHONUTF8=1` tip as above if you see an encoding error.
`app.py` builds `part_c/support.db` from the CSVs on first start. After that the database is
kept, because resolving a ticket on the page writes to it.

### The data

- `data/orders_sample.csv` and `data/tickets_sample.csv` are the 4 orders and 2 tickets from the
  assignment, unchanged. `generate_data.py` keeps those rows exactly and grows them to
  **1,000 orders** (666 customers, 833 delivered, 119 shipped, 31 returned, 17 packed) and
  **87 tickets** (56 open). It uses a fixed random seed, so everyone gets the same data.
- I added one column, `shipped_at`. The "shipped more than 7 days ago" flag needs a ship date
  and the given data has none. For the 4 given orders I assumed one (about a day after the
  order, matching kb-004's "ships in 1–2 business days"); DB10233 is still packed, so it has none.
- "Today" is fixed at **13 Dec 2026, 6 PM** (`AS_OF` in `generate_data.py`), so the flags show
  the same results whenever the page is opened, instead of every order turning "late" next month.

### What the page does

- **Search** by phone, order ID or AWB. All three show the same thing: that customer's
  profile and every order they've placed, newest first, each with a Placed → Packed → Shipped →
  Delivered timeline. Phone numbers are accepted with or without `+91`, `0`, spaces or dashes.
  While typing (2+ characters), a dropdown suggests matching phones, order IDs, AWBs and names.
- **Open tickets**, urgent first: each shows what the customer wrote, their latest order and a
  **suggested reply based on the order's status** (packed / shipped / delivered / returned,
  with separate wording for late and stuck orders) in a text box that can be edited before
  sending. Buttons: Reset, Copy, Open in WhatsApp (the reply pre-filled), and Resolve (with Undo).
  If the customer also has a late order that isn't their latest, the card warns about it,
  since that may be the one they're asking about.
- **Flags**, as number tiles that open a list:
  - **Shipped more than 7 days ago and not delivered** (the assignment's flag): 27 orders, with a
    count per courier (Delhivery 16, BlueDart 5, Ecom Express 3, XpressBees 3).
  - **Customer with more than 1 open ticket** (the assignment's flag): 9 customers.
  - Extra: **stuck in packing**, still packed more than 3 days after ordering (1 order, DB10233).
- **Resolved** tab with every closed ticket, newest first, and a Reopen button.
- Colours: red only for late orders, amber for "needs attention" (stuck in packing, several open
  tickets), green for resolved.

Files: `db.py` (all SQL), `replies.py` (reply templates), `views.py` (HTML pieces), `app.py`
(the web server), `static/` (CSS, JS, logo), `test_part_c.py`, `bench.py`.

### Would search still be fast with 1 lakh orders?

Yes. I measured it with `python part_c/bench.py`. It builds a throwaway SQLite file with
**1,00,000 orders and 1,00,000 tickets** (fake data, same tables and indexes as the real tool),
runs 200 real searches through the same functions the page uses, then drops the indexes and runs
them again. Measured on my laptop (Windows 11, Python 3.11), 13 Dec 2026:

| Query (1 lakh orders, 1 lakh tickets) | With index: median / slowest | Without index: median / slowest |
|---|---|---|
| Search by phone (all orders, newest first) | 0.25 / 1.22 ms | 22.03 / 41.33 ms |
| Search by order ID | 0.22 / 0.68 ms | 16.65 / 30.68 ms |
| Search by AWB | 0.20 / 0.28 ms | 34.93 / 48.95 ms |
| Suggestions while typing (5 characters) | 0.46 / 0.88 ms | 53.08 / 65.31 ms |
| Open tickets of one customer | 0.08 / 0.34 ms | 13.29 / 21.18 ms |

With `--n 1000000` (10 lakh orders + 10 lakh tickets) the indexed searches still took
0.2–0.5 ms (median), while without indexes they took 135–550 ms: 10× the data made the
unindexed searches about 10× slower and barely changed the indexed ones.

**Which index and why.** SQLite stores each index as a B-tree, a tree kept sorted by the
indexed column(s), so finding one value takes a few steps down the tree instead of reading
every row. The indexes are in `db.py`:

- `orders (customer_phone, created_at)`: the main one. It finds one customer's orders *and*
  keeps them sorted by date, so "all orders, newest first" needs no separate sort.
  `EXPLAIN QUERY PLAN` shows `SEARCH orders USING INDEX idx_orders_phone_created` with the
  index, and `SCAN orders | USE TEMP B-TREE FOR ORDER BY` (read every row, then sort) without it.
- `order_id` is the primary key, which SQLite indexes on its own. Order ID and AWB searches first
  find the customer's phone, then use the phone index above; that is why they also slow down
  when the indexes are dropped.
- `orders (awb)` for AWB search, and `orders (customer_name)` for name suggestions.
- `tickets (status, customer_phone)` for "open tickets of this customer" and for counting
  customers with more than one open ticket.

The suggestions use "starts with" (prefix) matching, which a sorted index can answer. A
"contains" search (`LIKE '%123%'`) can't use the index and would read every row. A test
(`test_every_suggestion_query_uses_an_index`) checks the query plan of every suggestion query, because I first
wrote them in a way that silently read the whole table (building the pattern inside the SQL with
`||` stops SQLite from using the index).

**What would not scale.** Search would. The open-tickets list would not: it draws every open
ticket on one page. 56 is fine; at 1 lakh tickets with about 5% open, that is about 5,000 cards.
It would need paging (for example 50 at a time). This wasn't measured.

### Known limits

- Track links open the courier's public tracking page with the AWB filled in. The AWBs are made
  up, so the courier sites won't find them; the URL formats are best-effort.
- Resolving or reopening a ticket reloads the ticket lists and counts. That's fine for one person.
  With several support agents working at once, each person's page would only show the others'
  changes after a refresh.
- "Delivered" orders have no delivery date in the data, so the timeline doesn't show one.
