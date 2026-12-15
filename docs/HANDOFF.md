# Handoff: full context so far (read this first)

Written 2026-12-12 so work can continue in a new Claude Code session on Adi's laptop.
`CLAUDE.md` holds the rules; this file holds the story, decisions and next steps.

## Status 15 Dec 2026: ready to submit

Everything the brief asks for is in the repo: Parts B, C and A, `CLAUDE.md`, `AI_NOTES.md`,
`ai-logs/`, README (run, results, another week), video (YouTube https://youtu.be/gYCbU8VtOSE,
clip https://youtu.be/CoqlPSwxbuI, files in `videos/`). Live site on Vercel:
https://daily-brew-assignment.vercel.app (deployed from this laptop with the Vercel CLI, not
linked to GitHub: run `vercel deploy --prod` after changes). The repo is public.
The day-by-day plan and "Next steps" below are the history of how it was built.

## The situation

- Adi is applying for **Associate Software Engineer (intern → full-time) at Gutbasket**, Raysan, Gandhinagar.
  The job covers their Shopify site, mobile app, internal tools, AI APIs and international expansion.
- This repo is their **take-home assignment** ("Daily Brew", a made-up D2C coffee brand).
  Received **Thu 10 Dec 2026**, deadline **Tue 15 Dec 2026**. Plan: submit **Mon 14 Dec evening**.
- Effort expected: 12–15 h. **Total API spend must stay well under ₹200.**
- After review, shortlisted candidates get a **60-minute live round**: walk through the code, then
  **extend it live with an AI tool**, plus fundamentals (reading code, data structures, debugging).
  So Adi must understand and be able to defend every line. Keep code small and plain.

## What the assignment asks (summary)

- **Part B (mandatory):** make "Brew Buddy" (an LLM assistant that pastes the whole KB into every
  prompt and always uses a big model) cheaper without worse answers, and prove it with numbers.
  1. `/kb` with the 5 given entries + 10–15 own ones. 2. `baseline.py` from the starter code, only
  `call_llm` plugged in. 3. `eval/questions.txt` with 15 questions (1–2 medical, 1 off-topic, 1 angry,
  2 Hinglish, 1 unanswerable) + one line each on what a good answer contains. 4. At least one of:
  retrieval, model routing, skip-LLM for order status, caching. 5. Results table: avg input tokens,
  avg output tokens, est. cost per 1,000 questions (₹), avg latency, good answers /15, plus the cost
  formula. Bonus: a paragraph/config on launching in Dubai (AED, different delivery times, English/Arabic).
- **Then Part A or C. We chose Part C** ("Where is my order?" tool for support): grow `orders.csv`
  to ~1,000 rows with a script; search by phone / order ID / AWB showing all that customer's orders
  newest first; for each open ticket show latest order + an **editable** suggested reply by status
  (packed/shipped/delivered/returned); flags for "shipped > 7 days ago and not delivered" and
  "customer with > 1 open ticket"; web page or CLI is fine; README answer: would search be fast with
  1 lakh orders, which index/data structure and why (SQLite is a bonus).
