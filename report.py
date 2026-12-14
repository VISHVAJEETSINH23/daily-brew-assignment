"""report.py: turn the results files + my hand scores into the README results table.

    python report.py                                   -> baseline vs mine
    python report.py results_retrieval_only.json ...   -> add extra rows

Cost formula (per question):
    cost_usd = input_tokens  / 1,000,000 * input_price_per_million
             + output_tokens / 1,000,000 * output_price_per_million
    cost per 1,000 questions (Rs) = average cost_usd per question * 1,000 * USD_TO_INR
Questions answered without the LLM count as 0 tokens and Rs 0, and still count
in the average, because that is what a real mix of 15 questions would cost.
"""
import csv
import json
import sys

from llm import BIG_MODEL

# Prices in USD per 1 million tokens, Groq on-demand list prices.
# Source: https://console.groq.com/docs/models (checked 2026-12-12).
# Uses the full input price; Groq bills cached input tokens cheaper, so if the
# usage log shows cached tokens, real cost is a little lower than shown here.
PRICES = {
    "openai/gpt-oss-120b": {"input": 0.33, "output": 0.71},
    "openai/gpt-oss-20b": {"input": 0.17, "output": 0.36},
}
USD_TO_INR = 92.0  # approximate rate in Dec 2026; check on the day you submit

SCORES_FILE = "eval/scores.csv"


def cost_usd(row, default_model):
    if row.get("route") == "skip":
        return 0.0
    price = PRICES[row.get("model") or default_model]
    return (row["input_tokens"] * price["input"] + row["output_tokens"] * price["output"]) / 1_000_000


def load_scores():
    """eval/scores.csv: one row per question. Columns used here are one per results file
    name (results_baseline, results_mine), each good / bad by hand. The other columns
    (question, expected, both answers, notes) are there to read while scoring."""
    try:
        with open(SCORES_FILE, encoding="utf-8") as f:
            return list(csv.DictReader(f))
    except FileNotFoundError:
        return []


def good_count(scores, column):
    marks = [r.get(column, "").strip().lower() for r in scores]
    if not marks or any(m not in ("good", "bad") for m in marks):
        return "not scored yet"
    return f"{marks.count('good')} / {len(marks)}"


def summarise(path, scores):
    rows = json.load(open(path, encoding="utf-8"))
    n = len(rows)
    # baseline.py's rows don't record the model; it always uses BIG_MODEL.
    total_cost = sum(cost_usd(r, BIG_MODEL) for r in rows)
    name = path.removesuffix(".json")
    return {
        "version": name,
        "avg_in": sum(r["input_tokens"] for r in rows) / n,
        "avg_out": sum(r["output_tokens"] for r in rows) / n,
        "cost_1000_inr": total_cost / n * 1000 * USD_TO_INR,
        "avg_latency": sum(r["latency_s"] for r in rows) / n,
        "skipped": sum(r.get("route") == "skip" for r in rows),
        "good": good_count(scores, name),
    }


def main():
    sys.stdout.reconfigure(encoding="utf-8")  # the ₹ sign crashes Windows' default console encoding
    files = ["results_baseline.json", "results_mine.json"] + sys.argv[1:]
    scores = load_scores()
    print("| Version | Avg input tokens | Avg output tokens | Est. cost per 1,000 questions (₹) "
          "| Avg latency (s) | Answered without LLM | Good answers (out of 15) |")
    print("|---|---|---|---|---|---|---|")
    for path in files:
        s = summarise(path, scores)
        print(f"| {s['version']} | {s['avg_in']:.0f} | {s['avg_out']:.0f} | {s['cost_1000_inr']:.2f} "
              f"| {s['avg_latency']:.2f} | {s['skipped']} | {s['good']} |")


if __name__ == "__main__":
    main()
