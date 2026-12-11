# CLAUDE.md

Instructions for AI coding tools working in this repo. Read this before changing anything.

## What this project is

A take-home assignment for a made-up D2C coffee brand, **Daily Brew**.

- **Part B (mandatory):** make the "Brew Buddy" customer assistant cheaper without making answers worse, and prove it with measured numbers.
- **Part C:** a "Where is my order?" tool for the support team (search orders, suggested replies for open tickets, flags), backed by SQLite.

The reviewers care most about: it runs, the numbers are honest, and I (the author) understand every line. Prefer small, readable code over clever code.

## Structure (planned; keep to it)

```
kb/                 one knowledge-base entry per file (kb-001.yaml ...), YAML list with id/topic/text
eval/questions.txt  15 test questions, one per line (baseline.py reads this exact file)
eval/expected.md    what a good answer to each question must contain (written before any run)
baseline.py         the starter code from the assignment, only call_llm filled in
brew_buddy.py       my cheaper version (retrieval + order-status skip)
llm.py              the one place that talks to the LLM provider (shared by both versions)
results_*.json      raw outputs from each run, committed as-is
part_c/             support tool: data generator, SQLite setup, search, replies, flags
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
python baseline.py     # writes results_baseline.json
```

(More commands are added here as each part is built.)

## Do not

- Do not change `baseline.py` beyond filling in `call_llm`. It is the reference we compare against.
- Do not edit `eval/questions.txt` or `eval/expected.md` after results exist. If a question must change, re-run both versions and say so in the README.
- Do not invent results, token counts, latencies or scores. If something wasn't measured, say so.
- Do not run API calls in loops or "just to check" without asking. Total budget is well under ₹200.
- Do not add frameworks (Django, React, LangChain, vector DBs) without asking. Plain Python + SQLite is the plan.
- Do not write entries in AI_NOTES.md on my behalf. Those are my own observations.
