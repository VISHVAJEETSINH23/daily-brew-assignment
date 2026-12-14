"""part_c/db.py: the SQLite side of the "Where is my order?" tool.

build_db() loads data/orders.csv and data/tickets.csv into part_c/support.db and adds
indexes. Every other function is one question the support page asks the database
(plus set_ticket_status, the one write: resolving / reopening a ticket).
The CSVs are the starting data; support.db is the live copy that resolving changes.
app.py builds it on first start, and `python part_c/app.py --reset` rebuilds it.

Run on its own for a quick check:  python part_c/db.py
"""
import csv
import os
import re
import sqlite3
from datetime import datetime, timedelta
from pathlib import Path

from generate_data import AS_OF, iso  # the dataset's fixed "today", so flags never drift

HERE = Path(__file__).parent
# SUPPORT_DB lets a host with a read-only disk (Vercel) put the live copy in /tmp.
DB_PATH = Path(os.environ.get("SUPPORT_DB", HERE / "support.db"))
WEEK_AGO = iso(AS_OF - timedelta(days=7))
# kb-004 says orders ship in 1-2 business days; still packed after 3 calendar days = stuck.
PACKING_DAYS = 3
PACKED_BEFORE = iso(AS_OF - timedelta(days=PACKING_DAYS))
CUTOFFS = {"week_ago": WEEK_AGO, "packed_before": PACKED_BEFORE}  # the :names used in ORDER_COLUMNS

SCHEMA = """
DROP TABLE IF EXISTS orders;
DROP TABLE IF EXISTS tickets;
CREATE TABLE orders (
    order_id       TEXT PRIMARY KEY,   -- primary key = SQLite indexes it automatically
    customer_phone TEXT NOT NULL,
    customer_name  TEXT COLLATE NOCASE, -- so name search ignores case and can use its index
    created_at     TEXT NOT NULL,      -- ISO text, so sorting text = sorting by time
    status         TEXT NOT NULL,      -- packed / shipped / delivered / returned
    courier        TEXT,
    awb            TEXT,
    pincode        TEXT,
    items          TEXT,
    total          INTEGER,
    shipped_at     TEXT
);
CREATE TABLE tickets (
    ticket_id      TEXT PRIMARY KEY,
    customer_phone TEXT NOT NULL,
    created_at     TEXT NOT NULL,
    channel        TEXT,
    message        TEXT,
    status         TEXT NOT NULL,      -- open / closed
    resolved_at    TEXT                -- set when resolved on the page (not in the CSV)
);
-- Search by phone, newest first: one index answers both the WHERE and the ORDER BY.
CREATE INDEX idx_orders_phone_created ON orders (customer_phone, created_at);
-- Search by AWB.
CREATE INDEX idx_orders_awb ON orders (awb);
-- Suggestions by name while typing ("asha" -> "Asha R").
CREATE INDEX idx_orders_name ON orders (customer_name);
-- Open tickets, and counting open tickets per customer.
CREATE INDEX idx_tickets_status_phone ON tickets (status, customer_phone);
"""

# Every order row the page shows carries both flags: "late" = shipped more than 7 days ago
# and not delivered (the PDF's flag); "stuck" = still packed after PACKING_DAYS.
ORDER_COLUMNS = """order_id, customer_phone, customer_name, created_at, status, courier, awb,
    pincode, items, total, shipped_at,
    (status = 'shipped' AND shipped_at < :week_ago) AS late,
    (status = 'packed' AND created_at < :packed_before) AS stuck"""


def connect(path=DB_PATH):
    conn = sqlite3.connect(path)
    conn.row_factory = sqlite3.Row  # rows behave like dicts: row["status"]
    return conn


def build_db(path=DB_PATH):
    conn = connect(path)
    conn.executescript(SCHEMA)
    for table in ("orders", "tickets"):
        with open(HERE / "data" / f"{table}.csv", encoding="utf-8", newline="") as f:
            rows = list(csv.DictReader(f))
        columns = list(rows[0])
        conn.executemany(
            f"INSERT INTO {table} ({', '.join(columns)}) "
            f"VALUES ({', '.join('?' for _ in columns)})",
            [[row[c] or None for c in columns] for row in rows])  # empty cell -> NULL
    conn.commit()
    return conn


# ---------- 1. Search ----------

