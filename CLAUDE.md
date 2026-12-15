# CLAUDE.md

Instructions for AI coding tools working in this repo. Read this before changing anything.

Full background, decisions so far and next steps: @docs/HANDOFF.md

## What this project is

A take-home assignment for a made-up D2C coffee brand, **Daily Brew**.

- **Part B (mandatory):** make the "Brew Buddy" customer assistant cheaper without making answers worse, and prove it with measured numbers.
- **Part C:** a "Where is my order?" tool for the support team (search orders, suggested replies for open tickets, flags), backed by SQLite.
- **Part A** (done as well): a JSON-driven product page with an offer banner, cart and checkout.
- Live: https://daily-brew-assignment.vercel.app (Vercel, `api/index.py`). Redeploy after changes with `vercel deploy --prod`.

The reviewers care most about: it runs, the numbers are honest, and I (the author) understand every line. Prefer small, readable code over clever code.

## Structure (planned; keep to it)

```
kb/                 one knowledge-base entry per file (kb-001.yaml ...), YAML list with id/topic/text
eval/questions.txt  15 test questions, one per line (baseline.py reads this exact file)
eval/expected.md    what a good answer to each question must contain (written before any run)
baseline.py         the starter code from the assignment, only call_llm filled in
brew_buddy.py       my cheaper version (retrieval + order-status skip)
llm.py              the one place that talks to the LLM provider (shared by both versions)
report.py           builds the results table from results_*.json + eval/scores.csv
eval/scores.csv     my hand scores (good / bad) for every answer of every version
eval/score_ui.py    local web page for scoring: both answers side by side, saves to scores.csv
results_*.json      raw outputs from each run, committed as-is
part_a/             product page template: index.html + product.js fill from products/<id>.json; offers.json drives the banner;
                    hero.js: slider (one can per product), cans.js: can photos + printed strips, motion.js: page animations
                    cart.js (localStorage) + cart-drawer.js, checkout.html/js (demo, no payment), pricing.js: KB shipping/coupon/COD rules
website.py + web/   the one-page site: Part B chat + results + per-question compare, Part A + Part C embedded
api/index.py        Vercel entry point for website.py (DB + usage log in /tmp); vercel.json routes every path to it
part_c/             support tool: generate_data, db (SQL), replies, views (HTML), app (server), static/, tests, bench
ai-logs/            exported AI session transcripts, raw
AI_NOTES.md         where the AI got things wrong, and one decision I made against it
```

## Conventions

- Python 3.11+. Standard library first; add a dependency only when it clearly saves work, and add it to `requirements.txt`.
- Keep functions short and named for what they do. Short comments only where the *why* isn't obvious.
- Secrets come from `.env` (see `.env.example`). Never hard-code keys, never print them, never commit `.env`.
- Token counts must come from the provider's response (`usage`), never estimated by us.
- Costs are calculated with an explicit formula and prices written in one place, with the date and source of the price.

## How to run

```
python -m venv .venv && source .venv/bin/activate
pip install -r requirements.txt
cp .env.example .env   # then add your key
PYTHONUTF8=1 python baseline.py # writes results_baseline.json (15 API calls, big model, whole KB)
                                # PYTHONUTF8=1: starter code saves without encoding, crashes on Windows otherwise
python brew_buddy.py --dry-run   # shows routing + retrieved KB ids, no API calls
python brew_buddy.py            # writes results_mine.json (13 API calls, small model, top-3 KB)
                                # results_mine_v1.json = first run with the baseline's prompt (kept)
python eval/score_ui.py         # score each answer good / bad at http://127.0.0.1:8000, then:
python report.py                # prints the README results table

# Part C (no API key needed, stdlib + SQLite only)
python part_c/generate_data.py  # rebuilds part_c/data/orders.csv + tickets.csv (seeded, same every run)
python part_c/app.py            # support page at http://127.0.0.1:8001 (--reset rebuilds support.db)
python -m unittest discover -s part_c -v   # Part C tests
python part_c/bench.py          # search speed on 1 lakh orders, with/without indexes (temp DB)

# Part A (static files; needs HTTP, not file://)
python -m http.server 8002 -d part_a   # or via website.py at /part_a/
node --test "part_a/*.test.js"         # Part A tests (Node 21+, no packages)

# The one-page site (all parts). Each chat question = 1 real Groq call, logged to usage_log_site.jsonl
python website.py               # http://127.0.0.1:8080
```

Provider: Groq. Models: openai/gpt-oss-120b (big) and openai/gpt-oss-20b (small).
Llama models on Groq are enterprise-only since Aug 2026, so don't suggest them.
Every API call appends its raw usage to usage_log.jsonl (commit it with the results).

## Do not

- Do not change `baseline.py` beyond filling in `call_llm`. It is the reference we compare against.
- Do not edit `eval/questions.txt` or `eval/expected.md` after results exist. If a question must change, re-run both versions and say so in the README.
- Do not invent results, token counts, latencies or scores. If something wasn't measured, say so.
- Do not run API calls in loops or "just to check" without asking. Total budget is well under ₹200.
- Do not add frameworks (Django, React, LangChain, vector DBs) without asking. Plain Python + SQLite is the plan.
- Do not write entries in AI_NOTES.md on my behalf. Those are my own observations.
