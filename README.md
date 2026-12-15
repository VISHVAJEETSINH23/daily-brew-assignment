# Daily Brew take-home

Take-home assignment for a made-up D2C coffee brand, Daily Brew. **Part B** makes the "Brew
Buddy" customer assistant cheaper without worse answers, measured on 15 test questions.
**Part C** is a "Where is my order?" tool for the support team, on SQLite. **Part A** (done as
well) is a product page template with an offer banner, a cart and checkout.

| | |
|---|---|
| **Live demo** (all three parts) | https://daily-brew-assignment.vercel.app |
| **Video walkthrough** (5:03) | https://youtu.be/gYCbU8VtOSE (file: [`videos/15.12.2026_10.40.09_REC.mp4`](videos/15.12.2026_10.40.09_REC.mp4)) |
| **Short clip** (0:42) | https://youtu.be/CoqlPSwxbuI (file: [`videos/15.12.2026_10.53.43_REC.mp4`](videos/15.12.2026_10.53.43_REC.mp4)) |
| **Code** | https://github.com/vishvajeetsinh23/daily-brew-assignment |

### Results at a glance (Part B, 15 test questions)

| Version | Cost per 1,000 questions | Avg latency | Good answers (scored by hand) |
|---|---|---|---|
| Baseline (starter code: whole KB, big model) | ₹49.22 | 4.44 s | 11 / 15 |
| **Mine** (order-status skip, BM25 top 3, small model, prompt rules) | **₹7.46** | **1.64 s** | **15 / 15** |

