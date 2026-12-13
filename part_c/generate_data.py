"""part_c/generate_data.py: grow the given sample data to ~1,000 orders and ~80 tickets.

Keeps the 4 given orders and 2 given tickets exactly as given, and adds realistic-looking
rows around them. Uses a fixed random seed, so every run (and every reviewer) gets the
same data. All dates are generated relative to AS_OF, the "today" of this dataset.

One column is added to orders: shipped_at. The given data has no ship date, but the flag
"shipped more than 7 days ago and still not delivered" needs one. For the 4 given orders
it is assumed (about a day after the order, within kb-004's "ships in 1-2 business days").

Run from the repo root:  python part_c/generate_data.py
"""
import csv
import random
from collections import Counter
from datetime import datetime, timedelta
from pathlib import Path

DATA = Path(__file__).parent / "data"
AS_OF = datetime(2026, 12, 13, 18, 0)  # "today" for this dataset
DAYS_OF_HISTORY = 60
N_ORDERS = 1000
N_NEW_TICKETS = 78
SEED = 42

ORDER_FIELDS = ["order_id", "customer_phone", "customer_name", "created_at", "status",
                "courier", "awb", "pincode", "items", "total", "shipped_at"]
TICKET_FIELDS = ["ticket_id", "customer_phone", "created_at", "channel", "message", "status"]

# Assumed ship times for the 4 given orders (the given data has none). DB10233 is still packed.
GIVEN_SHIPPED_AT = {"DB10231": "2026-11-21T15:30:00", "DB10232": "2026-11-22T11:10:00",
                    "DB10233": "", "DB10234": "2026-11-19T16:45:00"}

PRODUCTS = {"Cold Brew 6-pack": 540, "Beans 250g": 399, "Instant Coffee": 249}  # prices from kb-006
COURIERS = {"Delhivery": "DL", "BlueDart": "BD", "Ecom Express": "EE", "XpressBees": "XB"}
COURIER_WEIGHTS = [45, 25, 15, 15]
PINCODES = ["560034", "560102", "400050", "400076", "110017", "110085", "380015", "382421",
            "411014", "600040", "500081", "700091", "302017", "122002", "201301", "395007",
            "226010", "160022", "682024", "452010"]
FIRST_NAMES = ["Aarav", "Aditi", "Akash", "Ananya", "Arjun", "Diya", "Farhan", "Gaurav", "Isha",
               "Kabir", "Kavya", "Manish", "Neha", "Nikhil", "Pooja", "Priya", "Rahul", "Riya",
               "Sanjay", "Sneha", "Tanvi", "Varun", "Vikram", "Zoya", "Harsh", "Meghna",
               "Dhruv", "Krupa", "Jay", "Nidhi"]

MESSAGES = {  # what a customer writes, by the status of their latest order
    "packed": ["when will my order ship?", "order kab dispatch hoga?",
               "It still shows packed, please check"],
    "shipped": ["where is my order??", "tracking not updating since 3 days",
                "order kab aayega?", "my parcel seems stuck, please help"],
    "delivered": ["received a leaking bottle", "got the wrong item in my box",
                  "it says delivered but I didn't get it"],
    "returned": ["when will I get my refund?", "return done, refund status?",
                 "I never got my coffee, refund please"],
}
FOLLOW_UPS = ["Still waiting, no reply yet!!", "Hello?? any update?",
              "This is my second message, please reply"]


def iso(dt):
    return dt.strftime("%Y-%m-%dT%H:%M:%S")


def read_csv(name):
    with open(DATA / name, encoding="utf-8", newline="") as f:
        return list(csv.DictReader(f))


def write_csv(name, fields, rows):
    with open(DATA / name, "w", encoding="utf-8", newline="") as f:
        writer = csv.DictWriter(f, fieldnames=fields)
        writer.writeheader()
        writer.writerows(rows)


def new_phone(used):
    while True:
        phone = random.choice("6789") + "".join(random.choices("0123456789", k=9))
        if phone not in used:
            used.add(phone)
            return phone


def new_awb(courier, used):
    while True:
        awb = COURIERS[courier] + str(random.randint(100000, 999999))
        if awb not in used:
            used.add(awb)
            return awb


def random_items():
    """Mostly one product, sometimes two; total uses the KB prices."""
    kinds = random.sample(list(PRODUCTS), k=1 if random.random() < 0.8 else 2)
    parts, total = [], 0
    for kind in kinds:
        qty = random.choices([1, 2, 3], weights=[70, 22, 8])[0]
        parts.append(f"{kind} x{qty}")
        total += PRODUCTS[kind] * qty
    return "; ".join(parts), total


def life_of_order(created):
    """What has happened to an order by AS_OF. Returns (status, shipped_at or None)."""
    shipped = created + timedelta(hours=random.randint(6, 48))
    if shipped > AS_OF:
        return "packed", None
    delivered = shipped + timedelta(days=random.randint(3, 7))
    stuck = random.random() < 0.03  # lost or delayed at the courier: never delivered
    if stuck or delivered > AS_OF:
        return "shipped", shipped
    if random.random() < 0.04:
        return "returned", shipped
    return "delivered", shipped


