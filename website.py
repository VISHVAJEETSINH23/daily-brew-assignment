"""website.py: one page that shows the whole take-home.

    python website.py        # then open http://127.0.0.1:8080

- Part B: ask Brew Buddy (my cheaper version) a question, see the results table, and compare
  the baseline's and my saved answer to each of the 15 test questions with my hand scores.
- Part A: the product page template, shown at phone width (375 px), with buttons to switch
  product and pretend it is another date (to see the offer banner hide itself).
- Part C: the support tool, shown in a frame. All Part C URLs (/tool, /panel, /suggest,
  /customer, /status, /static/...) are handled by part_c/app.py's own Handler, unchanged.

Numbers come from the same files and functions as the README (report.py, results_*.json,
eval/scores.csv), so the page and the README can't disagree.
Asking Brew Buddy here makes one real Groq call (about ₹0.006). Those calls are logged to
usage_log_site.jsonl, kept apart from usage_log.jsonl, which holds only the measured runs.
"""
import csv
import html
import json
import os
import sys
from http.server import ThreadingHTTPServer
from pathlib import Path
from urllib.parse import urlparse

ROOT = Path(__file__).parent
os.chdir(ROOT)  # brew_buddy, report and llm use paths relative to the repo root
sys.path.insert(0, str(ROOT / "part_c"))

import brew_buddy  # noqa: E402
import llm  # noqa: E402
import report  # noqa: E402
import app as support  # noqa: E402  (part_c/app.py)
import db as support_db  # noqa: E402  (part_c/db.py)

# demo questions must not mix with the measured runs; SITE_USAGE_LOG moves it to /tmp on Vercel
llm.USAGE_LOG = os.environ.get("SITE_USAGE_LOG", "usage_log_site.jsonl")
PORT = 8080
WEB = ROOT / "web"
WEB_TYPES = {".css": "text/css; charset=utf-8", ".js": "text/javascript; charset=utf-8"}
PART_A = ROOT / "part_a"
PART_A_TYPES = {**WEB_TYPES, ".html": "text/html; charset=utf-8", ".json": "application/json; charset=utf-8",
                ".png": "image/png"}
MAX_QUESTION = 500  # characters; longer questions are cut
ENTRIES = brew_buddy.load_entries()
TOPICS = {e["id"]: e["topic"] for e in ENTRIES}
esc = html.escape


# ---------- Part B: ask Brew Buddy ----------

def kb_list(ids):
    return [{"id": i, "topic": TOPICS.get(i, "")} for i in ids]


def ask(question):
    """Answer one question the way brew_buddy.py does (skip / top-3 KB / small model, low effort)."""
    question = question.strip()[:MAX_QUESTION]
    if not question:
        return {"error": "Type a question first."}
    if not brew_buddy.is_order_status(question) and not os.getenv("GROQ_API_KEY"):
        picked = [e["id"] for e in brew_buddy.retrieve(question, ENTRIES)]
        return {"error": "No GROQ_API_KEY in .env, so no live answer. This is what would be sent:",
                "route": "llm", "kb": kb_list(picked)}
    try:
        r = brew_buddy.answer(question, ENTRIES, llm.SMALL_MODEL, "low")
    except Exception as e:  # network, rate limit, bad key: say so, never show the key
        return {"error": f"The model call failed ({type(e).__name__}). Try again in a moment."}
    return {"answer": r["answer"], "route": r["route"], "kb": kb_list(r["kb_ids"]),
            "input_tokens": r["input_tokens"], "output_tokens": r["output_tokens"],
            "cost_inr": report.cost_usd(r, llm.SMALL_MODEL) * report.USD_TO_INR,
            "latency_s": r["latency_s"]}


# ---------- Part B: saved results ----------

def eval_rows():
    """The 15 test questions with both saved answers and my hand scores, for the comparer."""
    base = json.load(open("results_baseline.json", encoding="utf-8"))
    mine = json.load(open("results_mine.json", encoding="utf-8"))
    with open(report.SCORES_FILE, encoding="utf-8") as f:
        scores = list(csv.DictReader(f))
    rows = []
    for i, (b, m, s) in enumerate(zip(base, mine, scores), 1):
        rows.append({
            "n": i, "question": b["question"], "must_have": s["must_have"], "notes": s["notes"],
            "baseline": {"answer": b["answer"], "good": s["results_baseline"], "in": b["input_tokens"],
                         "out": b["output_tokens"], "latency": b["latency_s"]},
            "mine": {"answer": m["answer"], "good": s["results_mine"], "in": m["input_tokens"],
                     "out": m["output_tokens"], "latency": m["latency_s"], "route": m["route"],
                     "kb": kb_list(m["kb_ids"])},
        })
    return rows


