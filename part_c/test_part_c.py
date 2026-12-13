"""part_c/test_part_c.py: checks that the support tool does what the assignment asks.

Each test builds its own throwaway database from data/*.csv, so support.db is never touched.
Run from the repo root:  python -m unittest discover -s part_c -v
"""
import os
import tempfile
import unittest

import db
import views
from replies import suggested_reply


class PartCTest(unittest.TestCase):
    def setUp(self):
        handle, self.path = tempfile.mkstemp(suffix=".db")
        os.close(handle)
        self.conn = db.build_db(self.path)

    def tearDown(self):
        self.conn.close()
        os.remove(self.path)

    # ---------- the data ----------

    def test_data_has_about_1000_orders_and_keeps_the_given_rows(self):
        count = self.conn.execute("SELECT COUNT(*) FROM orders").fetchone()[0]
        self.assertEqual(count, 1000)
        given = self.conn.execute("SELECT * FROM orders WHERE order_id = 'DB10231'").fetchone()
        self.assertEqual((given["customer_phone"], given["status"], given["awb"], given["total"]),
                         ("9876500011", "shipped", "DL883201", 540))

    # ---------- 1. search ----------

    def test_parse_query_understands_phone_order_id_and_awb(self):
        self.assertEqual(db.parse_query("9876500011"), ("phone", "9876500011"))
        self.assertEqual(db.parse_query("+91 98765-00011"), ("phone", "9876500011"))
        self.assertEqual(db.parse_query("098765 00011"), ("phone", "9876500011"))
        self.assertEqual(db.parse_query("db10232"), ("order_id", "DB10232"))
        self.assertEqual(db.parse_query("dl883355"), ("awb", "DL883355"))

    def test_search_by_phone_order_id_or_awb_finds_all_orders_newest_first(self):
        by_phone = [r["order_id"] for r in db.search(self.conn, "9876500011")]
        by_order = [r["order_id"] for r in db.search(self.conn, "DB10231")]
        by_awb = [r["order_id"] for r in db.search(self.conn, "DL883201")]
        self.assertEqual(by_phone, by_order)
        self.assertEqual(by_phone, by_awb)
        self.assertIn("DB10231", by_phone)
        self.assertIn("DB10233", by_phone)
        dates = [r["created_at"] for r in db.search(self.conn, "9876500011")]
        self.assertEqual(dates, sorted(dates, reverse=True))

    def test_search_for_unknown_value_returns_nothing(self):
        self.assertEqual(db.search(self.conn, "0000000000"), [])
        self.assertEqual(db.search(self.conn, "ZZ123"), [])

    def test_phone_search_uses_the_index(self):
        plan = self.conn.execute(
            f"EXPLAIN QUERY PLAN SELECT {db.ORDER_COLUMNS} FROM orders "
            "WHERE customer_phone = :phone ORDER BY created_at DESC",
            {"phone": "9876500011", **db.CUTOFFS}).fetchall()
        details = " ".join(r["detail"] for r in plan)
        self.assertIn("USING INDEX idx_orders_phone_created", details)
        self.assertNotIn("TEMP B-TREE", details)  # the index already gives the order: no extra sort

    def test_suggestions_match_the_start_of_phone_order_awb_or_name(self):
        def phones(text):
            return [row[2] for row in db.suggest(self.conn, text)]
        self.assertIn("9876500011", phones("98765"))
        self.assertIn("9876500011", phones("db1023"))      # order ID, any case
        self.assertIn("9876500033", phones("DL8833"))      # AWB
        self.assertIn("9876500011", phones("asha"))        # name, any case
        self.assertEqual(db.suggest(self.conn, "9"), [])   # under 2 characters: nothing
        self.assertEqual(db.suggest(self.conn, "%_*"), []) # wildcards are stripped, not used
        self.assertEqual(len(set(phones("ar"))), len(phones("ar")))  # one row per customer

    def test_every_suggestion_query_uses_an_index(self):
        # A pattern built inside the SQL (:prefix || '*') makes SQLite SCAN every row;
        # passing the finished pattern lets it SEARCH a range of the index instead.
        for field, operator, sql in db.SUGGEST_QUERIES:
            pattern = "AS%" if operator == "LIKE" else "D*"
            plan = self.conn.execute("EXPLAIN QUERY PLAN " + sql, {"pattern": pattern, "limit": 8})
            details = " ".join(r["detail"] for r in plan)
            self.assertIn("SEARCH", details, field)
            self.assertIn("USING INDEX", details, field)

    # ---------- 2. suggested replies ----------

    def test_each_status_gets_its_own_reply(self):
        replies = {r["order_id"]: suggested_reply(r) for r in db.search(self.conn, "9876500011")}
        self.assertIn("taking longer than usual to ship", replies["DB10233"])  # packed, stuck
        self.assertIn("taking longer than it should", replies["DB10231"])      # shipped, late
        returned = suggested_reply(db.search(self.conn, "DB10234")[0])
        self.assertIn("5–7 business days", returned)
        rohit = {r["order_id"]: r for r in db.search(self.conn, "DB10232")}
        self.assertIn("48 hours", suggested_reply(rohit["DB10232"]))  # delivered
        self.assertIn("order number", suggested_reply(None))

    # ---------- 3. flags ----------

    def test_late_orders_are_shipped_more_than_7_days_ago(self):
        late = db.late_orders(self.conn)
        self.assertIn("DB10231", [r["order_id"] for r in late])
        for r in late:
            self.assertEqual(r["status"], "shipped")
            self.assertLess(r["shipped_at"], db.WEEK_AGO)
        self.assertEqual(sum(r["n"] for r in db.late_by_courier(self.conn)), len(late))

    def test_stuck_in_packing_finds_the_given_packed_order(self):
        self.assertEqual([r["order_id"] for r in db.stuck_in_packing(self.conn)], ["DB10233"])

    def test_customers_with_many_open_tickets_all_have_more_than_one(self):
        rows = db.customers_with_many_open_tickets(self.conn)
        self.assertTrue(rows)
        for r in rows:
            self.assertGreater(r["open_count"], 1)
            self.assertEqual(len(db.open_tickets_for_phone(self.conn, r["customer_phone"])), r["open_count"])

    def test_urgent_tickets_come_first(self):
        urgent = [bool(r["reasons"]) for r in views.inbox(self.conn)]
        self.assertEqual(urgent, sorted(urgent, reverse=True))  # all True before any False

    # ---------- resolve / reopen ----------

    def test_resolve_and_reopen_a_ticket(self):
        before = len(db.open_tickets(self.conn))
        db.set_ticket_status(self.conn, "T501", "closed")
        self.assertEqual(len(db.open_tickets(self.conn)), before - 1)
        self.assertEqual(db.closed_tickets(self.conn)[0]["ticket_id"], "T501")  # just resolved = first
        self.assertIsNotNone(db.get_ticket(self.conn, "T501")["resolved_at"])
        db.set_ticket_status(self.conn, "T501", "open")
        self.assertEqual(len(db.open_tickets(self.conn)), before)
        self.assertIsNone(db.get_ticket(self.conn, "T501")["resolved_at"])


if __name__ == "__main__":
    unittest.main()