def assign_order_ids(rows, given):
    """Order IDs go up with time, like a real store. The given orders are DB10231-DB10234
    (18-25 Nov), so older generated orders count down from DB10230, newer ones up from DB10235."""
    cutoff = min(g["created_at"] for g in given)
    rows.sort(key=lambda r: r["created_at"])
    older = [r for r in rows if r["created_at"] < cutoff]
    newer = [r for r in rows if r["created_at"] >= cutoff]
    for i, row in enumerate(reversed(older)):
        row["order_id"] = f"DB{10230 - i}"
    for i, row in enumerate(newer):
        row["order_id"] = f"DB{10235 + i}"


def generate_orders(given):
    customers = {g["customer_phone"]: (g["customer_name"], g["pincode"]) for g in given}
    used_phones, used_awbs = set(customers), {g["awb"] for g in given if g["awb"]}
    rows = []
    for _ in range(N_ORDERS - len(given)):
        if random.random() < 0.35:  # repeat customer
            phone = random.choice(list(customers))
        else:
            phone = new_phone(used_phones)
            name = f"{random.choice(FIRST_NAMES)} {random.choice('ABDGJKMNPRSTV')}"
            customers[phone] = (name, random.choice(PINCODES))
        name, pincode = customers[phone]
        created = AS_OF - timedelta(seconds=random.randint(0, DAYS_OF_HISTORY * 86400))
        status, shipped = life_of_order(created)
        courier = random.choices(list(COURIERS), weights=COURIER_WEIGHTS)[0] if shipped else ""
        items, total = random_items()
        rows.append({"customer_phone": phone, "customer_name": name, "created_at": iso(created),
                     "status": status, "courier": courier,
                     "awb": new_awb(courier, used_awbs) if courier else "",
                     "pincode": pincode, "items": items, "total": total,
                     "shipped_at": iso(shipped) if shipped else ""})
    assign_order_ids(rows, given)
    for g in given:
        g["shipped_at"] = GIVEN_SHIPPED_AT[g["order_id"]]
    return sorted(given + rows, key=lambda r: r["created_at"])


def generate_tickets(orders, given_tickets):
    """New tickets come after the given ones (26 Nov), about each customer's latest order."""
    latest = {}
    for order in orders:  # orders are sorted by date, so the last one per phone wins
        latest[order["customer_phone"]] = order
    start = datetime(2026, 11, 26, 13, 0)
    candidates = [o for o in latest.values()
                  if datetime.fromisoformat(o["created_at"]) < AS_OF - timedelta(hours=6)]
    weights = [{"packed": 3, "shipped": 6, "delivered": 0.3, "returned": 3}[o["status"]]
               for o in candidates]
    rows = []
    for order in random.choices(candidates, weights=weights, k=N_NEW_TICKETS):
        earliest = max(start, datetime.fromisoformat(order["created_at"]))
        created = earliest + (AS_OF - earliest) * random.random()
        recent = AS_OF - created < timedelta(days=4)
        is_open = random.random() < (0.8 if recent else 0.2)
        rows.append({"customer_phone": order["customer_phone"], "created_at": created,
                     "channel": random.choices(["whatsapp", "email", "instagram"], [60, 30, 10])[0],
                     "message": random.choice(MESSAGES[order["status"]]),
                     "status": "open" if is_open else "closed"})
        if is_open and random.random() < 0.15:  # customer chases with a second open ticket
            rows.append({**rows[-1], "created_at": created + (AS_OF - created) * random.random(),
                         "message": random.choice(FOLLOW_UPS)})
    rows.sort(key=lambda r: r["created_at"])
    for i, row in enumerate(rows):
        row["ticket_id"] = f"T{503 + i}"
        row["created_at"] = iso(row["created_at"])
    return given_tickets + rows


def summary(orders, tickets):
    phones = Counter(o["customer_phone"] for o in orders)
    open_per_phone = Counter(t["customer_phone"] for t in tickets if t["status"] == "open")
    week_ago = iso(AS_OF - timedelta(days=7))
    stuck = [o for o in orders if o["status"] == "shipped" and o["shipped_at"] < week_ago]
    print(f"orders: {len(orders)}  by status: {dict(Counter(o['status'] for o in orders))}")
    print(f"customers: {len(phones)}  with more than 1 order: {sum(n > 1 for n in phones.values())}")
    print(f"tickets: {len(tickets)}  open: {sum(open_per_phone.values())}  "
          f"customers with >1 open ticket: {sum(n > 1 for n in open_per_phone.values())}")
    print(f"shipped more than 7 days ago, not delivered: {len(stuck)}")


def main():
    random.seed(SEED)
    orders = generate_orders(read_csv("orders_sample.csv"))
    tickets = generate_tickets(orders, read_csv("tickets_sample.csv"))
    write_csv("orders.csv", ORDER_FIELDS, orders)
    write_csv("tickets.csv", TICKET_FIELDS, tickets)
    summary(orders, tickets)


if __name__ == "__main__":
    main()