def results_table(summaries):
    rows = "".join(
        f'<tr><td>{"Baseline" if s["version"] == "results_baseline" else "Mine"}</td>'
        f'<td>{s["avg_in"]:.0f}</td><td>{s["avg_out"]:.0f}</td><td>₹{s["cost_1000_inr"]:.2f}</td>'
        f'<td>{s["avg_latency"]:.2f} s</td><td>{s["skipped"]}</td><td>{esc(s["good"])}</td></tr>'
        for s in summaries)
    return ('<table class="results-table"><thead><tr><th>Version</th><th>Avg input tokens</th>'
            '<th>Avg output tokens</th><th>Cost per 1,000 questions</th><th>Avg latency</th>'
            '<th>Answered without LLM</th><th>Good answers</th></tr></thead>'
            f'<tbody>{rows}</tbody></table>')


def good_delta(base, mine):
    """'12 / 15' vs '11 / 15' -> 'One more good answer'. Words, so it reads at a glance."""
    try:
        diff = int(mine.split("/")[0]) - int(base.split("/")[0])
    except ValueError:
        return "Not scored yet"
    return {0: "Same as baseline", 1: "One more good answer"}.get(
        diff, f"{diff:+d} good answers")


def landing_page():
    scores = report.load_scores()
    base = report.summarise("results_baseline.json", scores)
    mine = report.summarise("results_mine.json", scores)
    data = json.dumps(eval_rows(), ensure_ascii=False).replace("</", "<\\/")  # safe inside <script>
    parts = {
        "cost_mine": f'{mine["cost_1000_inr"]:.2f}', "cost_base": f'{base["cost_1000_inr"]:.2f}',
        "cost_x": f'{base["cost_1000_inr"] / mine["cost_1000_inr"]:.1f}',
        "lat_mine": f'{mine["avg_latency"]:.2f}', "lat_base": f'{base["avg_latency"]:.2f}',
        "lat_x": f'{base["avg_latency"] / mine["avg_latency"]:.1f}',
        # bar lengths for the hero charts: mine as a share of the baseline
        "cost_ratio": f'{mine["cost_1000_inr"] / base["cost_1000_inr"]:.4f}',
        "lat_ratio": f'{mine["avg_latency"] / base["avg_latency"]:.4f}',
        "good_mine": esc(mine["good"]), "good_base": esc(base["good"]),
        "in_mine": f'{mine["avg_in"]:.0f}', "in_base": f'{base["avg_in"]:.0f}',
        "skipped": str(mine["skipped"]),
        "results_table": results_table([base, mine]),
        "usd_inr": f"{report.USD_TO_INR:.0f}",
        "prices": ", ".join(f'{m.split("/")[-1]} ${p["input"]:.2f} / ${p["output"]:.2f}'
                            for m, p in report.PRICES.items()),
        "good_delta": good_delta(base["good"], mine["good"]),
        "eval_data": data,
    }
    out = PAGE
    for key, value in parts.items():
        out = out.replace("{" + key + "}", value)
    return out


# ---------- server ----------

class SiteHandler(support.Handler):
    """Part C's handler plus: the landing page, /tool, Part A's files under /part_a/, and POST /ask."""

    def do_GET(self):
        path = urlparse(self.path).path
        if path == "/":
            return self._send(200, landing_page())
        if path == "/tool":  # Part C's own page lives at its "/"
            self.path = "/"
            return super().do_GET()
        if path.startswith("/web/"):
            return self._web_file(path.removeprefix("/web/"))
        if path == "/part_a" or path.startswith("/part_a/"):
            return self._part_a_file(path.removeprefix("/part_a").lstrip("/") or "index.html")
        return super().do_GET()

    def do_POST(self):
        if urlparse(self.path).path != "/ask":
            return super().do_POST()
        length = min(int(self.headers.get("Content-Length") or 0), 10_000)
        try:
            question = str(json.loads(self.rfile.read(length) or b"{}").get("question", ""))
        except (ValueError, AttributeError):
            question = ""
        self._send(200, json.dumps(ask(question), ensure_ascii=False), "application/json; charset=utf-8")

    def _web_file(self, name):
        path = WEB / name
        if path.parent != WEB or path.suffix not in WEB_TYPES or not path.exists():
            return self._send(404, "Not found")  # only files directly in web/
        self._send(200, path.read_bytes(), WEB_TYPES[path.suffix])

    def _part_a_file(self, name):
        """Part A is plain static files (it also runs with `python -m http.server`). Its JSON lives in
        products/, so subfolders are allowed, but nothing outside part_a/ and only known file types."""
        path = (PART_A / name).resolve()
        if (not path.is_relative_to(PART_A.resolve()) or path.suffix not in PART_A_TYPES
                or not path.is_file()):
            return self._send(404, "Not found")
        self._send(200, path.read_bytes(), PART_A_TYPES[path.suffix])