- **Must submit:** repo link, 5-min video (demo, results table, one AI mistake you caught),
  `CLAUDE.md`, `/ai-logs` (raw exported AI transcripts, planning chats count), `AI_NOTES.md`
  (3 AI mistakes + how caught/fixed, 1 decision made against the AI and why), `README.md`
  (run in under 5 minutes, results, what you'd do with another week).
- Scoring: does it run, honest numbers, understands own code, how well AI was used and checked,
  built on the starter code and given data.

## Plan by day

- **Fri 11 — done:** repo setup, CLAUDE.md, kb (20 entries), eval questions + expected answers
  (committed before any model run), .env.example, AI_NOTES template.
- **Sat 12–Sun 13 morning — done:** Part B run and scored (see Current state).
- **Sun 13 — done:** Part C with SQLite (see Current state).
- **Mon 14:** one single-page scrollable site: nice hero, a Part B section (chat box + results
  table), a Part C section (the support tool). Only after B and C work. Then README, AI_NOTES,
  ai-logs, video. Submit in the evening.

## Decisions made and why

- **Python**, standard library first. No frameworks without asking.
- **Provider: Groq** (Adi's choice). Groq's Llama models became enterprise-only in Aug 2026, so:
  big = `openai/gpt-oss-120b` ($0.33 in / $0.71 out per 1M), small = `openai/gpt-oss-20b`
  ($0.17 / $0.36). Prices from https://console.groq.com/docs/models, checked 2026-12-12.
  gpt-oss models "think" before answering; those reasoning tokens are billed as output and are
  included in `completion_tokens`, which is what we report.
- **KB format:** one file per entry, `kb/kb-001.yaml` … `kb-020.yaml`, each a one-item YAML list
  (same shape as the assignment). The baseline just concatenates the files. Don't put `": "`
  inside `text:` or YAML parsing breaks.
- **questions.txt holds questions only**, because the starter code reads every line as a question.
  Expected answers live in `eval/expected.md`.
- **Part B approach** (`brew_buddy.py`): (1) skip the LLM for order-status questions with a fixed
  "share your order number, handing to support" reply, since kb-004 says exactly that;
  (2) BM25 retrieval of the top 3 entries, hand-written so Adi can explain it; (3) small model with
  low reasoning effort. Each switchable (`--model big`, `--effort default`, `--no-skip`) so the
  effect of each can be measured. `--dry-run` shows routing without API calls.
- Costs use list price (no cached-input discount) and ₹92/USD (re-check on submission day).
- Work is committed straight to `main` (Adi approved).

## Current state of files

- `llm.py` Groq wrapper, writes every call's raw usage to `usage_log.jsonl`.
- `baseline.py` starter code, only `call_llm` filled in.
- `brew_buddy.py` cheaper version. `report.py` prints the README table from `results_*.json`
  and `eval/scores.csv`.
- Real runs done 12–13 Dec: baseline 11/15 good, ₹49.22 per 1,000 Qs, 4.44 s;
  mine 12/15 good, ₹6.12 per 1,000 Qs, 0.47 s. Total spend ~₹1.6 (43 calls).
- 14 Dec: prompt got four rules (off-topic, Hinglish, all numbers, no KB ids); final run
  15/15 good, ₹7.46, 1.64 s (3 calls slowed by Groq rate limit). v1 kept as results_mine_v1.json.
  Total spend ~₹1.9 (82 calls).
- First baseline run crashed on save (starter code has no `encoding=`, cp1252 on Windows);
  re-ran with `PYTHONUTF8=1`. The lost run's 15 calls are the first 15 lines of usage_log.jsonl.
- Scored by Adi in `eval/score_ui.py` (strict reading of expected.md: Hindi script ≠ Hinglish).
- **Part C done 13 Dec** (`part_c/`, README section written). 1,000 orders / 87 tickets (56 open),
  fixed AS_OF 2026-12-13 18:00, added `shipped_at` column (assumed for the 4 given orders).
  Flags: 27 late (shipped > 7 days, not delivered), 9 customers with > 1 open ticket, plus
  1 stuck in packing. Page: search + type-ahead suggestions, urgent-first tickets with editable
  replies, Resolve/Undo, Resolved tab, logo, ivory/charcoal design (red = late only, amber =
  needs attention). 13 tests. `bench.py`: indexed search 0.2–0.5 ms median at 1 lakh and at
  10 lakh; without indexes 13–53 ms at 1 lakh, 135–550 ms at 10 lakh.
- Original logo `Daily Brew Gold Emblem.png` (1 MB) is kept out of git; the page uses cropped
  copies in `part_c/static/`.

## Next steps (in order)

1. ~~Run both versions~~, ~~score~~, ~~table in README~~: done 13 Dec.
2. Optional: `python brew_buddy.py --model big --out results_retrieval_only.json` to show how much
   of the saving comes from retrieval alone.
3. Bonus: Dubai paragraph / config.
4. ~~Sunday: Part C~~: done 13 Dec.
5. ~~Part A~~ done 13 Dec as well (Adi's call, though the brief says A *or* C): JSON-driven
   product page (Classic + Hazelnut), offers.json banner with IST dates, 9 node tests, README section.
6. Monday: single-page site (built 13 Dec: website.py + web/) (Part B chat + results table + Part C), README "another week"
   (include Part C ticket-list paging), AI_NOTES (Adi writes), ai-logs export, video, submit.

## Candidate AI mistakes seen so far (Adi decides which to use, in their own words)

These really happened while building; verify against the git history and ai-logs before using.
- First BM25 version ranked filler words ("how", "the", "my") highest: the "leaking bottle"
  question missed kb-017 and "how long after opening" lost kb-001 (7 days). Caught with a
  routing printout (now `--dry-run`); fixed with stopwords, a tiny stemmer and a Hinglish word map.
  Caveat: these were tuned on the same 15 questions, so retrieval may look better than it is.
- Order-status regex first flagged "I have not received my refund" as "where is my order" and
  missed "DB10231 not delivered yet". Caught by testing extra phrases; fixed the pattern.
- KB entries with `": "` inside the text broke YAML parsing; caught by a parse check.
- The starter code's `open("results_baseline.json", "w")` has no encoding; first real run lost
  all 15 answers on Windows. The fake-LLM test never returned non-ASCII, so it didn't catch it.
- Llama models were the first suggestion for Groq but are no longer self-serve; caught by checking
  Groq's live model page.
- Part C: the type-ahead queries first built the GLOB/LIKE pattern inside SQL (`:prefix || '*'`),
  so SQLite read the whole table instead of using the index. Caught with EXPLAIN QUERY PLAN;
  fixed by passing the finished pattern; a test now checks every plan.
- Part C: the first server was single-threaded and froze while a browser kept a connection open;
  fixed with ThreadingHTTPServer (also in eval/score_ui.py).
- Part C bench: the first run reported the index still in use after DROP INDEX (stale prepared
  statement on the same connection); timings were right, the plan printout wasn't. Fixed by
  reading the plan on a fresh connection.

## Watch out

- Never commit `.env`. Never invent numbers or scores. Don't edit questions/expected after results exist.
- Export AI chats (including the planning chats on claude.ai) into `ai-logs/`.
