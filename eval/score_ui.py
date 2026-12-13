"""eval/score_ui.py: a small local web page for scoring the answers by hand.

Each question is shown with what a good answer must contain (from expected.md),
the baseline answer and my answer side by side, and good / bad buttons.
"Save" writes the marks into eval/scores.csv (the file report.py reads) and
shows the results table. Standard library only, runs on this machine only.

Run from anywhere:  python eval/score_ui.py   then open http://127.0.0.1:8000
"""
import csv
import html
import json
import os
import sys
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
os.chdir(ROOT)            # all paths below are relative to the repo root
sys.path.insert(0, ROOT)  # so "import report" works from eval/
import report  # noqa: E402

SCORES = "eval/scores.csv"
VERSIONS = {"results_baseline": "Baseline (big model, whole KB)",
            "results_mine": "Mine (cheaper version)"}


def load_rows():
    with open(SCORES, encoding="utf-8") as f:
        return list(csv.DictReader(f))


def save_marks(marks):
    """marks: {"1": {"results_baseline": "good", "results_mine": "bad", "notes": "..."}}"""
    rows = load_rows()
    for row in rows:
        row.update(marks.get(row["n"], {}))
    with open(SCORES, "w", encoding="utf-8", newline="") as f:
        writer = csv.DictWriter(f, fieldnames=list(rows[0].keys()))
        writer.writeheader()
        writer.writerows(rows)


def report_table():
    scores = load_rows()
    lines = ["<table><tr><th>Version</th><th>Avg input tokens</th><th>Avg output tokens</th>"
             "<th>Cost per 1,000 Qs (₹)</th><th>Avg latency (s)</th><th>No LLM</th>"
             "<th>Good answers</th></tr>"]
    for name in VERSIONS:
        s = report.summarise(name + ".json", scores)
        lines.append(f"<tr><td>{s['version']}</td><td>{s['avg_in']:.0f}</td><td>{s['avg_out']:.0f}</td>"
                     f"<td>{s['cost_1000_inr']:.2f}</td><td>{s['avg_latency']:.2f}</td>"
                     f"<td>{s['skipped']}</td><td>{s['good']}</td></tr>")
    return "".join(lines) + "</table>"


def answer_column(version, result, mark, n):
    esc = html.escape
    if result.get("route") == "skip":
        meta = "fixed reply, no LLM call (0 tokens)"
    else:
        meta = f"{result['input_tokens']} in / {result['output_tokens']} out tokens, {result['latency_s']} s"
    buttons = "".join(
        f'<label class="btn {v}"><input type="radio" name="{n}-{version}" value="{v}"'
        f'{" checked" if mark == v else ""}> {v.upper()}</label>' for v in ("good", "bad"))
    return (f'<div class="col"><h3>{esc(VERSIONS[version])}</h3>'
            f'<div class="answer">{esc(result["answer"])}</div>'
            f'<div class="meta">{esc(meta)}</div><div class="buttons">{buttons}</div></div>')


def page():
    rows = load_rows()
    results = {v: json.load(open(v + ".json", encoding="utf-8")) for v in VERSIONS}
    cards = []
    for i, row in enumerate(rows):
        n = row["n"]
        cols = "".join(answer_column(v, results[v][i], row.get(v, "").strip(), n) for v in VERSIONS)
        cards.append(
            f'<section class="card" data-n="{n}"><h2>Q{n}. {html.escape(row["question"])}</h2>'
            f'<div class="must"><b>A good answer must:</b> {html.escape(row["must_have"])}</div>'
            f'<div class="cols">{cols}</div>'
            f'<input class="notes" placeholder="Notes (why bad, anything odd)" '
            f'value="{html.escape(row.get("notes", ""), quote=True)}"></section>')
    return PAGE.replace("{cards}", "".join(cards)).replace("{table}", report_table())


class Handler(BaseHTTPRequestHandler):
    def do_GET(self):
        self._send(200, "text/html", page())

    def do_POST(self):
        if self.path != "/save":
            return self._send(404, "text/plain", "not found")
        body = self.rfile.read(int(self.headers["Content-Length"]))
        save_marks(json.loads(body))
        self._send(200, "text/html", report_table())

    def _send(self, code, kind, text):
        data = text.encode("utf-8")
        self.send_response(code)
        self.send_header("Content-Type", kind + "; charset=utf-8")
        self.send_header("Content-Length", str(len(data)))
        self.end_headers()
        self.wfile.write(data)