PAGE = """<!DOCTYPE html>
<html lang="en"><head><meta charset="utf-8">
<meta name="viewport" content="width=device-width, initial-scale=1">
<title>Daily Brew · take-home</title>
<link rel="icon" type="image/png" href="/static/logo-mark.png">
<link rel="preconnect" href="https://fonts.googleapis.com">
<link rel="preconnect" href="https://fonts.gstatic.com" crossorigin>
<link rel="preconnect" href="https://images.higgs.ai" crossorigin>
<link href="https://fonts.googleapis.com/css2?family=Archivo:wdth,wght@62.5..125,100..900&family=Inter:wght@100..900&family=Newsreader:opsz,wght@6..72,600&display=swap" rel="stylesheet">
<link rel="stylesheet" href="/web/site.css">
</head><body>
<div class="progress" id="progress" aria-hidden="true"></div>

<nav class="nav" id="nav"><div class="wrap">
  <a class="brand" href="#top"><img src="/static/logo-mark.png" alt="">Daily Brew</a>
  <div class="links"><a href="#part-b">Part B<span class="long"> · Brew Buddy</span></a>
    <a href="#part-a">Part A<span class="long"> · Product page</span></a>
    <a href="#part-c">Part C<span class="long"> · Support tool</span></a></div>
</div></nav>

<header class="top" id="top">
  <div class="glow" aria-hidden="true"></div>
  <div class="wrap top-grid">
    <div class="top-copy">
      <div class="eyebrow rise" style="--d:0">Take-home assignment · Daily Brew cold coffee</div>
      <h1><span class="rise" style="--d:1">Cheaper answers for customers.</span>
        <span class="rise accent" style="--d:2">Faster answers for support.</span></h1>
      <p class="lead rise" style="--d:3">Three parts, one shop. <b>Part B</b> makes the Brew Buddy assistant
        {cost_x}× cheaper without worse answers, measured on 15 test questions. <b>Part A</b> is a
        product page filled from a JSON file, with a cart, checkout and a date-aware offer banner.
        <b>Part C</b> is a "Where is my order?" tool for the support team, built on SQLite.</p>
      <div class="cta rise" style="--d:4"><a class="btn primary" href="#ask">Ask Brew Buddy</a>
        <a class="btn" href="#part-a">See the product page</a></div>
    </div>
    <div class="cans rise" style="--d:2" id="cans" aria-label="Daily Brew Classic and Hazelnut cans" role="img"></div>
  </div>

  <div class="wrap kpis">
    <div class="kpi" data-reveal>
      <div class="k-label">Cost per 1,000 questions</div>
      <div class="k-value">₹<span data-count="{cost_mine}" data-dec="2">{cost_mine}</span></div>
      <div class="k-delta"><b>{cost_x}× cheaper</b> than the starter code</div>
      <div class="bars" role="img" aria-label="Baseline ₹{cost_base}, mine ₹{cost_mine}">
        <div class="bar base" style="--w:1"><span>Baseline</span><em>₹{cost_base}</em></div>
        <div class="bar mine" style="--w:{cost_ratio}"><span>Mine</span><em>₹{cost_mine}</em></div>
      </div>
    </div>
    <div class="kpi" data-reveal style="--delay:.1s">
      <div class="k-label">Average reply time</div>
      <div class="k-value"><span data-count="{lat_mine}" data-dec="2">{lat_mine}</span> s</div>
      <div class="k-delta"><b>{lat_x}× faster</b> than the starter code</div>
      <div class="bars" role="img" aria-label="Baseline {lat_base} s, mine {lat_mine} s">
        <div class="bar base" style="--w:1"><span>Baseline</span><em>{lat_base} s</em></div>
        <div class="bar mine" style="--w:{lat_ratio}"><span>Mine</span><em>{lat_mine} s</em></div>
      </div>
    </div>
    <div class="kpi" data-reveal style="--delay:.2s">
      <div class="k-label">Good answers, scored by hand</div>
      <div class="k-value">{good_mine}</div>
      <div class="k-delta"><b>{good_delta}</b> · baseline {good_base}</div>
      <div class="dots-pair" id="kpi-dots"></div>
    </div>
  </div>
</header>

<main>
<section class="section" id="part-b"><div class="wrap">
  <div class="section-title" data-reveal><span class="tag">Part B</span><h2>Brew Buddy, made cheaper</h2>
    <p>The starter code pasted all 20 knowledge-base entries into every prompt and always used the
      big model. Three changes, each switchable and measured on its own, plus four short rules in the
      prompt that I added after scoring the first version (kept in the README as v1).</p></div>

  <div class="steps">
    <div class="step" data-reveal><span class="num">1</span>
      <div class="step-art skip-art" aria-hidden="true"><span class="q">"Where is my order?"</span><span class="arrow">→</span><span class="zero">₹0</span></div>
      <h3>Skip the LLM for "where is my order?"</h3>
      <p>The knowledge base says to ask for the order number and hand over to support. A fixed
        reply does exactly that. {skipped} of 15 test questions were answered this way.</p></div>
    <div class="step" data-reveal style="--delay:.1s"><span class="num">2</span>
      <div class="step-art kb-art" aria-hidden="true" id="kb-art"></div>
      <h3>Send 3 entries, not 20</h3>
      <p>BM25 keyword search picks the 3 most relevant entries. Average input drops from
        {in_base} to {in_mine} tokens per question.</p></div>
    <div class="step" data-reveal style="--delay:.2s"><span class="num">3</span>
      <div class="step-art model-art" aria-hidden="true"><s>gpt-oss-120b</s><span class="arrow">→</span><b>gpt-oss-20b</b></div>
      <h3>Small model, low reasoning</h3>
      <p>About half the price per token, and quick enough for "read 3 short facts and answer
        politely".</p></div>
  </div>

  <div class="panel chat" id="ask" data-reveal>
    <div class="panel-head"><div><h3>Ask Brew Buddy</h3>
      <p class="muted">Live: my version answers with the small model. Each question costs about ₹0.006.</p></div>
      <span class="live"><i></i>Live</span></div>
    <ol class="trace" id="trace" aria-label="How the last question was answered">
      <li data-step="route"><b>Order question?</b><span>waiting</span></li>
      <li data-step="kb"><b>Pick 3 of 20 entries</b><span>waiting</span></li>
      <li data-step="model"><b>gpt-oss-20b</b><span>waiting</span></li>
    </ol>
    <div class="chat-log" id="chat-log" aria-live="polite">
      <div class="msg bot"><div class="bubble">Hi! I'm Brew Buddy. Ask me about brewing, storage, caffeine, orders or offers.</div></div>
    </div>
    <div class="chips" id="chips">
      <button data-q="How long does the cold brew last after opening?">Cold brew after opening</button>
      <button data-q="Where is my order DB10231?">Where is my order?</button>
      <button data-q="cold brew kitne din chalega fridge mein?">Hinglish question</button>
      <button data-q="Can I cancel my order after placing it?">Cancel an order</button>
      <button data-q="Who won the IPL?">Off-topic</button>
    </div>
    <form class="chat-form" id="chat-form">
      <input id="chat-input" maxlength="500" placeholder="Ask about Daily Brew coffee…" autocomplete="off" aria-label="Your question">
      <button class="btn primary" type="submit">Ask</button>
    </form>
  </div>

  <div class="panel" data-reveal>
    <div class="panel-head"><div><h3>Results on the 15 test questions</h3>
      <p class="muted">Token counts from Groq's own usage numbers. Good / bad scored by hand
        against answers written before any run.</p></div></div>
    <div class="table-wrap">{results_table}</div>
    <p class="formula">Cost = input tokens / 1M × input price + output tokens / 1M × output price,
      at Groq list prices checked 12 Dec 2026 ({prices} per 1M tokens, input / output), × 1,000 questions × ₹{usd_inr} per USD.</p>
  </div>

  <div class="panel" id="compare" data-reveal>
    <div class="panel-head"><div><h3>Baseline vs mine, question by question</h3>
      <p class="muted">The saved answers from the measured runs, with my score for each. A red dot
        means at least one of the two answers was scored bad.</p></div></div>
    <div class="q-pills" id="q-pills"></div>
    <div class="q-detail" id="q-detail"></div>
  </div>
</div></section>

<section class="section alt" id="part-a"><div class="wrap a-grid">
  <div>
    <div class="section-title" data-reveal><span class="tag">Part A</span><h2>Product page, cart and checkout</h2>
      <p>Plain HTML, CSS and JavaScript. The page has no product text in it: everything comes from
        <code>products/&lt;id&gt;.json</code>, and the banner comes from <code>offers.json</code>.</p></div>
    <div class="a-controls" data-reveal>
      <div class="a-label">Product (same template, different JSON file)</div>
      <div class="seg" id="a-products">
        <button class="active" data-product="classic-cold-brew">Classic</button>
        <button data-product="hazelnut-cold-brew">Hazelnut</button>
      </div>
      <div class="a-label">Pretend today is</div>
      <div class="seg" id="a-dates">
        <button class="active" data-date="">Real date</button>
        <button data-date="2026-12-16">16 Dec 2026</button>
        <button data-date="2027-01-05">5 Jan 2027</button>
        <input type="date" id="a-date" aria-label="Any date">
      </div>
      <div class="a-status" id="a-status" aria-live="polite">Loading…</div>
      <ul class="a-points">
        <li><b>Banner rules:</b> on only between its start and end date (Indian time); the first matching
          offer in <code>offers.json</code> wins; a typo in a date hides it instead of showing it forever.</li>
        <li><b>Hazelnut launch offer</b> (buy 2, get 1 free) runs 15–21 Dec, so on 16 Dec it shows only for Hazelnut.
          BREW15 runs all of December. Nothing runs in January.</li>
        <li><b>Cart and checkout:</b> the cart lives in the browser, so the slider, page and checkout share it.
          Shipping, BREW15 and cash-on-delivery rules come from the knowledge base. Demo only: no payment is taken.</li>
        <li><b>Mobile-first:</b> the CSS is written for 375 px first, which is the width shown here.</li>
      </ul>
      <a class="btn" id="a-open" href="/part_a/index.html" target="_blank" rel="noopener">Open full page ↗</a>
    </div>
  </div>
  <div class="phone" data-reveal><iframe id="a-frame" src="/part_a/index.html" title="Product page at 375 px"></iframe></div>
</div></section>

<section class="section" id="part-c"><div class="wrap">
  <div class="section-title" data-reveal><span class="tag">Part C</span><h2>"Where is my order?" for the support team</h2>
    <p>Search any customer by phone, order ID or AWB. Open tickets come urgent first, each with the
      latest order and an editable reply based on its status. Flags show orders shipped over 7 days
      ago and not delivered, and customers with more than one open ticket.</p></div>
  <div class="c-grid">
    <div class="facts">
      <div data-reveal><b><span data-count="1000" data-dec="0">1,000</span></b><span>orders, grown from the given 4 with a seeded script</span></div>
      <div data-reveal style="--delay:.1s"><b><span data-count="56" data-dec="0">56</span> open</b><span>tickets of 87, urgent first, each with a reply to edit</span></div>
      <div data-reveal style="--delay:.2s"><b>SQLite</b><span>with indexes on phone + date, AWB, name and ticket status</span></div>
    </div>
    <div class="panel bench" data-reveal>
      <div class="panel-head"><div><h3>Search time with 1 lakh orders</h3>
        <p class="muted">Median of 200 searches, with and without the indexes. Shorter is faster.</p></div></div>
      <div class="legend"><span><i class="sw idx"></i>With index</span><span><i class="sw noidx"></i>Without index</span></div>
      <div class="bench-rows" id="bench-rows"></div>
      <p class="footnote">Measured with <code>python part_c/bench.py</code> on 13 Dec 2026 on my laptop;
        copied from the README's table.</p>
    </div>
  </div>
  <div class="browser" data-reveal>
    <div class="browser-bar"><i></i><i></i><i></i><span>Daily Brew · support tool</span>
      <a href="/tool" target="_blank" rel="noopener">Open full page ↗</a></div>
    <iframe src="/tool" title="Where is my order? support tool" loading="lazy"></iframe>
  </div>
</div></section>
</main>

<footer class="footer"><div class="wrap">
  <img src="/static/logo-mark.png" alt="">
  <p>Python standard library, SQLite, plain JavaScript and Groq. Part B numbers are worked out from
    the committed results files and scores each time this page loads; the Part C speeds are copied
    from the benchmark in the README.</p>
</div></footer>

<script type="application/json" id="eval-data">{eval_data}</script>
<script type="module" src="/web/site.js"></script>
</body></html>"""


if __name__ == "__main__":
    if not support_db.DB_PATH.exists():
        support_db.build_db().close()
    print(f"Daily Brew take-home: http://127.0.0.1:{PORT}  (Ctrl+C to stop)")
    ThreadingHTTPServer(("127.0.0.1", PORT), SiteHandler).serve_forever()