def parse_query(text):
    """Work out what support typed. Returns ("phone" | "order_id" | "awb", cleaned value)."""
    cleaned = re.sub(r"[\s-]", "", text).upper()
    digits = cleaned.removeprefix("+")
    if digits.isdigit():
        if len(digits) == 12 and digits.startswith("91"):  # +91 98765 00011
            digits = digits[2:]
        elif len(digits) == 11 and digits.startswith("0"):  # 098765 00011
            digits = digits[1:]
        return "phone", digits
    if re.fullmatch(r"DB\d+", cleaned):
        return "order_id", cleaned
    return "awb", cleaned


def find_phone(conn, text):
    """The customer's phone for whatever was typed, or None if nothing matches."""
    kind, value = parse_query(text)
    if kind == "phone":
        row = conn.execute("SELECT 1 FROM orders WHERE customer_phone = ? LIMIT 1", (value,)).fetchone()
        return value if row else None
    row = conn.execute(f"SELECT customer_phone FROM orders WHERE {kind} = ?", (value,)).fetchone()
    return row["customer_phone"] if row else None


def orders_for_phone(conn, phone):
    return conn.execute(
        f"SELECT {ORDER_COLUMNS} FROM orders WHERE customer_phone = :phone "
        "ORDER BY created_at DESC",
        {"phone": phone, **CUTOFFS}).fetchall()


def search(conn, text):
    """All orders of the customer behind a phone / order ID / AWB, newest first."""
    phone = find_phone(conn, text)
    return orders_for_phone(conn, phone) if phone else []


# ---------- 1b. Suggestions while typing ----------

# One query per field. Each is a prefix match ("starts with") that SQLite answers from an
# index: GLOB 'x*' on the case-sensitive columns, LIKE 'x%' on the NOCASE name column.
# The pattern must arrive as a finished value (:pattern): if it were built inside the SQL
# (:prefix || '*'), SQLite could not use the index and would scan every row.
SUGGEST_QUERIES = [
    ("Phone", "GLOB", """SELECT customer_phone, customer_name, customer_phone AS value, COUNT(*) AS n
                         FROM orders WHERE customer_phone GLOB :pattern
                         GROUP BY customer_phone LIMIT :limit"""),
    ("Order", "GLOB", """SELECT customer_phone, customer_name, order_id AS value, status AS n
                         FROM orders WHERE order_id GLOB :pattern ORDER BY order_id LIMIT :limit"""),
    ("AWB", "GLOB", """SELECT customer_phone, customer_name, awb AS value, courier AS n
                       FROM orders WHERE awb GLOB :pattern ORDER BY awb LIMIT :limit"""),
    # One row per order here, so ask for more rows; suggest() keeps one per customer.
    ("Name", "LIKE", """SELECT customer_phone, customer_name, customer_name AS value, '' AS n
                        FROM orders WHERE customer_name LIKE :pattern
                        ORDER BY customer_name LIMIT :limit * 5"""),
]


def suggest(conn, text, limit=8):
    """Customers whose phone, order ID, AWB or name starts with what was typed, one row per
    customer: (field, value, phone, name, extra). Only letters, digits and spaces are kept,
    so the input can never contain a GLOB / LIKE wildcard."""
    typed = re.sub(r"[^A-Za-z0-9 ]", "", text).strip()
    if len(typed) < 2:
        return []
    compact = typed.replace(" ", "").upper()  # phones, order IDs and AWBs have no spaces
    seen, out = set(), []
    for field, operator, sql in SUGGEST_QUERIES:
        pattern = typed + "%" if operator == "LIKE" else compact + "*"
        for r in conn.execute(sql, {"pattern": pattern, "limit": limit}):
            if r["customer_phone"] not in seen and len(out) < limit:
                seen.add(r["customer_phone"])
                out.append((field, r["value"], r["customer_phone"], r["customer_name"], r["n"]))
    return out


# ---------- 2. Open tickets with the customer's latest order ----------

def latest_order(conn, phone):
    return conn.execute(
        f"SELECT {ORDER_COLUMNS} FROM orders WHERE customer_phone = :phone "
        "ORDER BY created_at DESC LIMIT 1",
        {"phone": phone, **CUTOFFS}).fetchone()


def get_ticket(conn, ticket_id):
    return conn.execute("SELECT * FROM tickets WHERE ticket_id = ?", (ticket_id,)).fetchone()