PAGE = """<!DOCTYPE html>
<html lang="en"><head><meta charset="utf-8"><title>Score Brew Buddy answers</title>
<style>
 body { font-family: system-ui, sans-serif; background: #f6f3ef; color: #2b2118; margin: 0; padding: 24px; }
 .wrap { max-width: 1200px; margin: 0 auto; }
 h1 { margin: 0 0 4px; } .sub { color: #6b5b4d; margin: 0 0 20px; }
 .card { background: #fff; border-radius: 10px; padding: 18px 20px; margin-bottom: 18px;
         box-shadow: 0 1px 3px rgba(0,0,0,.08); }
 .card h2 { margin: 0 0 10px; font-size: 1.15rem; }
 .must { background: #fff4d6; border-left: 4px solid #e0a800; padding: 8px 12px; margin-bottom: 12px; }
 .cols { display: grid; grid-template-columns: 1fr 1fr; gap: 14px; }
 .col h3 { margin: 0 0 6px; font-size: .95rem; color: #6b5b4d; }
 .answer { white-space: pre-wrap; background: #faf8f5; border: 1px solid #e8e1d8; border-radius: 6px;
           padding: 10px; min-height: 60px; line-height: 1.45; }
 .meta { font-size: .8rem; color: #8a7a6b; margin: 6px 0; }
 .btn { display: inline-block; padding: 6px 14px; border: 2px solid #ccc; border-radius: 6px;
        margin-right: 8px; cursor: pointer; font-weight: 600; }
 .btn input { display: none; }
 .btn.good:has(input:checked) { background: #2e7d32; border-color: #2e7d32; color: #fff; }
 .btn.bad:has(input:checked) { background: #c62828; border-color: #c62828; color: #fff; }
 .notes { width: 100%; box-sizing: border-box; margin-top: 12px; padding: 8px; border: 1px solid #ddd;
          border-radius: 6px; font: inherit; }
 .bar { position: sticky; bottom: 0; background: #2b2118; color: #fff; padding: 12px 20px;
        border-radius: 10px; display: flex; gap: 16px; align-items: center; }
 .bar button { padding: 8px 22px; font-size: 1rem; font-weight: 700; border: 0; border-radius: 6px;
               background: #e0a800; cursor: pointer; }
 table { border-collapse: collapse; background: #fff; margin: 10px 0 24px; }
 td, th { border: 1px solid #ddd; padding: 6px 10px; text-align: left; }
 @media (max-width: 800px) { .cols { grid-template-columns: 1fr; } }
</style></head><body><div class="wrap">
<h1>Score Brew Buddy answers</h1>
<p class="sub">For each question, compare both answers with the yellow box and mark GOOD or BAD.
Then press Save: the marks go into eval/scores.csv.</p>
<h2>Results table</h2><div id="table">{table}</div>
{cards}
<div class="bar"><button onclick="save()">Save</button><span id="status"></span></div>
</div>
<script>
function countDone() {
  const total = document.querySelectorAll('.card').length * 2;
  const done = document.querySelectorAll('input[type=radio]:checked').length;
  document.getElementById('status').textContent = done + ' of ' + total + ' answers marked';
}
async function save() {
  const marks = {};
  document.querySelectorAll('.card').forEach(card => {
    const n = card.dataset.n, m = { notes: card.querySelector('.notes').value };
    card.querySelectorAll('input[type=radio]:checked').forEach(r => { m[r.name.split('-')[1]] = r.value; });
    marks[n] = m;
  });
  const res = await fetch('/save', { method: 'POST', body: JSON.stringify(marks) });
  document.getElementById('table').innerHTML = await res.text();
  document.getElementById('status').textContent = 'Saved to eval/scores.csv. ' + document.getElementById('status').textContent;
}
document.addEventListener('change', countDone); countDone();
</script></body></html>"""


if __name__ == "__main__":
    print("Scoring page: http://127.0.0.1:8000  (Ctrl+C to stop)")
    ThreadingHTTPServer(("127.0.0.1", 8000), Handler).serve_forever()  # one thread per request