About 6.6× cheaper and 2.7× faster, with 4 more good answers. Full table, cost formula and
caveats in [Part B](#part-b-making-brew-buddy-cheaper).

### What's in this repo

| Deliverable | Where |
|---|---|
| Part B: KB (5 given + 15 own entries), baseline, my version, 15 questions + expected answers, results table, cost formula, Dubai bonus | [Part B](#part-b-making-brew-buddy-cheaper), `kb/`, `baseline.py`, `brew_buddy.py`, `eval/`, `report.py`, `results_*.json`, `usage_log.jsonl` |
| Part C: 1,000 orders from a script, search, suggested replies, both flags, 1 lakh orders answer (SQLite bonus) | [Part C](#part-c-where-is-my-order-tool-for-the-support-team), `part_c/` |
| Part A: JSON-driven product page, offer banner by date, cart and checkout, safe-release bonus | [Part A](#part-a-product-page-template-offer-banner-cart-and-checkout), `part_a/` |
| Instructions for AI tools | [`CLAUDE.md`](CLAUDE.md) |
| 3 AI mistakes + 1 decision against the AI | [`AI_NOTES.md`](AI_NOTES.md) |
| Raw AI transcripts | [`ai-logs/`](ai-logs/) |
| What I'd do with another week | [below](#what-id-do-with-another-week) |

### Quick start (under 5 minutes)

Needs Python 3.11+ (and Node 21+ only for the Part A tests).

```
python -m venv .venv && source .venv/bin/activate      # Windows: .venv\Scripts\activate
pip install -r requirements.txt
cp .env.example .env                                    # add a Groq key (only the live chat needs it)
python website.py                                       # http://127.0.0.1:8080: all three parts
```

Each part also runs on its own; see its section. Tests: `python -m unittest discover -s part_c`
(13) and `node --test "part_a/*.test.js"` (16).

## The one-page site

**Live:** https://daily-brew-assignment.vercel.app (the first visit after a quiet spell can
take a few seconds while Vercel starts the function).

```
python website.py        # then open http://127.0.0.1:8080
```

One page with all three parts: ask Brew Buddy a question (live, small model, about ₹0.006 per
question; works without a key for "where is my order?" questions), the Part B results table,
the baseline's and my answer to each of the 15 test questions side by side with my scores,
the Part A product page at phone width (switch product, pretend it's another date), and the
Part C support tool. The Part B numbers there are computed from the same files as the
table below. Questions asked on the page are logged to `usage_log_site.jsonl`, not to
`usage_log.jsonl`, so they never mix with the measured runs.

**Hosted on Vercel.** The same server runs as one Vercel Python function (`api/index.py`,
`vercel.json`); no code is duplicated. Vercel's disk is read-only except `/tmp`, so there the
Part C database is built from the CSVs in `/tmp` when an instance starts, and resolving a ticket
lasts only while that instance is warm. To deploy: import the GitHub repo in Vercel (no build
settings needed) and add `GROQ_API_KEY` under Settings → Environment Variables.

## Part B: making Brew Buddy cheaper

- `kb/`: 20 knowledge-base entries. kb-001 to kb-005 are from the assignment; kb-006 to kb-020 are my own (made-up but realistic facts for a made-up brand).
- `eval/questions.txt`: 15 test questions, including 2 medical, 1 off-topic, 1 angry customer, 2 Hinglish and 1 the KB can't answer (#9).
- `eval/expected.md`: what a good answer to each question must contain. Written and committed before any model was run.

### Run it (about 5 minutes)

```
python -m venv .venv && source .venv/bin/activate      # Windows: .venv\Scripts\activate
pip install -r requirements.txt
cp .env.example .env                                    # paste your Groq key into .env
PYTHONUTF8=1 python baseline.py                         # starter code, whole KB, big model (see Windows note)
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
| **Four rules added to the prompt** (second version, after scoring the first) | My first version used the baseline's prompt word for word. Scoring it showed where it failed, so I added four short rules: say clearly when a question is off-topic; answer Hinglish in Hinglish (English letters, never Devanagari); include every number from the entry; never mention entry ids. They add about 90 input tokens to every question. |

Each change can be switched off from the command line (`--model big`, `--effort default`,
`--no-skip`), so its effect can be measured on its own.

### Results

15 questions each. Output of `python report.py results_mine_v1.json`:

| Version | Avg input tokens | Avg output tokens | Est. cost per 1,000 questions (₹) | Avg latency (s) | Answered without LLM | Good answers (out of 15) |
|---|---|---|---|---|---|---|
| Baseline (run 12 Dec) | 1252 | 172 | 49.22 | 4.44 | 0 | 11 / 15 |
| **Mine, final** (prompt with rules, run 14 Dec) | 346 | 62 | 7.46 | 1.64 | 2 | 15 / 15 |
| Mine v1 (baseline's prompt, run 13 Dec) | 255 | 64 | 6.12 | 0.47 | 2 | 12 / 15 |

The final version is about **6.6× cheaper and 2.7× faster than the baseline, with 15 good
answers instead of 11**. v1 is kept for comparison: it was cheaper still, but the four extra
rules cost about ₹1.34 per 1,000 questions and fixed its three bad answers.

- **Latency of the final run:** 3 of its 13 calls (Q13–15) took about 6.5 s each, the rest
  0.2–0.6 s. Groq's client waits and retries when the free tier's rate limit is hit, and that
  wait is counted. I kept the numbers as measured rather than re-running until they looked better.
- **How I got there:** the prompt with rules took three runs on 14 Dec. The first answered an
  English question (Q11) in Hindi, so I made the language rule stricter ("reply in English; only
  Hinglish if the customer writes Hinglish"). The second ran straight after and hit the rate
  limit on most calls, so I ran it again, unchanged, after a pause. Only that last run is in the
  table. Caveat: the rules came from scoring these same 15 questions, so 15 / 15 may be
  better than it would be on new questions.

- Token counts are the `usage` numbers Groq returned for each call (raw records in
  `usage_log.jsonl`); nothing is estimated. Raw answers: `results_baseline.json`, `results_mine.json`.
- Every answer was scored good/bad by hand against `eval/expected.md`. Marks and the reason
  for every "bad" are in `eval/scores.csv` (column `results_mine` for the final run,
  `results_mine_v1` for v1, whose answers are in `results_mine_v1.json`). I used a small local page to read both answers
  side by side while scoring: `python eval/score_ui.py`, then open http://127.0.0.1:8000.
- Where each version lost points: the baseline and v1 both failed Q5 (didn't say they only help
  with Daily Brew questions) and Q8 (replied in Hindi script, not Hinglish). The baseline also
  promised a refund on Q6 and answered Q7 in Hindi script. v1 left out the 90–96°C water
  temperature on Q15. The final version passed all four of those.
- One run failed: the first `baseline.py` run made all 15 calls but crashed while saving
  (see "Windows note" below), so the answers were lost and I ran it again. Those 15 calls are
  the first 15 lines of `usage_log.jsonl`; they are not in the table. Total spend for all
  82 calls in `usage_log.jsonl` (all runs, including the ones not in the table): about ₹1.9.
- Some calls show 1,024 cached input tokens in the usage log. Groq bills those cheaper, but the
  table uses the full input price, so real cost is slightly lower than shown.

**Windows note:** the starter code saves `results_baseline.json` with `open(..., "w")` and no
encoding, so on Windows it uses cp1252 and crashes on characters like the narrow space `\u202f` that the model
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

## Part A: product page template, offer banner, cart and checkout

The assignment asks for Part A *or* Part C. I did Part C in full first, then Part A as well,
because it is the "update the website" side of the job. Plain HTML, CSS and JavaScript, no
framework, no build step.

### Run it

```
python website.py            # then open http://127.0.0.1:8080/#part-a  (phone-width preview + controls)
# or on its own:
python -m http.server 8002 -d part_a    # then open http://127.0.0.1:8002
node --test "part_a/*.test.js"          # 16 tests (Node 21+ for the glob, no packages)
```

It has to be served over HTTP (not opened as a file), because the page loads its JSON with `fetch`.

- `index.html?product=classic-cold-brew` (the default) and `index.html?product=hazelnut-cold-brew`
- add `&today=2026-12-16` to pretend it is another date and see the banner change.

### How it works

- **One template, any product.** `part_a/index.html` has no product text in it at all.
  `product.js` reads `products/<id>.json` and builds the page from it: name, size, price, MRP and
  the % off (calculated), price per can, 3 benefits, ingredients, how to serve, 4 FAQs,
  reviews with the average rating (calculated), and a "You may also like" card built from the
  other product's JSON. The JSON also holds the product's colours (`theme`: the whole page and its
  slide are drawn in them) and its can photo (`can`: photo, clip, and the strips printed on it).
  The second product, `hazelnut-cold-brew.json`, uses the same template with no code changes.
  Adding a third product means adding a third JSON file.
- **Offer banner from `offers.json`.** Each offer has a text, an optional code, which products it
  applies to (`"all"` or a list), an `enabled` switch, and a start and end date written with the
  Indian time zone (`2026-12-31T23:59:59+05:30`). The banner shows the **first** offer in the list
  that covers this product and is running now, and hides itself otherwise. A mistyped date hides
  the offer rather than showing it forever.
  - BREW15 (flat 15% off above ₹999, from kb-014) runs 1–31 Dec 2026 on all products.
  - "Buy 2, get 1 free" runs 15–21 Dec 2026 on Hazelnut only, and is listed first, so it wins there.
- **Mobile-first.** The base CSS is the 375 px phone layout; one `@media (min-width: 768px)`
  block adds the two-column desktop layout. I checked it at 375 px: no sideways scrolling.
- **Look** (`style.css`, `motion.js`): the slider's palette and fonts (dark background in the
  product's colours, gold accent, Archivo headings), kept calm below it so the product details are
  easy to read. Sections fade in once as they scroll into view. "Add to cart" flies the can into a
  buy bar, which also stays at the bottom once the main button has scrolled away. The fade and the
  flight are skipped for visitors whose system asks for reduced motion.
- **Product slider on top.** Above the product sits a full-screen slider with one can per
  product, Classic and Hazelnut (`hero.js` + `hero.css`); the product of the page comes first, and
  "Learn More" on the other slide opens the other product's page. Every 4.5 s, or with the arrows, dashes,
  left/right keys or a sideways swipe, the old slide streaks out and the next one streaks in, and a
  short clip plays. "Shop Now" flies the can into the cart. "Learn More" on the same product
  scrolls down to its details. The mouse wheel and up/down swipes scroll the page as usual, and
  the slider pauses while it is scrolled out of view. Its styles are all under `.hero`. `cans.js`
  holds the photo links and the printed strips, shared by the slider and the page.
- **Cart and checkout** (`cart.js`, `cart-drawer.js`, `checkout.html` + `checkout.js`,
  `pricing.js`). The cart is a list of `{id, qty}` in the browser's `localStorage`, so the slider,
  the page and checkout share it, and it survives a reload. Every change sends a `cart:change`
  event that the counts and the drawer listen to. The bag icon opens a drawer (change quantity,
  remove, subtotal, link to checkout). Checkout asks for contact and address (phone and pincode
  checked by pattern), offers online or cash on delivery, and works out the total with the
  shop's rules from the knowledge base: free shipping above ₹499 else ₹49 (kb-015), BREW15 is 15%
  off above ₹999 with one coupon per order (kb-014), COD up to ₹2,000 for a ₹30 fee (kb-019),
  plus the Hazelnut "buy 2, get 1 free" while it runs. The coupon is applied after the free cans.
- **Safe with any text in the JSON.** Everything goes into the page with `textContent`, never as
  HTML, so a stray `<` in a review can't break or inject into the page.
- **Tests** (`offer.test.js`, 9; `pricing.test.js`, 7 for the totals): the banner shows on the first and last second of its dates and hides
  just outside them; disabled or mistyped offers never show; the right offer wins for each product
  and date; `?today=` only accepts real dates; discount and rating maths; and both product files
  contain everything the template needs (3 benefits, 4 FAQs, prices, existing related products,
  theme colours, can photo and strips).

### Honest notes

- The Classic's facts match the knowledge base (price ₹540 / MRP ₹600, 150 mg caffeine, 7 days
  after opening, ingredients, leak replacement policy). **Hazelnut is made up** as the "next
  product" the brief suggests: its price, flavour and FAQs are not in the KB, so Brew Buddy doesn't
  know about it. The reviews are made up too, as the brief asks.
- **Checkout is a demo.** "Place order" shows a confirmation and empties the cart; nothing is sent
  anywhere, and no card or UPI details are asked for. Prices are worked out in the browser, so a
  real store would have to recheck them on its server.
- **Cans, not bottles.** The page sells the 200 ml × 6 pack as cans, to match the photos. The
  knowledge base for Brew Buddy (Part B) still says bottles (kb-005 caffeine, kb-007 shelf life and the cap, kb-011 shake the bottle), so on a
  real store the two would need to agree.
- **The slider's photos and clips are AI-generated** (Higgsfield) and load from Higgsfield's CDN, so
  the slider and the product pictures need internet; the text of the page works without it. The cans in those images were
  generated for another made-up brand and flavours ("250 mL" too). The page prints over those lines
  with strips that copy the can's own surface from just next to the line and write our text on it
  ("Daily Brew", "CLASSIC" / "HAZELNUT", "200 mL"); positions measured by hand on a zoomed grid of
  each photo. While a slide's entrance clip plays, the original text may show for a moment, and the
  blurred cans at the far edges still carry the old name. New images would remove the strips.
- The Hazelnut photo's floating pieces are toffee-like, not hazelnuts.
- The banner uses the visitor's device clock. Someone with a wrong clock would see the wrong
  banner. On a real store the server (or Shopify's scheduled discounts) should decide.

### Bonus: releasing this safely on a live store

1. **Preview first.** On Shopify, work on a duplicate (unpublished) theme and share its preview
   link; here, the same code runs locally. Check the real product pages on a phone and on desktop,
   plus a banner date before, during and after the offer (`?today=`).
2. **Test automatically.** Run the tests and a JSON check on every change (for example in a GitHub
   Action), so a missing FAQ or a mistyped date fails before it reaches customers.
3. **Release small.** Content changes are JSON edits, not code changes, so most releases touch
   only data. Turn a new offer on with `enabled` and its dates, and watch orders and errors for the
   first hour.
4. **Undo fast.** Set the offer's `enabled` to `false` (or its end date to the past) to take the
   banner down in one edit. For a broken template, publish the previous theme again (Shopify keeps
   it) or `git revert` the commit, which restores the last working version.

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

## What I'd do with another week

**Part B (Brew Buddy)**
- **Test on new questions.** The stopwords, the Hinglish word map and the four prompt rules were
  all tuned while looking at the same 15 questions, so 15 / 15 is probably optimistic. I'd write
  20 fresh questions with expected answers first, then run both versions on them.
- **Measure each change on its own.** `python brew_buddy.py --model big --out results_retrieval_only.json`
  would show how much of the saving comes from retrieval alone and how much from the small model.
- **Handle the rate limit properly.** Log every retry with its wait time, so latency shows the
  model's own speed and the rate-limit wait separately, and space out calls in batch runs.
- **One source of truth for the product.** The knowledge base still says bottles while the
  product page sells cans; on a real store both would read from the same product data.

**Part A (product page)**
- Check prices and coupons on the server too. Right now the browser works out the total, which
  is fine for a demo but must never be trusted on a real store.
- Turn the template into a Shopify section with product metafields, and host the can photos on
  the store's own CDN instead of the image generator's.

**Part C (support tool)**
- Paging for the ticket lists, so they stay quick with thousands of open tickets.
- Live updates when several agents work at once, and PostgreSQL instead of SQLite once many
  people write at the same time (same SQL, same indexes).
- A delivery date in the data, so the timeline can show when an order arrived.