def open_tickets_for_phone(conn, phone):
    return conn.execute("SELECT * FROM tickets WHERE status = 'open' AND customer_phone = ? "
                        "ORDER BY created_at", (phone,)).fetchall()


def closed_tickets(conn):
    """Resolved tickets: the ones just resolved on the page first (by resolved_at), then the
    tickets.csv history (no resolved_at) newest first."""
    return conn.execute("SELECT * FROM tickets WHERE status = 'closed' "
                        "ORDER BY resolved_at DESC NULLS LAST, created_at DESC").fetchall()


def set_ticket_status(conn, ticket_id, status):
    """Resolve ('closed') or reopen ('open') a ticket. The only write the page makes."""
    resolved_at = datetime.now().isoformat(timespec="seconds") if status == "closed" else None
    conn.execute("UPDATE tickets SET status = ?, resolved_at = ? WHERE ticket_id = ?",
                 (status, resolved_at, ticket_id))
    conn.commit()


def open_tickets(conn):
    """Open tickets, oldest first (first come, first served), each with how many open
    tickets that customer has in total (for the "more than 1 open ticket" flag)."""
    return conn.execute(
        """SELECT t.*,
                  (SELECT COUNT(*) FROM tickets t2
                   WHERE t2.status = 'open' AND t2.customer_phone = t.customer_phone)
                  AS open_count
           FROM tickets t WHERE t.status = 'open' ORDER BY t.created_at""").fetchall()


# ---------- 3. Flags ----------

def late_orders(conn):
    """Shipped more than 7 days ago (before AS_OF) and still not delivered."""
    return conn.execute(
        f"SELECT {ORDER_COLUMNS} FROM orders WHERE status = 'shipped' AND shipped_at < :week_ago "
        "ORDER BY shipped_at", CUTOFFS).fetchall()


def late_by_courier(conn):
    """How many late orders each courier has, worst first: which partner to chase."""
    return conn.execute(
        """SELECT courier, COUNT(*) AS n FROM orders
           WHERE status = 'shipped' AND shipped_at < :week_ago
           GROUP BY courier ORDER BY n DESC, courier""", CUTOFFS).fetchall()


def stuck_in_packing(conn):
    """Still packed more than PACKING_DAYS after the order: stuck in the warehouse."""
    return conn.execute(
        f"SELECT {ORDER_COLUMNS} FROM orders WHERE status = 'packed' AND created_at < :packed_before "
        "ORDER BY created_at", CUTOFFS).fetchall()


def customers_with_many_open_tickets(conn):
    return conn.execute(
        """SELECT customer_phone, COUNT(*) AS open_count FROM tickets
           WHERE status = 'open' GROUP BY customer_phone HAVING COUNT(*) > 1
           ORDER BY open_count DESC, customer_phone""").fetchall()


# ---------- Quick check ----------

def _demo():
    conn = build_db()
    print(f"support.db built. Today in this dataset: {iso(AS_OF)}; 'late' = shipped before {WEEK_AGO}\n")
    for text in ["9876500011", "+91 98765-00011", "db10232", "DL883355", "0000000000"]:
        rows = search(conn, text)
        print(f"search {text!r} -> {parse_query(text)} -> {len(rows)} orders")
        for r in rows:
            print(f"    {r['order_id']}  {r['created_at']}  {r['status']:<9} {r['awb'] or '-':<9}"
                  f"{'  LATE' if r['late'] else ''}")
    tickets = open_tickets(conn)
    print(f"\nopen tickets: {len(tickets)}; first: {dict(tickets[0])}")
    print(f"latest order for that customer: {latest_order(conn, tickets[0]['customer_phone'])['order_id']}")
    print(f"late orders: {len(late_orders(conn))}")
    print(f"customers with >1 open ticket: {[tuple(r) for r in customers_with_many_open_tickets(conn)]}")
    plan = conn.execute(f"EXPLAIN QUERY PLAN SELECT {ORDER_COLUMNS} FROM orders "
                        "WHERE customer_phone = :phone ORDER BY created_at DESC",
                        {"phone": "9876500011", **CUTOFFS}).fetchall()
    print(f"\nquery plan for phone search: {[r['detail'] for r in plan]}")


if __name__ == "__main__":
    _demo()
