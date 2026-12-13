"""part_c/bench.py: how fast is search with 1 lakh orders and 1 lakh tickets?

Builds a throwaway SQLite file with fake data (same schema and indexes as support.db),
times the real functions the page calls, then drops the indexes and times them again.
Does not touch support.db. No network, no API calls.

    python part_c/bench.py               # 100,000 orders + 100,000 tickets
    python part_c/bench.py --n 1000000   # 10 lakh
"""
import argparse
import os
import random
import statistics
import tempfile
import time
from datetime import timedelta

import db
from generate_data import AS_OF, COURIERS, FIRST_NAMES, iso

INDEXES = ["idx_orders_phone_created", "idx_orders_awb", "idx_orders_name", "idx_tickets_status_phone"]


def fill(conn, n):
    """n orders and n tickets for ~n/1.5 customers (so many customers have repeat orders)."""
    rng = random.Random(42)
    phones = [str(6000000000 + rng.randrange(3999999999)) for _ in range(int(n / 1.5))]
    names = {p: f"{rng.choice(FIRST_NAMES)} {rng.choice('ABDGJKMNPRSTV')}" for p in phones}
    orders = []
    for i in range(n):
        phone = rng.choice(phones)
        created = AS_OF - timedelta(minutes=rng.randrange(365 * 24 * 60))
        status = rng.choices(["delivered", "shipped", "returned", "packed"], [83, 12, 3, 2])[0]
        courier = rng.choice(list(COURIERS)) if status != "packed" else None
        awb = f"{COURIERS[courier]}{i:07d}" if courier else None  # unique, like real AWBs
        shipped = iso(created + timedelta(days=1)) if courier else None
        orders.append((f"DB{1_000_000 + i}", phone, names[phone], iso(created), status, courier, awb,
                       "380001", "Beans 250g x1", 399, shipped))
    conn.executemany("INSERT INTO orders VALUES (?,?,?,?,?,?,?,?,?,?,?)", orders)
    tickets = []
    for i in range(n):
        created = AS_OF - timedelta(minutes=rng.randrange(365 * 24 * 60))
        status = "open" if rng.random() < 0.05 else "closed"  # most old tickets are closed
        tickets.append((f"T{1_000_000 + i}", rng.choice(phones), iso(created), "whatsapp",
                        "where is my order?", status, None))
    conn.executemany("INSERT INTO tickets VALUES (?,?,?,?,?,?,?)", tickets)
    conn.commit()
    return orders


def ms(fn, args_list):
    """Run fn once per args, return (median ms, slowest ms)."""
    times = []
    for args in args_list:
        start = time.perf_counter()
        fn(*args)
        times.append((time.perf_counter() - start) * 1000)
    return statistics.median(times), max(times)


def run_all(conn, orders):
    rng = random.Random(7)
    sample = rng.sample(orders, 200)
    shipped = [o for o in sample if o[6]]
    checks = {
        "Search by phone (all orders, newest first)": (db.search, [(conn, o[1]) for o in sample]),
        "Search by order ID": (db.search, [(conn, o[0]) for o in sample]),
        "Search by AWB": (db.search, [(conn, o[6]) for o in shipped]),
        "Suggestions while typing (5 chars)": (db.suggest, [(conn, o[1][:5]) for o in sample[:50]]),
        "Open tickets of one customer": (db.open_tickets_for_phone, [(conn, o[1]) for o in sample]),
    }
    return {label: ms(fn, args) for label, (fn, args) in checks.items()}


def plan(conn, phone):
    rows = conn.execute(f"EXPLAIN QUERY PLAN SELECT {db.ORDER_COLUMNS} FROM orders "
                        "WHERE customer_phone = :phone ORDER BY created_at DESC",
                        {"phone": phone, **db.CUTOFFS}).fetchall()
    return " | ".join(r["detail"] for r in rows)


def main():
    parser = argparse.ArgumentParser()
    parser.add_argument("--n", type=int, default=100_000)
    n = parser.parse_args().n

    fd, path = tempfile.mkstemp(suffix=".db")
    os.close(fd)
    try:
        conn = db.connect(path)
        conn.executescript(db.SCHEMA)
        start = time.perf_counter()
        orders = fill(conn, n)
        print(f"Built {n:,} orders + {n:,} tickets in {time.perf_counter() - start:.1f} s "
              f"({os.path.getsize(path) / 1e6:.0f} MB)\n")
        phone = orders[0][1]

        with_idx = run_all(conn, orders)
        plan_with = plan(conn, phone)
        for name in INDEXES:
            conn.execute(f"DROP INDEX {name}")
        conn.commit()
        conn.close()
        conn = db.connect(path)  # fresh connection: no prepared statements left from before
        without = run_all(conn, orders)
        plan_without = plan(conn, phone)
        conn.close()

        print(f"| Query ({n:,} orders, {n:,} tickets) | With index: median / slowest | "
              "Without index: median / slowest |")
        print("|---|---|---|")
        for label in with_idx:
            (a, b), (c, d) = with_idx[label], without[label]
            print(f"| {label} | {a:.2f} / {b:.2f} ms | {c:.2f} / {d:.2f} ms |")
        print("\nOrder ID / AWB first find the customer's phone, then list all their orders by phone,")
        print("so without the phone index they scan the table too. The order ID lookup itself always")
        print("uses the primary key, which SQLite indexes on its own.")
        print(f"\nPhone search plan, with index:    {plan_with}")
        print(f"Phone search plan, without index: {plan_without}")
    finally:
        os.remove(path)


if __name__ == "__main__":
    main()
