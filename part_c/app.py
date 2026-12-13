"""part_c/app.py: the "Where is my order?" dashboard for the Daily Brew support team.

A header with live search (phone / order ID / AWB), four number tiles that switch
between tabs (open tickets, late shipments, customers with repeat tickets, resolved), and one
card per ticket with the order timeline and an editable suggested reply.
Standard library only: http.server + sqlite3.

Routes (the page's JavaScript calls the fragment ones and drops the HTML in place):
  GET  /                            the page
  GET  /panel?view=inbox            one tab's content: inbox | late | repeat | resolved
  GET  /suggest?q=98765             dropdown suggestions while typing (prefix of phone,
                                    order ID, AWB or name)
  GET  /customer?q=9876500011       search result (phone, order ID or AWB)
  POST /status?id=T501&to=closed    resolve (or reopen with to=open); returns the new counts
  GET  /static/style.css, /static/app.js

Run from the repo root:  python part_c/app.py   (add --reset to rebuild the database
from the CSVs, e.g. to bring back resolved tickets), then open http://127.0.0.1:8001
"""
import json
import sys
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer
from urllib.parse import parse_qs, urlparse

import db
import views
from generate_data import AS_OF

PORT = 8001
STATIC = db.HERE / "static"
CONTENT_TYPES = {".css": "text/css; charset=utf-8", ".js": "text/javascript; charset=utf-8",
                 ".png": "image/png"}


def page(conn):
    c = views.counts(conn)
    parts = {"as_of": AS_OF.strftime("%d %b %Y, %I:%M %p"),
             "n_inbox": str(c["inbox"]), "n_late": str(c["late"]), "n_repeat": str(c["repeat"]),
             "n_resolved": str(c["resolved"]), "n_stuck": str(c["stuck"]),
             "inbox": views.inbox_panel(conn), "late": views.late_panel(conn),
             "repeat": views.repeat_panel(conn), "resolved": views.resolved_panel(conn)}
    out = PAGE
    for key, value in parts.items():  # fill the {placeholders} in PAGE
        out = out.replace("{" + key + "}", value)
    return out


class Handler(BaseHTTPRequestHandler):
    def do_GET(self):
        url = urlparse(self.path)
        args = {k: v[0] for k, v in parse_qs(url.query).items()}
        if url.path.startswith("/static/"):
            return self._static(url.path.removeprefix("/static/"))
        if url.path == "/favicon.ico":
            return self._static("logo-mark.png")
        if url.path == "/":
            return with_db(lambda conn: self._send(200, page(conn)))
        if url.path == "/panel" and args.get("view") in views.PANELS:
            return with_db(lambda conn: self._send(200, views.PANELS[args["view"]](conn)))
        if url.path == "/suggest":
            return with_db(lambda conn: self._send(200, views.suggestions_html(conn, args.get("q", ""))))
        if url.path == "/customer":
            return with_db(lambda conn: self._send(200, views.customer_detail(conn, args.get("q", ""))))
        self._send(404, "Not found")

    def do_POST(self):
        url = urlparse(self.path)
        args = {k: v[0] for k, v in parse_qs(url.query).items()}
        if url.path != "/status" or args.get("to") not in ("open", "closed"):
            return self._send(404, "Not found")

        def change(conn):
            db.set_ticket_status(conn, args.get("id", ""), args["to"])
            self._send(200, json.dumps(views.counts(conn)), "application/json; charset=utf-8")
        with_db(change)

    def _static(self, name):
        path = STATIC / name
        if path.parent != STATIC or path.suffix not in CONTENT_TYPES or not path.exists():
            return self._send(404, "Not found")  # only files directly in static/
        self._send(200, path.read_bytes(), CONTENT_TYPES[path.suffix])  # bytes: PNGs are not text

    def _send(self, code, body, kind="text/html; charset=utf-8"):
        data = body if isinstance(body, bytes) else body.encode("utf-8")
        self.send_response(code)
        self.send_header("Content-Type", kind)
        self.send_header("Content-Length", str(len(data)))
        self.end_headers()
        self.wfile.write(data)


def with_db(action):
    """Open a connection for one request and always close it (one per request = thread-safe)."""
    conn = db.connect()
    try:
        action(conn)
    finally:
        conn.close()


PAGE = """<!DOCTYPE html>
<html lang="en"><head><meta charset="utf-8">
<meta name="viewport" content="width=device-width, initial-scale=1">
<title>Daily Brew · Where is my order?</title>
<link rel="icon" type="image/png" href="/static/logo-mark.png">
<link rel="stylesheet" href="/static/style.css">
</head><body>
<header class="topbar"><div class="wrap">
  <img class="logo" src="/static/logo-mark.png" alt="Daily Brew logo">
  <div><h1>Where is my order?</h1><div class="sub">Daily Brew · support tool</div></div>
  <div class="asof">Data as of {as_of}</div>
</div></header>

<main class="wrap">
  <section class="card">
    <div class="search" id="search-box"><svg viewBox="0 0 24 24"><circle cx="11" cy="11" r="7"/><path d="m20 20-4-4"/></svg>
      <input id="search" placeholder="Search by phone, order ID or AWB" autocomplete="off">
      <button class="clear" id="clear" title="Clear">✕</button>
      <div class="suggest" id="suggest" hidden></div></div>
    <div class="examples">Try: <a href="#" data-search="9876500011">9876500011</a>
      <a href="#" data-search="DB10232">DB10232</a> <a href="#" data-search="DL883355">DL883355</a></div>
    <div class="results" id="results" hidden></div>
  </section>

  <div class="tiles">
    <button class="tile active" data-tab="inbox"><div class="eyebrow"><i></i>Inbox</div>
      <div class="n" id="n-inbox">{n_inbox}</div><div class="t">Open tickets · urgent first</div></button>
    <button class="tile tone-danger" data-tab="late"><div class="eyebrow"><i></i>Late</div>
      <div class="n" id="n-late">{n_late}</div><div class="t">Shipped over 7 days ago, not delivered</div>
      <div class="sub-t">+ <span id="n-stuck">{n_stuck}</span> stuck in packing</div></button>
    <button class="tile tone-warn" data-tab="repeat"><div class="eyebrow"><i></i>Follow up</div>
      <div class="n" id="n-repeat">{n_repeat}</div><div class="t">Customers with more than 1 open ticket</div></button>
    <button class="tile tone-ok" data-tab="resolved"><div class="eyebrow"><i></i>Done</div>
      <div class="n" id="n-resolved">{n_resolved}</div><div class="t">Resolved tickets</div></button>
  </div>

  <section class="panel active" id="inbox">{inbox}</section>
  <section class="panel" id="late">{late}</section>
  <section class="panel" id="repeat">{repeat}</section>
  <section class="panel" id="resolved">{resolved}</section>
</main>
<div class="toast" id="toast"></div>
<script src="/static/app.js"></script>
</body></html>"""


if __name__ == "__main__":
    if "--reset" in sys.argv or not db.DB_PATH.exists():
        db.build_db().close()
        print("Built support.db from part_c/data/*.csv")
    print(f"Support dashboard: http://127.0.0.1:{PORT}  (Ctrl+C to stop)")
    ThreadingHTTPServer(("127.0.0.1", PORT), Handler).serve_forever()  # one thread per request
